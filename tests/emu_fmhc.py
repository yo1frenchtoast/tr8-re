#!/usr/bin/env python3
"""Test the FM shaker patch (patches/fmhc, docs/FMHC.md) in the patched image. Modelled on emu_fmsd.py.

  python3 tests/emu_fmhc.py work/patched_fmhc/appA.bin [work/patched_stock/appA.bin]

The firmware's own program loader and HC knob functions run in emulation. The DSP is not emulated here:
tools/dsp/emu_fmhc.py does that, with enorrmann's emulator. Neither proves that the unit runs the program.
"""
import json, os, struct, sys
from unicorn import Uc, UcError, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import *

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import dspprogs, tr8patch as T
BASE, FAST_IMG, FAST_RUN, RET = 0x60000000, 0x601265EC, 0x01000400, 0x7000F000
CODE_TABLE, MODEL, LOAD, DSP_OBJ = 0x6008FD2C, 0x60091084, 0x0100793A, 0x20000A2C
SETTERS = 0x6007ED88
img = open(sys.argv[1], "rb").read()
stock = open(sys.argv[2], "rb").read() if len(sys.argv) > 2 else None
fails = 0


def check(name, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f": got {got}, expected {want}"))


w32 = lambda d, a: struct.unpack_from("<I", d, a - BASE)[0]
rec = w32(img, CODE_TABLE + 4 * 7)
addr, length, src = (w32(img, rec + 4 * i) for i in range(3))
check("HC model 7 (tone 8) uses our record, and the start values of tone 2", (rec, w32(img, 0x6008FD50 + 4 * 7)), (T.FMHC_RECORD, w32(img, 0x6008FD50 + 4)))
check("record: DSP address; the code is in our memory", (addr, T.FMHC_IMAGE[0] < src and src + length <= T.FMHC_IMAGE[1]), (0x3D00, True))
pay = bytes.fromhex(next(r["data"] for r in json.load(open(os.path.join(ROOT, "patches/fmhc/payload.json")))["regions"] if r["section"] == ".dsp_hc"))
check("the length in the record is that of the payload", length, len(pay))
check("the payload is in the image", img[src - BASE:src - BASE + length], pay)
words = dspprogs.stream(img, src, length)
check("the instruction lengths end on the last word", dspprogs.count(words), 74)
check("start and end words of Roland's tone", (words[:4], words[-4:]),
      ([0x3A06, 0xFF71, 0x0FE0, 0x1FE2], [0x1A03, 0xFF70, 0x00F8, 1]))
check("one record only points to this code",
      [a for a in range(BASE, BASE + len(img) - 3, 4) if src <= w32(img, a) < src + length], [rec + 8])
if stock:
    diff = [a for a in range(BASE, BASE + len(stock)) if img[a - BASE] != stock[a - BASE]]
    sites = [a for a, _, _ in T.PATCHES["fmhc"]["sites"]]
    check("nothing else in the image changes",
          all(any(s <= a < s + 4 for s in sites) for a in diff), True)
    check("above the stock image: only our code", [hex(BASE + len(stock) + k) for k, b in enumerate(img[len(stock):])
          if b and not T.FMHC_IMAGE[0] <= BASE + len(stock) + k < T.FMHC_IMAGE[1]], [])


def machine():
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
    for a, n in ((BASE, 0x02000000), (0x20000000, 0x20000), (0x01000000, 0x20000), (0x40000000, 0x200000),
                 (0x70000000, 0x10000), (0xE0000000, 0x10000)):
        uc.mem_map(a, n)
    uc.mem_write(BASE, img)
    uc.mem_write(FAST_RUN, img[FAST_IMG - BASE:FAST_IMG - BASE + 0xA274])       # the boot's copy
    uc.mem_write(RET, b"\xfe\xe7")
    return uc


def call(uc, fn, *args):
    for i, v in enumerate(args):
        uc.reg_write(UC_ARM_REG_R0 + i, v)
    uc.reg_write(UC_ARM_REG_SP, 0x7000E000)
    uc.reg_write(UC_ARM_REG_LR, RET | 1)
    try:
        uc.emu_start(fn | 1, RET, count=400000)
    except UcError as e:
        print(f"  stopped at 0x{uc.reg_read(UC_ARM_REG_PC):08X}: {e}")


# The loader copies a program with two DMA transfers: the 16-byte blocks, then the rest. The driver's
# set-up functions are replaced by a copy, the start and wait functions by a return.
RUN = lambda a: a - FAST_IMG + FAST_RUN
SETUP, START = (RUN(0x6012BB6A), RUN(0x6012BB28)), (RUN(0x6012BBD8), RUN(0x6012BBB4))
WAIT = (RUN(0x6012C55A), RUN(0x60126F40), RUN(0x60126E6C))


def loaded(model):
    """(DSP program memory after the load, transfers); None where nothing was written."""
    uc, mem, moves = machine(), {}, []

    def code(u, a, n, d):
        if a in SETUP:
            words, src = u.reg_read(UC_ARM_REG_R2), u.reg_read(UC_ARM_REG_R3)
            dst = struct.unpack("<I", u.mem_read(u.reg_read(UC_ARM_REG_SP), 4))[0]
            moves.append((dst, words))
            for k, b in enumerate(u.mem_read(src, 4 * words)):
                mem[dst + k] = b
        if a in SETUP + START + WAIT:
            u.reg_write(UC_ARM_REG_R0, 1)
            u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))
    uc.hook_add(UC_HOOK_CODE, code)
    call(uc, LOAD, DSP_OBJ, 1, 0, w32(img, CODE_TABLE + 4 * model))
    done = uc.reg_read(UC_ARM_REG_PC) == RET
    return done, moves, mem


CORE_B = 0x40170000
for model in (7, 1, 0):
    rec_a = w32(img, CODE_TABLE + 4 * model)
    at, n, code_a = (w32(img, rec_a + 4 * i) for i in range(3))
    done, moves, mem = loaded(model)
    n &= ~3                                    # whole 32-bit words only: the stock tone 1 (1194 bytes) loses its last halfword
    check(f"HC model {model}: the stock loader sends {n} bytes to core B at 0x{at:04X}, nothing more",
          (done, len(mem), mem == {CORE_B + at + k: b for k, b in enumerate(img[code_a - BASE:code_a - BASE + n])}),
          (True, n, True))
check("the program is sent whole, in blocks of 16 bytes and then the rest", sum(m[1] for m in loaded(7)[1]), length // 4)

# The stock knob functions still write the parameters that the program reads.
uc, seen = machine(), {}
uc.hook_add(UC_HOOK_MEM_WRITE, lambda u, t, a, n, v, d: seen.__setitem__((a >> 4) & 0xFF, struct.unpack(
    "<f", struct.pack("<I", v & 0xFFFFFFFF))[0]) if a & 15 == 4 else None, begin=0x4014C000, end=0x4016CFFF)
uc.mem_write(MODEL, struct.pack("<I", 7))
fn = {w32(img, SETTERS + 12 * i): w32(img, SETTERS + 12 * i + 4) for i in range(206)}
for name, pid, prm, want in (("TUNE", 0x67, 0x27, (-1 / 3, 1 / 3)), ("DECAY", 0x68, 0x26, (0, 4)), ("DECAY", 0x68, 0x23, (.99932, .99967)), ("LEVEL", 0x69, 0x22, (0, .063096))):
    got = []
    for v in (0, 255):
        seen.clear()
        call(uc, fn[pid], 0, v)
        got.append(seen.get(prm))
    check(f"{name} writes C{prm:03X} over the tested range",
          None not in got and all(abs(g - x) <= 1e-7 + (1e-3 if prm != 0x23 else 1e-5) * abs(x) for g, x in zip(got, want)), True)
check("the program reads 6016, A102, C022, C023, C026, C027 and writes A109",
      all(w in words for w in (0x6016, 0xA102, 0xC022, 0xC023, 0xC026, 0xC027, 0xA109)), True)
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(fails > 0)
