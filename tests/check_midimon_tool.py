#!/usr/bin/env python3
"""Check tools/midimon.py without a TR-8: a fake unit answers the monitor's protocol
(docs/MIDIMON.md) from a memory map, loses replies, echoes requests and sends clocks.

  python3 -I tests/check_midimon_tool.py
"""
import os, random, sys, tempfile, time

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

    def __init__(self, mem, drop=0.0, jumble=0, echo=False, seed=1, tick=None):
        self.mem, self.drop, self.jumble, self.echo = mem, drop, jumble, echo
        self.rng = random.Random(seed)
        self.out, self.held = [], []
        self.requests = 0
        self.tick = tick

    def send(self, msg):
        msg = list(msg)
        self.requests += 1
        if self.echo:
            self.out.append(msg)
        if msg[:4] == M.H and msg[4] == 0x02:
            a, n = M.unaddr7(msg[5:10]), msg[10]
            if any(x not in self.mem for x in range(a, a + n)):
                reply = M.H + [0x7F, 0x02, 0x02, 0xF7]
            else:
                data = [self.mem[x] for x in range(a, a + n)]
                reply = M.H + [0x42] + msg[5:11] + [v for b in data for v in (b >> 4, b & 15)] + [0xF7]
            if self.rng.random() >= self.drop:
                self.held.append(reply)
        elif msg[:4] == M.H and msg[4] == 0x01:
            self.held.append(M.H + [0x41, 0x01, 0xF7])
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

print("FAILED" if fails else "ALL PASS")
sys.exit(1 if fails else 0)
