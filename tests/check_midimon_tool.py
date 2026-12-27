#!/usr/bin/env python3
"""Check tools/midimon.py without a TR-8: a fake unit answers the monitor's protocol
(docs/MIDIMON.md) from a memory map, loses replies, echoes requests and sends clocks.

  python3 -I tests/check_midimon_tool.py
"""
import os, random, struct, sys, tempfile, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import midimon as M  # noqa: E402

fails = 0


def expect(name, ok, detail=""):
    global fails
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name}" + ("" if ok else f"  {detail}"))


class FakeTR8:
    """Answers read requests from `mem` {address: byte}. Replies can be lost (`drop`, a
    fraction), come in a different order (up to `jumble` replies are held back), and each
    request can be echoed. `tick(n)` is called after each request: it changes the memory."""

    def __init__(self, mem, drop=0.0, jumble=0, echo=False, seed=1, tick=None, version=1,
                 trace=None):
        self.mem, self.drop, self.jumble, self.echo = mem, drop, jumble, echo
        self.version, self.trace = version, trace
        self.mask = M.TRACE_DEFAULT
        self.kinds, self.pressed = [], []
        self.rng = random.Random(seed)
        self.out, self.held = [], []
        self.requests = 0
        self.tick = tick

    def send(self, msg):
        msg = list(msg)
        self.requests += 1
        if self.echo:
            self.out.append(msg)
        if msg[:4] == M.H and msg[4] in (0x02, 0x03):
            fast = msg[4] == 0x03
            if fast:
                self.kinds.append("fast")
            if fast and self.version < 2:
                reply = M.H + [0x7F, 0x03, 0x03, 0xF7]
            else:
                a = M.unaddr7(msg[5:10])
                n = msg[10] << 7 | msg[11] if fast else msg[10]
                if any(x not in self.mem for x in range(a, a + n)):
                    reply = M.H + [0x7F, msg[4], 0x02, 0xF7]
                elif fast:
                    data = [self.mem[x] for x in range(a, a + n)]
                    body = []
                    for i in range(0, n, 7):
                        g = data[i:i + 7]
                        body += [sum((b >> 7) << k for k, b in enumerate(g))] + [b & 0x7F for b in g]
                    reply = M.H + [0x43] + msg[5:12] + body + [0xF7]
                else:
                    data = [self.mem[x] for x in range(a, a + n)]
                    reply = M.H + [0x42] + msg[5:11] + [v for b in data for v in (b >> 4, b & 15)] + [0xF7]
            if self.rng.random() >= self.drop:
                self.held.append(reply)
        elif msg[:4] == M.H and msg[4] == 0x01:
            self.held.append(M.H + [0x41, self.version, 0xF7])
        elif msg[:4] == M.H and msg[4] == 0x04 and self.trace is not None:
            self.held.append(M.H + [0x44] + M.addr7(self.trace) + [0xF7])
        elif msg[:4] == M.H and msg[4] == 0x05 and self.trace is not None:
            self.mask = M.unaddr7(msg[5:10]) & 0x0E
            self.held.append(M.H + [0x45] + M.addr7(self.mask) + [0xF7])
        elif msg[:4] == M.H and msg[4] == 0x06:
            self.pressed.append(tuple(msg[5:7]))
            if self.rng.random() >= self.drop:
                self.held.append(M.H + [0x46] + msg[5:7] + [0xF7])
        while len(self.held) > self.jumble:
            self.out.append(self.held.pop(self.rng.randrange(len(self.held))))
        if self.tick:
            self.tick(self.requests)

    def message(self, timeout):
        if not self.out and self.held:      # the unit sends what it held back
            self.out.append(self.held.pop(0))
        return self.out.pop(0) if self.out else None


def memory(base, size, seed=7):
    rng = random.Random(seed)
    return {base + i: rng.randrange(256) for i in range(size)}


# --- parsing of the MIDI byte stream (a SysEx with clocks inside, a note between messages)
link = M.Link.__new__(M.Link)
link.sysex, link.messages = None, []
link.feed(bytes([0xF0, 0x7D, 0xF8, 0x54, 0x38, 0x41, 0x01, 0xFE, 0xF7, 0x9B, 0x24, 0x7F,
                 0xF0, 0x7D, 0x54, 0x90, 0xF0, 0x7E, 0xF7]))
expect("feed: clocks inside a SysEx are dropped, a status byte ends an open SysEx",
       link.messages == [[0xF0, 0x7D, 0x54, 0x38, 0x41, 0x01, 0xF7], [0xF0, 0x7E, 0xF7]],
       link.messages)

# --- opening a port that never stops receiving (the TR-8 sends its clock on USB 1 and DIN)
class Busy(M.Link):
    def __init__(self):
        self.sysex, self.messages, self.reads = None, [], 0

    def _read(self, timeout):
        self.reads += 1
        self.feed(bytes([0xF8]))
        return True


busy = Busy()
t = time.monotonic()
busy.drain(0.2)
expect("drain: ends on a port that is never quiet", time.monotonic() - t < 1 and busy.reads > 0)

# --- addresses and replies
expect("addr7 / unaddr7", all(M.unaddr7(M.addr7(a)) == a
                              for a in (0, 0x01010000, 0x6007E118, 0x61FFFFFF, 0xFFFFFFFF)))
r = M.parse_read_reply(M.H + [0x42] + M.addr7(0x20000010) + [2, 0x0A, 0x0B, 0x00, 0x01, 0xF7])
expect("parse_read_reply", r == (0x20000010, bytes([0xAB, 0x01])), r)
expect("parse_read_reply: wrong length", M.parse_read_reply(
    M.H + [0x42] + M.addr7(0x20000010) + [2, 0x0A, 0x0B, 0xF7]) is None)

# --- reads in flight: losses, order, echo
mem = memory(0x20000000, 3000)
want = bytes(mem[0x20000000 + i] for i in range(3000))
for name, kw in [("in order", {}),
                 ("echo", {"echo": True}),
                 ("lost replies", {"drop": 0.2}),
                 ("out of order", {"jumble": 5}),
                 ("all of them", {"drop": 0.2, "jumble": 5, "echo": True})]:
    fake = FakeTR8(mem, **kw)
    got = M.read_block(fake, 0x20000000, 3000, window=8, timeout=0)
    expect(f"read_block, {name}", got == want)
fake = FakeTR8(mem, echo=True)
expect("read: one block with an echo", M.read(fake, 0x20000100, 32) == want[0x100:0x120])
expect("ping", M.ping(FakeTR8(mem, echo=True)) == 1)
fake = FakeTR8(mem, drop=1.0)
try:
    M.read_block(fake, 0x20000000, 64, timeout=0, tries=3)
    expect("read_block: gives up", False)
except M.MidiError as e:
    expect("read_block: gives up after its tries", fake.requests == 2 * 3, f"{fake.requests} {e}")
try:
    M.read_block(FakeTR8(mem), 0x20000BC0, 0x100, timeout=0)
    expect("read_block: error reply", False)
except M.MidiError as e:
    expect("read_block: an error reply stops the read", "address not allowed" in str(e), e)

# --- fast read (version 2)
expect("unpack7", M.unpack7(bytes([0b101, 0x7F, 0x00, 0x7F, 0x01])) == bytes([0xFF, 0x00, 0xFF, 0x01]))
r = M.parse_fast_reply(M.H + [0x43] + M.addr7(0x100) + [0, 2, 0b10, 0x05, 0x06, 0xF7])
expect("parse_fast_reply", r == (0x100, bytes([0x05, 0x86])), r)
expect("parse_fast_reply: wrong length", M.parse_fast_reply(
    M.H + [0x43] + M.addr7(0x100) + [0, 3, 0b10, 0x05, 0x06, 0xF7]) is None)
mem = memory(0x20000000, 3000)
want = bytes(mem[0x20000000 + i] for i in range(3000))
for name, kw in [("in order", {}), ("all of them", {"drop": 0.2, "jumble": 5, "echo": True})]:
    fake = FakeTR8(mem, version=2, **kw)
    M.ping(fake)
    got = M.read_block(fake, 0x20000000, 3000, window=8, timeout=0)
    expect(f"read_block, fast, {name}", got == want and fake.kinds and fake.requests < 40,
           (got == want, fake.requests))
fake = FakeTR8(mem, version=1)
M.ping(fake)
expect("read_block: version 1 uses the old read", M.read_block(fake, 0x20000000, 300, timeout=0)
       == want[:300] and not fake.kinds)

# --- trace ring (patches/midimon/midimon.c): header, records of 8 words, seq + 1 first
TR, NREC = 0x60290D9C, 6
tmem = {}
def put(a, *words):
    for i, w in enumerate(words):
        for k, b in enumerate(struct.pack("<I", w)):
            tmem[a + 4 * i + k] = b
put(TR, 0x45435254, 1, 8, NREC, 0, 8, 0, 0)
for i in range(NREC):
    put(TR + 32 + 32 * i, *[0] * 8)
fmt = 0x60100000
for i, b in enumerate(b"vol %d id %#x %s!\0" + bytes(40)):
    tmem[fmt + i] = b
for i, b in enumerate(b"kick\0" + bytes(40)):
    tmem[fmt + 0x80 + i] = b
seq = [0]
def log(kind, *w):
    s = seq[0]; seq[0] += 1
    put(TR + 32 + 32 * (s % NREC), s + 1, kind, *w, 0x1234, 0)
    put(TR + 16, seq[0])
fake = FakeTR8(tmem, version=2, trace=TR)
M.ping(fake)
tr = M.Trace(fake, lambda a, n: M.read_block(fake, a, n, timeout=0))
expect("trace: address and header", (tr.base, tr.nrec, tr.seq) == (TR, NREC, 0))
log(3, fmt, (-5) & 0xFFFFFFFF, 0x2A, fmt + 0x80)
log(2, 0x2501, 0x82, 200, 0x6000FA57)
got = tr.poll()
expect("trace: two records", [r[1] for r in got] == [3, 2] and tr.lost == 0, got)
expect("trace: debug text formatted", tr.describe(got[0]).endswith("txt  'vol -5 id 0x2a kick!'"),
       tr.describe(got[0]))
expect("trace: parameter write", "prm  area 1  id 0x082  value 200  from 0x6000fa56" in tr.describe(got[1]),
       tr.describe(got[1]))
log(1, 0x6014A164, 0x20, 0x3F800000, 0x60026B5B)
expect("trace: sound engine, value as float too",
       "(1)" in tr.describe(tr.poll()[0]))
for i in range(NREC + 3):
    log(2, 0, i, i, 0)
got = tr.poll()
expect("trace: the ring wrapped, 3 lost, the last NREC kept",
       (tr.lost, len(got), got[-1][3]) == (3, NREC, NREC + 2), (tr.lost, len(got)))
log(4, 0x2B0, 5, 0x3F800000, 0x5555)                # kind 4: caller and routine in words 6, 7
seq[0] -= 1; put(TR + 32 + 32 * (seq[0] % NREC), seq[0] + 1, 4, 0x2B0, 5, 0x3F800000, 0x5555,
                  0x6001F56B, 0x6F71 << 16 | 15); seq[0] += 1
d = tr.describe(tr.poll()[-1])
expect("trace: engine call", "eng  0x01006f70  r1 0x000002b0  r2 0x0005  r3 0x3f800000 (1)  sp0 0x5555"
       "  from 0x6001f56a [irq 15]" in d, d)
put(TR + 32 + 32 * (seq[0] % NREC), seq[0] + 1, 5, 0x6001BD8D, 0x6000F935, 0, 0, 0, 0); seq[0] += 1
put(TR + 16, seq[0])
d = tr.describe(tr.poll()[-1])
expect("trace: call chain (kind 5), nearest first", d.endswith("stk  0x6001bd8c < 0x6000f934"), d)
expect("trace: nothing new", tr.poll() == [])
expect("trace mask", M.trace_mask(fake, 0xFF) == 0x0E and fake.mask == 0x0E)
expect("cformat", M.cformat("%5d|%-3u|%02X|%c|%%|%s", [-1 & 0xFFFFFFFF, 7, 10, 65]) ==
       "   -1|7  |0A|A|%|<0x0>")

# --- ranges
expect("parse_range", [M.parse_range(x) for x in ("tcm", "0x6007E100+0x40", "0x100-0x180")]
       == [(0x20000000, 0x6250), (0x6007E100, 0x40), (0x100, 0x80)])

# --- snapshots, diff, noise and ignored ranges
mem = memory(0x20000000, 0x100)
mem.update(memory(0x01010000, 0x80, seed=9))
ranges = [(0x20000000, 0x100), (0x01010000, 0x80)]
s1 = M.snapshot(FakeTR8(mem, drop=0.1, jumble=3), ranges, "before", timeout=0)
path = os.path.join(tempfile.mkdtemp(), "a.snap")
s1.save(path)
s1b = M.Snapshot.load(path)
expect("snapshot: save and load", s1b.blocks == s1.blocks and s1b.info["note"] == "before")
mem[0x20000040] ^= 1                                  # a counter
noise = M.snapshot(FakeTR8(mem), ranges, timeout=0)
mem[0x20000040] ^= 3
mem[0x200000F0] ^= 0xFF                               # in an ignored range
mem[0x01010010] = (mem[0x01010010] + 1) & 255         # the knob
mem[0x01010012] = (mem[0x01010012] + 1) & 255
s2 = M.snapshot(FakeTR8(mem), ranges, timeout=0)
expect("changed", [c[0] for c in M.changed(s1, s2)] == [0x20000040, 0x200000F0, 0x01010010, 0x01010012])
ch = M.changed(s1, s2, [noise], [(0x200000E0, 0x20000100)])
expect("changed: noise and ignored ranges", [c[0] for c in ch] == [0x01010010, 0x01010012], ch)
lines = M.format_runs(M.changed(s1, s2), s1, s2)
expect("format_runs: a run per area, never across blocks",
       len(lines) == 3 and lines[2].startswith("01010010 +3 "), lines)

# --- watch: a counter that moves all the time, a buffer that is ignored, a knob turned once
mem = memory(0x01010000, 0x40, seed=3)
state = {"passes": 0, "go": None}


def tick(n):
    if n % 2 == 0:                                    # one pass = 2 requests of 32 bytes
        state["passes"] += 1
        mem[0x01010004] = (mem[0x01010004] + 1) & 255
        mem[0x01010030] = state["passes"] & 255
        if state["go"] is not None:
            if state["passes"] == state["go"] + 5:
                mem[0x01010021] = 0x5A
            if state["passes"] == state["go"] + 20:
                raise KeyboardInterrupt


printed = []


def out(line):
    printed.append(line)
    if line.endswith("(Ctrl-C to stop)."):
        state["go"] = state["passes"]


try:
    M.watch(FakeTR8(mem, tick=tick), [(0x01010000, 0x40)], 0.05,
            [(0x01010030, 0x01010031)], out)
except KeyboardInterrupt:
    pass
shown = [p.split()[1] for p in printed[2:]]
expect("watch: only the knob is shown", shown == ["01010021"], printed)

# --- panel buttons (version 3)
def presses(chord, **kw):
    fake = FakeTR8({}, **{"version": 3, **kw})
    try:
        M.tap(fake, chord, 0, 0)
        return fake.pressed, None
    except M.MidiError as e:
        return fake.pressed, str(e)
expect("tap: press, then release", presses("pad3") == ([(2, 1), (2, 0)], None))
expect("tap: a chord releases in the reverse order", presses("clear+bd") == ([(0x1C, 1), (0x21, 1), (0x21, 0), (0x1C, 0)], None))
expect("tap: an unknown name presses nothing", presses("clear+nope")[0] == [])
expect("tap: version 2 is refused, nothing sent", presses("pad1", version=2)[0] == [])
class Deaf(FakeTR8):                       # answers the first press only, then no reply at all
    def message(self, timeout):
        return super().message(timeout) if len(self.pressed) < 2 else None
deaf, real = Deaf({}, version=3), M.request
M.request = lambda l, m, w, k=None: real(l, m, w, k, timeout=0)
try:
    M.tap(deaf, "clear+bd", 0, 0); err = ""
except M.MidiError as e:
    err = str(e)
M.request = real
expect("tap: with no reply, every pressed button is still released", {(0x21, 0), (0x1C, 0)} <= set(deaf.pressed) and "bd" in err, (deaf.pressed, err))

print("FAILED" if fails else "ALL PASS")
sys.exit(1 if fails else 0)
