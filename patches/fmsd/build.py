#!/usr/bin/env python3
"""Rebuild payload.json and payload_fmbd_fmsd.json from fmsd.s (docs/FMSD.md).

    python3 -I patches/fmsd/build.py CLONE

CLONE = a clone of github.com/enorrmann/roland-plugout-reveng (MIT): its assembler is used. The patcher
itself does not need it."""
import json, os, struct, sys
if len(sys.argv) != 2:
    sys.exit(__doc__)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(sys.argv[1], "asm"))
import asm
FMBD = os.path.join(HERE, "../fmbd")
sys.path.insert(0, FMBD)
import tonepad

ADDR, ROOM = 0x6008BC28, 2630               # the stock program of SD tone 8, which no pad selects
END = [0x1A03, 0xFF70, 0x00F8, 0x0001]       # its end words
r = asm.Assembler().assemble(open(os.path.join(HERE, "fmsd.s")).read())
if r.errors:
    sys.exit(f"fmsd.s: {r.errors}")
words = r.words + END
if len(words) % 2 or 2 * len(words) > ROOM:  # an even count: the stock loader then sends whole 32-bit words
    sys.exit(f"{len(words)} words: not even, or more than {ROOM} bytes")
data = b"".join(struct.pack("<I", words[i] << 16 | words[i + 1]) for i in range(0, len(words), 2))
mine = {"section": ".dsp", "addr": ADDR, "data": data.hex()}
bd = json.load(open(os.path.join(FMBD, "payload.json")))["regions"][:2]     # build patches/fmbd first
for name, regions in (("payload.json", [mine, tonepad.region(0, 8)]),
                      ("payload_fmbd_fmsd.json", bd + [dict(mine, section=".dsp_sd"), tonepad.region(9, 8)])):
    with open(os.path.join(HERE, name), "w") as f:
        json.dump({"regions": regions, "symbols": tonepad.SYMBOLS}, f, indent=1)
        f.write("\n")
print(f"payload.json: {len(data)} bytes; the length in tools/tr8patch.py (FMSD_LEN) must be the same")
