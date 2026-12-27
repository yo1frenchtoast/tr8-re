#!/usr/bin/env python3
"""Rebuild payload.json from fmbd.s (docs/FMBD.md).

    python3 -I patches/fmbd/build.py CLONE

CLONE = a clone of github.com/enorrmann/roland-plugout-reveng (MIT): its assembler is used. The patcher
itself does not need it."""
import json, os, struct, sys
if len(sys.argv) != 2:
    sys.exit(__doc__)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(sys.argv[1], "asm"))
import asm

ADDR, ROOM = 0x600871C4, 954                 # the stock program of BD model 2
END = [0x1A03, 0xFF70, 0x00F8, 0x0001]       # its end words
r = asm.Assembler().assemble(open(os.path.join(HERE, "fmbd.s")).read())
if r.errors:
    sys.exit(f"fmbd.s: {r.errors}")
words = r.words + END
if len(words) % 2 or 2 * len(words) > ROOM:  # an even count: the stock loader then sends whole 32-bit words
    sys.exit(f"{len(words)} words: not even, or more than {ROOM} bytes")
data = b"".join(struct.pack("<I", words[i] << 16 | words[i + 1]) for i in range(0, len(words), 2))
with open(os.path.join(HERE, "payload.json"), "w") as f:
    json.dump({"regions": [{"section": ".dsp", "addr": ADDR, "data": data.hex()}], "symbols": {}}, f, indent=1)
    f.write("\n")
print(f"payload.json: {len(data)} bytes; the length in tools/tr8patch.py (FMBD_LEN) must be the same")
