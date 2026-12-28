#!/usr/bin/env python3
"""Test the FM hi-hats (CH and OH pad 6, docs/FMHH.md), the FM cymbals (CC pad 7, RC pad 9, docs/FMCY.md) and their builds with the FM clave, in the
second processor's image.

  python3 tests/emu_fmhh.py work/patched_fmhh/appB.bin work/patched_stock/appB.bin [fmrs-fmhh] [work/patched_fmhh/appA.bin work/patched_stock/appA.bin]

fmrs-fmhh, fmcy, fmrs-fmcy, fmhh-fmcy, fmrs-fmhh-fmcy, or with fmtom (the toms themselves: tests/emu_fm7x7.py): the patch in the build (none given: fmhh). The firmware's own tone change, kit load and knob functions run in emulation. The DSP is not emulated here
(tools/dsp/emu_fmhh.py, emu_fmcy.py). The panel is in tests/emu_fmpad.py (ch, oh, rs, cc, rc)."""
import json, os, struct, sys
from unicorn import Uc, UcError, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import *

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import dspprogs, tr8patch as T
BASE, FAST_IMG, FAST_RUN, RET = 0x60000000, 0x600FE740, 0x01000000, 0x7000F000
KIT, LOAD, QUEUE, GET = 0x60006DBE, 0x60006AD0, 0x60006CBC, 0x60003F2A
# table of program records, model word, tone whose knobs are used, tone change, parameter id, DSP address, words of the program,
# knobs: name, id, DSP parameter, values for 0 and 255
DRUMS = {
    "CH": (0x60039E60, 0x6003A418, 4, 0x600084E2, 0x93, 0x3D00, (0x6012, 0xC025, 0xC026, 0xC029, 0x2002),
           (("TUNE", 0x6C, 0x26, (-.8, .5)), ("DECAY", 0x6D, 0x25, (.99909, .99969)), ("LEVEL", 0x6E, 0x29, (0, .063096)))),
    "OH": (0x60039E88, 0x6003A41C, 4, 0x600088F6, 0x94, 0x5900, (0x6013, 0x6012, 0xC036, 0xC037, 0xC03A, 0x2003),
           (("TUNE", 0x71, 0x37, (-.8, .5)), ("DECAY", 0x72, 0x36, (.00042, .00003)), ("LEVEL", 0x73, 0x3A, (0, .063096)))),
    "RS": (0x60039E38, 0x6003A414, 2, 0x6000818C, 0x91, 0x2100, (0x6011, 0xC014, 0xC016, 0xC017, 0x2001),
           (("TUNE", 0x62, 0x16, (-.5, 1)), ("DECAY", 0x63, 0x17, (1.5, -.75)), ("LEVEL", 0x64, 0x14, (0, .063096)))),
    "CC": (0x60039EB0, 0x6003A420, 5, 0x60008CB4, 0x95, 0x3D00, (0x6014, 0xC024, 0xC025, 0xC02A, 0x2002),
           (("TUNE", 0x76, 0x25, (-.8, .5)), ("DECAY", 0x77, 0x24, (.99988, .99999)), ("LEVEL", 0x78, 0x2A, (0, .063096)))),
    "RC": (0x60039EE0, 0x6003A424, 0, 0x60008FF8, 0x96, 0x5900, (0x6015, 0xC034, 0xC035, 0xC037, 0x2003),
           (("TUNE", 0x7B, 0x35, (-.5, 1)), ("DECAY", 0x7C, 0x37, (-.0005, .00015)), ("LEVEL", 0x7D, 0x34, (0, .063096)))),
}
NEW = {"CH": 5, "OH": 5, "RS": 5, "CC": 6, "RC": 8}            # the index of our tone: the first one without a stock program
args = [a for a in sys.argv[1:] if a not in T.PATCHES]
name = next((a for a in sys.argv[1:] if a in T.PATCHES), "fmhh")
drums = [d for part, ds in (("fmhh", ["CH", "OH"]), ("fmrs", ["RS"]), ("fmcy", ["CC", "RC"])) if part in name.split("-") for d in ds]
img, stock = (open(p, "rb").read() for p in args[:2])
fails = 0


def check(what, got, want):
    global fails
    fails += got != want
    print(("PASS " if got == want else "FAIL ") + what + ("" if got == want else f": got {got}, expected {want}"))


w32 = lambda d, a: struct.unpack_from("<I", d, a - BASE)[0]
spec = T.PATCHES[name]["b"]
region = json.load(open(os.path.join(ROOT, spec["payload"])))["regions"][0]
at, code = region["addr"], bytes.fromhex(region["data"])

# 1. The image
check("the code is in the image", img[at - BASE:at - BASE + len(code)], code)
record = {}
for d in drums:
    table, _, _, _, _, dsp, need, _ = DRUMS[d]
    found = [at + i for i in range(0, len(code) - 11, 4) if w32(code, BASE + i) == dsp and at <= w32(code, BASE + i + 8) < at + len(code)
             and all(x in dspprogs.stream(img, w32(code, BASE + i + 8), w32(code, BASE + i + 4)) for x in need)]   # CH and CC, OH and RC: the same address
    check(f"{d}: one program record, whose program names its trigger, its parameters and its output", len(found), 1)
    record[d] = found[0]
    size, src = w32(img, record[d] + 4), w32(img, record[d] + 8)
    words = dspprogs.stream(img, src, size)
    longest = max(dspprogs.count(dspprogs.stream(stock, w32(stock, w32(stock, table + 4 * t) + 8), w32(stock, w32(stock, table + 4 * t) + 4))) for t in range(NEW[d]))
    check(f"{d}: the program ends on an instruction, inside our region, no longer than the longest stock one",
          (src % 4, src + size <= at + len(code), dspprogs.count(words) is not None and dspprogs.count(words) <= longest), (0, True, True))
    check(f"{d}: start and end words of Roland's tones", (words[:2], words[-4:]), ([0x1B04, 0xFF71], [0x1A03, 0xFF70, 0x00F8, 1]))
spans = sorted((w32(img, r + 8), w32(img, r + 8) + w32(img, r + 4)) for r in record.values())
check("the programs do not overlap", all(a[1] <= b[0] for a, b in zip(spans, spans[1:])), True)
rooms = [(a, a + 4) for a, _, _ in spec["sites"]]
check("nothing else in the stock part changes", [hex(BASE + i) for i in range(len(stock)) if img[i] != stock[i]
      and not any(lo <= BASE + i < hi for lo, hi in rooms)], [])
check("only zeros between the stock image and the code", any(img[len(stock):at - BASE]), False)
check("the RTOS pool starts above the code", ([w32(img, a) for a in (0x6000443C, 0x601017AC)], spec["allowed"][0][1] >= at + len(code)),
      ([spec["allowed"][0][1]] * 2, True))
if len(args) > 2:
    a, b = (open(p, "rb").read() for p in args[2:4])
    lo, hi = T.PATCHES[name]["allowed"][0]
    ok = [(x, x + 4) for x, _, _ in T.PATCHES[name]["sites"]] + [(lo, hi)]
    check("main processor: only the listed sites and the pad code change", [hex(BASE + i) for i in range(len(a))
          if a[i] != (b[i] if i < len(b) else 0) and not any(p <= BASE + i < q for p, q in ok)], [])


def machine(image):
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    for a, n in ((BASE, 0x02000000), (0x20000000, 0x20000), (FAST_RUN, 0x20000), (0x40000000, 0x200000),
                 (0x70000000, 0x10000), (0xE0000000, 0x10000)):
        uc.mem_map(a, n)
    uc.mem_write(BASE, image)
    uc.mem_write(FAST_RUN, image[FAST_IMG - BASE:FAST_IMG - BASE + 0x7000])     # the boot's copy
    uc.mem_write(FAST_IMG, bytes(0xA000))                                       # then the bss
    uc.mem_write(RET, b"\xfe\xe7")
    return uc


def call(uc, fn, *args):
    keep = {UC_ARM_REG_R4 + i: 0x11110000 + i for i in range(8)}
    for r, v in keep.items():
        uc.reg_write(r, v)
    for i, v in enumerate(args):
        uc.reg_write(UC_ARM_REG_R0 + i, v)
    uc.reg_write(UC_ARM_REG_SP, 0x7000E000)
    uc.reg_write(UC_ARM_REG_LR, RET | 1)
    try:
        uc.emu_start(fn | 1, RET, count=400000)
    except UcError as e:
        return f"{e} at 0x{uc.reg_read(UC_ARM_REG_PC):08X}"
    return (uc.reg_read(UC_ARM_REG_PC), uc.reg_read(UC_ARM_REG_SP), all(uc.reg_read(r) == v for r, v in keep.items())) \
        == (RET, 0x7000E000, True)


def writes(uc):
    w = []
    uc.hook_add(UC_HOOK_MEM_WRITE, lambda u, t, a, n, v, d: w.append((a, n, v & 0xFFFFFFFF)), begin=0x40000000, end=0x401FFFFF)
    return w


def back(u, value=None):
    if value is not None:
        u.reg_write(UC_ARM_REG_R0, value)
    u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))


def ours(d, t):
    return record[d] if t == NEW[d] else w32(stock, DRUMS[d][0] + 4 * (t if t < NEW[d] else 0))


# 2. The tone change: path 0 loads the program, path 1 switches the knobs. The program loader and the parameter store are replaced.
def change(image, d, tones, path):
    uc, out, rec = machine(image), [], []
    uc.hook_add(UC_HOOK_CODE, lambda u, a, n, _: (rec.append(u.reg_read(UC_ARM_REG_R2)), back(u, 0)), begin=LOAD, end=LOAD)
    for h in (0x60006B56, 0x60003EF4, GET, 0x60005994):
        uc.hook_add(UC_HOOK_CODE, lambda u, a, n, _: back(u, 0), begin=h, end=h)
    uc.hook_add(UC_HOOK_CODE, lambda u, a, n, _: back(u, 0), begin=FAST_RUN, end=FAST_RUN + 0x1FFFF)
    w = writes(uc)
    for t in tones:
        rec.clear(), w.clear()
        done = call(uc, DRUMS[d][3], path, t)
        out.append((done, list(rec), struct.unpack("<I", uc.mem_read(DRUMS[d][1], 4))[0], list(w)))
    return out


for d in drums:
    like, new = DRUMS[d][2], NEW[d]
    order = (0, new, like, new, 1, *range(new - 1, 1, -1), new, 2, 0, new + 1, new, 15)
    for path in (0, 1):
        a = change(stock, d, [like if t == new else t for t in order], path)
        b = change(img, d, order, path)
        check(f"{d} tone change, path {path}: runs to its end and keeps the registers", [x[0] for x in a + b], [True] * 2 * len(order))
        check(f"{d} tone change, path {path}: tones 1 to {new} and numbers out of range as stock, tone {new + 1} with the knobs of tone {like + 1}",
              [(x[2], x[3]) for x in b], [(x[2], x[3]) for x in a])
        check(f"{d} tone change, path {path}: the program of each tone, tone {like + 1} after tone {new + 1} included", [x[1] for x in b],
              [[ours(d, t)] for t in order] if a[0][1] else [[]] * len(order))
        check(f"{d} tone change, path {path}: stock loads the programs that we expect", [x[1] for x in a],
              [[ours(d, like if t == new else t)] for t in order] if path == 0 else [x[1] for x in a])


# 3. The kit load puts the records of all eight instruments in lists.
def kit(image, tones):
    uc, rec = machine(image), []
    uc.hook_add(UC_HOOK_CODE, lambda u, a, n, _: (u.mem_write(u.reg_read(UC_ARM_REG_R2), struct.pack(
        "<I", tones[u.reg_read(UC_ARM_REG_R1)])), back(u, 1)), begin=GET, end=GET)
    uc.hook_add(UC_HOOK_CODE, lambda u, a, n, _: (rec.append(u.reg_read(UC_ARM_REG_R1)), back(u)), begin=QUEUE, end=QUEUE)
    for h in (0x60003EF4, 0x60006C9C):
        uc.hook_add(UC_HOOK_CODE, lambda u, a, n, _: back(u, 0), begin=h, end=h)
    return call(uc, KIT), rec


ids = [0x8E, 0x8F, 0x90, 0x91, 0x93, 0x94, 0x95, 0x96]
bad = []
for other in (0, 1, 4):
    for choice in range(2 ** len(drums)):                      # each set of drums on our tone
        new = [d for i, d in enumerate(drums) if choice >> i & 1]
        for t in range(5) if not new else (other,):
            tones = {i: other for i in ids}
            tones.update({DRUMS[d][4]: t for d in drums})
            a = kit(stock, {**tones, **{DRUMS[d][4]: DRUMS[d][2] for d in new}})
            b = kit(img, {**tones, **{DRUMS[d][4]: NEW[d] for d in new}})
            swap = {w32(stock, DRUMS[d][0] + 4 * DRUMS[d][2]): record[d] for d in new}
            if (a[0], b[0]) != (True, True) or b[1] != [swap.get(r, r) for r in a[1]] or any(record[d] not in b[1] for d in new):
                bad.append((other, new, t))
check("kit load: every set of the FM drums, with three tones of the others: the right records", bad, [])

# 4. The knobs give the parameters over the range that the programs were made for.
setters = {w32(stock, a): w32(stock, a + 4) for a in range(0x60026C00, 0x60027600, 4)
           if w32(stock, a) < 0x100 and 0x60006000 < w32(stock, a + 4) < 0x60012000 and w32(stock, a + 4) & 1}
for d in drums:
    for knob, pid, prm, want in DRUMS[d][7]:
        got = []
        for v in (0, 255):
            uc = machine(img)
            uc.mem_write(DRUMS[d][1], struct.pack("<I", DRUMS[d][2]))
            w = writes(uc)
            call(uc, setters[pid], 0, v)
            got += [struct.unpack("<f", struct.pack("<I", x))[0] for a, _, x in w if a in (0x4014C004 + 16 * prm, 0x4016C004 + 16 * prm)][-1:]
        check(f"{d} {knob} writes C0{prm:02X} over the tested range", len(got) == 2 and all(abs(g - x) < .02 * abs(want[1] - want[0]) for g, x in zip(got, want)), True)
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(fails > 0)
