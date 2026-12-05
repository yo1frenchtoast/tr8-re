#!/usr/bin/env python3
"""Talk to a TR-8 that runs the MIDI monitor build (patches/midimon, docs/MIDIMON.md).

  midimon.py --port hw:4,0,1 ping
  midimon.py --port hw:4,0,1 identity
  midimon.py --port hw:4,0,1 read 0x6007E100 32
  midimon.py --port hw:4,0,1 dump 0x6007E100 0x400 seq.bin
  midimon.py --port hw:4,0,1 snap before.snap iram tcm 0x6007E000+0x200
  midimon.py diff before.snap after.snap [--noise rest.snap ...]
  midimon.py --port hw:4,0,1 watch iram tcm

Over USB, give the TR-8's port "TR-8 MIDI 2" with --port (it does not echo). Over DIN, give
--in (the interface port that receives the TR-8's MIDI OUT) and --out (the port that drives its
MIDI IN). `amidi -l` lists the ports. Needs libasound (alsa-lib).

A RANGE is START-END, START+LENGTH or a region name: iram (internal RAM data and bss), tcm
(tightly coupled RAM), stacks (internal RAM that is zeroed at start), bss (main bss, 1.4 MB).
"""
import argparse, ctypes, ctypes.util, errno, json, select, sys, time

H = [0xF0, 0x7D, 0x54, 0x38]
ERRORS = {1: "bad message", 2: "address not allowed", 3: "unknown command"}
MAXREAD = 32
REGIONS = {                                   # docs/FINDINGS.md section 4
    "iram": (0x01010000, 0x01015274),
    "stacks": (0x01020000, 0x01028000),
    "tcm": (0x20000000, 0x20006250),
    "bss": (0x601264EC, 0x60280988),
}
# Buffers of USB-MIDI packets that change with every MIDI message, so `diff` and `watch` do not
# show them (unless --all). docs/FINDINGS.md section 10, "Send".
KNOWN_NOISE = [
    (0x20004514, 0x20004594),   # the USB-MIDI send ring of FUN_600087E0 (32 packets)
    (0x200047E4, 0x200057E4),   # a 4 KB ring of packets: clock F8, active sensing FE, CCs
]
SNAP_MAGIC = b"TR8SNAP1\n"


class MidiError(Exception):
    pass


# ---------------------------------------------------------------- link

class _Pollfd(ctypes.Structure):
    _fields_ = [("fd", ctypes.c_int), ("events", ctypes.c_short), ("revents", ctypes.c_short)]


class Link:
    """Raw MIDI through alsa-lib. Collects complete SysEx messages; every other message (notes,
    clocks while a pattern plays) is dropped."""
    NONBLOCK = 2

    def __init__(self, port_in, port_out=None):
        port_out = port_out or port_in
        name = ctypes.util.find_library("asound")
        if not name:
            raise MidiError("libasound not found (install alsa-lib)")
        self.a = a = ctypes.CDLL(name)
        a.snd_rawmidi_read.restype = a.snd_rawmidi_write.restype = ctypes.c_ssize_t
        a.snd_strerror.restype = ctypes.c_char_p
        self.hin, self.hout = ctypes.c_void_p(), ctypes.c_void_p()
        if port_in == port_out:
            self._open(ctypes.byref(self.hin), ctypes.byref(self.hout), port_in)
        else:
            self._open(ctypes.byref(self.hin), None, port_in)
            self._open(None, ctypes.byref(self.hout), port_out)
        pfd = _Pollfd()
        if a.snd_rawmidi_poll_descriptors(self.hin, ctypes.byref(pfd), 1) != 1:
            raise MidiError("no poll descriptor for " + port_in)
        self.fd = pfd.fd
        self.buf = ctypes.create_string_buffer(4096)
        self.sysex = None                     # bytes of the SysEx in progress
        self.messages = []
        self.drain()

    def _open(self, pin, pout, port):
        r = self.a.snd_rawmidi_open(pin, pout, port.encode(), self.NONBLOCK)
        if r < 0:
            raise MidiError(f"cannot open {port}: {self.a.snd_strerror(r).decode()}")

    def close(self):
        for h in (self.hin, self.hout):
            if h.value:
                self.a.snd_rawmidi_close(h)
                h.value = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def send(self, msg):
        data = bytes(msg)
        while data:
            r = self.a.snd_rawmidi_write(self.hout, data, len(data))
            if r == -errno.EAGAIN:
                time.sleep(0.0005)
                continue
            if r < 0:
                raise MidiError("write: " + self.a.snd_strerror(int(r)).decode())
            data = data[r:]

    def feed(self, data):
        for b in data:
            if b >= 0xF8:                     # real-time bytes can come inside a SysEx
                continue
            if b == 0xF0:
                self.sysex = [b]
            elif self.sysex is not None:
                if b == 0xF7:
                    self.messages.append(self.sysex + [b])
                    self.sysex = None
                elif b & 0x80:                # another status byte ends the SysEx
                    self.sysex = None
                else:
                    self.sysex.append(b)

    def _read(self, timeout):
        if not select.select([self.fd], [], [], max(timeout, 0))[0]:
            return False
        while True:
            r = self.a.snd_rawmidi_read(self.hin, self.buf, len(self.buf))
            if r == -errno.EAGAIN:
                return True
            if r < 0:
                raise MidiError("read: " + self.a.snd_strerror(int(r)).decode())
            self.feed(self.buf.raw[:r])

    def drain(self, limit=0.3):
        """Drop what is already received. Stop after `limit` seconds: a port that receives
        the TR-8's clock (USB port 1, DIN) is never quiet."""
        end = time.monotonic() + limit
        while time.monotonic() < end and self._read(min(0.05, end - time.monotonic())):
            pass
        self.messages, self.sysex = [], None

    def message(self, timeout):
        """Next complete SysEx message (a list of bytes), or None after `timeout` seconds."""
        end = time.monotonic() + timeout
        while not self.messages:
            if not self._read(end - time.monotonic()) and time.monotonic() >= end:
                return None
        return self.messages.pop(0)


def is_mon(m):
    return m[:4] == H and len(m) > 4


def check_error(m):
    if is_mon(m) and len(m) > 6 and m[4] == 0x7F:
        raise MidiError(f"TR-8 error {m[6]} ({ERRORS.get(m[6], '?')}) for command {m[5]:02X}")


# ---------------------------------------------------------------- protocol

def addr7(a):
    return [(a >> s) & 0x7F for s in (28, 21, 14, 7, 0)]


def unaddr7(g):
    a = 0
    for x in g:
        a = a << 7 | x
    return a & 0xFFFFFFFF


def read_request(a, n):
    return H + [0x02] + addr7(a) + [n, 0xF7]


def parse_read_reply(m):
    """(address, data) of a whole read reply, or None."""
    if not is_mon(m) or m[4] != 0x42 or len(m) < 12 or len(m) != 12 + 2 * m[10]:
        return None
    return unaddr7(m[5:10]), bytes(m[11 + 2 * i] << 4 | m[12 + 2 * i] for i in range(m[10]))


def request(link, msg, want, match=None, timeout=0.5, tries=3):
    """Send `msg`; return the first reply whose 5th byte is `want` and that `match` accepts
    (any other SysEx if want is None). A request with no reply is sent again, up to `tries`
    times: every request is a read, so a repeat is harmless. `link` is a Link, or any object
    with send(bytes) and message(timeout)."""
    for _ in range(tries):
        link.send(msg)
        end = time.monotonic() + timeout
        while True:
            m = link.message(end - time.monotonic())
            if m is None:
                break
            if m == list(msg):
                continue                      # the TR-8's echo of our request
            check_error(m)
            if want is None or (is_mon(m) and m[4] == want and (match is None or match(m))):
                return m
    raise MidiError("no reply (is a midimon build flashed? is the port right?)")


def ping(link):
    return request(link, H + [0x01, 0xF7], 0x41)[5]


def read(link, a, n):
    """One read of n <= 32 bytes."""
    def ok(m):
        r = parse_read_reply(m)
        return r is not None and r[0] == a and len(r[1]) == n
    return parse_read_reply(request(link, read_request(a, n), 0x42, ok))[1]


def read_block(link, a, size, window=8, timeout=0.3, tries=5, progress=None):
    """Read `size` bytes from `a`, with up to `window` requests in flight. A request with no
    reply after `timeout` seconds is sent again, up to `tries` times (a reply can be lost: the
    firmware's USB send gives up when its ring stays full; a request is a read, so a repeat is
    harmless). `link` is a Link, or any object with send(bytes) and message(timeout)."""
    chunks = [(a + o, min(MAXREAD, size - o)) for o in range(0, size, MAXREAD)]
    queue = list(chunks)
    sent = dict.fromkeys((ca for ca, _ in chunks), 0)
    flying = {}                               # address -> (n, deadline)
    got = {}
    while queue or flying:
        while queue and len(flying) < window:
            ca, n = queue.pop(0)
            sent[ca] += 1
            if sent[ca] > tries:
                raise MidiError(f"no reply for {ca:#010x} after {tries} tries")
            link.send(read_request(ca, n))
            flying[ca] = (n, time.monotonic() + timeout)
        m = link.message(min(d for _, d in flying.values()) - time.monotonic())
        if m is not None:
            check_error(m)
            r = parse_read_reply(m)
            if r and r[0] in flying and flying[r[0]][0] == len(r[1]):
                del flying[r[0]]
                got[r[0]] = r[1]
                if progress:
                    progress(sum(map(len, got.values())), size)
            continue                          # an echo, a late duplicate or another message
        now = time.monotonic()
        for ca, (n, d) in sorted(flying.items()):
            if d <= now:
                del flying[ca]
                queue.insert(0, (ca, n))
    return b"".join(got[ca] for ca, _ in chunks)


# ---------------------------------------------------------------- snapshots

def parse_range(s):
    s = s.strip().lower()
    if s in REGIONS:
        return REGIONS[s][0], REGIONS[s][1] - REGIONS[s][0]
    if "+" in s:
        a, n = s.split("+")
        return int(a, 0), int(n, 0)
    if "-" in s:
        a, b = s.split("-")
        return int(a, 0), int(b, 0) - int(a, 0)
    raise ValueError(f"bad range {s!r} (START-END, START+LENGTH or one of {', '.join(REGIONS)})")


class Snapshot:
    def __init__(self, blocks, info=None):
        self.blocks = blocks                  # [(address, bytes)]
        self.info = info or {}

    @property
    def ranges(self):
        return [(a, len(d)) for a, d in self.blocks]

    def save(self, path):
        head = dict(self.info, ranges=self.ranges)
        with open(path, "wb") as f:
            f.write(SNAP_MAGIC + json.dumps(head).encode() + b"\n")
            for _, d in self.blocks:
                f.write(d)

    @classmethod
    def load(cls, path):
        raw = open(path, "rb").read()
        if not raw.startswith(SNAP_MAGIC):
            raise MidiError(f"{path}: not a snapshot")
        end = raw.index(b"\n", len(SNAP_MAGIC))
        head = json.loads(raw[len(SNAP_MAGIC):end])
        blocks, p = [], end + 1
        for a, n in head.pop("ranges"):
            blocks.append((a, raw[p:p + n]))
            p += n
        if p != len(raw):
            raise MidiError(f"{path}: size does not match its header")
        return cls(blocks, head)


def snapshot(link, ranges, note="", progress=None, **kw):
    t = time.time()
    total, done = sum(n for _, n in ranges), [0]

    def step(k, _):
        if progress:
            progress(done[0] + k, total)
    blocks = []
    for a, n in ranges:
        blocks.append((a, read_block(link, a, n, progress=step, **kw)))
        done[0] += n
    return Snapshot(blocks, {"time": t, "seconds": round(time.time() - t, 2), "note": note})


def changed(a, b, noise=(), ignore=()):
    """Changed bytes (address, old, new) between two snapshots of the same ranges, without
    those that change between `a` and any snapshot in `noise`, and those in the `ignore`
    ranges [(start, end)]."""
    for s in (b, *noise):
        if s.ranges != a.ranges:
            raise MidiError("the snapshots do not cover the same ranges")
    out = []
    for i, (base, da) in enumerate(a.blocks):
        db = b.blocks[i][1]
        quiet = [s.blocks[i][1] for s in noise]
        for k in range(len(da)):
            if da[k] != db[k] and all(q[k] == da[k] for q in quiet) \
                    and not any(lo <= base + k < hi for lo, hi in ignore):
                out.append((base + k, da[k], db[k]))
    return out


def runs(changes, gap=4):
    """Group changed bytes that are less than `gap` bytes apart."""
    groups = []
    for c in changes:
        if groups and 0 < c[0] - groups[-1][-1][0] < gap:
            groups[-1].append(c)
        else:
            groups.append([c])
    return groups


def format_runs(changes, a=None, b=None, gap=4, limit=None):
    """Lines like `01012345 +3  old 00 00 01 -> new 00 00 02`: each run from its first to its
    last changed byte, unchanged bytes between them included when the snapshots are given
    (only the changed bytes otherwise). At most `limit` bytes are printed per run."""
    lines = []
    for g in runs(changes, gap):
        lo, hi = g[0][0], g[-1][0]
        if a is not None:
            old, new = byte_span(a, lo, hi), byte_span(b, lo, hi)
        else:
            old = bytes(o for _, o, _ in g)
            new = bytes(n for _, _, n in g)
        if limit and len(old) > limit:
            old, new, more = old[:limit], new[:limit], " ..."
        else:
            more = ""
        lines.append(f"{lo:08X} +{hi - lo + 1:<3} old {old.hex(' ')}{more} -> new {new.hex(' ')}{more}")
    return lines


def byte_span(s, lo, hi):
    for base, d in s.blocks:
        if base <= lo and hi < base + len(d):
            return d[lo - base:hi - base + 1]
    raise ValueError("span not in snapshot")


# ---------------------------------------------------------------- command line

def hexdump(a, data):
    for i in range(0, len(data), 16):
        row = data[i:i + 16]
        text = "".join(chr(b) if 32 <= b < 127 else "." for b in row)
        print(f"{a + i:08X}  {row.hex(' '):<47}  {text}")


def bar(done, total):
    print(f"\r{done}/{total} bytes", end="", file=sys.stderr, flush=True)


def watch(link, ranges, settle, ignore=(), out=print):
    """Print the bytes that change and keep their new value. First learn, for `settle`
    seconds, the bytes that change by themselves (counters, MIDI buffers, stacks): they are not
    shown. After that a change is shown when the new value is the same in two passes in a row,
    so a value that moves all the time (a counter the learning missed) is not shown either."""
    out(f"learning what changes by itself for {settle:g} s; do not touch the TR-8")
    prev = snapshot(link, ranges)
    noise = set()
    end = time.monotonic() + settle
    while time.monotonic() < end:
        s = snapshot(link, ranges)
        noise |= {c[0] for c in changed(prev, s, ignore=ignore)}
        prev = s
    out(f"{len(noise)} bytes change by themselves and are not shown; one pass reads "
        f"{sum(n for _, n in ranges)} bytes in {prev.info['seconds']} s. Go (Ctrl-C to stop).")
    shown = Snapshot([(a, bytearray(d)) for a, d in prev.blocks])
    t0 = time.monotonic()
    while True:
        s = snapshot(link, ranges)
        before = {k: v for k, _, v in changed(shown, prev, ignore=ignore)}
        new = [c for c in changed(shown, s, ignore=ignore)
               if c[0] not in noise and before.get(c[0]) == c[2]]
        for line in format_runs(new, gap=4, limit=16):
            out(f"{time.monotonic() - t0:7.2f}  {line}")
        for k, _, v in new:
            for base, d in shown.blocks:
                if base <= k < base + len(d):
                    d[k - base] = v
        prev = s


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", help="one port for both directions (USB: \"TR-8 MIDI 2\")")
    ap.add_argument("--in", dest="port_in", help="port that receives the TR-8's MIDI OUT")
    ap.add_argument("--out", dest="port_out", help="port that drives the TR-8's MIDI IN")
    ap.add_argument("--window", type=int, default=8, help="reads in flight (default 8)")
    ap.add_argument("--noise", action="append", default=[], help="diff: a snapshot taken at rest")
    ap.add_argument("--note", default="", help="snap: a note stored in the file")
    ap.add_argument("--ignore", action="append", default=[], metavar="RANGE",
                    help="diff, watch: do not show changes in RANGE")
    ap.add_argument("--all", action="store_true",
                    help="diff, watch: also show the MIDI buffers that are hidden by default")
    ap.add_argument("--settle", type=float, default=10, help="watch: seconds to learn the noise")
    ap.add_argument("cmd", choices=["ping", "identity", "read", "dump", "snap", "diff", "watch"])
    ap.add_argument("args", nargs="*")
    a = ap.parse_args()
    ignore = [] if a.all else list(KNOWN_NOISE)
    ignore += [(s, s + n) for s, n in map(parse_range, a.ignore)]
    try:
        if a.cmd == "diff":
            if len(a.args) != 2:
                ap.error("diff BEFORE AFTER")
            s1, s2 = Snapshot.load(a.args[0]), Snapshot.load(a.args[1])
            ch = changed(s1, s2, [Snapshot.load(p) for p in a.noise], ignore)
            print("\n".join(format_runs(ch, s1, s2)) or "no change")
            print(f"{len(ch)} bytes changed", file=sys.stderr)
            return
        pin, pout = (a.port, a.port) if a.port else (a.port_in, a.port_out)
        if not pin or not pout:
            ap.error("give --port, or --in and --out")
        with Link(pin, pout) as link:
            if a.cmd == "ping":
                print(f"midimon version {ping(link)}")
            elif a.cmd == "identity":
                print(bytes(request(link, [0xF0, 0x7E, 0x7F, 0x06, 0x01, 0xF7], None))
                      .hex(" ").upper())
            elif a.cmd in ("read", "dump"):
                addr, size = int(a.args[0], 0), int(a.args[1], 0)
                t = time.monotonic()
                data = read_block(link, addr, size, a.window,
                                  progress=bar if a.cmd == "dump" else None)
                if a.cmd == "dump":
                    open(a.args[2], "wb").write(data)
                    dt = time.monotonic() - t
                    print(f"\n{size} bytes from {addr:#010x} written to {a.args[2]} "
                          f"in {dt:.1f} s ({size / dt / 1024:.1f} KB/s)", file=sys.stderr)
                else:
                    hexdump(addr, data)
            elif a.cmd == "snap":
                ranges = [parse_range(r) for r in (a.args[1:] or ["iram", "tcm"])]
                s = snapshot(link, ranges, a.note, progress=bar, window=a.window)
                s.save(a.args[0])
                print(f"\n{sum(n for _, n in ranges)} bytes in {s.info['seconds']} s "
                      f"written to {a.args[0]}", file=sys.stderr)
            elif a.cmd == "watch":
                ranges = [parse_range(r) for r in (a.args or ["iram", "tcm"])]
                try:
                    watch(link, ranges, a.settle, ignore,
                          out=lambda t: print(t, flush=True))
                except KeyboardInterrupt:
                    pass
    except MidiError as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
