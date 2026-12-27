"""The source of one FM hi-hat, "CH" or "OH", from fmhh.s (docs/FMHH.md)."""
import os, re
NAMES = "T L K C E A P1 P2 P3 Y1 Y2 H1 H2 M1 M2".split()
DRUMS = {"CH": dict(TRIG=0x6012, TUNE=0xC026, LEVEL=0xC029, OUT=0x2002, cells=0x01F4),
         "OH": dict(TRIG=0x6013, TUNE=0xC037, LEVEL=0xC03A, OUT=0x2003, cells=0x02BC)}


def source(drum):
    d = DRUMS[drum]
    place = {k: v for k, v in d.items() if k != "cells"}
    for i, n in enumerate(NAMES):            # the memory moves by one word per sample: two words for each value
        place[n], place[n + "+"] = d["cells"] + 2 * i, d["cells"] + 2 * i + 1
    out = []
    for line in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fmhh.s")).read().splitlines():
        if line[:3] in ("CH:", "OH:"):
            if line[:2] != drum:
                continue
            line = line[4:]
        if not line.startswith(";"):
            line = re.sub(r"<([^>]+)>", lambda m: "%04x" % place[m[1]], line)
        out.append(line)
    return "\n".join(out) + "\n"
