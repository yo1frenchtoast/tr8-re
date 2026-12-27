#!/usr/bin/env python3
"""Rebuild payload.json from fmbd.s and fmbd_hard.s (docs/FMBD.md). Then run patches/fmsd/build.py: its second payload holds these drums too.

    python3 -I patches/fmbd/build.py CLONE

CLONE = a clone of github.com/enorrmann/roland-plugout-reveng (MIT): its assembler is used. The patcher
itself does not need it."""
import json, os, struct, sys
if len(sys.argv) != 2:
    sys.exit(__doc__)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(sys.argv[1], "asm"))
import asm
sys.path.insert(0, HERE)
import tonepad

END = [0x1A03, 0xFF70, 0x00F8, 0x0001]       # the end words of the stock tones
# source, section, stock program that it replaces (BD tone 8, BD tone 9: no pad selects them), its size, name of the length in tools/tr8patch.py
VOICES = (("fmbd.s", ".dsp", 0x60087610, 966, "FMBD_LEN"), ("fmbd_hard.s", ".dsp_hard", 0x60087A68, 1004, "FMBD9_LEN"))
regions = []
for name, section, addr, room, length in VOICES:
    r = asm.Assembler().assemble(open(os.path.join(HERE, name)).read())
    if r.errors:
        sys.exit(f"{name}: {r.errors}")
    words = r.words + END
    if len(words) % 2 or 2 * len(words) > room:  # an even count: the stock loader then sends whole 32-bit words
        sys.exit(f"{name}: {len(words)} words: not even, or more than {room} bytes")
    data = b"".join(struct.pack("<I", words[i] << 16 | words[i + 1]) for i in range(0, len(words), 2))
    regions.append({"section": section, "addr": addr, "data": data.hex()})
    print(f"{name}: {len(data)} bytes; {length} in tools/tr8patch.py must be the same")
with open(os.path.join(HERE, "payload.json"), "w") as f:
    json.dump({"regions": regions + [tonepad.region(9, 0)], "symbols": tonepad.SYMBOLS}, f, indent=1)
    f.write("\n")
