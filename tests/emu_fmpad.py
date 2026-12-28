#!/usr/bin/env python3
"""Test the pads of the FM drums, BD 8 and 9, SD 8 and HC 8 (docs/FMBD.md, docs/FMSD.md, docs/FMHC.md): the panel, the knobs and the tone change, against the stock image.

  python3 tests/emu_fmpad.py work/patched_fmbd_fmsd/appA.bin work/patched_stock/appA.bin [bd] [sd] [hc] [rs] [ch] [oh] [cc] [rc] [lt] [mt] [ht]

bd, sd, hc, rs, ch, oh, cc, rc, lt, mt, ht: the drums in the build (none given: bd and sd). The others (docs/FMRS.md, docs/FMHH.md, docs/FMCY.md, docs/FMTOM.md): the panel and the kit load only; their knobs are in tests/emu_fmrs.py, emu_fmhh.py and emu_fm7x7.py. The firmware's own functions run in emulation."""
import os, random, struct, sys
from unicorn import (Uc, UcError, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_CODE, UC_HOOK_MEM_WRITE)
from unicorn.arm_const import *

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import tr8patch as T
BASE, FAST_IMG, FAST_RUN, RET, SETTERS = 0x60000000, 0x601265EC, 0x01000400, 0x7000F000, 0x6007ED88
img, stock = (open(p, "rb").read() for p in sys.argv[1:3])
drums = sys.argv[3:] or ["bd", "sd"]
# drum: (instrument, its tone indexes, tone index whose knobs they use, code and parameter tables, entries, knobs, tone change)
DRUM = {"bd": (0, (7, 8), 2, 0x6008FC94, 0x6008FCC0, 11, range(0x45, 0x4A), 0x60023A8C),
        "sd": (1, (7,), 1, 0x6008FCEC, 0x6008FD0C, 8, range(0x4C, 0x51), 0x60024002),
        "hc": (6, (7,), 1, 0x6008FD2C, 0x6008FD50, 8, range(0x67, 0x6A), 0x6002443C)}
PANEL = {**DRUM, "rs": (5, (5,)), "ch": (7, (5,)), "oh": (8, (5,)), "cc": (9, (6,)), "rc": (10, (8,)), "lt": (2, (9, 10, 11, 12)), "mt": (3, (9, 10, 11, 12)), "ht": (4, (9, 10, 11, 12))}
fails = 0


def check(name, got, want):
    global fails
    fails += got != want
    print(("PASS " if got == want else "FAIL ") + name + ("" if got == want else f": got {got}, expected {want}"))


w32 = lambda d, a: struct.unpack_from("<I", d, a - BASE)[0]


def machine(image):
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    for a, n in ((BASE, 0x02000000), (0x20000000, 0x20000), (0x01000000, 0x20000), (0x40000000, 0x200000),
                 (0x70000000, 0x10000), (0xE0000000, 0x10000)):
        uc.mem_map(a, n)
    uc.mem_write(BASE, image)
    uc.mem_write(FAST_RUN, image[FAST_IMG - BASE:FAST_IMG - BASE + 0xA274])       # the boot's copy
    uc.mem_write(RET, b"\xfe\xe7")
    return uc


def call(uc, fn, *args, end=RET):
    for i, v in enumerate(args):
        uc.reg_write(UC_ARM_REG_R0 + i, v & 0xFFFFFFFF)
    uc.reg_write(UC_ARM_REG_SP, 0x7000E000)
    uc.reg_write(UC_ARM_REG_LR, RET | 1)
    try:
        uc.emu_start(fn | 1, end, count=400000)
    except UcError:
        return None
    return uc.reg_read(UC_ARM_REG_R0) if uc.reg_read(UC_ARM_REG_PC) == end else None


signed = lambda v: v - (1 << 32) if v >> 31 else v

# 1. The panel. Setup[5] (0 = without the 7X7) is given to the stock function; everything else runs.
def pads(image, flag):
    uc, out = machine(image), {}
    uc.hook_add(UC_HOOK_CODE, lambda u, a, n, d: (u.reg_write(UC_ARM_REG_R0, flag),
                                                  u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))),
                begin=0x6001B12E, end=0x6001B12E)
    for inst in range(11):
        for site in (0x60016808, 0x6004DE6E):                 # pad light, pad press: bl, then cmp r0, r4
            row = []
            for pad in range(16):
                uc.reg_write(UC_ARM_REG_R4, pad)
                if signed(call(uc, site, 0, inst, end=site + 4)) >= pad:
                    row.append(pad + 1)
            out[inst, site] = row
        out[inst, "group"] = [p + 1 for p in range(16) if signed(call(uc, 0x6001AB46, 0, inst, p)) >= 0]
        out[inst, "colour"] = [call(uc, 0x6001AB80, 0, inst, p) for p in range(16)]
    return out


opened = {PANEL[d][0]: PANEL[d][1] for d in drums}
NAMES = " and ".join(f"{d.upper()} {'/'.join(str(t + 1) for t in PANEL[d][1])}" for d in drums)
for flag in (0, 1):
    a, b = pads(stock, flag), pads(img, flag)
    want = {k: v + [t + 1 for t in opened[k[0]]] if k[0] in opened and k[1] != "colour" else v for k, v in a.items()}
    check(f"{'with' if flag else 'without'} the 7X7: the panel opens {NAMES} only, all other pads as stock", b, want)

# 2. After each kit load, power-on included, FUN_60051098 puts tones above the panel's limit back to tone 1 on a unit without the 7X7
# (found on the unit, build 61). The parameter reads and writes are given here; everything else runs.
def kept(image, flag, tone):
    """The tones after a kit load. tone: for all 11 instruments, or a list of 11."""
    uc, tones = machine(image), list(tone) if isinstance(tone, (list, tuple)) else [tone] * 11

    def param(u, a, n, d):
        pid, r2 = u.reg_read(UC_ARM_REG_R1), u.reg_read(UC_ARM_REG_R2)
        if a == 0x6000F844:
            u.mem_write(r2, struct.pack("<I", flag if pid == 0x2F else tones[pid - 0x8C]))
        elif a == 0x6000FA2C:
            tones[pid - 0x8C] = r2
        u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))
    for h in (0x6000F80E, 0x6000F844, 0x6000F9E0, 0x6000FA2C, 0x6000FA20):
        uc.hook_add(UC_HOOK_CODE, param, begin=h, end=h)
    return tones if call(uc, 0x60051098) is not None else None


for flag in (0, 1):
    want = {t: kept(stock, flag, t) for t in range(16)}
    want = {t: [t if t in opened.get(i, ()) else v for i, v in enumerate(row)] for t, row in want.items()}
    check(f"{'with' if flag else 'without'} the 7X7: a kit load keeps {NAMES}, all other tones as stock",
          {t: kept(img, flag, t) for t in range(16)}, want)
rng = random.Random(7)                                        # kits that mix the tones of the 7X7 and ours
last7 = [w32(stock, 0x600614D0 + 4 * i) for i in range(11)]
mixed = [[rng.choice(opened[i]) if i in opened and rng.random() < .5 else rng.randrange(n + 1) for i, n in enumerate(last7)] for _ in range(60)]
check("with the 7X7: a kit load keeps every tone of 60 mixed kits", [k for k in mixed if kept(img, 1, k) != k], [])
check("without the 7X7: the same kits keep ours, and the tones of the 7X7 become tone 1", [k for k in mixed if kept(img, 0, k) != [
    t if t in opened.get(i, ()) else s for i, (t, s) in enumerate(zip(k, kept(stock, 0, k)))]], [])

# 3. The knobs and the tone change write the same DSP registers as the stock tone whose knobs the drum uses.
def writes(uc):
    w = []
    uc.hook_add(UC_HOOK_MEM_WRITE, lambda u, t, a, n, v, d: w.append((a, n, v & 0xFFFFFFFF)),
                begin=0x40000000, end=0x401FFFFF)
    return w


fn = {w32(stock, SETTERS + 12 * i): w32(stock, SETTERS + 12 * i + 4) for i in range(206)}


def knobs(image, inst, tone, ids):
    out = []
    for pid in ids:
        for v in (0, 64, 128, 192, 255):
            uc = machine(image)
            w = writes(uc)
            uc.mem_write(0x6009106C + 4 * inst, struct.pack("<I", tone))
            out.append((pid, v, call(uc, fn[pid], 0, v) is not None, w))
    return out


def change(image, fnc, path, tone):
    uc, rec = machine(image), []
    w = writes(uc)

    def skip(u, a, n, d):                                     # the program loader and the parameter store
        if a == 0x600226A0:
            rec.append((u.reg_read(UC_ARM_REG_R2), u.reg_read(UC_ARM_REG_R3)))
        u.reg_write(UC_ARM_REG_R0, 0)
        u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))
    for h in (0x600226A0, 0x60022726, 0x6000F80E, 0x6000F844, 0x6001F0F4):
        uc.hook_add(UC_HOOK_CODE, skip, begin=h, end=h)
    return call(uc, fnc, path, tone) is not None, w, rec


for name, (inst, mine, like, code, param, count, ids, fnc) in DRUM.items():
    up, others = name.upper(), [t for t in range(count) if (t not in mine or name not in drums) and w32(stock, code + 4 * t)]
    for tone in mine if name in drums else ():
        a, b = knobs(stock, inst, like, ids), knobs(img, inst, tone, ids)
        check(f"{up} pad {tone + 1}: all {len(ids)} knobs run and write what those of tone {like + 1} write",
              (b == a, all(x[2] and x[3] for x in b)), (True, True))
        for path in (0, 1):
            (ok1, w1, r1), (ok2, w2, r2) = change(stock, fnc, path, like), change(img, fnc, path, tone)
            check(f"{up} pad {tone + 1}: tone change, path {path}, as tone {like + 1}", (ok1, ok2, w1 == w2, len(w2) > 0), (True,) * 4)
            check(f"{up} pad {tone + 1}: path {path} loads the drum's records", r2,
                  [(w32(img, code + 4 * tone), w32(img, param + 4 * tone))] if r1 else [])
    check(f"{up}: the knobs of the other {len(others)} tones as stock",
          all(knobs(img, inst, t, ids) == knobs(stock, inst, t, ids) for t in others), True)
    check(f"{up}: programs and records of the other tones as stock", all(
        img[a - BASE:a - BASE + n] == stock[a - BASE:a - BASE + n] for t in others for r in (w32(stock, code + 4 * t),)
        for a, n in ((r, 16), (w32(stock, r + 8), w32(stock, r + 4)))), True)
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(fails > 0)
