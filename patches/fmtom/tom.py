"""The source of one FM tom: drum LT, MT or HT, voice A (sine with sub bass) or B (the same with an FM attack), from fmtom.s (docs/FMTOM.md)."""
import os, re
# T0, SLOPE: step of the phase = SLOPE x (TUNE - T0). D0, D1: decay per sample = -(D0 + D1 x x), x = 1 (DECAY 0) to 0.
DRUMS = {"LT": dict(TRIG=0x600E, TUNE=0xC005, DECAY=0xC006, LEVEL=0xC008, OUT=0x2000, cells=0x0064, T0=.000532, SLOPE=.243, D0=.000022, D1=.00015),
         "MT": dict(TRIG=0x600F, TUNE=0xC015, DECAY=0xC016, LEVEL=0xC018, OUT=0x2001, cells=0x012C, T0=.002472, SLOPE=.3264, D0=.000026, D1=.000176),
         "HT": dict(TRIG=0x6010, TUNE=0xC004, DECAY=0xC005, LEVEL=0xC007, OUT=0x2000, cells=0x0064, T0=.007631, SLOPE=.4861, D0=.000031, D1=.000214)}
NAMES = "T L E P A V S C M"                             # the state: two words for each value, because the memory moves by one word per sample
CODES = ("TRIG", "TUNE", "DECAY", "LEVEL", "OUT")


def source(drum, voice):
    d, place = DRUMS[drum], {}
    for k in CODES:
        place[k] = "%04x" % d[k]
    for i, n in enumerate(NAMES.split()):
        place[n], place[n + "+"] = "%04x" % (d["cells"] + 2 * i), "%04x" % (d["cells"] + 2 * i + 1)
    for k in ("T0", "SLOPE", "D0", "D1"):
        place[k] = "%.8f" % d[k]
    out = []
    for x in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fmtom.s")).read().splitlines(True):
        if x.startswith("B: "):
            if voice != "B":
                continue
            x = x[3:]
        out.append(x if x.startswith(";") else re.sub(r"<([^>]+)>", lambda m: place[m[1]], x))
    return "".join(out)
