#!/usr/bin/env python3
"""Emulate the FX focus add-on (patches/fxfocus, docs/FXFOCUS.md) in a patched v1.61 image.

  python3 tests/emu_fxfocus.py work/patched_fxfocus/appA.bin [--payload patches/fxfocus/payload.json]

Checks the hook sites in the image, then runs each site through the firmware's own code around
it (the control event handler 0x60013892, the sequencer loop's tick call 0x600090D0, the step
number call 0x60026374 in FUN_600262F2, the run flag call 0x600268C4 in FUN_60026894), with
stubs for the far functions: the button state, the global control table, the clock tick, the
engine thunk, the 22 send set functions, the row getter and senders, and the kit slot context.
"""
import json, os, struct, sys
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE
from unicorn.arm_const import *

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from tr8patch import thumb_bl

PAYLOAD = sys.argv[sys.argv.index("--payload") + 1] if "--payload" in sys.argv else "patches/fxfocus/payload.json"
S = json.load(open(os.path.join(ROOT, PAYLOAD)))["symbols"]
with open(sys.argv[1], "rb") as f:
    app = f.read()

uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
uc.mem_map(0x60000000, 0x00400000)
uc.mem_write(0x60000000, app)
uc.mem_map(0x70000000, 0x10000)
RET = 0x7000F000
uc.mem_write(RET, b"\xfe\xe7")
r8 = lambda a: uc.mem_read(a, 1)[0]
r16 = lambda a: struct.unpack("<H", uc.mem_read(a, 2))[0]
w8 = lambda a, v: uc.mem_write(a, bytes([v & 0xFF]))
w16 = lambda a, v: uc.mem_write(a, struct.pack("<H", v & 0xFFFF))
w32 = lambda a, v: uc.mem_write(a, struct.pack("<I", v & 0xFFFFFFFF))

RUNNING = 0x6007E102                               # TR8_SEQ_RUNNING
PLAYER, PTN = 0x6014A164, 0x6012FA64
KIT_VALS, KIT_FIRST = 0x70008000, 0x8C             # the fake kit slot (area 3, slot 0)
ZEROS = 0x7000A000                                 # 2 KB of zeros: any other area
SEQ_OBJ = struct.unpack_from("<I", app, 0x6000935C - 0x60000000)[0]   # the loop's literal
BTN = [0x21, 0x22, 0x23, 0x24, 0x25, 0x27, 0x26, 0x28, 0x29, 0x2A, 0x2B]   # instrument i -> button
BD, SD, MT, RS, HC = 0, 1, 3, 5, 6
STUBS = {0x60013168: "held", 0x60013F6A: "ctrl", 0x6000989C: "tick", 0x6004BCBE: "thunk",
         0x6005263E: "row_get", 0x60026B6E: "row_rv", 0x60026B90: "row_ec", 0x6000F80E: "pctx",
         0x6001A27C: "modal", 0x60013242: "screen"}
for i in range(11):
    STUBS[0x600232BE + 10 * i] = ("send", 0, i)
    STUBS[0x60023336 + 10 * i] = ("send", 1, i)
log, held, rows, kit = [], set(), {1: 0, 2: 0}, {}
REGS = (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)
RN = REGS + (UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R7)

def hook(uc, addr, size, _):
    name = STUBS[addr]
    r = [uc.reg_read(x) for x in REGS]
    ret = 0
    if name == "held":
        ret = int(r[0] in held)
    elif name == "ctrl":
        log.append(("ctrl", r[0], r[1]))
    elif name == "tick":
        log.append(("tick", r[0]))
    elif name == "thunk":
        log.append(("thunk", *r))
    elif name == "row_get":
        assert r[0] == PTN, hex(r[0])
        ret = rows[r[1]]
    elif name in ("row_rv", "row_ec"):
        assert r[0] == PLAYER and r[1] == 0, (hex(r[0]), r[1])
        log.append((name, r[2]))
    elif name == "pctx":                          # the kit: the fake slot; another area (motion
        if (r[1], r[2]) == (3, 0):                # v2 on the same control path): zeros
            w32(r[0], KIT_VALS); w32(r[0] + 8, KIT_FIRST)
        else:
            w32(r[0], ZEROS); w32(r[0] + 8, 0)
    elif name in ("modal", "screen"):
        ret = 0
    else:
        log.append(("send", name[1], name[2], r[1]))
    uc.reg_write(UC_ARM_REG_R0, ret)
    uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR) | 1)
def bl_target(site):
    """The target of the Thumb-2 bl at `site` in the image."""
    h1, h2 = struct.unpack_from("<HH", app, site - 0x60000000)
    s_, j1, j2 = h1 >> 10 & 1, h2 >> 13 & 1, h2 >> 11 & 1
    off = (s_ << 24 | (1 - (j1 ^ s_)) << 23 | (1 - (j2 ^ s_)) << 22 | (h1 & 0x3FF) << 12 | (h2 & 0x7FF) << 1)
    return site + 4 + (off - (1 << 25) if s_ else off)
# The screen call of the control handler: the stock FUN_60013242, or motion v2's hook in a
# combined image; either way it declines the move here.
STUBS[bl_target(0x600138C8)] = "screen"
for a in STUBS:
    uc.hook_add(UC_HOOK_CODE, hook, begin=a, end=a)

def run(start, stop, regs):
    """Run the firmware from `start` to `stop` with the given registers (r0-r7)."""
    for n, v in regs.items():
        uc.reg_write(RN[n], v & 0xFFFFFFFF)
    uc.reg_write(UC_ARM_REG_SP, 0x7000E000)
    uc.emu_start(start | 1, stop, count=200000)
    assert uc.reg_read(UC_ARM_REG_PC) == stop, f"0x{start:08x} did not reach 0x{stop:08x}"
    assert uc.reg_read(UC_ARM_REG_SP) == 0x7000E000, f"0x{start:08x}: stack not balanced"

def call(fn, *args):
    for reg, v in zip(REGS, args):
        uc.reg_write(reg, v & 0xFFFFFFFF)
    uc.reg_write(UC_ARM_REG_SP, 0x7000E000)
    uc.reg_write(UC_ARM_REG_LR, RET | 1)
    uc.emu_start(fn | 1, RET, count=200000)
    assert uc.reg_read(UC_ARM_REG_PC) == RET, f"0x{fn:08x} did not return"
    assert uc.reg_read(UC_ARM_REG_SP) == 0x7000E000, f"0x{fn:08x}: stack not balanced"
    return uc.reg_read(UC_ARM_REG_R0)

fails = 0
def expect(name, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name}" + ("" if ok else f"  got {got!r}, want {want!r}"))

# ------------------------------------------------------------------------------- the paths
EV = 0x70009000
def knob(cid, value=100):
    """A control move through the stock event handler 0x60013892 (screen declines it)."""
    w16(EV, 10); w16(EV + 2, cid); w16(EV + 4, value)
    log.clear()
    uc.reg_write(UC_ARM_REG_LR, RET | 1)
    run(0x60013892, RET, {0: EV})
    return list(log)

def tick():
    """The sequencer loop's clock call at 0x600090D0 (r0 = the sequencer object)."""
    log.clear()
    run(0x600090CE, 0x600090D4, {})
    return list(log)

def step(n, regs=(0x20000A2C, 0x11, 0x60061714, 0x3F800000)):
    """The step number call at 0x60026374 in FUN_600262F2 (r7 = step)."""
    log.clear()
    run(0x60026374, 0x60026378, {0: regs[0], 1: regs[1], 2: regs[2], 3: regs[3], 7: n})
    return list(log)

def runflag(run_):
    """The run flag call at 0x600268C4 in FUN_60026894 (r5 = run)."""
    log.clear()
    run(0x600268C4, 0x600268C8, {0: 0x20000A2C, 1: 0x22, 2: 0x60061744, 3: 0x3F800000, 5: run_})
    return list(log)

live = lambda fx: r16(S["fxf_live"] + 2 * fx)
arm = lambda fx, i: r8(S["fxf_arm"] + 11 * fx + i)
def sends(lg, fx):
    return [v for e in lg if e[0] == "send" and e[1] == fx for v in [e[2:]]]
def set_kit(values_gr, values_se):
    for i in range(11):
        w32(KIT_VALS + 4 * (0xAD + i - KIT_FIRST), values_gr[i])
        w32(KIT_VALS + 4 * (0xB8 + i - KIT_FIRST), values_se[i])
def reset():
    held.clear(); w8(RUNNING, 1); tick()
    for fx in (0, 1):
        w16(S["fxf_live"] + 2 * fx, 0)

# ------------------------------------------------------------------------------- hook sites
o = lambda a: a - 0x60000000
expect("b.w at 0x600138D8 -> fxf_ctl", app[o(0x600138D8):o(0x600138D8) + 4],
       thumb_bl(0x600138D8, S["fxf_ctl"] & ~1, link=False))
for site, sym in ((0x600090D0, "fxf_tick"), (0x60026374, "fxf_step_entry"), (0x600268C4, "fxf_run_entry")):
    expect(f"bl at 0x{site:08X} -> {sym}", app[o(site):o(site) + 4], thumb_bl(site, S[sym] & ~1))

ALL1 = [1] * 11
set_kit(ALL1, [0] + [1] * 10)                      # BD's delay send off in the kit
rows[1], rows[2] = 0x0101, 0x0011                  # RV row: steps 0, 8; EC row: steps 0, 4 (index)

# ------------------------------------------------------------------------------- the knob
reset()
w8(RUNNING, 0); held.add(BTN[SD])
lg = knob(7)
expect("stopped: a knob move arms nothing, the stock table gets it", (arm(1, SD), lg), (0, [("ctrl", 7, 100)]))
w8(RUNNING, 1); held.clear()
lg = knob(7, 200)
expect("playing, no button: nothing armed, the stock table gets (id, value)", (sum(arm(1, i) for i in range(11)), lg),
       (0, [("ctrl", 7, 200)]))
held.add(BTN[SD])
a0 = arm(1, SD); lg = knob(7)
expect("SD held + DELAY LEVEL (id 7): SD armed for the delay only", (arm(1, SD) - a0, arm(0, SD), lg),
       (1, 0, [("ctrl", 7, 100)]))
for cid, fx in ((5, 1), (6, 1), (2, 0), (3, 0), (4, 0)):
    a0 = arm(fx, SD); knob(cid)
    expect(f"control {cid} arms effect {fx}", arm(fx, SD) - a0, 1)
a = [arm(f, i) for f in (0, 1) for i in range(11)]; knob(8); knob(1); knob(47)
expect("BD tune, accent, EXT level arm nothing", [arm(f, i) for f in (0, 1) for i in range(11)], a)
held.clear(); held.add(0x26)                    # the HC button
a0 = arm(1, HC); a1 = arm(1, RS); knob(7)
expect("the HC button (0x26) arms HC (kit index 6), not RS", (arm(1, HC) - a0, arm(1, RS) - a1), (1, 0))

# ------------------------------------------------------------------------------- the tick
reset()
held.add(BTN[SD])
lg = tick()
expect("a held button without a knob move: no focus", (live(0), live(1)), (0, 0))
expect("the tick hands the sequencer object on to FUN_6000989C", lg, [("tick", SEQ_OBJ)])
knob(7)
lg = tick()
expect("SD held + DELAY moved: SD in the delay focus at the next tick", (live(0), live(1)), (0, 1 << SD))
expect("no engine write at the tick while the focus starts", [e[0] for e in lg], ["tick"])
knob(3); tick()
expect("then REVERB moved: SD joins the reverb focus too", (live(0), live(1)), (1 << SD, 1 << SD))
held.add(BTN[MT]); knob(7); tick()
expect("MT held too + DELAY: SD and MT in the delay, SD alone in the reverb",
       (live(0), live(1)), (1 << SD, 1 << SD | 1 << MT))
held.discard(BTN[MT]); lg = tick()
expect("MT released: MT leaves, no restore while SD stays", (live(1), sends(lg, 1)), (1 << SD, []))
held.clear(); lg = tick()
expect("SD released: no focus", (live(0), live(1)), (0, 0))
expect("release: the kit's reverb and delay sends back", (sends(lg, 0), sends(lg, 1)),
       ([(i, 1) for i in range(11)], [(0, 0)] + [(i, 1) for i in range(1, 11)]))
expect("release: the pattern's rows back", [e for e in lg if e[0].startswith("row")],
       [("row_rv", 0x0101), ("row_ec", 0x0011)])
expect("release: the restore comes before the clock tick", lg[-1][0], "tick")
held.add(BTN[SD]); tick()
expect("pressed again without a knob move: no focus", (live(0), live(1)), (0, 0))

# ------------------------------------------------------------------------------- the steps
reset()
held.add(BTN[SD]); knob(7); tick()
regs = (0x20000A2C, 0x11, 0x60061714, 0x40400000)
lg = step(4, regs)
expect("step 4 (on the EC row): SD 1, BD 0 (kit), the others their kit send (1)",
       sends(lg, 1), [(0, 0), (1, 1)] + [(i, 1) for i in range(2, 11)])
expect("step 4: the EC row as every step, no reverb write", ([e for e in lg if e[0].startswith("row")], sends(lg, 0)),
       ([("row_ec", 0xFFFF)], []))
expect("step 4: the thunk last, with the stock r0-r3", lg[-1], ("thunk",) + regs)
lg = step(2, regs)
expect("step 2 (not on the EC row): SD alone", sends(lg, 1), [(i, int(i == SD)) for i in range(11)])
knob(3); tick()
lg = step(8)
expect("step 8 with the reverb focus too (on the RV row, not the EC row): all reverb sends 1, delay SD alone",
       (sends(lg, 0), sends(lg, 1)), ([(i, 1) for i in range(11)], [(i, int(i == SD)) for i in range(11)]))
lg = step(40)
expect("a step out of range: only the thunk", [e[0] for e in lg], ["thunk"])
held.clear(); tick(); lg = step(4)
expect("no focus: the step writes nothing but the thunk", [e[0] for e in lg], ["thunk"])

# ------------------------------------------------------------------------------- stop and start
reset()
held.add(BTN[SD]); knob(7); tick()
lg = runflag(0)
expect("stop with a delay focus: the kit's delay sends and the EC row back, then the thunk",
       (sends(lg, 1), [e for e in lg if e[0].startswith("row")], sends(lg, 0), lg[-1]),
       ([(0, 0)] + [(i, 1) for i in range(1, 11)], [("row_ec", 0x0011)], [],
        ("thunk", 0x20000A2C, 0x22, 0x60061744, 0x3F800000)))
expect("stop: the focus state is not written (the tick owns it)", live(1), 1 << SD)
lg = runflag(1)
expect("start: only the thunk", [e[0] for e in lg], ["thunk"])
held.clear(); tick()
lg = runflag(0)
expect("stop without a focus: only the thunk", [e[0] for e in lg], ["thunk"])

print(f"{'ALL PASS' if not fails else f'{fails} FAILED'}")
sys.exit(1 if fails else 0)
