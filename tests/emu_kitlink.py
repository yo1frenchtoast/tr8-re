#!/usr/bin/env python3
"""Emulate the pattern-memory payload inside the patched v1.61 application (needs: unicorn).

  python3 tests/emu_kitlink.py work/patched_kitlink/appA.bin [--payload patches/kitlink/payload_cond.json]

The KIT press runs through the firmware's own global button handler FUN_6001961E (button 0x15),
so the hook at 0x600196FE and its return paths are the real ones. The screen tick hook is called
as the firmware calls it (Setup database, index 0x15). The kit and effect loads are the
firmware's own FUN_6001AA9C and FUN_6001BE22 (the slot copy FUN_6000F3EC on the real bank
tables). Stubs: the Setup getter and setter (Setup[n] = area 1 slot 0 word n), the System getter
and setter, the Ptn2 setter, the button-held bitmap, the display, the screen request, the
observer notification and the sound-engine update after a load, and the two commits (which copy
slot 0 into slot kit + 1 and log the flash request the firmware would make).

The controls: a recall posts through the ADC change callback 0x60000CC0 (stubbed: the event is
queued), and each queued or physical event runs through the firmware's own control handler
0x60013892, so the catch hook at 0x600138A0 and the value table are the real ones. Stubs there:
the modal check, the screen and the global control table. The physical positions are written
into the ADC driver's arrays, found through the firmware's control table. The snapshots go to
the flash model of tests/periph.py through the firmware's own drivers.
"""
import struct, sys, json, os
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE
from unicorn.arm_const import *

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAYLOAD = sys.argv[sys.argv.index("--payload") + 1] if "--payload" in sys.argv else "patches/kitlink/payload.json"
pay = json.load(open(os.path.join(ROOT, PAYLOAD)))
S = pay["symbols"]
app = open(sys.argv[1], "rb").read()

uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
uc.mem_map(0x60000000, 0x00400000)
uc.mem_write(0x60000000, app)
uc.mem_map(0x70000000, 0x10000)
RET = 0x7000F000
uc.mem_write(RET, b"\xfe\xe7")

SETUP_DB, SYSTEM_DB, KIT_DB, EFX_DB = 0x60149F38, 0x6007ED20, 0x6007ED14, 0x6007ED28
SETUP = 0x60143DBC                             # area 1 slot 0: Setup[n] = word n
KIT, KN = 0x60144004, 0x37                     # area 3
EFX, EN = 0x60143F38, 3                        # area 2
PTN2, PN = 0x60146930, 0x28                    # area 6
PANEL = 0x60149B8C
PTN_SELECT, KIT_BTN = 0x12, 0x15
r32 = lambda a: struct.unpack("<I", uc.mem_read(a, 4))[0]
w32 = lambda a, v: uc.mem_write(a, struct.pack("<I", v & 0xFFFFFFFF))

def slot(base, n, s):
    return list(struct.unpack(f"<{n}I", uc.mem_read(base + 4 * n * s, 4 * n)))
def set_slot(base, n, s, vals):
    uc.mem_write(base + 4 * n * s, struct.pack(f"<{n}I", *vals))
def setup(i, v=None):
    if v is not None:
        w32(SETUP + 4 * i, v)
    return struct.unpack("<i", uc.mem_read(SETUP + 4 * i, 4))[0]

log, held, SYSTEM, posted = [], set(), {}, []
STUBS = {0x60000CC0: "post", 0x6001A27C: "modal", 0x60013242: "screen_ev", 0x60013F6A: "apply",
         0x60013168: "held", 0x6001B12E: "setup_get", 0x600186FA: "set", 0x6001B432: "system_get",
         0x6001D432: "ptn2_set", 0x60015980: "text", 0x60013972: "screen",
         0x6001AA3C: "kit_commit", 0x6001BDD0: "efx_commit",
         0x6001774E: "led", 0x60050F70: "f", 0x60010148: "notify", 0x6000F0F0: "f", 0x60051098: "f", 0x6001AE5C: "engine"}

def hook(uc, addr, size, _):
    name = STUBS[addr]
    r0, r1, r2 = (uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
    ret = 0
    if name == "post":
        posted.append((r0, r1))
        log.append(("post", r0, r1))
    elif name == "apply":
        log.append(("apply", r0, r1))
    elif name == "led":
        log.append(("led", r0, r1))
    elif name == "held":
        ret = int(r0 in held)
    elif name == "setup_get":
        assert r0 == SETUP_DB, hex(r0)
        ret = r32(SETUP + 4 * r1)
    elif name == "system_get":
        ret = SYSTEM.get(r1, 0)
    elif name == "set":
        r3 = uc.reg_read(UC_ARM_REG_R3)
        log.append(("set", "setup" if r0 == SETUP_DB else "system" if r0 == SYSTEM_DB else hex(r0), r1, r2, r3))
        if r0 == SETUP_DB:
            w32(SETUP + 4 * r1, r2)
        elif r0 == SYSTEM_DB:
            SYSTEM[r1] = r2
    elif name == "ptn2_set":
        log.append(("ptn2", r1, r2))
        w32(PTN2 + 4 * r1, r2)
    elif name == "text":
        log.append(("text", bytes(uc.mem_read(r1, 4)).decode()))
    elif name == "screen":
        log.append(("screen", r0))
    elif name in ("kit_commit", "efx_commit"):
        base, n = (KIT, KN) if name == "kit_commit" else (EFX, EN)
        assert r0 == (KIT_DB if name == "kit_commit" else EFX_DB)
        set_slot(base, n, r1 + 1, slot(base, n, 0))
        log.append((name, r1))
    elif name in ("notify", "engine"):
        log.append((name,))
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
LOG, NBLK, SPB, SLOT, RECW = 0x3BA000, 8, 16, 256, 16
AREA = NBLK * 0x1000
BUSY = 0x6027F558
uc.mem_write(BUSY, b"\x00")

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

def tick():
    log.clear()
    w32(SETUP + 4 * 0x15, 0x5A)                # the value the tick's own call reads (playing)
    r = call(S["kitlink_tick"], SETUP_DB, 0x15, 0)
    expect("  the tick returns the firmware's value", r, 0x5A)
    out = [e for e in log if e[0] not in ("notify", "engine")]
    if posted:                                 # the panel task then applies the posted events
        deliver()
    return out

def kit_press(*buttons):
    """KIT pressed with `buttons` held, through the firmware's global button handler."""
    log.clear()
    held.clear()
    held.update(buttons + (KIT_BTN,))
    w32(0x6007ECE8 + 0xC, 0)                   # FUN_6001961E returns at once while this is set
    r = call(0x6001961E, 0x70002000, KIT_BTN)
    return r, [e for e in log if e[0] not in ("notify", "engine")]

def kit_values(k):                             # kit k: recognisable values
    return [(k << 8) | i for i in range(KN)]

# ---------------------------------------------------------------- hook sites
def bl_target(a):
    h1, h2 = struct.unpack("<HH", app[a - 0x60000000:a - 0x60000000 + 4])
    s = (h1 >> 10) & 1
    j1, j2 = (h2 >> 13) & 1, (h2 >> 11) & 1
    i1, i2 = ~(j1 ^ s) & 1, ~(j2 ^ s) & 1
    off = (s << 24) | (i1 << 23) | (i2 << 22) | ((h1 & 0x3FF) << 12) | ((h2 & 0x7FF) << 1)
    off -= (1 << 25) if s else 0
    return a + 4 + off, bool(h2 & 0x4000)
expect("0x600196FE: b.w kitlink_kit (tail, no link)", bl_target(0x600196FE), (S["kitlink_kit"] & ~1, False))
expect("0x60019F56: bl kitlink_tick", bl_target(0x60019F56), (S["kitlink_tick"] & ~1, True))
expect("0x600138A0: bl kitlink_ctl", bl_target(0x600138A0), (S["kitlink_ctl"] & ~1, True))
expect("0x6004CE08: bl kitlink_pad", bl_target(0x6004CE08), (S["kitlink_pad"] & ~1, True))
expect("0x60016554: bl kitlink_led", bl_target(0x60016554), (S["kitlink_led"] & ~1, True))
expect("RTOS pool start moved", r32(0x600104A8), 0x60290988)

# ---------------------------------------------------------------- boot
# Panel numbers are 1-based, the firmware's 0-based: "kit 2" on the panel is kit index 1. Below,
# kit k and pattern p are firmware indexes; the flag holds kit + 1.
for k in range(16):
    set_slot(KIT, KN, k + 1, kit_values(k + 1))
    set_slot(EFX, EN, k + 1, [k % 8, (k + 1) % 8, (k + 2) % 8])
set_slot(KIT, KN, 0, kit_values(1))            # kit 0 in use, unchanged
set_slot(EFX, EN, 0, [0, 1, 2])
setup(1, 0)
setup(2, 0)
w32(PTN2 + 4 * PN * (3 + 1), 3 + 1)           # pattern 3 was linked to kit 3 before power off
w32(PTN2 + 4 * PN * (7 + 1), 1 + 1)           # pattern 7 to kit 1
w32(PTN2 + 4 * PN * (5 + 1), 99)              # garbage in the id: not a kit, not linked
w32(PANEL, 0)

r, lg = kit_press(PTN_SELECT)
expect("before the first tick, PTN SELECT + KIT is the stock KIT", lg[:1], [("set", "setup", 0, 4, 0)])
expect("first tick: nothing loaded or saved", tick(), [])

# ---------------------------------------------------------------- pattern changes
setup(2, 1)
expect("to pattern 1 (not linked): the kit stays", tick(), [])
expect("  kit in use unchanged", setup(1), 0)
setup(2, 3)
lg = tick()
expect("to pattern 3 (linked to kit 3 before power off): kit 3 loaded, nothing saved", lg,
       [("set", "setup", 1, 3, 0), ("set", "system", 0xE, 3, 0)])
expect("  slot 0 = kit 3", slot(KIT, KN, 0), kit_values(4))
expect("  repaint pads + text", r32(PANEL) & 0x44, 0x44)
expect("  the same pattern at the next tick: nothing", tick(), [])

set_slot(KIT, KN, 0, [0xEE] + kit_values(4)[1:])   # an edit of kit 3
setup(2, 5)
expect("to pattern 5 (id 0x127 = 99, not a kit): nothing", tick(), [])
setup(2, 7)
expect("to pattern 7 (kit 1): the edit of kit 3 is saved, kit 1 loaded", tick(),
       [("kit_commit", 3), ("set", "setup", 1, 1, 0), ("set", "system", 0xE, 1, 0)])
expect("  kit 3 memory holds the edit", slot(KIT, KN, 4)[0], 0xEE)
expect("  slot 0 = kit 1", slot(KIT, KN, 0), kit_values(2))

# ---------------------------------------------------------------- PTN SELECT + KIT: several patterns, one kit
for p in (0, 5, 8):                            # panel patterns 1, 6, 9
    setup(2, p)
    tick()
    r, lg = kit_press(PTN_SELECT)
    expect(f"PTN SELECT + KIT on pattern {p}: linked to the kit in use (1), no mode or screen change",
           (r, lg), (1, [("ptn2", 0, 2), ("text", "L  2")]))
    expect("  nothing to load: the kit is already in use", tick(), [])
w32(PANEL, 0)
held.clear()
tick()
expect("PTN SELECT released: the screen redraws its text", r32(PANEL) & 0x40, 0x40)
setup(2, 0)
expect("pattern 0 after 8, same kit: nothing", tick(), [])
setup(2, 3)
lg = tick()
expect("to pattern 3: kit 3 loaded", lg, [("set", "setup", 1, 3, 0), ("set", "system", 0xE, 3, 0)])
setup(2, 8)
expect("to pattern 8: kit 1 again", tick(), [("set", "setup", 1, 1, 0), ("set", "system", 0xE, 1, 0)])
setup(2, 5)
expect("to pattern 5 (linked now, kit 1): nothing", tick(), [])

r, lg = kit_press()
expect("KIT alone: stock (Setup[0] = 4, screen 9, returns 1)", (r, lg),
       (1, [("set", "setup", 0, 4, 0), ("screen", 9)]))

setup(1, 15)                                   # kit 16 chosen by hand on pattern 2
setup(2, 2)
tick()
r, lg = kit_press(PTN_SELECT)
expect("kit 16: the display shows L 16", lg, [("ptn2", 0, 16), ("text", "L 16")])
r, lg = kit_press(PTN_SELECT)
expect("PTN SELECT + KIT on a linked pattern: unlinked", lg, [("ptn2", 0, 0), ("text", " OFF")])
setup(2, 0)
tick()
setup(2, 2)
expect("pattern 2 no longer linked: kit 1 stays", tick(), [])

# ---------------------------------------------------------------- effects with the kit
set_slot(EFX, EN, 0, slot(EFX, EN, 1 + 1))   # the effects in use are kit 1's (in use now)
SYSTEM[0x16] = 1
setup(2, 3)
expect("System 0x16 = 1, to pattern 3: kit 3 and its effects loaded, nothing saved", tick(),
       [("set", "setup", 1, 3, 0), ("set", "system", 0xE, 3, 0)])
expect("  effects of kit 3 in use", slot(EFX, EN, 0), [3, 4, 5])
set_slot(EFX, EN, 0, [7, 7, 7])                # effect types changed on kit 3
setup(2, 5)
lg = tick()
expect("System 0x16 = 1: effects of kit 3 saved, kit 1 and its effects loaded", lg,
       [("efx_commit", 3), ("set", "setup", 1, 1, 0), ("set", "system", 0xE, 1, 0)])
expect("  effect memory 3 holds the change", slot(EFX, EN, 4), [7, 7, 7])
expect("  effects of kit 1 in use", slot(EFX, EN, 0), [1, 2, 3])
SYSTEM[0x16] = 0

# ---------------------------------------------------------------- out of range values
setup(2, 0xFFFFFFFF)
expect("Setup[2] = -1: ignored", tick(), [])
setup(1, 0xFFFFFFFF)
setup(2, 3)
lg = tick()
expect("current kit -1: nothing saved, kit 3 loaded", lg, [("set", "setup", 1, 3, 0), ("set", "system", 0xE, 3, 0)])
setup(1, 0xFFFFFFFF)
setup(2, 2)
tick()
r, lg = kit_press(PTN_SELECT)
expect("PTN SELECT + KIT with kit -1: nothing linked", lg, [("text", "----")])

# ================================================================ controls (pattern memory)
CTRL_VALUE = 0x6014894C                        # + id * 8, s16
EVENT = 0x70003000
def ctrl(i, v=None):
    if v is not None:
        uc.mem_write(CTRL_VALUE + 8 * i, struct.pack("<h", v))
    return struct.unpack("<h", uc.mem_read(CTRL_VALUE + 8 * i, 2))[0]
ADC = {0: 0x60126588, 1: 0x601269D6, 2: 0x6007DC1C}
def phys(i, v):
    t, idx = struct.unpack("<II", app[0x544D0 + 8 * i:0x544D0 + 8 * i + 8])
    uc.mem_write(ADC[t & 0xFF] + 2 * idx, struct.pack("<H", v))
def event(i, v):
    """A control event as the panel FIFO hands it over: through the firmware's own handler."""
    uc.mem_write(EVENT, struct.pack("<hhh", 10, i, v))
    log.clear()
    call(0x60013892, EVENT)
    return [e for e in log if e[0] == "apply"]
def move(i, v):
    """The user moves a control to v."""
    phys(i, v)
    return event(i, v)
def deliver():
    """The panel task applies the posted events (the recall)."""
    q = posted[:]
    posted.clear()
    for i, v in q:
        event(i, v)
    return q
def set_all(vals, volume=None):
    for i in range(1, 49):
        ctrl(i, vals[i])
        phys(i, vals[i])
    if volume is not None:
        ctrl(0, volume)
        phys(0, volume)
def posts(lg):
    return [e[1:] for e in lg if e[0] == "post"]

A = [(i * 5) & 0xFF for i in range(49)]
B = [(i * 7 + 1) & 0xFF for i in range(49)]
BD_TUNE, BD_LEVEL, SD_TUNE, SHUFFLE, VOLUME = 8, 12, 13, 45, 0

SYSTEM[0x16] = 0
setup(1, 1)
setup(2, 10)
tick()
set_all(A, volume=200)
r, lg = kit_press(PTN_SELECT)
expect("memory on pattern 10: linked to kit 2, nothing posted", lg, [("ptn2", 0, 2), ("text", "L  2")])
tick()
setup(2, 11)
tick()
r, lg = kit_press(PTN_SELECT)
expect("memory on pattern 11 (same kit)", lg, [("ptn2", 0, 2), ("text", "L  2")])
set_all(B)                                     # the knobs turned on pattern 11
tick()
setup(2, 10)
lg = tick()
want = [(i, A[i]) for i in range(1, 49) if A[i] != B[i]]
expect("back to pattern 10: each control that differs takes its value, no kit load", posts(lg), want)
expect("  the master volume is not touched", [p for p in posts(lg) if p[0] == VOLUME], [])
deliver()
expect("  the firmware stored the recalled values", [ctrl(i) for i in range(1, 49)], A[1:])
expect("  volume unchanged", ctrl(VOLUME), 200)

# catch: the physical controls are still at B
expect("BD tune at 57 (recalled 40): a move to 50 does nothing", (move(BD_TUNE, 50), ctrl(BD_TUNE)), ([], 40))
expect("  a move to 41 reaches the value: caught, applied", (move(BD_TUNE, 41), ctrl(BD_TUNE)),
       ([("apply", BD_TUNE, 41)], 41))
expect("  then it acts as usual", move(BD_TUNE, 90), [("apply", BD_TUNE, 90)])
expect("BD level fader (85, recalled 60) jumps past the value to 10: caught", move(BD_LEVEL, 10),
       [("apply", BD_LEVEL, 10)])
expect("shuffle (centre detent: 60, recalled 225): a move to 100 does nothing", move(SHUFFLE, 100), [])
expect("  a move to 230: caught", move(SHUFFLE, 230), [("apply", SHUFFLE, 230)])
expect("SD tune not caught: an event far from its position (motion playback) goes through",
       event(SD_TUNE, 200), [("apply", SD_TUNE, 200)])
expect("  a move of the knob itself does nothing", move(SD_TUNE, 93), [])
expect("the master volume is never held back", move(VOLUME, 10), [("apply", VOLUME, 10)])

setup(2, 12)
expect("to pattern 12 (no memory): nothing posted", posts(tick()), [])
expect("  SD tune still waits to be caught", move(SD_TUNE, 94), [])
setup(2, 10)
lg = tick()
expect("back to 10: nothing to post (the uncaught knob changed nothing)", posts(lg), [])
deliver()

# ---------------------------------------------------------------- storage
def rec_sum(w):
    h = 0x811C9DC5
    for i, x in enumerate(w):
        if i != 3:
            h = ((h ^ x) * 0x01000193) & 0xFFFFFFFF
    return h
def records():
    out = []
    for i in range(NBLK * SPB):
        w = struct.unpack_from(f"<{RECW}I", FL, LOG + i * SLOT)
        if w[0] == 0x314D4C4B and w[2] < 16 and w[3] == rec_sum(w):
            out.append((w[1], w[2], bytes(FL[LOG + i * SLOT + 16:LOG + i * SLOT + 64])))
    return out
def newest(k):
    r = [x for x in records() if x[1] == k]
    return max(r)[2] if r else None
def ticks(n=3):
    for _ in range(n):
        tick()
def writes():
    return sum(op in (0x02, 0x20) for op, *_ in flash.ops)
BSS = [r for r in pay["regions"] if r["section"] in (".kitlink_bss", ".kitlink_data")]
def boot():
    """Power cycle. Patterns 10 and 11 were saved by the firmware with their link (kit 1 + 1)."""
    for p in (10, 11):
        w32(PTN2 + 4 * PN * (p + 1), 2)
    flash.power_cycle()
    for r in BSS:
        uc.mem_write(r["addr"], bytes.fromhex(r["data"]))
    tick()

A10 = list(A)
A10[BD_TUNE], A10[BD_LEVEL], A10[SD_TUNE], A10[SHUFFLE] = 90, 10, 200, 230
expect("snapshots in flash: pattern 11, pattern 10 with the moves made on it", (newest(10), newest(11)),
       (bytes(A10[1:]), bytes(B[1:])))
set_all(A)
for i in range(1, 49):
    phys(i, A[i])
boot()
setup(2, 11)
expect("power cycle, to pattern 11: its snapshot comes back from flash", posts(tick()),
       [(i, B[i]) for i in range(1, 49) if A[i] != B[i]])
deliver()

SYSTEM[0x27] = 1                               # Pattern Lock
n0 = writes()
move(BD_TUNE, B[BD_TUNE])                      # caught: same position
move(BD_TUNE, 33)
setup(2, 10)
tick()
expect("Pattern Lock: the snapshot of 11 is not written", writes() - n0, 0)
SYSTEM[0x27] = 0
ticks()
expect("  written once unlocked (one record per tick)", newest(11)[BD_TUNE - 1], 33)

uc.mem_write(BUSY, b"\x01")
setup(2, 11)
deliver()
tick()
move(BD_TUNE, 34)
n0, r0 = writes(), flash.window_reads
setup(2, 10)
tick(); deliver(); tick()
expect("the firmware is writing its own data: no flash access", (writes() - n0, flash.window_reads - r0), (0, 0))
uc.mem_write(BUSY, b"\x00")
ticks()
expect("  written once the firmware is done", newest(11)[BD_TUNE - 1], 34)

setup(2, 11); tick(); deliver(); ticks()
move(BD_TUNE, 35)
setup(2, 10)
tick()                                         # snapshot of 11 taken
flash.drop = lambda op, a, n: op == 0x02
expect("a write the chip drops: FAIL on the display", [e for e in tick() if e[0] == "text"], [("text", "FAIL")])
flash.drop = None
n0 = writes(); ticks()
expect("  no retry on its own", writes() - n0, 0)
expect("  the record in flash is the earlier one", newest(11)[BD_TUNE - 1], 34)
setup(2, 11); tick()
move(BD_TUNE, 36)
setup(2, 10); ticks()
expect("  written at the next change", newest(11)[BD_TUNE - 1], 36)

setup(2, 11); tick(); deliver(); ticks()
move(BD_TUNE, 37)
n0 = writes()
ticks(38)
expect("controls still for less than 2 s: nothing written", writes() - n0, 0)
ticks(4)
expect("  after 2 s the pattern in use is saved", newest(11)[BD_TUNE - 1], 37)
n0 = writes(); ticks(60)
expect("  once", writes() - n0, 0)

for k in range(60):                            # many snapshots: crosses reclaims
    setup(2, 10 + k % 2); tick(); deliver()
    move(SHUFFLE, 0); move(SHUFFLE, k)         # caught at 0, then k
setup(2, 12); ticks()
boot()
expect("60 more changes: the newest snapshot of each pattern", (newest(10)[SHUFFLE - 1], newest(11)[SHUFFLE - 1]),
       (58, 59))
expect("  one block stays erased", any(all(b == 0xFF for b in FL[LOG + n * 0x1000:LOG + (n + 1) * 0x1000])
                                     for n in range(NBLK)), True)

# a power cut at each flash operation of a run of changes that crosses a reclaim: first fill the
# log until a single erased block and a few free slots are left
def free_slots():
    blank = lambda i: all(x == 0xFF for x in FL[LOG + i * SLOT:LOG + (i + 1) * SLOT])
    erased_blocks = sum(all(blank(b * SPB + i) for i in range(SPB)) for b in range(NBLK))
    return erased_blocks, sum(blank(i) for i in range(NBLK * SPB)) - erased_blocks * SPB
k = 0
while free_slots() != (1, 3) and k < 400:
    setup(2, 10 + k % 2); tick()
    move(SHUFFLE, 0); move(SHUFFLE, k % 50)
    setup(2, 12); ticks()
    k += 1
expect("the log filled up to a reclaim", free_slots(), (1, 3))
base = bytes(FL[LOG:LOG + AREA])
COUNT = 12
def run(cut):
    FL[LOG:LOG + AREA] = base
    set_all(A)
    setup(2, 12)
    boot()
    flash.cut_at = cut
    try:
        for k in range(COUNT):
            setup(2, 10 + k % 2); tick()
            move(SHUFFLE, 0); move(SHUFFLE, 100 + k)
        setup(2, 12); ticks()
    except PowerCut:
        flash.cut_at = None
        boot()
        return (newest(10), newest(11))
    flash.cut_at = None
    return None
n0 = len(flash.ops)
run(None)
done = [op for op, *_ in flash.ops[n0:] if op in (2, 0x20)]
expect("the run holds programs and erases", (done.count(2) >= COUNT, done.count(0x20) >= 1), (True, True))
OK = tuple(range(0, 60)) + tuple(range(100, 100 + COUNT))   # 58, 59: the values before the fill
bad = []
for cut in range(len(done)):
    got = run(cut)
    if got is None or None in got or any(x[SHUFFLE - 1] not in OK for x in got):
        bad.append(cut)
expect(f"power cut at each of the {len(done)} flash operations: every pattern keeps a whole snapshot", bad, [])

expect("flash written inside the log only",
       sorted({a for op, a, *_ in flash.ops if op in (2, 0x20) and not LOG <= a < LOG + AREA}), [])

# ---------------------------------------------------------------- double press, pad colour
# Fresh state: pattern 10 in use with A (its snapshot), pattern 11's snapshot = B.
boot()
setup(2, 10); ticks(); deliver()
set_all(A)
setup(2, 11); ticks(); deliver()
set_all(B)
setup(2, 10); ticks(); deliver()
set_all(A)

def pad(p):
    """A bare pad pressed in the PTN SELECT screen: the hook at 0x6004CE08 (Setup[3] = p)."""
    log.clear()
    call(S["kitlink_pad"], SETUP_DB, 3, p, 0)
    return [e for e in log if e[0] == "set"]
def wait(n):
    """n ticks; the posts and kit loads they made."""
    out = []
    for _ in range(n):
        lg = tick()
        out += [e for e in lg if e[0] in ("post", "set")]
    return out
def cur():
    return [ctrl(i) for i in range(1, 49)]

expect("a pad press: the stock setter runs (Setup[3] = 11)", pad(11), [("set", "setup", 3, 11, 0)])
setup(2, 11)                                   # stopped: the firmware changes at once
before = cur()
expect("single press on pattern 11: nothing in the 0.3 s after the press", wait(5), [])
lg = tick()
want = [(i, B[i]) for i in range(1, 49) if B[i] != before[i - 1]]
expect("  then pattern 11 comes back (the posts of the recall)", posts(lg), want)
deliver()
expect("  the controls hold pattern 11's values", cur(), B[1:])
snap10 = before                                # taken when pattern 10 was left

pad(10)
tick()
pad(10)                                        # the same pad again, 50 ms later
setup(2, 10)
expect("double press on pattern 10 (memory): no kit load, no recall", wait(8), [])
expect("  the controls keep pattern 11's values", cur(), B[1:])
setup(2, 12)
expect("leave 10 untouched for 12 (no memory)", wait(1), [])
set_all(B)
setup(2, 10)
lg = tick()
expect("back to 10 without a pad press: its snapshot was kept", posts(lg),
       [(i, snap10[i - 1]) for i in range(1, 49) if snap10[i - 1] != B[i]])
deliver()
expect("  the controls hold pattern 10's values", cur(), snap10)

pad(11)
pad(11)
setup(2, 11)
expect("double press on pattern 11: no recall", wait(7), [])
expect("  a hand move of a caught control (BD tune) is applied", move(BD_TUNE, snap10[BD_TUNE - 1]),
       [("apply", BD_TUNE, snap10[BD_TUNE - 1])])
setup(2, 12)
wait(1)
setup(2, 11)
expect("back to 11: nothing to post, its snapshot took the values in use", posts(tick()), [])

pad(11)
pad(11)                                        # double press on the pattern in use: nothing
wait(7)
setup(2, 12)
wait(1)
set_all(B)
setup(2, 11)
lg = tick()
expect("a later change to 11 without a pad press recalls it", posts(lg),
       [(i, snap10[i - 1]) for i in range(1, 49) if snap10[i - 1] != B[i]])
deliver()

def led(p, colour):
    log.clear()
    call(S["kitlink_led"], 0x1D + p, colour)
    return [e[1:] for e in log if e[0] == "led"]
expect("PTN SELECT pads: pattern 10 (memory, other colour 0x0E) is green", led(10, 0x0E), [(0x1D + 10, 0x2A)])
expect("  pattern 12 (no memory): stock", led(12, 0x0E), [(0x1D + 12, 0x0E)])
expect("  pattern 10 in use (0x0D), pending (0x0F) or chained (0x10): stock",
       [led(10, c) for c in (0x0D, 0x0F, 0x10)], [[(0x1D + 10, c)] for c in (0x0D, 0x0F, 0x10)])

print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
