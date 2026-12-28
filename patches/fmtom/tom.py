"""The source of one voice of LT, MT or HT (docs/FMTOM.md): the toms A (sine with sub bass) and B (the same with an FM attack) from fmtom.s, the zaps C (sine) and D (with FM) from zap.s."""
import math, os, re
# T0, SLOPE: step of the phase = SLOPE x (TUNE - T0). D0, D1: decay per sample = -(D0 + D1 x x), x = 1 (DECAY 0) to 0.
DRUMS = {"LT": dict(TRIG=0x600E, TUNE=0xC005, DECAY=0xC006, LEVEL=0xC008, OUT=0x2000, cells=0x0064, T0=.000532, SLOPE=.243, D0=.000022, D1=.00015),
         "MT": dict(TRIG=0x600F, TUNE=0xC015, DECAY=0xC016, LEVEL=0xC018, OUT=0x2001, cells=0x012C, T0=.002472, SLOPE=.3264, D0=.000026, D1=.000176),
         "HT": dict(TRIG=0x6010, TUNE=0xC004, DECAY=0xC005, LEVEL=0xC007, OUT=0x2000, cells=0x0064, T0=.007631, SLOPE=.4861, D0=.000031, D1=.000214)}
# The zaps, for the same three toms. HZ: start of the fall with TUNE left, middle, right. RATIO: start / end. GAIN: C, D.
ZAPS = {"LT": dict(HZ=(900, 1530, 2600), RATIO=26, GAIN=(.65, .61), T0=.00439, T2=.00739),
        "MT": dict(HZ=(1800, 3000, 5000), RATIO=32, GAIN=(.55, .55), T0=.006812, T2=.009812),
        "HT": dict(HZ=(3500, 5612, 9000), RATIO=36, GAIN=(.49, .49), T0=.011917, T2=.014917)}
RATE = 96000
NAMES = "T L E P A V S C M"                             # the state: two words for each value, because the memory moves by one word per sample
CODES = ("TRIG", "TUNE", "DECAY", "LEVEL", "OUT")


def source(drum, voice):
    d, place, zap = dict(DRUMS[drum]), {}, voice in "CD"
    if zap:
        z = ZAPS[drum]
        y0, y1, y2 = (2 * f / RATE for f in z["HZ"])
        c2 = 2 * (y0 + y2 - 2 * y1)
        # the amplitude falls with 0.75 of the time of the fall, which is 600 ms (DECAY right) to 50 ms
        d.update(T0=z["T0"], TX=1 / (z["T2"] - z["T0"]), C0=y0, C1=y2 - y0 - c2, C2=c2, END=.6 / z["RATIO"], PK=.75 * math.log(z["RATIO"]),
                 D0=1 / (.75 * .6 * RATE), D1=(1 / .05 - 1 / .6) / (.75 * RATE), GAIN=z["GAIN"][voice == "D"])
    for k in CODES:
        place[k] = "%04x" % d[k]
    for i, n in enumerate(NAMES.split()):
        place[n], place[n + "+"] = "%04x" % (d["cells"] + 2 * i), "%04x" % (d["cells"] + 2 * i + 1)
    for k in ("T0", "D0", "D1") + (("TX", "C0", "C1", "C2", "END", "PK", "GAIN") if zap else ("SLOPE",)):
        place[k] = "%.8f" % d[k]
    out = []
    for x in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "zap.s" if zap else "fmtom.s")).read().splitlines(True):
        if x.startswith("B: "):
            if voice in "AC":
                continue
            x = x[3:]
        out.append(x if x.startswith(";") else re.sub(r"<([^>]+)>", lambda m: place[m[1]], x))
    return "".join(out)
