#!/usr/bin/env python3
"""Emulate motion v2 (patches/motion2, docs/MOTION2.md) in a patched v1.61 image.

  python3 tests/emu_motion2.py work/patched_motion2/appA.bin [--payload patches/motion2/payload.json]

Runs the payload's hooks with stubs for the firmware functions they call (the control event's
screen, the button state, the Setup and System getters, the stock TR-REC press and release
handlers, the per-step function, the ADC change post, the edit side, the display). The flash
store runs on the firmware's own flash driver and the serial flash model (tests/periph.py), with
power cuts at each flash operation.
"""
import json, os, struct, sys
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE
from unicorn.arm_const import *

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAYLOAD = sys.argv[sys.argv.index("--payload") + 1] if "--payload" in sys.argv else "patches/motion2/payload.json"
pay = json.load(open(os.path.join(ROOT, PAYLOAD)))
S = pay["symbols"]
with open(sys.argv[1], "rb") as f:
    app = f.read()

uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
uc.mem_map(0x60000000, 0x00400000)
uc.mem_write(0x60000000, app)
uc.mem_map(0x70000000, 0x10000)
RET = 0x7000F000
uc.mem_write(RET, b"\xfe\xe7")
r32 = lambda a: struct.unpack("<I", uc.mem_read(a, 4))[0]
w32 = lambda a, v: uc.mem_write(a, struct.pack("<I", v & 0xFFFFFFFF))
w8 = lambda a, v: uc.mem_write(a, bytes([v]))

SETUP_DB, SETUP = 0x60149F38, 0x60143DBC        # Setup[n] = word n of area 1 slot 0
RUNNING, COUNTER, VARIATION = 0x6007E102, 0x6007E118, 0x6012FA74
TR_REC, CLEAR, LAST_STEP, BD_BTN = 0x11, 0x1C, 0x1A, 0x21
log, held, SYSTEM, side, queue = [], set(), {}, [0], []
STUBS = {0x60013242: "screen", 0x60013168: "held", 0x6001B12E: "setup_get", 0x6001B432: "system_get",
         0x60000CC0: "post", 0x6000978E: "orig_step", 0x6004C2D0: "press", 0x6004C21C: "release",
         0x60008C98: "poll", 0x60018D7A: "side", 0x60015980: "text",
         0x6000F9E0: "pw_init", 0x6000FA2C: "pw_write", 0x6000FA20: "pw_commit"}
# control id -> area 1 id of its sound parameter (FINDINGS section 10); 0, 45, 46 have none
PRM = dict(zip([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17] + list(range(18, 45)) + [47, 48],
               [0x86, 0x81, 0x82, 0x80, 0x83, 0x84, 0x85, 0x45, 0x46, 0x48, 0x47, 0x49, 0x4C, 0x4D, 0x4F,
                0x4E, 0x50, 0x53, 0x54, 0x55, 0x58, 0x59, 0x5A, 0x5D, 0x5E, 0x5F, 0x62, 0x63, 0x64, 0x67,
                0x68, 0x69, 0x6C, 0x6D, 0x6E, 0x71, 0x72, 0x73, 0x76, 0x77, 0x78, 0x7B, 0x7C, 0x7D,
                0x88, 0x87]))
CTRL_OF = {v: k for k, v in PRM.items()}
pw = {}

def hook(uc, addr, size, _):
    name = STUBS[addr]
    r0, r1, r2 = (uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
    ret = 0
    if name == "screen":
        ev = struct.unpack("<3h", uc.mem_read(r1, 6))
        log.append(("screen", ev[1], ev[2]))
        if 0 <= ev[1] < 49:                       # the knob path sets the value in use
            uc.mem_write(0x6014894C + 8 * ev[1], struct.pack("<h", ev[2]))
    elif name == "held":
        ret = int(r0 in held)
    elif name == "setup_get":
        assert r0 == SETUP_DB, hex(r0)
        ret = r32(SETUP + 4 * r1)
    elif name == "system_get":
        ret = SYSTEM.get(r1, 0)
    elif name == "post":
        log.append(("post", r0, r1))
        queue.append((r0, r1))
    elif name == "press":
        log.append(("toggle", r1))               # the stock handler: toggles the step
        ret = 1
    elif name == "release":
        log.append(("stock_release", r1))
    elif name == "pw_init":
        pw["ctx"], pw["area"], pw["open"] = r0, r1, True
        assert (r1, r2) == (1, 0), "area 1 slot 0"
    elif name == "pw_write":
        assert pw.get("open") and r0 == pw["ctx"], "a write needs its context"
        log.append(("post", CTRL_OF[r1], r2))     # a direct write: logged as the value it plays
        log.append(("write",))
    elif name == "pw_commit":
        assert r0 == pw["ctx"]
        pw["open"] = False
        log.append(("commit",))
    elif name == "orig_step":
        log.append(("orig_step",))
    elif name == "poll":
        ret = 0x5A
    elif name == "side":
        ret = side[0]
    elif name == "text":
        log.append(("text", bytes(uc.mem_read(r1, 4)).decode()))
    uc.reg_write(UC_ARM_REG_R0, ret)
    uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR) | 1)
for a in STUBS:
    uc.hook_add(UC_HOOK_CODE, hook, begin=a, end=a)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from periph import RomApi, SerialFlash, PowerCut
rom = RomApi(uc)
flash = SerialFlash(uc, rom)
flash.protect_all()
FL = flash.mem
LOG, NBLK, SPB, SLOT = 0x3AE000, 12, 2, 2048
AREA = NBLK * 0x1000
NCTRL, NSLOT, RECW = 49, 32, 445
BUSY = 0x6027F558
w8(BUSY, 0)

def call(fn, *args):
    for reg, v in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args):
        uc.reg_write(reg, v & 0xFFFFFFFF)
    uc.reg_write(UC_ARM_REG_SP, 0x7000E000)
    uc.reg_write(UC_ARM_REG_LR, RET | 1)
    uc.emu_start(fn | 1, RET, count=40000000)
    assert uc.reg_read(UC_ARM_REG_PC) == RET, f"0x{fn:08x} did not return"
    assert uc.reg_read(UC_ARM_REG_SP) == 0x7000E000, f"0x{fn:08x}: stack not balanced"
    return uc.reg_read(UC_ARM_REG_R0)

fails = 0
def expect(name, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name}: {got}" + ("" if ok else f"  (want {want})"))

def state(mode=0, pat=0, running=0, step=0, var=0):
    w32(SETUP, mode)
    w32(SETUP + 8, pat)
    w8(RUNNING, running)
    w32(COUNTER, step)
    w32(VARIATION, var)

EV = 0x70001000
def knob(i, v):
    log.clear()
    uc.mem_write(EV, struct.pack("<3h", 10, i, v))
    call(S["m2_knob"], 0x1234, EV)
    return [e for e in log]
def deliver():
    """The panel task applies the posted events: they come back through the control event,
    so through m2_knob (the echo)."""
    while queue:
        i, v = queue.pop(0)
        uc.mem_write(EV, struct.pack("<3h", 10, i, v))
        n = len(log)
        call(S["m2_knob"], 0x1234, EV)
        del log[n:]
def press(n):
    log.clear()
    held.add(n)
    r = call(S["m2_press"], 0x4444, n)
    return r, list(log)
def release(n):
    log.clear()
    held.discard(n)
    call(S["m2_release"], 0x4444, n)
    return list(log)
def tick(n=1):
    out = []
    for _ in range(n):
        log.clear()
        r = call(S["m2_tick"])
        assert r == 0x5A, "the tick hands on the firmware's value"
        out += log
        deliver()
    return out
def step(s, var=0, pat=None):
    """One step of the sequencer (first call for that step)."""
    if pat is not None:
        w32(SETUP + 8, pat)
    w8(RUNNING, 1)
    w32(COUNTER, s)
    w32(VARIATION, var)
    log.clear()
    call(S["m2_step"], 0x5678, 7)
    k = [e[0] for e in log]
    assert k.count("orig_step") == 1 and all(i < k.index("orig_step") for i, x in enumerate(k)
                                             if x in ("write", "commit")), f"writes before the notes: {k}"
    assert k.count("write") == k.count("commit"), k
    out = [e for e in log if e[0] == "post"]
    deliver()
    return out
def play_pass(var=0, pat=None):
    """Steps 0..15 once; returns {step: [(id, value)...]} of what was posted."""
    out = {}
    for s in range(16):
        p = step(s, var, pat)
        if p:
            out[s] = [(e[1], e[2]) for e in p]
    return out

CTRL_VALUE = 0x6014894C                         # + id * 8, s16: the value in use
def ctrl(i, v=None):
    if v is not None:
        uc.mem_write(CTRL_VALUE + 8 * i, struct.pack("<h", v))
    return struct.unpack("<h", uc.mem_read(CTRL_VALUE + 8 * i, 2))[0]
BSS = [r for r in pay["regions"] if r["section"] == ".motion2_data"]
def boot():
    """Power cycle: the payload's data and bss come back as in the image, then the first tick
    reads the flash."""
    flash.power_cycle()
    queue.clear()
    for i in range(NCTRL):
        ctrl(i, 64)                             # the kit's values, as the boot loads them
    for r in BSS:
        uc.mem_write(r["addr"], bytes.fromhex(r["data"]))
    held.clear()
    state()
    tick()

def records():
    out = []
    for i in range(NBLK * SPB):
        w = struct.unpack(f"<{RECW}I", FL[LOG + i * SLOT:LOG + i * SLOT + RECW * 4])
        if w[0] == 0x324E544D:
            out.append((w[1], w[2], w[4:4 + NCTRL], bytes(FL[LOG + i * SLOT + (4 + NCTRL) * 4:LOG + i * SLOT + RECW * 4])))
    return out
def newest(k):
    r = [x for x in records() if x[1] == k]
    return max(r) if r else None
def writes():
    return sum(op in (0x02, 0x20) for op, *_ in flash.ops)

BD_TUNE, SD_LEVEL, SHUFFLE = 8, 17, 45
boot()

# reported on the unit (build 43, test 5): a lock set while playing moved the global value
state(mode=0, running=1, step=3)
press(9); knob(BD_TUNE, 120); release(9)
lg = [e for e in tick(2) if e[0] == "post"]
expect("bug 43/5: lock while playing, released: the control goes back to its value", lg, [("post", BD_TUNE, 64)])
for _ in range(3):
    step(0)                                     # the 2-step hold ends
expect("bug 43/5: the lock plays at its step, the next step without one gets the value back",
       {s: v for s, v in play_pass().items() if s in (9, 10)}, {9: [(BD_TUNE, 120)], 10: [(BD_TUNE, 64)]})
state(mode=0)
lg = [e for e in tick() if e[0] == "post"]
expect("  stopped: nothing to put back (step 15 has no lock)", lg, [])
FL[LOG:LOG + AREA] = b"\xff" * AREA            # start again from an empty log
boot()
expect("boot: nothing in flash, nothing posted", (records(), [e for e in log if e[0] != "text"]), ([], []))

# ---------------------------------------------------------------- the gesture
state(mode=0)
r, lg = press(4)
expect("TR-REC, step pad 5 pressed: taken, the toggle waits", (r, lg), (1, []))
expect("  released at once: the stock toggle, then the stock release", release(4),
       [("toggle", 4), ("stock_release", 4)])
press(4); tick(5)
expect("released after 5 ticks (250 ms): still a short press", release(4), [("toggle", 4), ("stock_release", 4)])
press(4); tick(6)
expect("held 6 ticks (300 ms): a long press, no toggle", release(4), [("stock_release", 4)])
press(6)
expect("a control moved while pad 7 is held: the sound changes", knob(BD_TUNE, 90), [("screen", BD_TUNE, 90)])
expect("  released: no toggle (a lock)", release(6), [("stock_release", 6)])
expect("the lock plays at step 7 only, then BD TUNE gets its value back, in pattern 1", play_pass(),
       {6: [(BD_TUNE, 90)], 7: [(BD_TUNE, 64)]})
held.add(TR_REC)
r, lg = press(2)
expect("TR-REC held + pad: the stock handler at once (weak step)", (r, lg), (1, [("toggle", 2)]))
held.discard(TR_REC); release(2)
held.add(BD_TUNE and BD_BTN)
r, lg = press(3)
expect("instrument held + pad: the stock handler at once", lg, [("toggle", 3)])
held.discard(BD_BTN); release(3)
state(mode=2)
r, lg = press(5)
expect("not TR-REC (INST PLAY): the stock handler at once", lg, [("toggle", 5)])
release(5)
state(mode=0)
expect("a control moved with no pad held, stopped: nothing stored", (knob(SD_LEVEL, 50), play_pass()),
       ([("screen", SD_LEVEL, 50)], {6: [(BD_TUNE, 90)], 7: [(BD_TUNE, 64)]}))

# two pads held, variation B
state(mode=0)
side[0] = 1
press(0); press(8)
knob(SD_LEVEL, 200)
release(0); release(8)
side[0] = 0
expect("two pads held in B: both steps of B, then SD LEVEL's own value (50)", play_pass(var=1),
       {0: [(SD_LEVEL, 200)], 1: [(SD_LEVEL, 50)], 8: [(SD_LEVEL, 200)], 9: [(SD_LEVEL, 50)]})
expect("  A unchanged", play_pass(var=0), {6: [(BD_TUNE, 90)], 7: [(BD_TUNE, 64)]})
state(mode=0, running=1, step=6)
log.clear()
call(S["m2_step"], 0x5678, 7)
expect("bug 44/5: the value is written to its sound parameter before the step plays its notes",
       [e[0] for e in log], ["post", "write", "commit", "orig_step"])
deliver()

# VOLUME has no sound parameter: its values are still posted, and their echo is not a hand move
state(mode=0)
press(2); knob(0, 30); release(2)
tick()
A1 = {2: [(0, 30)], 3: [(0, 64)], 6: [(BD_TUNE, 90)], 7: [(BD_TUNE, 64)]}
expect("VOLUME lock: posted at its step, its own value posted at the next", play_pass(), A1)
expect("  the echoes did not change its own value: the next pass is the same", play_pass(), A1)
state(mode=0)
held.add(CLEAR); knob(0, 64); held.discard(CLEAR)

# pattern change, then while held a mode change drops the pad
state(mode=0, pat=3)
expect("pattern 4: none of pattern 1's motion", play_pass(pat=3), {})
press(10)
state(mode=1, pat=3)
tick()
state(mode=0, pat=3)
expect("left TR-REC with a pad held: the release toggles nothing", release(10), [("stock_release", 10)])

# live recording (motion v1 rules)
state(mode=0, pat=3)
held.add(TR_REC)
w8(RUNNING, 1); w32(COUNTER, 12); w32(VARIATION, 0)
knob(SHUFFLE, 33)
held.discard(TR_REC)
expect("TR-REC held + running: recorded at the step that plays (step 13)", (step(13), step(14)), ([], []))
expect("  played back after the 2-step hold, then SHUFFLE's own value", play_pass(pat=3),
       {12: [(SHUFFLE, 33)], 13: [(SHUFFLE, 64)]})

# CLEAR erases a lane of the pattern in use
held.add(CLEAR)
knob(SHUFFLE, 0)
held.discard(CLEAR)
expect("CLEAR + control: the lane is erased in pattern 4", play_pass(pat=3), {})
expect("  pattern 1 keeps its motion", play_pass(pat=0), {6: [(BD_TUNE, 90)], 7: [(BD_TUNE, 64)]})

# ---------------------------------------------------------------- storage
state(mode=0, pat=0)
n0 = writes()
tick(39)
expect("no write before 2 s without a change", writes() - n0, 0)
tick(3)
r0 = newest(0)
expect("then pattern 1 is written: the lock and the B steps", r0 and (r0[2][BD_TUNE], r0[2][SD_LEVEL]),
       (1 << 6, (1 << 16) | (1 << 24)))
tick(3)
expect("  and pattern 4 (its erased lane)", newest(3) and newest(3)[2][SHUFFLE], 0)
boot()
expect("power cycle: pattern 1's motion comes back from flash", (play_pass(pat=0), play_pass(var=1, pat=0)),
       ({6: [(BD_TUNE, 90)], 7: [(BD_TUNE, 64)]},
        {0: [(SD_LEVEL, 200)], 1: [(SD_LEVEL, 64)], 8: [(SD_LEVEL, 200)], 9: [(SD_LEVEL, 64)]}))

SYSTEM[0x27] = 1                                # Pattern Lock
n0 = writes()
state(mode=0, pat=0)
press(1); knob(BD_TUNE, 7); release(1)
tick(45)
expect("Pattern Lock: nothing written", writes() - n0, 0)
SYSTEM[0x27] = 0
tick(3)
expect("  written once unlocked", newest(0)[2][BD_TUNE] >> 1 & 1, 1)

# a power cut at each flash operation of a run of saves that crosses reclaims
def save_run(count, first=0):
    for k in range(count):
        p = (first + k) % 3
        state(mode=0, pat=p)
        press(15); knob(SHUFFLE, 100 + k); release(15)
        tick(42)
base = bytes(FL[LOG:LOG + AREA])
COUNT = 30
def run(cut):
    FL[LOG:LOG + AREA] = base
    boot()
    flash.cut_at = cut
    try:
        save_run(COUNT)
    except PowerCut:
        flash.cut_at = None
        boot()
        return [play_pass(pat=p).get(15) for p in range(3)]
    flash.cut_at = None
    return None
n0 = len(flash.ops)
run(None)
done = [op for op, *_ in flash.ops[n0:] if op in (2, 0x20)]
expect("the run holds programs and erases", (len(done) > COUNT, done.count(0x20) >= 1), (True, True))
ok = {None} | {((SHUFFLE, 100 + k),) for k in range(COUNT)}
bad = []
for cut in range(len(done)):
    got = run(cut)
    if got is None or any((tuple(x) if x else None) not in ok for x in got):
        bad.append(cut)
expect(f"power cut at each of the {len(done)} flash operations: each pattern keeps a whole record", bad, [])
expect("one block stays erased", any(all(b == 0xFF for b in FL[LOG + n * 0x1000:LOG + (n + 1) * 0x1000])
                                     for n in range(NBLK)), True)

flash.drop = lambda op, a, n: op == 0x02
state(mode=0, pat=5)
press(3); knob(BD_TUNE, 1); release(3)
lg = tick(42)
flash.drop = None
expect("a write the chip drops: FAIL on the display", ("text", "FAIL") in lg, True)
expect("  the motion stays in RAM", play_pass(pat=5), {3: [(BD_TUNE, 1)], 4: [(BD_TUNE, 64)]})
state(mode=0, pat=5)
press(4); knob(BD_TUNE, 2); release(4)
tick(42)
expect("  written at the next change", newest(5) and newest(5)[2][BD_TUNE], (1 << 3) | (1 << 4))

expect("flash written inside the log only",
       sorted({hex(a) for op, a, *_ in flash.ops if op in (2, 0x20) and not LOG <= a < LOG + AREA}), [])
print("FAILED" if fails else "ALL PASS")
sys.exit(1 if fails else 0)
