#!/usr/bin/env python3
"""Check tools/fxmeasure.py without a TR-8: its measurements on synthetic takes, the CC
conversion, the plans and the settings read through a fake monitor.

  python3 -I tests/check_fxmeasure.py
"""
import os, sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import fxmeasure as F  # noqa: E402

R = F.RATE
fails = 0


def expect(name, ok, detail=""):
    global fails
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name}" + ("" if ok else f"  {detail}"))


def burst(n=int(0.02 * R), seed=0):
    rng = np.random.default_rng(seed)
    return rng.standard_normal(n) * np.exp(-np.arange(n) / (0.004 * R))


def take(echoes, secs=3.0):
    """A hit at 0 and echoes [(ms, gain, side)], side L, R or C."""
    a = np.zeros((int(secs * R), 2))
    b = burst()
    a[:len(b)] += 0.5 * b[:, None]
    for ms, g, side in echoes:
        i = int(ms * R / 1000)
        if side in "LC":
            a[i:i + len(b), 0] += 0.5 * g * b
        if side in "RC":
            a[i:i + len(b), 1] += 0.5 * g * b
    return a


# Echoes every 370 ms, -9 dB each, centre: the One Head Tape type at TIME 64.
g = 10 ** (-9 / 20)
m = F.metrics(take([(370 * k, g ** k, "C") for k in range(1, 6)]))
times = [t for t, _, _ in m["echoes"]]
expect("echo times", times[:5] == [370, 740, 1110, 1480, 1850], times)
levels = [d for _, d, _ in m["echoes"]][:3]
expect("echo levels -9 dB each", all(abs(d - x) < 1.5 for d, x in zip(levels, (-9, -18, -27))), levels)
expect("echoes are centre", all(s == "C" for _, _, s in m["echoes"]), m["echoes"])

# Pan delay: left and right in turn.
m = F.metrics(take([(190, 0.9, "L"), (380, 0.8, "R"), (570, 0.7, "L"), (760, 0.6, "R")]))
expect("pan delay sides", [s for _, _, s in m["echoes"]][:4] == ["L", "R", "L", "R"], m["echoes"])

# A dry hit: no echo, short decay.
m = F.metrics(take([]))
expect("dry hit has no echo", m["echoes"] == [], m["echoes"])
expect("dry hit decays fast", m["t40"] <= 30 and m["t60"] <= 50, (m["t40"], m["t60"]))

# A long exponential tail: -20 dB after about 1 s.
a = np.zeros((3 * R, 2))
rng = np.random.default_rng(1)
tail = rng.standard_normal((3 * R, 2)) * np.exp(-np.arange(3 * R) / (R / np.log(10)))[:, None]
a += 0.3 * tail
m = F.metrics(a)
expect("decay -20 dB near 1 s", 900 <= m["t20"] <= 1100, m["t20"])
expect("decay -40 dB near 2 s", 1900 <= m["t40"] <= 2100, m["t40"])
expect("wide tail has low L/R correlation", abs(m["corr"]) < 0.1, m["corr"])

# Onset and silence.
a = np.zeros((R, 2))
a[5000, 1] = 0.3
expect("onset", F.hit_onset(a) == 5000, F.hit_onset(a))
expect("no onset in silence", F.hit_onset(np.zeros((R, 2))) is None)
expect("silent", F.silent(np.zeros((10, 2))) and not F.silent(a))

# Stored 0-255 value back to CC: CC v stores v * 255 / 127 (FINDINGS section 10).
expect("to_cc round trip", all(F.to_cc(v * 255 // 127) == v for v in range(128)))
expect("to_cc clamps", F.to_cc(-5) == 0 and F.to_cc(300) == 127)

# Plans.
expect("plan sizes", (len(F.plan("reverb")), len(F.plan("delay")), len(F.plan("hidden")),
                      len(F.plan("hidden-reverb")), len(F.plan("all"))) == (25, 17, 32, 25, 99))
expect("hidden-reverb takes: CC 102 = 8-14 at three TIMEs, reverb flushed",
       sorted((s[102], s[89]) for _, s, _, _ in F.plan("hidden-reverb") if s[102] > 7)
       == [(t, tm) for t in range(8, 15) for tm in (0, 64, 127)]
       and all(flush for *_, flush in F.plan("hidden-reverb")))
rev = F.plan("reverb")
expect("reverb takes flush and hold note 14",
       all(fl and hold == (14,) for _, _, hold, fl in rev[1:]), rev[1])
expect("delay takes hold note 16", all(hold == (16,) for _, _, hold, _ in F.plan("delay")[1:]))
expect("hidden plan uses CC 103 = 8-15",
       sorted({s[103] for _, s, _, _ in F.plan("hidden")}) == list(range(8, 16)))
try:
    F.plan("nope")
    expect("unknown plan refused", False)
except SystemExit:
    expect("unknown plan refused", True)


# The probe hit has a gate: Note Off in its own message, 10 ms or more after Note On (on the unit,
# Note Off in the same message as Note On, or 1 ms later, gave no sound: FINDINGS section 10).
ev = F.hit_events(11, 38)
on = [t for t, m in ev if m[0] == 0x9B and len(m) == 3]
off = [t for t, m in ev if m[0] == 0x8B and len(m) == 3]
expect("hit: Note On and Note Off in separate messages", len(on) == 1 and len(off) == 1, ev)
expect("hit: gate of 10 ms or more", on and off and off[0] - on[0] >= 0.010, ev)

# Settings read through a fake monitor.
class FakeLink:
    def __init__(self, mem):
        self.mem = mem

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        pass


mem = {}
for name, (_, cc, i) in F.INSTRUMENTS.items():
    mem[F.AREA1 + 4 * (i - 0x2A)] = 200
mem[F.AREA1 + 4 * (0x82 - 0x2A)] = 175          # reverb level
mem[F.EFX_TYPES] = 7
mem[F.EFX_TYPES + 4] = 12
mem[F.EFX_TYPES + 8] = -1                       # out of range: not sent back


def fake_read_block(link, a, size, **kw):
    out = bytearray()
    for o in range(0, size, 4):
        out += int(link.mem.get(a + o, 0)).to_bytes(4, "little", signed=True)
    return bytes(out)


F.M.Link = lambda port: FakeLink(mem)
F.M.read_block = fake_read_block
st = F.read_state(type("A", (), {"monitor": "fake"})())
expect("levels read back as CC", st[24] == F.to_cc(200) and st[88] == F.to_cc(200), st)
expect("reverb level read back", st[91] == F.to_cc(175), st.get(91))
expect("types read back", st[102] == 7 and st[103] == 12 and 104 not in st, st)
expect("no monitor, nothing read", F.read_state(type("A", (), {"monitor": None})()) is None)

print(f"{'ALL PASS' if not fails else f'{fails} FAILED'}")
sys.exit(1 if fails else 0)
