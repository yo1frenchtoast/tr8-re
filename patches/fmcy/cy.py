"""The source of one FM cymbal, "CC" (crash.s) or "RC" (ride.s) (docs/FMCY.md)."""
import os, re
DRUMS = {"CC": dict(file="crash.s", TRIG=0x6014, TUNE=0xC025, DECAY=0xC024, LEVEL=0xC02A, OUT=0x2002, cells=0x0190,
                    names="T L F A E B P1 P2 P3 P4 Y1 Y2 H1 M1 H2 H3 M2 M3"),
         "RC": dict(file="ride.s", TRIG=0x6015, TUNE=0xC035, DECAY=0xC037, LEVEL=0xC034, OUT=0x2003, cells=0x0226,
                    names="T L E A D B P1 P2 P3 P4 P5 Y1 Y2 H1 H2 M1 M2")}


def source(drum):
    d = DRUMS[drum]
    place = {k: d[k] for k in ("TRIG", "TUNE", "DECAY", "LEVEL", "OUT")}
    for i, n in enumerate(d["names"].split()):          # the memory moves by one word per sample: two words for each value
        place[n], place[n + "+"] = d["cells"] + 2 * i, d["cells"] + 2 * i + 1
    text = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), d["file"])).read()
    return "".join(x if x.startswith(";") else re.sub(r"<([^>]+)>", lambda m: "%04x" % place[m[1]], x) for x in text.splitlines(True))
