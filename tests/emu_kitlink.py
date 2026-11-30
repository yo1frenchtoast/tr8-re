#!/usr/bin/env python3
"""Emulate the kit-link payload inside the patched v1.61 application (needs: unicorn).

  python3 tests/emu_kitlink.py work/patched_kitlink/appA.bin [--payload patches/kitlink/payload_cond.json]

The KIT press runs through the firmware's own global button handler FUN_6001961E (button 0x15),
so the hook at 0x600196FE and its return paths are the real ones. The screen tick hook is called
as the firmware calls it (Setup database, index 0x15). The kit and effect loads are the
firmware's own FUN_6001AA9C and FUN_6001BE22 (the slot copy FUN_6000F3EC on the real bank
tables). Stubs: the Setup getter and setter (Setup[n] = area 1 slot 0 word n), the System getter
and setter, the Ptn2 setter, the button-held bitmap, the display, the screen request, the
observer notification and the sound-engine update after a load, and the two commits (which copy
slot 0 into slot kit + 1 and log the flash request the firmware would make).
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

log, held, SYSTEM = [], set(), {}
STUBS = {0x60013168: "held", 0x6001B12E: "setup_get", 0x600186FA: "set", 0x6001B432: "system_get",
         0x6001D432: "ptn2_set", 0x60015980: "text", 0x60013972: "screen",
         0x6001AA3C: "kit_commit", 0x6001BDD0: "efx_commit",
         0x60050F70: "f", 0x60010148: "notify", 0x6000F0F0: "f", 0x60051098: "f", 0x6001AE5C: "engine"}

def hook(uc, addr, size, _):
    name = STUBS[addr]
    r0, r1, r2 = (uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
    ret = 0
    if name == "held":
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

def call(fn, *args):
    for reg, v in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args):
        uc.reg_write(reg, v & 0xFFFFFFFF)
    uc.reg_write(UC_ARM_REG_SP, 0x7000E000)
    uc.reg_write(UC_ARM_REG_LR, RET | 1)
    uc.emu_start(fn | 1, RET, count=2000000)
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
    return [e for e in log if e[0] not in ("notify", "engine")]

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

print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
