#!/usr/bin/env python3
"""Talk to a TR-8 that runs the MIDI monitor build (patches/midimon, docs/MIDIMON.md).

  midimon.py --in hw:4,0,1 --out hw:4,0,1 ping
  midimon.py --in hw:4,0,1 --out hw:4,0,1 read 0x6007E100 32
  midimon.py --in hw:4,0,1 --out hw:4,0,1 dump 0x6007E100 0x400 seq.bin
  midimon.py --in hw:4,0,1 --out hw:4,0,1 identity

Over USB, give the TR-8's port "TR-8 MIDI 2" for both (it does not echo). Over DIN, --in is the
interface port that receives the TR-8's MIDI OUT, --out the port that drives its MIDI IN
(`amidi -l` lists them). Needs `amidi` (alsa-utils). The TR-8 echoes every message it receives
to its MIDI OUT; the tool skips the echo of its own request.
"""
import argparse, os, select, subprocess, sys, time

H = [0xF0, 0x7D, 0x54, 0x38]
ERRORS = {1: "bad message", 2: "address not allowed", 3: "unknown command"}
MAXREAD = 32


class Link:
    def __init__(self, port_in, port_out):
        self.port_out = port_out
        self.rx = subprocess.Popen(["amidi", "-p", port_in, "-d"], stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL)
        time.sleep(0.5)                     # let amidi open the port before the first request
        self.pending = []

    def close(self):
        self.rx.terminate()

    def send(self, msg):
        subprocess.run(["amidi", "-p", self.port_out, "-S", " ".join(f"{b:02X}" for b in msg)],
                       check=True)

    def message(self, timeout):
        """Next complete SysEx message (a list of bytes), or None after `timeout` seconds."""
        end = time.monotonic() + timeout
        while True:
            if "F7" in self.pending:
                i = self.pending.index("F7")
                msg, self.pending = self.pending[:i + 1], self.pending[i + 1:]
                if "F0" in msg:
                    return [int(x, 16) for x in msg[msg.index("F0"):]]
                continue
            left = end - time.monotonic()
            if left <= 0 or not select.select([self.rx.stdout], [], [], min(left, 0.2))[0]:
                if left <= 0:
                    return None
                continue
            # amidi prints each byte as two hex digits, a newline before each status byte
            chunk = os.read(self.rx.stdout.fileno(), 4096)
            if not chunk:
                sys.exit("amidi stopped (is the --in port busy or wrong?)")
            self.pending += chunk.decode().split()
            # keep the SysEx in progress only: notes and clocks (a pattern plays) are dropped
            self.pending = self.pending[self.pending.index("F0"):] if "F0" in self.pending else []

    def request(self, msg, want, match=None, timeout=0.5, tries=3):
        """Send `msg`; return the first reply whose 5th byte is `want` and that `match` accepts
        (any message if want is None). A request with no reply is sent again, up to `tries`
        times: every request is a read, so a repeat is harmless. A late reply to an earlier
        try does not match a later read (`match` checks the address)."""
        for _ in range(tries):
            self.send(msg)
            end = time.monotonic() + timeout
            while True:
                left = end - time.monotonic()
                m = self.message(left) if left > 0 else None
                if m is None:
                    break
                if m == msg:
                    continue                # the TR-8's echo of our request
                if m[:4] == H and len(m) > 6 and m[4] == 0x7F:
                    sys.exit(f"TR-8 error {m[6]} ({ERRORS.get(m[6], '?')}) for command {m[5]:02X}")
                if want is None or (m[:4] == H and len(m) > 4 and m[4] == want
                                    and (match is None or match(m))):
                    return m
        sys.exit("no reply (is a midimon build flashed? are --in/--out right?)")


def addr7(a):
    return [(a >> s) & 0x7F for s in (28, 21, 14, 7, 0)]


def read(link, a, n):
    ok = lambda m: m[5:10] == addr7(a) and len(m) > 10 and m[10] == n and len(m) == 12 + 2 * n
    m = link.request(H + [0x02] + addr7(a) + [n, 0xF7], 0x42, ok)
    return bytes(m[11 + 2 * i] << 4 | m[12 + 2 * i] for i in range(n))


def hexdump(a, data):
    for i in range(0, len(data), 16):
        row = data[i:i + 16]
        text = "".join(chr(b) if 32 <= b < 127 else "." for b in row)
        print(f"{a + i:08X}  {row.hex(' '):<47}  {text}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--in", dest="port_in", required=True)
    ap.add_argument("--out", dest="port_out", required=True)
    ap.add_argument("cmd", choices=["ping", "read", "dump", "identity"])
    ap.add_argument("args", nargs="*")
    a = ap.parse_args()
    link = Link(a.port_in, a.port_out)
    try:
        if a.cmd == "ping":
            m = link.request(H + [0x01, 0xF7], 0x41)
            print(f"midimon version {m[5]}")
        elif a.cmd == "identity":
            req = [0xF0, 0x7E, 0x7F, 0x06, 0x01, 0xF7]
            print(bytes(link.request(req, None)).hex(" ").upper())
        elif a.cmd in ("read", "dump"):
            addr, size = int(a.args[0], 0), int(a.args[1], 0)
            data = b""
            while len(data) < size:
                n = min(MAXREAD, size - len(data))
                data += read(link, addr + len(data), n)
            if a.cmd == "dump":
                open(a.args[2], "wb").write(data)
                print(f"{size} bytes from {addr:#010x} written to {a.args[2]}")
            else:
                hexdump(addr, data)
    finally:
        link.close()


if __name__ == "__main__":
    main()
