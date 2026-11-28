#!/usr/bin/env python3
"""Emulate the conditional-trig payload inside the patched v1.61 application (needs: unicorn).

  python3 tests/emu_cond.py work/patched_cond/appA.bin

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
pay = json.load(open(os.path.join(ROOT, "patches/cond/payload.json")))
S = pay["symbols"]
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
         0x60018D9E: "f", 0x6004BB4C: "led", 0x6001D3FA: "f", 0x6001900A: "f", 0x60019516: "f"}

def hook(uc, addr, size, _):
    if addr not in STUBS:
        return
    name = STUBS[addr]
    r0, r1 = uc.reg_read(UC_ARM_REG_R0), uc.reg_read(UC_ARM_REG_R1)
    ret = 0
    if name == "screen" and screen["takes"] and r0 == 0xFFFFFF9C:   # button press offered
        uc.reg_write(UC_ARM_REG_R0, 0x70002000)                     # the TR-REC screen object
        uc.reg_write(UC_ARM_REG_R1, struct.unpack("<h", uc.mem_read(r32(0x60013B7C) + 10, 2))[0])
        uc.reg_write(UC_ARM_REG_PC, 0x6004C2D1)
        return
    if name == "engine" and during:
        during.pop(0)()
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
uc.hook_add(UC_HOOK_CODE, hook)

def call(fn, *args):
    for reg, v in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args):
        uc.reg_write(reg, v & 0xFFFFFFFF)
    uc.reg_write(UC_ARM_REG_SP, 0x7000E000)
    uc.reg_write(UC_ARM_REG_LR, RET | 1)
    uc.emu_start(fn | 1, RET, count=400000)
    assert uc.reg_read(UC_ARM_REG_PC) == RET, f"0x{fn:08x} did not return"
    return uc.reg_read(UC_ARM_REG_R0)

fails = 0
def expect(name, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name}: {got}" + ("" if ok else f"  (want {want})"))

# ---- the cond table, indexed by pattern row
def tab_addr(pat, inst, v, s):
    return S["cond_tab"] + ((pat * NI + row_of(inst)) * 2 + v) * 16 + s
def cond(inst, s, c=None, pat=0, v=0):
    if c is not None:
        uc.mem_write(tab_addr(pat, inst, v, s), struct.pack("b", c))
    return struct.unpack("b", uc.mem_read(tab_addr(pat, inst, v, s), 1))[0]
def wipe():
    uc.mem_write(S["cond_tab"], bytes(16 * NI * 2 * 16))

RATIO = {(a, b): sum(range(2, b)) + a for b in range(2, 9) for a in range(1, b + 1)}
expect("35 ratios, 1..35", sorted(RATIO.values()), list(range(1, 36)))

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
    call(S["cond_run"], P, 0, 1)
    pw(POS, last)                               # as after a stop: the next advance plays step 1

def passes(n, inst, step=0, last=15):
    """Play n passes; return the 1-based passes on which `inst` fired at `step`."""
    out = []
    for k in range(n):
        for s in range(last + 1):
            m = call(S["cond_trig"], P, -1, 0)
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
call(S["cond_run"], P, 0, 0); call(S["cond_run"], P, 0, 1); pw(POS, 15)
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
m = call(S["cond_trig"], P, -1, 0)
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
        hits += call(S["cond_trig"], P, -1, 0) >> BD & 1
    expect(f"probability {p}%: {hits / 20:.1f}% of 2000 draws within 4 points", abs(hits / 20 - p) <= 4, True)

wipe(); cond(BD, 0, RATIO[2, 2]); start()
pw(FLAM + BD, 1)
pw(ACC + BD, 1)
call(S["cond_trig"], P, -1, 0)
expect("flam hit of a refused step is refused", call(S["cond_trig"], P, 0, 1) >> BD & 1, 0)
expect("masks restored", [pr(INST + BD), pr(ACC + BD), pr(FLAM + BD)], [1, 1, 1])
for _ in range(16):
    call(S["cond_trig"], P, -1, 0)
expect("flam hit of a played step plays", call(S["cond_trig"], P, 0, 1) >> BD & 1, 1)

wipe(); cond(BD, 0, RATIO[2, 2]); start()
during.append(lambda: pw(INST + BD, 0b101))
call(S["cond_trig"], P, -1, 0)
expect("mask changed during the call is kept", pr(INST + BD), 0b101)

wipe(); cond(BD, 0, RATIO[2, 2]); start(held_idx=0)
uc.mem_write(P + 0x1D8, bytes([1])); uc.mem_write(P + 0x1DC, bytes([0]))
expect("step loop: plays as written", call(S["cond_trig"], P, -1, 0) >> BD & 1, 1)
expect("step loop: no pass counted", r32(S["cond_state"]), 0)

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

sites = [(0x60009800, "cond_trig"), (0x6000985A, "cond_trig"), (0x60009884, "cond_trig"),
         (0x60009A50, "cond_trig"), (0x6000966E, "cond_run"), (0x600096AE, "cond_run"),
         (0x60013842, "cond_press"), (0x600137D2, "cond_release"), (0x6001363A, "cond_dial"),
         (0x60017748, "cond_led4"), (0x6001776C, "cond_led4"), (0x60017E18, "cond_led4"),
         (0x60017E3A, "cond_led4")]
def bl_target(a):
    h1, h2 = struct.unpack_from("<HH", app, a - 0x60000000)
    s, j1, j2 = h1 >> 10 & 1, h2 >> 13 & 1, h2 >> 11 & 1
    off = (s << 24) | ((j1 ^ s ^ 1) << 23) | ((j2 ^ s ^ 1) << 22) | ((h1 & 0x3FF) << 12) | ((h2 & 0x7FF) << 1)
    return a + 4 + off - ((1 << 25) if s else 0)
expect("every site calls its payload function", [bl_target(a) for a, _ in sites], [S[n] & ~1 for _, n in sites])
expect("RTOS pool start moved past the payload", r32(0x600104A8), 0x60290988)
expect("payload ends below the pool",
       max(r["addr"] + len(r["data"]) // 2 for r in pay["regions"]) <= 0x60286200 < r32(0x600104A8), True)

print("FAILED" if fails else "ALL PASS"); sys.exit(1 if fails else 0)
