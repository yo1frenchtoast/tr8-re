#!/usr/bin/env python3
"""List the DSP programs in an extracted module (work/appA.bin, work/appB.bin).

    python3 -I tools/dspprogs.py work/appA.bin work/appB.bin

A program is found by its record {DSP byte address, length in bytes, pointer}. It is then cut into
instructions with the length rule documented for the SYSTEM-8 and the SYSTEM-1 by
github.com/enorrmann/roland-plugout-reveng: a 32-bit word holds two 16-bit words, the upper half
first, and the low 5 bits of an instruction's first word are its length in words. If the rule fits,
the last instruction ends exactly at the end of the program. Shuffled programs are the control.
docs/FINDINGS.md section 10, "The DSP programs".
"""
import random
import struct
import sys

BASE = 0x60000000
MARKERS = (0xFF70, 0xFF71)      # second word of every program


def stream(d, src, length):
    raw = d[src - BASE:src - BASE + ((length + 3) & ~3)]
    return [h for (w,) in struct.iter_unpack("<I", raw) for h in (w >> 16, w & 0xFFFF)][:length // 2]


def count(words):
    """Number of instructions, or None if they do not end exactly at the end of the program."""
    i = n = 0
    while i < len(words):
        size = words[i] & 31
        if not size:
            return None
        i += size
        n += 1
    return n if i == len(words) else None


def programs(d):
    found = {}
    for off in range(0, len(d) - 12, 4):
        addr, length, src = struct.unpack_from("<3I", d, off)
        if (0 < addr and 40 <= length < 0x4000 and length % 2 == 0 and addr + length <= 0x10000
                and src % 4 == 0 and BASE <= src < BASE + len(d) - length
                and stream(d, src, length)[1] in MARKERS):
            found.setdefault((addr, length, src), off + BASE)
    return found


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    rng = random.Random(1)
    bad = 0
    for path in sys.argv[1:]:
        with open(path, "rb") as f:
            d = f.read()
        progs = programs(d)
        control = fit = 0
        print("%s\n  DSP addr  bytes  instructions  record      code" % path)
        for (addr, length, src), rec in sorted(progs.items()):
            words = stream(d, src, length)
            n = count(words)
            fit += n is not None
            print("  0x%04X    %5d  %-12s  0x%08X  0x%08X" % (addr, length, n or "NO FIT", rec, src))
            for _ in range(100):
                rng.shuffle(words)
                control += count(words) is not None
        bad += len(progs) - fit
        print("  %d programs, %d fit; control: %d of %d shuffled programs fit"
              % (len(progs), fit, control, 100 * len(progs)))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
