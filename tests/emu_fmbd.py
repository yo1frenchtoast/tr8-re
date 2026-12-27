#!/usr/bin/env python3
"""Test the FM bass drum patch (patches/fmbd, docs/FMBD.md) in the patched image.

  python3 tests/emu_fmbd.py work/patched_fmbd/appA.bin [work/patched_stock/appA.bin]

The firmware's own program loader and BD knob functions run in emulation. The DSP is not emulated here:
tools/dsp/emu_tr8.py does that, with enorrmann's emulator. Neither proves that the unit runs the program.
"""
import json, os, struct, sys
from unicorn import Uc, UcError, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import *

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import dspprogs, tr8patch as T
BASE, FAST_IMG, FAST_RUN, RET = 0x60000000, 0x601265EC, 0x01000400, 0x7000F000
CODE_TABLE, MODEL, LOAD, DSP_OBJ = 0x6008FC94, 0x6009106C, 0x0100793A, 0x20000A2C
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
# model (tone - 1): record, code, stock length, length, instructions, region of the payload
VOICES = {7: (T.FMBD_RECORD, T.FMBD_CODE, T.FMBD_STOCK_LEN, T.FMBD_LEN, 88, 0),
          8: (T.FMBD9_RECORD, T.FMBD9_CODE, T.FMBD9_STOCK_LEN, T.FMBD9_LEN, 117, 1)}
regions = json.load(open(os.path.join(ROOT, "patches/fmbd/payload.json")))["regions"]
words, rooms = {}, []
for model, (record, src, stock_len, length, count, k) in VOICES.items():
    name = f"tone {model + 1}"
    rec = w32(img, CODE_TABLE + 4 * model)
    check(f"BD {name} uses the patched record", rec, record)
    check(f"{name} record: DSP address, length, code", tuple(w32(img, rec + 4 * i) for i in range(3)), (0x500, length, src))
    pay = bytes.fromhex(regions[k]["data"])
    check(f"{name}: the length in the record is that of the payload", length, len(pay))
    check(f"{name}: the payload is in the image", img[src - BASE:src - BASE + length], pay)
    w = words[model] = dspprogs.stream(img, src, length)
    check(f"{name}: the instruction lengths end on the last word", dspprogs.count(w), count)
    check(f"{name}: start and end words of Roland's tone", (w[:4], w[-4:]), ([0x1B04, 0xFF71, 0x1FE0, 0xA100], [0x1A03, 0xFF70, 0x00F8, 1]))
    check(f"{name}: one record only points to this code",
          [a for a in range(BASE, BASE + len(img) - 3, 4) if src <= w32(img, a) < src + stock_len
           and a != 0x6004E180], [rec + 8])  # 0x6004E180: two instructions (movw, str) that look like an address
    rooms.append((src, src + length))
if stock:
    diff = [a for a in range(BASE, BASE + len(stock)) if img[a - BASE] != stock[a - BASE]]
    sites = [a for a, _, _ in T.PATCHES["fmbd"]["sites"]]
    check("nothing else in the image changes",
          all(any(lo <= a < hi for lo, hi in rooms) or any(s <= a < s + 4 for s in sites) for a in diff), True)
    check("above the stock image: only the pad code", [hex(BASE + len(stock) + k) for k, b in enumerate(img[len(stock):])
          if b and not T.TONEPAD_IMAGE[0] <= BASE + len(stock) + k < T.TONEPAD_IMAGE[1]], [])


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
for model in (7, 8, 2, 0):
    rec_a = w32(img, CODE_TABLE + 4 * model)
    at, n, code_a = (w32(img, rec_a + 4 * i) for i in range(3))
    done, moves, mem = loaded(model)
    n &= ~3                                    # whole 32-bit words only: the stock tone 3 (954 bytes) loses its last halfword
    check(f"BD model {model}: the stock loader sends {n} bytes to core B at 0x{at:04X}, nothing more",
          (done, mem), (True, {CORE_B + at + k: b for k, b in enumerate(img[code_a - BASE:code_a - BASE + n])}))
check("the programs are sent whole, in blocks of 16 bytes and then the rest", [[m[1] for m in loaded(t)[1]] for t in (7, 8)], [[144, 1], [188, 1]])

# The stock knob functions still write the four parameters that the programs read.
fn = {w32(img, SETTERS + 12 * i): w32(img, SETTERS + 12 * i + 4) for i in range(206)}
for model in VOICES:
    uc, seen = machine(), {}
    uc.hook_add(UC_HOOK_MEM_WRITE, lambda u, t, a, n, v, d: seen.__setitem__((a >> 4) & 0xFF, struct.unpack(
        "<f", struct.pack("<I", v & 0xFFFFFFFF))[0]) if a & 15 == 4 else None, begin=0x4014C000, end=0x4016CFFF)
    uc.mem_write(MODEL, struct.pack("<I", model))
    for name, pid, prm, want in (("TUNE", 0x45, 7, (-1 / 3, 1 / 3)), ("ATTACK", 0x46, 8, (.020345, .84106)),
                                 ("DECAY", 0x47, 4, (.453, .461)), ("LEVEL", 0x49, 9, (0, .063096))):
        got = []
        for v in (0, 255):
            seen.clear()
            call(uc, fn[pid], 0, v)
            got.append(seen.get(prm))
        check(f"tone {model + 1}: {name} writes C00{prm} over the tested range",
              None not in got and all(abs(g - x) <= .0002 for g, x in zip(got, want)), True)
    check(f"tone {model + 1}: the program reads A100, C004, C007-C009 and writes A107",
          all(w in words[model] for w in (0xA100, 0xC004, 0xC007, 0xC008, 0xC009, 0xA107)), True)
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(fails > 0)
