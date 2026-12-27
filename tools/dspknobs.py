#!/usr/bin/env python3
"""Emulate the stock knob functions of BD or SD and print the DSP parameters they write.

    python3 -I tools/dspknobs.py work/appA.bin [MODEL ...]      (bd0-bd10, sd0-sd7; a number alone is BD; default bd1 bd6; needs unicorn)

Research tool for issue #7: docs/FINDINGS.md section 10, "The interface of a tone". The firmware's own
set functions run with the model number in place; the writes to the parameter blocks of the two DSP
cores are recorded. Nothing initialises the engine objects, so the core shown (A or B) and the scale of
the level are not those of the unit; the parameter numbers and the other values are.
"""
import struct
import sys

from unicorn import UC_ARCH_ARM, UC_HOOK_MEM_WRITE, UC_MODE_THUMB, Uc
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_SP

BASE, FAST_RUN, FAST_IMAGE = 0x60000000, 0x01000400, 0x601265EC
SETTERS, COUNT = 0x6007ED88, 206            # {id, set, get}
PARAMS = (0x4014C000, 0x4016C000)           # 16 bytes per parameter, the value at +4
# instrument: model number, program records, knobs
INST = {"bd": (0x6009106C, 0x6008FC94, (("tune", 0x45), ("attack", 0x46), ("decay", 0x47), ("comp", 0x48), ("level", 0x49))),
        "sd": (0x60091070, 0x6008FCEC, (("tune", 0x4C), ("snappy", 0x4D), ("decay", 0x4E), ("comp", 0x4F), ("level", 0x50)))}
RET, STACK = 0x7000F000, 0x7000E000

if len(sys.argv) < 2:
    sys.exit(__doc__)
with open(sys.argv[1], "rb") as f:
    img = f.read()
models = [(a[:2], int(a[2:])) if a[:2] in INST else ("bd", int(a)) for a in sys.argv[2:]] or [("bd", 1), ("bd", 6)]
word = lambda a: struct.unpack_from("<I", img, a - BASE)[0]
uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
for addr, size in ((BASE, 0x02000000), (0x20000000, 0x20000), (0x01000000, 0x20000),
                   (0x40000000, 0x200000), (0x70000000, 0x10000)):
    uc.mem_map(addr, size)
uc.mem_write(BASE, img)
uc.mem_write(FAST_RUN, img[FAST_IMAGE - BASE:])
uc.mem_write(RET, b"\xfe\xe7")
written = {}


def on_write(_uc, _access, addr, _size, value, _data):
    for block in PARAMS:
        if block <= addr < block + 0x1000 and addr & 15 == 4:
            written[(addr - block) >> 4] = struct.unpack("<f", struct.pack("<I", value & 0xFFFFFFFF))[0]


uc.hook_add(UC_HOOK_MEM_WRITE, on_write, begin=0x40000000, end=0x401FFFFF)
setters = {word(SETTERS + 12 * i): word(SETTERS + 12 * i + 4) for i in range(COUNT)}
for inst, model in models:
    MODEL, CODE, KNOBS = INST[inst]
    uc.mem_write(MODEL, struct.pack("<I", model))
    print("%s model %d, DSP program 0x%08X" % (inst.upper(), model, word(word(CODE + 4 * model) + 8)))
    for name, pid in KNOBS:
        for value in (0, 64, 128, 192, 255):
            written.clear()
            for reg, v in ((UC_ARM_REG_R0, 0), (UC_ARM_REG_R1, value), (UC_ARM_REG_SP, STACK),
                           (UC_ARM_REG_LR, RET | 1)):
                uc.reg_write(reg, v)
            uc.emu_start(setters[pid] | 1, RET, count=400000)
            if uc.reg_read(UC_ARM_REG_PC) & ~1 != RET:
                sys.exit("%s: the function did not return" % name)
            print("  %-6s %3d  %s" % (name, value, "  ".join("C%03X = %.5g" % kv for kv in sorted(written.items()))))
