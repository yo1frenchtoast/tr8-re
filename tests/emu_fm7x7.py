#!/usr/bin/env python3
"""The FM drums, the toms (docs/FMTOM.md) included, with the tones of the 7X7 (docs/FMDRUMS.md "The 7X7 in emulation"): both processors, against the stock image.

  python3 tests/emu_fm7x7.py work/patched_X/appA.bin work/patched_X/appB.bin work/patched_stock/appA.bin work/patched_stock/appB.bin [fmbd-fmsd-fmhc] [fmrs-fmhh-fmcy-fmtom]

The last arguments are the FM patches in the build (none given: all). Setup[5] (1 = with the 7X7) is given to the stock functions; nothing changes it in an image. Each machine keeps its
memory from one event to the next: the selectors of the second processor write in a table in RAM, so the order of the events counts.
In stock, the tone whose knobs an FM drum uses takes the place of its number. The DSP is not emulated here."""
import itertools, os, random, struct, sys
from unicorn import Uc, UcError, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import *

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import dspprogs
BASE, RET = 0x60000000, 0x7000F000
NAMES = "BD SD LT MT HT RS HC CH OH CC RC".split()
LAST7 = 0x600614D0                                             # last tone of the panel with the 7X7, from 0
FM = {"BD": {7: 2, 8: 2}, "SD": {7: 1}, "HC": {7: 1}, "RS": {5: 2}, "CH": {5: 4}, "OH": {5: 4}, "CC": {6: 5}, "RC": {8: 0},
      "LT": {9: 8, 10: 8, 11: 8, 12: 8}, "MT": {9: 8, 10: 8, 11: 8, 12: 8}, "HT": {9: 8, 10: 8, 11: 8, 12: 8}}   # our tone: the tone whose knobs it uses
PARTS = {"fmbd": ["BD"], "fmsd": ["SD"], "fmhc": ["HC"], "fmrs": ["RS"], "fmhh": ["CH", "OH"], "fmcy": ["CC", "RC"], "fmtom": ["LT", "MT", "HT"]}
if len(sys.argv) > 5:
    FM = {n: FM[n] for a in sys.argv[5:] for p in a.split("-") for n in PARTS[p]}
imgA, imgB, stockA, stockB = (open(p, "rb").read() for p in sys.argv[1:5])
w32 = lambda d, a: struct.unpack_from("<I", d, a - BASE)[0]
LAST = {n: w32(stockA, LAST7 + 4 * i) for i, n in enumerate(NAMES)}
TONES = {n: list(range(LAST[n] + 1)) + list(FM.get(n, ())) for n in NAMES}
fails = 0


def check(what, got, want=True):
    global fails
    fails += got != want
    print(("PASS " if got == want else "FAIL ") + what + ("" if got == want else f": got {str(got)[:600]}, expected {str(want)[:600]}"), flush=True)


class Machine:
    """One processor. kit = its kit load; get, queue, load = parameter read, list of records, live program loader; skip = other calls to leave out."""
    def __init__(self, image, second):
        self.image = image
        self.fast = (0x600FE740, 0x01000000, 0x7000) if second else (0x601265EC, 0x01000400, 0xA274)
        self.kit, self.get, self.queue, self.load = (0x60006DBE, 0x60003F2A, 0x60006CBC, 0x60006AD0) if second else (0x60022918, 0x6000F844, 0x60020D08, 0x600226A0)
        skip = (0x60006B56, 0x60003EF4, 0x60005994, 0x60006C9C) if second else (0x60022726, 0x6000F80E, 0x6001F0F4, 0x60020CE8)
        table = (0x60026C00, 0x60027600, 4) if second else (0x6007ED88, 0x6007ED88 + 12 * 206, 12)
        self.fn = {w32(image, a): w32(image, a + 4) for a in range(*table) if w32(image, a) < 0x100 and w32(image, a + 4) & 1 and BASE < w32(image, a + 4) < BASE + 0x40000}
        self.tones, self.records, self.writes, self.knob = None, [], [], False
        uc = self.uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        for a, n in ((BASE, 0x02000000), (0x20000000, 0x20000), (0x01000000, 0x20000), (0x40000000, 0x200000), (0x70000000, 0x10000), (0xE0000000, 0x10000)):
            uc.mem_map(a, n)
        uc.mem_write(BASE, image)
        img, run, n = self.fast
        uc.mem_write(run, image[img - BASE:img - BASE + n])    # the boot's copy
        if second:
            uc.mem_write(img, bytes(0xA000))                   # then the bss
            uc.hook_add(UC_HOOK_CODE, lambda u, a, n, _: None if self.knob else self.back(0), begin=0x01000000, end=0x0101FFFF)
        uc.mem_write(RET, b"\xfe\xe7")
        if not second:                                         # SD tone 1 calls an object that the start of the firmware makes: here its functions return at once
            uc.mem_write(RET + 0x100, b"\x70\x47")
            uc.mem_write(RET + 0x200, struct.pack("<I", RET + 0x101) * 16)
            uc.mem_write(0x6014A398, struct.pack("<I", RET + 0x200))
        reg = uc.reg_read

        def get(u, a, n, _):                                   # kit load: the kit's tone; else 0
            if self.tones is None:
                return self.back(0)
            u.mem_write(reg(UC_ARM_REG_R2), struct.pack("<I", self.tones[NAMES[reg(UC_ARM_REG_R1) - 0x8C]]))
            self.back(1)
        uc.hook_add(UC_HOOK_CODE, get, begin=self.get, end=self.get)
        uc.hook_add(UC_HOOK_CODE, lambda u, a, n, _: (self.records.append(reg(UC_ARM_REG_R1)), self.back(0)), begin=self.queue, end=self.queue)
        uc.hook_add(UC_HOOK_CODE, lambda u, a, n, _: (self.records.append(reg(UC_ARM_REG_R2)), self.back(0)), begin=self.load, end=self.load)
        for h in skip:
            uc.hook_add(UC_HOOK_CODE, lambda u, a, n, _: self.back(0), begin=h, end=h)
        uc.hook_add(UC_HOOK_MEM_WRITE, lambda u, t, a, n, v, _: self.writes.append((a, n, v & 0xFFFFFFFF)), begin=0x40000000, end=0x401FFFFF)

    def back(self, value):
        self.uc.reg_write(UC_ARM_REG_R0, value)
        self.uc.reg_write(UC_ARM_REG_PC, self.uc.reg_read(UC_ARM_REG_LR))

    def call(self, fn, *args, tones=None, knob=False):
        """(returned with its registers, records loaded, DSP registers written)"""
        uc, self.tones, self.records, self.writes, self.knob = self.uc, tones, [], [], knob
        keep = {UC_ARM_REG_R4 + i: 0x11110000 + i for i in range(8)}
        for r, v in [*keep.items(), *((UC_ARM_REG_R0 + i, v) for i, v in enumerate(args)), (UC_ARM_REG_SP, 0x7000E000), (UC_ARM_REG_LR, RET | 1)]:
            uc.reg_write(r, v)
        try:
            uc.emu_start(fn | 1, RET, count=400000)
        except UcError as e:
            return f"{e} at 0x{uc.reg_read(UC_ARM_REG_PC):08X}", self.records, self.writes
        return (uc.reg_read(UC_ARM_REG_PC), uc.reg_read(UC_ARM_REG_SP)) == (RET, 0x7000E000) and all(uc.reg_read(r) == v for r, v in keep.items()), \
            self.records, self.writes

    def change(self, name, tone, path):
        return self.call(self.fn[0x8C + NAMES.index(name)], path, tone)


SIDE = {n: n not in ("BD", "SD", "HC") for n in NAMES}         # True: second processor
like = lambda n, t: FM.get(n, {}).get(t, t)
pairs = {False: (stockA, imgA), True: (stockB, imgB)}
spec = {"RS": (0x60039E38, 0x2100, 0x6011), "CH": (0x60039E60, 0x3D00, 0x6012), "OH": (0x60039E88, 0x5900, 0x6013),
        "CC": (0x60039EB0, 0x3D00, 0x6014), "RC": (0x60039EE0, 0x5900, 0x6015),
        "LT": (0x60039D60, 0x0500, 0x600E), "MT": (0x60039DA8, 0x2100, 0x600F), "HT": (0x60039DF0, 0x0500, 0x6010)}
valid = lambda d, r, dsp=None: BASE < r < BASE + len(d) - 12 and (dsp is None or w32(d, r) == dsp) and BASE < w32(d, r + 8) < BASE + len(d) \
    and dspprogs.count(dspprogs.stream(d, w32(d, r + 8), w32(d, r + 4))) is not None


def expected(n, stock_records, tone, ours):
    """The records of stock with ours in the place of the tone whose knobs we use."""
    if tone not in FM.get(n, ()):
        return stock_records
    return [ours[n, tone]] + stock_records[1:] if stock_records else []


# 1. Our records, read from a first tone change
ours = {}
for n, tones in FM.items():
    for t in tones:
        m = Machine(pairs[SIDE[n]][1], SIDE[n])
        for path in (0, 1):
            ok, rec, _ = m.change(n, t, path)
            if rec:
                ours[n, t] = rec[0]
        d = pairs[SIDE[n]][1]
        r = ours.get((n, t), 0)
        words = dspprogs.stream(d, w32(d, r + 8), w32(d, r + 4)) if valid(d, r) else []
        trigger = spec[n][2] if n in spec else {"BD": 0xA100, "SD": 0xA101, "HC": 0xA102}[n]
        check(f"{n} {t + 1}: loads a complete program that reads the trigger of {n}", trigger in words)
        if n in spec:
            table, dsp, _ = spec[n]
            stock = [w32(stockB, table + 4 * i) for i in range(LAST[n] + 1)]
            longest = max(dspprogs.count(dspprogs.stream(stockB, w32(stockB, r0 + 8), w32(stockB, r0 + 4))) for r0 in stock)
            check(f"{n} {t + 1}: DSP address, end words, not longer than the longest stock program ({dspprogs.count(words)} of {longest})",
                  (w32(d, r), words[-4:], dspprogs.count(words) <= longest), (dsp, [0x1A03, 0xFF70, 0x00F8, 1], True))
check("each FM drum has its own record", len(set(ours.values())), sum(map(len, FM.values())))
spans = sorted((w32(imgB, r + 8), w32(imgB, r + 8) + w32(imgB, r + 4)) for (n, _), r in ours.items() if SIDE[n])
check("second processor: the programs do not overlap and end below the memory pool",
      all(a[1] <= b[0] for a, b in zip(spans, spans[1:])) and (not spans or spans[-1][1] <= w32(imgB, 0x6000443C) == w32(imgB, 0x601017AC)))

# 2. Tone changes: every tone after every other one, on one machine
def fields(m):
    base = 0x6009106C if m.fast[0] == 0x601265EC else 0x6003A408
    return bytes(m.uc.mem_read(base, 0x2C if base == 0x6009106C else 0x20))


for n in NAMES:
    second = SIDE[n]
    a, b = (Machine(d, second) for d in pairs[second])
    bad, count, loaded = [], 0, 0
    for before, after in itertools.product(TONES[n], repeat=2):
        for t in (before, after):
            for path in (0, 1):
                x, y = a.change(n, like(n, t), path), b.change(n, t, path)
                count += 1
                loaded += bool(y[1])
                same = fields(a) == fields(b) or not second and t in FM.get(n, ())    # BD, SD and HC keep their own number, with the same knobs
                if x[0] is not True or y[0] is not True or y[2] != x[2] or y[1] != expected(n, x[1], t, ours) or not same:
                    bad.append((before + 1, after + 1, t + 1, path, x[0], y[0], [hex(r) for r in y[1]]))
    check(f"{n}: every order of its {len(TONES[n])} tones ({count} calls, {loaded} programs loaded), as stock except ours", (bad, loaded > 0), ([], True))

# 3. The kit load: every tone of the 7X7 for each instrument, beside the FM drums of the others
rng = random.Random(7)


def random_kit(share):
    return {n: rng.choice(list(FM[n])) if n in FM and rng.random() < share else rng.randrange(LAST[n] + 1) for n in NAMES}


kits = [{**random_kit(share), n: t} for n in NAMES for t in TONES[n] for share in (0, .5, 1) for _ in range(2)]
ORDER = {False: ["BD", "SD", "HC"], True: ["LT", "MT", "CH", "OH", "HT", "RS", "CC", "RC"]}      # of the programs, then of the start values


def kit_pair(a, b, second, kit):
    """None if the kit load is as stock with our programs in their places, else what is wrong."""
    x, y = a.call(a.kit, tones={n: like(n, t) for n, t in kit.items()}), b.call(b.kit, tones=kit)
    names = ORDER[second]
    fixed = len(x[1]) - 2 * len(names)                         # the records of the mixer come first
    want = list(x[1])
    for i, n in enumerate(names):
        if kit[n] in FM.get(n, ()):
            want[fixed + i] = ours[n, kit[n]]
            if not second:                                     # BD, SD and HC: start values of our own tone number
                want[fixed + len(names) + i] = w32(imgA, {"BD": 0x6008FCC0, "SD": 0x6008FD0C, "HC": 0x6008FD50}[n] + 4 * kit[n])
    if x[0] is not True or y[0] is not True or y[1] != want or fixed != (8 if second else 3):
        return kit, x[0], y[0], [hex(r) for r in y[1]], [hex(r) for r in want]
    d = b.image
    if not all(valid(d, r) for r in y[1][fixed:fixed + len(names)]):
        return kit, "a program is not complete"


for second in (False, True):
    a, b = (Machine(d, second) for d in pairs[second])
    bad = [r for r in (kit_pair(a, b, second, k) for k in kits) if r]
    check(f"kit load, {'second' if second else 'main'} processor: {len(kits)} kits that mix the tones of the 7X7 and the FM drums", bad[:2], [])

# 4. A long session: kit loads, tone changes and knobs in any order, without a restart
KNOBS = {"LT": range(0x53, 0x56), "MT": range(0x58, 0x5B), "HT": range(0x5D, 0x60), "BD": range(0x45, 0x4A), "SD": range(0x4C, 0x51), "HC": range(0x67, 0x6A), "RS": range(0x62, 0x65), "CH": range(0x6C, 0x6F), "OH": range(0x71, 0x74), "CC": range(0x76, 0x79), "RC": range(0x7B, 0x7E)}
for second in (False, True):
    a, b = (Machine(d, second) for d in pairs[second])
    names, bad, n_events, ours_seen = [n for n in NAMES if SIDE[n] == second], [], [0, 0, 0], 0
    live = {n: 0 for n in names}
    for n in names:                                            # both start on tone 1
        for path in (0, 1):
            a.change(n, 0, path), b.change(n, 0, path)
    for _ in range(3000):
        kind = rng.choice((0, 1, 1, 2, 2))
        n = rng.choice([x for x in names if x in KNOBS] if kind == 2 else names)
        n_events[kind] += 1
        if kind == 0:
            kit = random_kit(.5)
            r = kit_pair(a, b, second, kit)
            if r:
                bad.append(("kit", r))
            for i in names:                                    # the firmware then switches the knobs of each tone
                x, y = a.change(i, like(i, kit[i]), 1), b.change(i, kit[i], 1)
                live[i] = kit[i]
                if x[0] is not True or y[0] is not True or x[2] != y[2]:
                    bad.append(("knobs after the kit", i, kit[i] + 1))
        elif kind == 1:
            t = rng.choice(TONES[n])
            for path in (0, 1):
                x, y = a.change(n, like(n, t), path), b.change(n, t, path)
                if x[0] is not True or y[0] is not True or x[2] != y[2] or y[1] != expected(n, x[1], t, ours):
                    bad.append(("tone", n, t + 1, path))
            live[n] = t
        else:
            pid, v = rng.choice(KNOBS[n]), rng.randrange(256)
            x, y = a.call(a.fn[pid], 0, v, knob=True), b.call(b.fn[pid], 0, v, knob=True)
            ours_seen += live[n] in FM.get(n, ())
            if x[0] is not True or x[0] != y[0] or x[2] != y[2] or not y[2]:
                bad.append(("knob", n, live[n] + 1, hex(pid), v))
    check(f"session, {'second' if second else 'main'} processor: {n_events[0]} kits, {n_events[1]} tone changes, {n_events[2]} knobs ({ours_seen} on an FM drum)",
          (len(bad), bad[:2], ours_seen > 100 or not set(names) & set(FM)), (0, [], True))

print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(fails > 0)
