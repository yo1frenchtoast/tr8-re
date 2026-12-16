#!/usr/bin/env python3
"""Emulate the conditional-trig payload inside the patched v1.61 application (needs: unicorn).

  python3 tests/emu_cond.py work/patched_cond/appA.bin [--payload patches/cond/payload_poly.json]

It runs on every build with conditions: with the per-instrument length, playback goes through
poly_trig, which calls cond_trig; the bar chain's own scenarios with conditions are in
tests/emu_chain.py.

cond_trig calls the firmware's real step trigger FUN_600262F2; its return value (bit i =
instrument i fired) shows which instruments play. The pad gestures run through the firmware's
own press dispatch FUN_60013B34; the active screen is the TR-REC pad handler FUN_6004C2D0, which
toggles the step with the firmware's own FUN_60018EDC. The SCATTER dial runs from the firmware's
encoder event handler at 0x60013610. Stubs: the sound engine, message posts and observers, the
Setup getter, the Ptn database getter and setter (its object is built at boot; index n = word n
of area 4 slot 0), the accent and flam clearing, the button-held bitmap, the display and the raw
LED setter. The pads are painted by the firmware's own FUN_60016386.
The mapping from pattern rows to player masks is checked with the firmware's FUN_6000E152.
"""
import struct, sys, json, os
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE
from unicorn.arm_const import *

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAYLOAD = sys.argv[sys.argv.index("--payload") + 1] if "--payload" in sys.argv else "patches/cond/payload.json"
pay = json.load(open(os.path.join(ROOT, PAYLOAD)))
S = pay["symbols"]
POLY, CHAIN = "poly_trig" in S, "chain_press" in S
TRIG, RUN_FN = S.get("poly_trig", S["cond_trig"]), S.get("poly_run", S["cond_run"])
TABLE = 16 * 8 * 2 * 11 * 16                  # pattern, bar, variation, row, step
app = open(sys.argv[1], "rb").read()

uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
uc.mem_map(0x60000000, 0x00400000)
uc.mem_write(0x60000000, app)
uc.mem_map(0x70000000, 0x10000)
uc.mem_map(0x20000000, 0x10000)
RET = 0x7000F000
uc.mem_write(RET, b"\xfe\xe7")

P, INST, ACC, FLAM, POS, RUN, LAST = 0x6014A164, 0x21, 0x42, 0x67, 0x66, 1, 3
VARIATION = 0x6012FA74                         # side that plays
CUR_PATTERN = 0x60143DC4                       # Setup[2]
A4 = 0x60144EA0                                # pattern parameters, slot 0 = working copy
NI, BD, SD, RS, HC, CH = 11, 0, 1, 5, 6, 7     # player instruments
TAP, LASTSTEP, CLEAR, DIAL_ENC = 0x2E, 0x1A, 0x1C, 0
r32 = lambda a: struct.unpack("<I", uc.mem_read(a, 4))[0]
w32 = lambda a, v: uc.mem_write(a, struct.pack("<I", v & 0xFFFFFFFF))
pw = lambda i, v: w32(P + 4 * i, v)
pr = lambda i: r32(P + 4 * i)
row_of = lambda i: i ^ 3 if i in (5, 6) else i # player instrument <-> pattern row

log, held, SETUP = [], set(), {}
during = []
screen = {"takes": True}
STUBS = {0x60013168: "held", 0x6001B12E: "setup_get", 0x60015980: "text", 0x60013242: "screen",
         0x60013FB0: "dial", 0x6001961E: "global", 0x6001A27C: "f", 0x60013558: "f",
         0x6001B432: "f", 0x6004BCBE: "engine", 0x6004B962: "engine_go", 0x6004FB34: "f",
         0x6000066E: "f", 0x60050F70: "f", 0x60010148: "f", 0x60053F38: "f", 0x60053B40: "f",
         0x600522E4: "range", 0x600521E8: "f", 0x60013B56: "release", 0x6001A29A: "f",
         0x60026894: "run", 0x6001B736: "ptn_get", 0x600186FA: "ptn_set", 0x60018E2A: "f",
         0x60018D9E: "f", 0x6004BB4C: "led", 0x6001D3FA: "f", 0x6001900A: "f", 0x60019516: "f",
         0x60016D00: "screen_tick"}
HOOKED = list(STUBS) + [0x6001B432]           # hooks on these addresses only: the log is big

def hook(uc, addr, size, _):
    if addr not in STUBS:
        return
    name = STUBS[addr]
    r0, r1 = uc.reg_read(UC_ARM_REG_R0), uc.reg_read(UC_ARM_REG_R1)
    ret = 0
    if name == "lock":                             # the System getter: 0x27 = Pattern Lock
        uc.reg_write(UC_ARM_REG_R0, int(r1 == 0x27))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR) | 1)
        return
    if name == "screen" and screen["takes"] and r0 == 0xFFFFFF9C:   # button press offered
        uc.reg_write(UC_ARM_REG_R0, 0x70002000)                     # the TR-REC screen object
        uc.reg_write(UC_ARM_REG_R1, struct.unpack("<h", uc.mem_read(r32(0x60013B7C) + 10, 2))[0])
        uc.reg_write(UC_ARM_REG_PC, 0x6004C2D1)
        return
    if name == "engine" and during:
        during.pop(0)()
    elif name == "screen_tick":
        log.append(("screen_tick", r1))
    elif name == "held":
        ret = 1 if r0 in held else 0
    elif name == "setup_get":
        ret = SETUP.get(r1, 0) & 0xFFFFFFFF
    elif name == "ptn_get":
        ret = struct.unpack("<I", uc.mem_read(A4 + 4 * r1, 4))[0]
    elif name == "ptn_set":
        if r0 == 0x6007ED24:                    # else Ptn2 (flams): not looked at here
            uc.mem_write(A4 + 4 * r1, struct.pack("<I", uc.reg_read(UC_ARM_REG_R2)))
    elif name == "led":                            # FUN_6004BB4C(obj, led, a, b, c)
        c = r32(uc.reg_read(UC_ARM_REG_SP))
        log.append(("led", r1 - 0x1D, (uc.reg_read(UC_ARM_REG_R2), uc.reg_read(UC_ARM_REG_R3), c)))
    elif name == "text":
        log.append(("text", bytes(uc.mem_read(r1, 4)).decode()))
    elif name == "dial":
        log.append(("dial", r0, struct.unpack("<i", struct.pack("<I", r1))[0]))
    elif name == "run":
        pw(RUN, uc.reg_read(UC_ARM_REG_R2))
    elif name in ("global", "release"):
        log.append((name, r1 if name == "global" else r0))
    uc.reg_write(UC_ARM_REG_R0, ret)
    uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR) | 1)
for a in HOOKED:
    uc.hook_add(UC_HOOK_CODE, hook, begin=a, end=a)

# The flash is the register model of tests/periph.py: the payload's flash calls run the firmware's
# own drivers on it, write sessions included.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from periph import RomApi, SerialFlash, PowerCut
rom = RomApi(uc)
flash = SerialFlash(uc, rom)
flash.protect_all()

def call(fn, *args):
    for reg, v in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args):
        uc.reg_write(reg, v & 0xFFFFFFFF)
    uc.reg_write(UC_ARM_REG_SP, 0x7000E000)
    uc.reg_write(UC_ARM_REG_LR, RET | 1)
    uc.emu_start(fn | 1, RET, count=40000000)
    assert uc.reg_read(UC_ARM_REG_PC) == RET, f"0x{fn:08x} did not return"
    return uc.reg_read(UC_ARM_REG_R0)

fails = 0
def expect(name, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name}: {got}" + ("" if ok else f"  (want {want})"))

# ---- the cond table, indexed by pattern row
def tab_addr(pat, inst, v, s, bar=0):
    return S["cond_tab"] + (((pat * 8 + bar) * 2 + v) * NI + row_of(inst)) * 16 + s
def cond(inst, s, c=None, pat=0, v=0, bar=0):
    if c is not None:
        uc.mem_write(tab_addr(pat, inst, v, s, bar), struct.pack("b", c))
    return struct.unpack("b", uc.mem_read(tab_addr(pat, inst, v, s, bar), 1))[0]
def wipe():
    uc.mem_write(S["cond_tab"], bytes(TABLE))

RATIO = {(a, b): sum(range(2, b)) + a for b in range(2, 9) for a in range(1, b + 1)}
expect("35 ratios, 1..35", sorted(RATIO.values()), list(range(1, 36)))

# ---------------------------------------------------------------- boot
BSS = [r for r in pay["regions"] if r["section"] in (".cond_bss", ".cond_data")]
BUSY = 0x6027F558                              # storage manager: the firmware is writing flash

def tick():
    log.clear()
    call(S["cond_tick"], 0x70003000, 50)
    return list(log)

def clear_ram():
    for r in BSS:
        uc.mem_write(r["addr"], bytes.fromhex(r["data"]))
    uc.mem_write(S["cond_tab"], b"\xA5" * TABLE)    # patch RAM: not zeroed at boot

def boot():
    """Power cycle: the payload's RAM is reset, the flash keeps its content."""
    flash.power_cycle()
    clear_ram()
    tick()

# ---------------------------------------------------------------- before the conditions are loaded
clear_ram()
for i in range(0x80):
    pw(i, 0)
pw(LAST, 15)
uc.mem_write(P + 0x1DA, struct.pack("<h", -1))
pw(INST + BD, 0xFFFF)
pw(RUN, 1)
pw(POS, 15)
w32(VARIATION, 0)
w32(CUR_PATTERN, 0)
expect("before the first tick the patch RAM is garbage and no condition applies",
       [call(TRIG, P, -1, 0) >> BD & 1 for _ in range(4)], [1, 1, 1, 1])
w32(CUR_PATTERN, 0)
SETUP.update({0: 0, 7: 4, 8: 1})
w32(A4 + 4 * 12, 1)                            # BD row, step 1 on
held.update([TAP, 0])
call(S["cond_press"], 0)
held.clear()
expect("... and a gesture changes nothing", bytes(uc.mem_read(S["cond_tab"], 4)), b"\xA5" * 4)
call(S["cond_release"], 0)
boot()
expect("the first tick fills the table (empty log: all zero)", any(uc.mem_read(S["cond_tab"], TABLE)), False)

# ---------------------------------------------------------------- playback
def start(last=15, held_idx=-1):
    for i in range(0x80):
        pw(i, 0)
    pw(LAST, last)
    uc.mem_write(P + 0x1DA, struct.pack("<h", held_idx))
    pw(INST + BD, 1)                            # BD and CH on step 1, SD on step 5
    pw(INST + CH, 1)
    pw(INST + SD, 1 << 4)
    w32(VARIATION, 0)
    w32(CUR_PATTERN, 0)
    call(RUN_FN, P, 0, 1)
    pw(POS, last)                               # as after a stop: the next advance plays step 1

def passes(n, inst, step=0, last=15):
    """Play n passes; return the 1-based passes on which `inst` fired at `step`."""
    out = []
    for k in range(n):
        for s in range(last + 1):
            m = call(TRIG, P, -1, 0)
            if s == step and m >> inst & 1:
                out.append(k + 1)
    return out

wipe(); start()
expect("no condition: BD on every pass", passes(4, BD), [1, 2, 3, 4])
bad = []
for (a, b), c in RATIO.items():
    wipe(); cond(BD, 0, c); start(last=3)
    n = 2 * b + 1
    got = passes(n, BD, last=3)
    if got != [k for k in range(1, n + 1) if (k - 1) % b == a - 1]:
        bad.append((a, b, got))
expect("every A:B plays pass A of every B", bad, [])

wipe(); cond(BD, 0, RATIO[2, 2]); start()
expect("a condition on BD leaves CH alone", passes(4, CH), [1, 2, 3, 4])
start()
passes(1, BD)
call(RUN_FN, P, 0, 0); call(RUN_FN, P, 0, 1); pw(POS, 15)
expect("stop/start: the count restarts at pass 1", passes(4, BD), [2, 4])

wipe(); cond(BD, 0, RATIO[1, 3]); start(last=1)
passes(840, BD, last=1)
expect("the count stays right past 840 passes", passes(6, BD, last=1), [1, 4])

wipe(); cond(BD, 0, RATIO[2, 2]); start(last=7)
expect("pattern of 8 steps: passes of 8 steps", passes(4, BD, last=7), [2, 4])

# counter-0 path: the sequencer sets LAST = 0 so that the advance wraps to step 1
wipe(); cond(BD, 0, RATIO[2, 2]); start()
passes(1, BD)
pw(LAST, 0)
m = call(TRIG, P, -1, 0)
expect("forced wrap counts a new pass (2:2 plays)", (pr(POS), m >> BD & 1), (0, 1))

# A+B: each variation counts its own passes
wipe(); cond(BD, 0, RATIO[2, 2], v=0); cond(BD, 0, RATIO[1, 2], v=1); start()
seq = []
for k in range(8):
    w32(VARIATION, k & 1)
    seq += [k] if passes(1, BD) else []
expect("A+B: A plays on its 2nd, 4th pass, B on its 1st, 3rd", seq, [1, 2, 5, 6])

wipe(); cond(BD, 0, RATIO[2, 2]); start()
w32(CUR_PATTERN, 3)
expect("conditions belong to their pattern", passes(2, BD), [1, 2])
w32(CUR_PATTERN, 0xFFFFFFFF)
expect("pattern number out of range: play as written", passes(2, BD), [1, 2])

for c, p in zip(range(-1, -7, -1), (90, 75, 50, 33, 25, 10)):
    wipe(); cond(BD, 0, c); start(last=0)
    pw(LAST, 0)
    hits = 0
    for _ in range(2000):
        hits += call(TRIG, P, -1, 0) >> BD & 1
    expect(f"probability {p}%: {hits / 20:.1f}% of 2000 draws within 4 points", abs(hits / 20 - p) <= 4, True)

wipe(); cond(BD, 0, RATIO[2, 2]); start()
pw(FLAM + BD, 1)
pw(ACC + BD, 1)
call(TRIG, P, -1, 0)
expect("flam hit of a refused step is refused", call(TRIG, P, 0, 1) >> BD & 1, 0)
expect("masks restored", [pr(INST + BD), pr(ACC + BD), pr(FLAM + BD)], [1, 1, 1])
for _ in range(16):
    call(TRIG, P, -1, 0)
expect("flam hit of a played step plays", call(TRIG, P, 0, 1) >> BD & 1, 1)

wipe(); cond(BD, 0, RATIO[2, 2]); start()
during.append(lambda: pw(INST + BD, 0b101))
call(TRIG, P, -1, 0)
expect("mask changed during the call is kept", pr(INST + BD), 0b101)

wipe(); cond(BD, 0, RATIO[2, 2]); start(held_idx=0)
uc.mem_write(P + 0x1D8, bytes([1])); uc.mem_write(P + 0x1DC, bytes([0]))
expect("step loop: plays as written", call(TRIG, P, -1, 0) >> BD & 1, 1)
expect("step loop: no pass counted", (r32(S["cond_last"]), any(uc.mem_read(S["cond_pass"], 64))), (0, False))

# ---------------------------------------------------------------- with the per-instrument length
if POLY:
    PTN2_SPARE = 0x60146930 + 4 * 4                # TR8_PTN2_CUR[4 + i]: length of instrument i

    def lengths(**kw):
        for i in range(NI):
            w32(PTN2_SPARE + 4 * i, 0)
        for name, v in kw.items():
            w32(PTN2_SPARE + 4 * {"bd": BD, "sd": SD, "ch": CH}[name], v)

    def fired(n, inst):
        """Advance numbers (1-based) of the first n advances on which `inst` fired."""
        return [k + 1 for k in range(n) if call(TRIG, P, -1, 0) >> inst & 1]

    wipe(); start(); lengths(bd=12)
    pw(INST + BD, 1)
    expect("BD loops over 12 steps: plays at advances 1, 13, 25...", fired(48, BD), [1, 13, 25, 37])
    wipe(); cond(BD, 0, RATIO[2, 2]); start()
    expect("... with 2:2 it counts its own loops", fired(48, BD), [13, 37])
    wipe(); cond(BD, 0, RATIO[2, 2]); start()
    expect("... an instrument without a length still counts the pattern's passes",
           [k for k in fired(64, CH)], [1, 17, 33, 49])
    wipe(); cond(BD, 3, RATIO[1, 2]); start(); pw(INST + BD, 1 << 3)
    expect("... the condition of step 4 follows that step, not the pattern position",
           fired(52, BD), [4, 28, 52])
    wipe(); cond(SD, 4, RATIO[2, 2]); start()
    expect("... a condition on another instrument is unchanged", fired(48, SD), [21])
    wipe(); cond(BD, 0, RATIO[2, 2]); start(); pw(FLAM + BD, 1)
    call(TRIG, P, -1, 0)
    expect("... flam of a refused step of a 12-step loop is refused",
           call(TRIG, P, 0, 1) >> BD & 1, 0)
    expect("... masks restored", [pr(INST + BD), pr(FLAM + BD)], [1, 1])
    lengths()

# ---------------------------------------------------------------- pattern row -> player mask
# The firmware's FUN_6000E152 copies the pattern struct to the player masks. Give each record of
# the struct (pattern row t, offset 0x30 + 6t) its own value and see where it lands.
PTN = 0x6012FA64
uc.mem_write(PTN, bytes(0x100))
uc.mem_write(PTN + 2, b"\x01")                 # the struct is filled
for t in range(NI):
    uc.mem_write(PTN + 0x30 + 6 * t, struct.pack("<HHB", 1 << t, 1 << t, 0))
for i in range(0x80):
    pw(i, 0)
w32(VARIATION, 0)
call(0x6000E152, PTN)
expect("pattern row t drives the player mask of row_of(t) (rows 5 and 6 swapped)",
       [pr(INST + i) for i in range(NI)], [1 << row_of(i) for i in range(NI)])

# ---------------------------------------------------------------- panel
def panel(row=4, mode=0, shown=1):
    SETUP.clear()
    SETUP.update({0: mode, 7: row, 8: shown})

def steps(t, v=0, value=None):
    """Step mask of instrument row t (Setup[7] = 4 + t): Ptn word 4 + 2 * (4 + t) + v."""
    a = A4 + 4 * (4 + 2 * (4 + t) + v)
    if value is not None:
        w32(a, value)
    return r32(a)

def press(i, *buttons):
    held.clear(); held.update(buttons, [i]); log.clear()
    r = call(S["cond_press"], i)
    held.clear()
    return list(log)

def release(i):
    log.clear()
    call(S["cond_release"], i)
    return list(log)

def turn(delta, *buttons, enc=DIAL_ENC):
    """The firmware's encoder event handler: event {type, encoder, delta}."""
    held.clear(); held.update(buttons); log.clear()
    uc.mem_write(0x70004000, struct.pack("<hhh", 11, enc, delta))
    call(0x60013610, 0x70004000)
    held.clear()
    return list(log)

def sel():
    return struct.unpack("b", uc.mem_read(S["cond_sel"], 1))[0]

wipe()
for k in range(56):
    w32(A4 + 4 * k, 0)
w32(CUR_PATTERN, 0)
w32(0x60149F38 + 0x10, 0)                      # edit side = VARI (Ptn word 0) = A
BDROW = 0
panel(row=4 + BDROW)

expect("dial without TAP: the firmware's own handling", turn(1), [("dial", 0, 1)])
expect("TAP + dial +1: 1-2, the scatter is not touched", turn(1, TAP), [("text", " 1-2")])
expect("TAP + dial +1: 2-2", turn(1, TAP), [("text", " 2-2")])
expect("TAP + dial to the end: 8-8, clamped", (turn(100, TAP), sel()), ([("text", " 8-8")], 35))
expect("TAP + dial to the other end: P 10, clamped", (turn(-100, TAP), sel()), ([("text", "P 10")], -6))
expect("TAP + dial: P 90 next to the centre", turn(5, TAP), [("text", "P 90")])
expect("TAP + dial: OFF in the centre", turn(1, TAP), [("text", " OFF")])
expect("TAP + tempo encoder: untouched", turn(1, TAP, enc=1), [("dial", 1, 1)])
expect("TAP + LAST STEP + dial: untouched", turn(1, TAP, LASTSTEP), [("dial", 0, 1)])
panel(row=4, mode=2)
expect("TAP + dial outside TR-REC: untouched", turn(1, TAP), [("dial", 0, 1)])
panel(row=0)
expect("TAP + dial on the AC row: untouched", turn(1, TAP), [("dial", 0, 1)])

panel(row=4 + BDROW)
expect("pad alone in TR-REC: the firmware toggles the step on", (press(0), steps(BDROW)), ([], 1))
turn(2 - sel(), TAP)                           # 2-2
expect("TAP + pad: 2-2 on step 1, shown", press(0, TAP), [("text", " 2-2")])
expect("... stored, step not toggled", (cond(BD, 0), steps(BDROW)), (2, 1))
expect("... its release is swallowed", release(0), [])
expect("releasing TAP repaints the screen's number", (release(TAP), r32(0x60149B8C) & 0x40), ([("release", TAP)], 0x40))
expect("TAP + same pad again: removed", (press(0, TAP), cond(BD, 0)), ([("text", " OFF")], 0))
release(0)
expect("TAP + pad on an empty step: nothing", (press(3, TAP), cond(BD, 3), steps(BDROW)), ([("text", "----")], 0, 1))
release(3)
press(0, TAP); release(0)
press(0)                                       # bare pad: step off
expect("a step turned off loses its condition", (steps(BDROW), cond(BD, 0)), (0, 0))
press(0)
expect("... and does not come back with the step", (steps(BDROW), cond(BD, 0)), (1, 0))
press(0, TAP); release(0)
expect("another pad press keeps it", (press(2), cond(BD, 0), steps(BDROW)), ([], 2, 0b101))
expect("TAP + CLEAR + pad goes to the firmware (step 6 toggled on, no condition)",
       (press(5, TAP, CLEAR), steps(BDROW) >> 5 & 1, cond(BD, 5)), ([], 1, 0))

# CLEAR + instrument, through the firmware's own button handler FUN_6001961E (the screen declines)
steps(BDROW, value=0b101)
cond(BD, 2, 7)
glob = STUBS.pop(0x6001961E)
screen["takes"] = False
STUBS[0x60013242] = "f"
w32(0x6007ECE8 + 0xC, 0)                       # the handler's "busy" word
held.clear(); held.update([CLEAR, 0x21]); log.clear()
call(S["cond_press"], 0x21)                    # BD button with CLEAR held
held.clear()
STUBS[0x60013242], STUBS[0x6001961E], screen["takes"] = "screen", glob, True
expect("CLEAR + instrument: the row is cleared and so are its conditions",
       (steps(BDROW), cond(BD, 0), cond(BD, 2)), (0, 0, 0))
steps(BDROW, value=0b101); cond(BD, 0, 2)

# B side: the pads edit and condition the B steps
w32(A4, 1)                                     # VARI = B
steps(BDROW, v=1, value=1 << 1)
press(1, TAP); release(1)
expect("VARI B: the condition goes to the B side", (cond(BD, 1, v=1), cond(BD, 1, v=0)), (2, 0))
w32(A4, 0)

# Every row: the condition set on the row's pad lands on the instrument whose mask that row drives
wipe()
got = []
for t in range(NI):
    panel(row=4 + t)
    steps(t, value=1)
    press(0, TAP); release(0)
    start_inst = row_of(t)
    got.append(cond(start_inst, 0))
expect("TAP + pad on each instrument row", got, [2] * NI)

# ---------------------------------------------------------------- pad LEDs
OFF, GREEN, RED, BLINK = (0, 0, 2), (1, 9, 2), (1, 9, 4), (1, 0, 4)
def pads(*buttons):
    """Paint the pads with the firmware's own painter FUN_60016386 (TR-REC row view)."""
    held.clear(); held.update(buttons); log.clear()
    w32(0x60149F38 + 0x20, 0)
    call(0x60016386, 0x70003000)
    held.clear()
    got = {x[1]: x[2] for x in log if x[0] == "led" and 0 <= x[1] <= 15}
    return [got.get(s) for s in range(16)]

wipe(); w32(A4, 0)
panel(row=4 + BDROW)
steps(BDROW, value=0b1111)
cond(BD, 1, 2); cond(BD, 2, -3); cond(BD, 5, 2)      # step 6 is off
uc.mem_write(S["cond_sel"], struct.pack("b", 2))
stock = pads()
expect("without TAP the screen paints its own pads (steps on in red)", stock, [RED] * 4 + [OFF] * 12)
expect("TAP held: green, blinking red (the dial's value), red, green, rest off (also a condition on an off step)",
       pads(TAP), [GREEN, BLINK, RED, GREEN] + [OFF] * 12)
uc.mem_write(S["cond_sel"], struct.pack("b", -3))
expect("... the blinking step follows the dial", pads(TAP)[1:3], [RED, BLINK])
panel(row=4 + BDROW, mode=2)
expect("TAP in another mode: stock pads", RED in pads(TAP) or BLINK in pads(TAP), False)

def flag(fn, *args, buttons=()):
    """Repaint bits that one panel call asks for."""
    w32(0x60149B8C, 0)
    held.clear(); held.update(buttons)
    call(fn, *args)
    held.clear()
    return r32(0x60149B8C) & 0x44
panel(row=4 + BDROW)
uc.mem_write(S["cond_sel"], struct.pack("b", 2))
expect("TAP press asks for a pad repaint", flag(S["cond_press"], TAP, buttons=(TAP,)), 0x04)
expect("TAP press shows the dial's value, the firmware still gets the press",
       press(TAP), [("global", TAP), ("text", " 2-2")])
expect("TAP release asks for a pad repaint", flag(S["cond_release"], TAP) & 0x04, 0x04)
expect("TAP + pad asks for a pad repaint", flag(S["cond_press"], 0, buttons=(TAP,)), 0x04)
release(0)
expect("TAP + dial asks for a pad repaint", flag(S["cond_dial"], 0, 1, buttons=(TAP,)), 0x04)

# ---------------------------------------------------------------- storage (docs/COND.md "Storage")
FL = flash.mem
LOG, NBLK, SPB, SLOT = 0x3C2000, 24, 16, 256
AREA, NKEY = NBLK * 0x1000, 256
MAGIC = 0x32444E43

def rec_sum(w):
    h = 0x811C9DC5
    for i, x in enumerate(w):
        if i != 3:
            h = ((h ^ x) * 0x01000193) & 0xFFFFFFFF
    return h

def records():
    """(sequence, key, slot, data) of every whole record in the log."""
    out = []
    for i in range(NBLK * SPB):
        w = struct.unpack_from("<48I", FL, LOG + i * SLOT)
        if w[0] == MAGIC and w[2] < NKEY and w[3] == rec_sum(w):
            out.append((w[1], w[2], i, bytes(FL[LOG + i * SLOT + 16:LOG + i * SLOT + 192])))
    return out

def key_of(pat, v, bar=0):
    return (pat * 8 + bar) * 2 + v

def fake(slot, seq, key, data):
    w = [MAGIC, seq, key, 0] + list(struct.unpack("<44I", data))
    w[3] = rec_sum(w)
    FL[LOG + slot * SLOT:LOG + slot * SLOT + 192] = struct.pack("<48I", *w)

def table():
    return bytes(uc.mem_read(S["cond_tab"], TABLE))

def blank():
    FL[LOG:LOG + AREA] = b"\xff" * AREA

def ticks(n=3):
    out = []
    for _ in range(n):
        out += [x for x in tick() if x[0] == "text"]
    return out

def writes():
    return sum(op in (0x02, 0x20) for op, *_ in flash.ops)

def edit(pat, v, step, value):
    """One change through the panel: TAP + pad on the BD row, then TAP released."""
    w32(CUR_PATTERN, pat)
    w32(A4, v)
    panel(row=4)
    steps(0, v=v, value=0xFFFF)
    uc.mem_write(S["cond_sel"], struct.pack("b", value))
    press(step, TAP)
    release(step)
    release(TAP)

def at(pat, v, step, bar=0):
    return cond(BD, step, pat=pat, v=v, bar=bar)

def fresh():
    blank()
    boot()

expect("no screen tick yet since those gestures: nothing written", records(), [])
fresh(); n0 = writes()
w32(CUR_PATTERN, 0); w32(A4, 0); panel(row=4); steps(0, value=0xFFFF)
uc.mem_write(S["cond_sel"], struct.pack("b", 2))
press(0, TAP); release(0); press(1, TAP); release(1)
ticks()
expect("TAP still held: nothing written", writes() - n0, 0)
release(TAP); ticks()
expect("TAP released: one record (key 0) for two gestures",
       [(r[1], r[3][0], r[3][1]) for r in records()], [(0, 2, 2)])
n0 = writes(); release(TAP); ticks()
expect("TAP released with nothing changed: nothing written", writes() - n0, 0)
expect("the chip is protected again after the write", flash.sr & 0x3C, 0x3C)

saved = table()
boot()
expect("power cycle: the conditions are back", table() == saved, True)
start()
expect("... and play (2-2 on step 1: pass 2 only)", passes(2, BD), [2])

edit(5, 1, 3, -4); ticks(); boot()
expect("another pattern, B side", (at(5, 1, 3), at(0, 0, 0), at(0, 0, 1)), (-4, 2, 2))

w32(CUR_PATTERN, 0); w32(A4, 0); panel(row=4); steps(0, value=0b11)
press(0); ticks(); boot()
expect("a step turned off: its removal is stored", (at(0, 0, 0), at(0, 0, 1)), (0, 2))

d = bytearray(176); d[0] = 9
fake(100, 50, key_of(3, 1, bar=6), bytes(d))
boot()
expect("a record of another bar of the chain is loaded", at(3, 1, 0, bar=6), 9)

glob = STUBS.get(0x6001B432)
STUBS[0x6001B432] = "lock"
n0 = writes(); edit(0, 0, 4, 7); ticks()
expect("Pattern Lock: nothing written, the condition stays in RAM", (writes() - n0, at(0, 0, 4)), (0, 7))
STUBS[0x6001B432] = glob
release(TAP); ticks(); boot()
expect("... written at the next TAP release once unlocked", at(0, 0, 4), 7)

uc.mem_write(BUSY, b"\x01")
n0 = writes(); r0 = flash.window_reads
edit(0, 0, 5, 9); ticks()
expect("the firmware is writing its own data: no flash access", (writes() - n0, flash.window_reads - r0), (0, 0))
uc.mem_write(BUSY, b"\x00")
ticks(1)
expect("... written at the next tick", writes() - n0 > 0, True)
clear_ram()
uc.mem_write(BUSY, b"\x01"); r0 = flash.window_reads
ticks()
expect("busy at boot: the load waits", (flash.window_reads - r0, table()[:4]), (0, b"\xA5" * 4))
uc.mem_write(BUSY, b"\x00"); ticks(1)
expect("... and happens once the firmware is done", at(0, 0, 5), 9)

# a write the chip does not take
fresh(); edit(1, 0, 0, 3); ticks()
flash.drop = lambda op, a, n: op == 0x02
edit(1, 0, 1, 4)
expect("dropped program: FAIL on the display", ticks(), [("text", "FAIL")])
expect("... the RAM keeps both conditions", (at(1, 0, 0), at(1, 0, 1)), (3, 4))
flash.drop = None
n0 = writes(); ticks()
expect("... no retry on its own", writes() - n0, 0)
boot()
expect("... the stored record is the earlier one", (at(1, 0, 0), at(1, 0, 1)), (3, 0))
flash.drop = lambda op, a, n: op == 0x02
edit(1, 0, 1, 4); ticks()
flash.drop = None
release(TAP); ticks(); boot()
expect("... tried again at the next TAP release", at(1, 0, 1), 4)

# bad slots
fresh()
data = bytearray(176); data[0] = 2; data[1] = 99; data[2] = 0x80
fake(3, 10, 0, bytes(data))
fake(4, 11, NKEY, bytes(data))                 # key out of range
newer = bytearray(data); newer[0] = 5
fake(5, 12, 0, bytes(newer)); FL[LOG + 5 * SLOT + 20] ^= 1      # newer, checksum wrong
FL[LOG + 6 * SLOT:LOG + 6 * SLOT + 4] = struct.pack("<I", MAGIC)
boot()
t = table()
expect("bad slots are skipped; values outside the list are dropped",
       (list(t[:3]), sum(1 for b in t if b)), ([2, 0, 0], 1))
edit(0, 0, 1, 3); ticks(); boot()
expect("... and a new record goes after them", (at(0, 0, 0), at(0, 0, 1)), (2, 3))

# sequence wrap (the numbers are 32-bit)
for start_seq in (0x7FFFFFFE, 0xFFFFFFFE):
    fresh()
    d = bytearray(176); d[row_of(BD) * 16] = 2
    fake(0, start_seq, 0, bytes(d))
    boot()
    got = []
    for value in (3, 4, 5):
        edit(0, 0, 0, value); ticks(); boot()
        got.append(at(0, 0, 0))
    expect(f"sequence numbers from {start_seq:#x}: the newest wins", got, [3, 4, 5])

# the ring. A full ring is built directly: 23 blocks full, one erased. Block b holds the newest
# record of the keys k with k % 23 == b (11 or 12 of them), the rest are older copies. The next
# save enters the erased block and has to copy a block's current records there.
model = {}                                     # (key, step) -> value

def full_ring():
    blank()
    model.clear()
    seq = 0
    for newest in (False, True):
        for b in range(NBLK - 1):
            keys = list(range(b, NKEY, NBLK - 1))
            slots = range(len(keys)) if newest else range(len(keys), SPB)
            for i in slots:
                key = keys[i % len(keys)]
                seq += 1
                d = bytearray(176)
                d[0] = 1 + (seq % 35)                  # BD row, step 1
                fake(b * SPB + i, seq, key, bytes(d))
                if newest:
                    model[key, 0] = d[0]

def put_model(pat, step, value):
    """A change on bar 1, variation A of pattern pat."""
    key = key_of(pat, 0)
    if value == model.get((key, step), 0):
        value = value % 35 + 1                 # the same value again would remove it
    edit(pat, 0, step, value)
    model[key, step] = value

def stored_ok():
    return all(cond(BD, step, pat=k >> 4, v=k & 1, bar=k >> 1 & 7) == val
               for (k, step), val in model.items())

def spare():
    return any(bytes(FL[LOG + b * 0x1000:LOG + (b + 1) * 0x1000]) == b"\xff" * 0x1000 for b in range(NBLK))

full_ring(); boot()
expect("full ring: all 256 keys load", (stored_ok(), len(model), len(records())), (True, 256, 368))
n0 = len(flash.ops)
for k in range(60):                            # crosses many reclaims
    put_model(k % 16, 10 + k % 3, 1 + k % 30)
    ticks(1)
erases = sum(op == 0x20 for op, *_ in flash.ops[n0:])
boot()
expect("60 more writes: nothing lost, blocks reclaimed, one stays erased",
       (stored_ok(), erases >= 8, spare()), (True, True, True))

# power cuts: at every program and erase of a run of saves that crosses two reclaims
full_ring()
base, base_model = bytes(FL[LOG:LOG + AREA]), dict(model)
COUNT = 8

def run_saves():
    """COUNT saves; returns (pattern, step, value before) of the change in progress at a cut."""
    for k in range(COUNT):
        old = model.get((key_of(k, 0), 12), 0)
        try:
            put_model(k, 12, 1 + (k * 7) % 35)
            ticks(1)
        except PowerCut:
            return (k, 12, old)
    return None

def restore():
    flash.cut_at = flash.after_op = None
    FL[LOG:LOG + AREA] = base
    model.clear()
    model.update(base_model)
    boot()

def recover(cut):
    """Power back after a cut: the change in progress is the old or the new value, everything
    stored before is there. Returns what is wrong, or None."""
    flash.cut_at = flash.after_op = None
    boot()
    if cut:
        pat, step, old = cut
        got = at(pat, 0, step)
        if got not in (old, model[key_of(pat, 0), step]):
            return "the change in progress is neither old nor new"
        model[key_of(pat, 0), step] = got
    return None if stored_ok() else "an earlier record was lost"

def still_writes():
    for k in range(7):
        put_model(0, 13, 1 + k)
        if ticks(1):
            return "FAIL on a later write"
    boot()
    return None if stored_ok() else "lost after the next writes"

restore(); n0 = len(flash.ops); run_saves()
done = [op for op, *_ in flash.ops[n0:] if op in (2, 0x20)]
expect("the run holds programs and at least two erases",
       (done.count(0x20) >= 2, done.count(2) > COUNT), (True, True))

def cut_after(k):
    left = [k]
    def after(op, a, n):
        if op in (2, 0x20):
            if not left[0]:
                raise PowerCut
            left[0] -= 1
    flash.after_op = after

bad = []
for mode in ("during", "after"):
    for k in range(len(done)):
        restore()
        if mode == "during":
            flash.cut_at = k
        else:
            cut_after(k)
        cut = run_saves()
        why = (recover(cut) or still_writes()) if cut else "no cut happened"
        if why:
            bad.append((mode, k, why))
expect(f"power cut during and after each of the {len(done)} flash operations", bad[:5], [])

# cuts in a row during one reclaim: each one leaves a half-written slot in the head, so after a few
# the copies no longer fit (once one copy has landed, the block is the head and stays it).
restore()
why = None
for k in range(24):
    flash.cut_at = 0 if k else 1               # the first attempt lands one copy
    old = model.get((key_of(1, 0), 14), 0)
    try:
        put_model(1, 14, 1 + k)
        ticks(1)
        why = why or "no cut happened"
    except PowerCut:
        why = why or recover((1, 14, old))
why = why or still_writes()
expect("24 power cuts in a row during one reclaim: nothing lost, the log still takes writes", why, None)

# garbage in the whole area
FL[LOG:LOG + AREA] = bytes((i * 31 + 7) & 0xFF for i in range(AREA))
boot()
expect("garbage in the log: nothing loaded", any(table()), False)
edit(0, 0, 0, 2)
failed = ticks()
boot()
expect("... and the log is usable", (failed, at(0, 0, 0)), ([], 2))

expect("flash written inside the log only",
       sorted({a for op, a, *_ in flash.ops if op in (2, 0x20) and not LOG <= a < LOG + AREA}), [])
expect("no program crosses a page",
       [(a, n) for op, a, n, _ in flash.ops if op == 2 and (a & 0xFF) + n > 0x100], [])
expect("the screen tick still gets its call", [x for x in tick() if x[0] == "screen_tick"], [("screen_tick", 50)])

trig = "poly_trig" if POLY else "cond_trig"
run = "poly_run" if POLY else "cond_run"
press_fn, release_fn, led_fn = (("chain_press", "chain_release", "chain_led4") if CHAIN else
                                ("cond_press", "cond_release", "cond_led4"))
sites = [(0x60019F38, "cond_tick"), (0x60009800, trig), (0x6000985A, trig), (0x60009884, trig),
         (0x60009A50, trig), (0x6000966E, run), (0x600096AE, run),
         (0x60013842, press_fn), (0x600137D2, release_fn), (0x6001363A, "cond_dial"),
         (0x60017748, led_fn), (0x6001776C, led_fn), (0x60017E18, led_fn), (0x60017E3A, led_fn)]
def bl_target(a):
    h1, h2 = struct.unpack_from("<HH", app, a - 0x60000000)
    s, j1, j2 = h1 >> 10 & 1, h2 >> 13 & 1, h2 >> 11 & 1
    off = (s << 24) | ((j1 ^ s ^ 1) << 23) | ((j2 ^ s ^ 1) << 22) | ((h1 & 0x3FF) << 12) | ((h2 & 0x7FF) << 1)
    return a + 4 + off - ((1 << 25) if s else 0)
expect("every site calls its payload function", [bl_target(a) for a, _ in sites], [S[n] & ~1 for _, n in sites])
expect("RTOS pool start moved past the payload (higher with an add-on)", r32(0x600104A8) >= 0x60290988, True)
ends = [r["addr"] + len(r["data"]) // 2 for r in pay["regions"]] + [r["addr"] + r["size"] for r in pay["ram"]]
expect("payload and patch RAM end below the pool", max(ends) <= r32(0x600104A8), True)
expect("the table is patch RAM, not in the image",
       [r["section"] for r in pay["ram"] if r["addr"] <= S["cond_tab"] < r["addr"] + r["size"]], [".ram_cond"])

print("FAILED" if fails else "ALL PASS"); sys.exit(1 if fails else 0)
