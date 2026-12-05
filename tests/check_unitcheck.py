#!/usr/bin/env python3
"""Check tools/unitcheck.py without a TR-8: its CC table is the one of docs/FINDINGS.md
(section 10, "MIDI CC received"), and its helpers compute what the firmware computes.

  python3 -I tests/check_unitcheck.py
"""
import os, re, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import unitcheck as U  # noqa: E402

fails = 0


def expect(name, ok, detail=""):
    global fails
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name}" + ("" if ok else f"  {detail}"))


text = open(os.path.join(ROOT, "docs/FINDINGS.md"), encoding="utf-8").read()
section = text.split("**MIDI CC received**", 1)[1].split("\n\n", 2)[1]
pairs = {int(cc): int(i, 16) for cc, i in re.findall(r"\| (\d+) [^|]*\| `0x([0-9A-F]{2})`", section)}
expect("FINDINGS CC table = unitcheck CC_TO_ID", pairs == U.CC_TO_ID,
       f"only in FINDINGS: {set(pairs.items()) - set(U.CC_TO_ID.items())}, "
       f"only in the tool: {set(U.CC_TO_ID.items()) - set(pairs.items())}")
expect("CC_TO_ID: 46 CCs, all ids in area 1", len(U.CC_TO_ID) == 46 and all(
    U.AREA1[1] <= i < U.AREA1[1] + U.AREA1[2] for i in U.CC_TO_ID.values()))
expect("scatter_scale: 0, 127, 64, 20 -> 0, 9, 5, 1",
       [U.scatter_scale(v) for v in (0, 127, 64, 20)] == [0, 9, 5, 1])
s255 = lambda v: v * 255 // 127
expect("nearest_cc finds the closest CC", [s255(U.nearest_cc(t, s255)) for t in (0, 107, 128, 255)]
       == [0, 106, 128, 255])
expect("nearest_cc for the scatter: every value 0..9 has a CC",
       all(U.scatter_scale(U.nearest_cc(t, U.scatter_scale)) == t for t in range(10)))

print("FAILED" if fails else "ALL PASS")
sys.exit(1 if fails else 0)
