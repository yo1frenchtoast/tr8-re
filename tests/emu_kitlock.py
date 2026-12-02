#!/usr/bin/env python3
"""Emulate lock and recall (patches/kitlink/lock.c) inside the patched v1.61 application (needs:
unicorn). Runs on the lock payload, and on the payload with the pattern memory too (not merged
yet, docs/HANDOVER.md):

  python3 tests/emu_kitlock.py work/patched_kitlock/appA.bin --payload patches/kitlink/payload_lock.json
  python3 tests/emu_kitlock.py work/patched_kitlink_kitlock/appA.bin --payload patches/kitlink/payload_both.json

The harness (tests/kitemu.py): the KIT press goes through the
firmware's own global button handler, the kit loads through FUN_6001AA9C, every control event
through the control handler 0x60013892, the flash through the firmware's drivers on the flash
model of tests/periph.py.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kitemu
from kitemu import *

BOTH = "kitlink_pad" in S                      # the payload also has the pattern memory
CLEAR, TAP = 0x1C, 0x2E
TAP_STATE = 0x60149F28
r16 = lambda a: struct.unpack("<h", uc.mem_read(a, 2))[0]
w16 = lambda a, v: uc.mem_write(a, struct.pack("<h", v))

# ---------------------------------------------------------------- hook sites
expect("0x600196FE: b.w kitlink_kit (tail, no link)", bl_target(0x600196FE), (S["kitlink_kit"] & ~1, False))
expect("0x60019F56: bl kitlink_tick", bl_target(0x60019F56), (S["kitlink_tick"] & ~1, True))
expect("0x600138A0: bl kitlink_ctl", bl_target(0x600138A0), (S["kitlink_ctl"] & ~1, True))
if BOTH:
    expect("0x6004CE08: bl kitlink_pad", bl_target(0x6004CE08), (S["kitlink_pad"] & ~1, True))
    expect("0x60016554: bl kitlink_led", bl_target(0x60016554), (S["kitlink_led"] & ~1, True))
else:
    expect("lock alone: 0x6004CE08 stock", bl_target(0x6004CE08), (0x600186FA, True))
    expect("lock alone: 0x60016554 stock", bl_target(0x60016554), (0x6001774E, True))

# ---------------------------------------------------------------- boot
for k in range(16):
    set_slot(KIT, KN, k + 1, kit_values(k + 1))
    set_slot(EFX, EN, k + 1, [k % 8, (k + 1) % 8, (k + 2) % 8])
set_slot(KIT, KN, 0, kit_values(1))            # kit 0 ("kit 1") in use, unchanged
set_slot(EFX, EN, 0, [0, 1, 2])
setup(1, 0)
setup(2, 2)
w32(PANEL, 0)
SYSTEM[0x16] = 0
A = [(i * 5) & 0xFF for i in range(49)]
B = [(i * 7 + 1) & 0xFF for i in range(49)]
BD_TUNE, SHUFFLE = 8, 45
set_all(A)
r, lg = kit_press(CLEAR)
expect("before the first tick, CLEAR + KIT is the stock KIT", lg[:1], [("set", "setup", 0, 4, 0)])
tick()

# ---------------------------------------------------------------- lock
r, lg = kit_press(CLEAR)
expect("CLEAR + KIT on pattern 2 (no memory): linked to kit 1, locked, nothing loaded", (r, lg),
       (1, [("ptn2", 0, 1), ("text", "LOCK")]))
held.clear()
ticks()
expect("  the record holds the controls and the lock", newest_rec(2)[2:], (bytes(A[1:]), 1))
w32(PTN2 + 4 * PN * (2 + 1), 1)               # the firmware saves the link with the pattern

# a drop: knobs and the sound change
set_all(B)
set_slot(KIT, KN, 0, [0xEE] + kit_values(1)[1:])
ticks(45)
expect("locked: no snapshot after 2 s still", newest_rec(2)[2:], (bytes(A[1:]), 1))

# ---------------------------------------------------------------- recall
w16(TAP_STATE, 1)                              # the TAP press armed the tap tempo
r, lg = kit_press(TAP)
expect("TAP + KIT: the tap is forgotten", r16(TAP_STATE), 0)
expect("  the kit is loaded again from memory (same kit number)", slot(KIT, KN, 0), kit_values(1))
expect("  the edit is not saved into the kit memory", slot(KIT, KN, 1)[0], kit_values(1)[0])
expect("  each control that differs takes its locked value", posts(lg), [(i, A[i]) for i in range(1, 49) if A[i] != B[i]])
expect("  display", [e for e in lg if e[0] == "text"], [("text", " RCL")])
deliver()
held.clear()
expect("  the controls hold the locked values", [ctrl(i) for i in range(1, 49)], A[1:])
expect("  catch: BD tune (at 57, locked 40) does nothing at 50", move(BD_TUNE, 50), [])
expect("  then is caught at 41", move(BD_TUNE, 41), [("apply", BD_TUNE, 41)])
ticks(45)
expect("  still locked: the move is not saved", newest_rec(2)[2:], (bytes(A[1:]), 1))

# ---------------------------------------------------------------- leave and come back
set_all(B)
set_slot(KIT, KN, 0, [0xEE] + kit_values(1)[1:])
setup(2, 3)
expect("leave locked 2 for 3 (no memory): nothing saved, nothing loaded", [e for e in tick() if e[0] != "post"], [])
setup(2, 2)
lg = tick()
expect("back to 2: the edited kit 1 is not saved (a locked pattern uses it)", slot(KIT, KN, 1)[0], kit_values(1)[0])
expect("  it is loaded again from memory", slot(KIT, KN, 0), kit_values(1))
expect("  the controls are recalled", posts(lg), [(i, A[i]) for i in range(1, 49) if A[i] != B[i]])

# another kit in use on a locked pattern is still saved (stock behaviour for that kit)
setup(1, 4)
set_slot(KIT, KN, 0, [0xDD] + kit_values(5)[1:])
setup(2, 3); tick()
setup(2, 2)
lg = tick()
expect("kit 5 edited by hand on 2, back to 2 from 3: kit 5 saved, kit 1 loaded", [e for e in lg if e[0] in ("kit_commit", "set")],
       [("kit_commit", 4), ("set", "setup", 1, 0, 0), ("set", "system", 0xE, 0, 0)])

# ---------------------------------------------------------------- effects with the kit
SYSTEM[0x16] = 1
set_slot(EFX, EN, 0, [7, 7, 7])
r, lg = kit_press(TAP)
held.clear()
expect("System 0x16 = 1: recall loads the effect types again too", slot(EFX, EN, 0), [0, 1, 2])
expect("  and does not save the changed ones", slot(EFX, EN, 1), [0, 1, 2])
SYSTEM[0x16] = 0
tick()

# ---------------------------------------------------------------- unlock, not locked
r, lg = kit_press(CLEAR)
held.clear()
expect("CLEAR + KIT on a locked pattern: unlocked" + ("" if BOTH else ", link removed"), lg,
       [("text", "UNLK")] if BOTH else [("ptn2", 0, 0), ("text", "UNLK")])
ticks()
expect("  the record is unlocked", newest_rec(2)[3], 0)
w16(TAP_STATE, 1)
r, lg = kit_press(TAP)
held.clear()
expect("TAP + KIT on a pattern that is not locked: ----, the tap forgotten", (lg, r16(TAP_STATE)), ([("text", "----")], 0))
setup(1, 0xFFFFFFFF)
r, lg = kit_press(CLEAR)
held.clear()
expect("CLEAR + KIT with kit -1: nothing locked", lg, [("text", "----")])
setup(1, 0)

# ---------------------------------------------------------------- power cycle, reclaims
set_all(A)
r, lg = kit_press(CLEAR)
held.clear()
ticks()
w32(PTN2 + 4 * PN * (2 + 1), 1)
setup(2, 3); tick()
for k in range(70):                            # many records of pattern 3: crosses reclaims
    r, lg = kit_press(CLEAR)
    held.clear()
    ticks(2)
expect("70 more records: pattern 2's record keeps its lock and values", newest_rec(2)[2:], (bytes(A[1:]), 1))
expect("  one block stays erased", any(all(b == 0xFF for b in FL[LOG + n * 0x1000:LOG + (n + 1) * 0x1000])
                                     for n in range(NBLK)), True)
w32(PTN2 + 4 * PN * (3 + 1), 1 if (BOTH or newest_rec(3)[3]) else 0)
w32(PTN2 + 4 * PN * (5 + 1), 4)               # pattern 5 linked to kit 4 by a pattern memory build
setup(2, 2)
set_all(B)
boot()
if not BOTH:
    setup(2, 5)
    expect("lock alone: a pattern linked by a pattern memory build, not locked, is stock",
           [e for e in tick() if e[0] in ("set", "post", "kit_commit")], [])
    setup(2, 2)
    tick()
    deliver()
    set_all(B)
r, lg = kit_press(TAP)
held.clear()
expect("power cycle: pattern 2 is still locked, TAP + KIT recalls it", (posts(lg), [e for e in lg if e[0] == "text"]),
       ([(i, A[i]) for i in range(1, 49) if A[i] != B[i]], [("text", " RCL")]))
deliver()

# ---------------------------------------------------------------- with the pattern memory
if BOTH:
    set_all(B)
    setup(2, 3); tick()
    expect("with memory: leaving locked 2 takes no snapshot", newest_rec(2)[2:], (bytes(A[1:]), 1))
    held.add(PTN_SELECT)
    for p in (2, 2):                           # double press on pad 2
        log.clear()
        call(S["kitlink_pad"], SETUP_DB, 3, p, 0)
    held.clear()
    setup(2, 2)
    out = []
    for _ in range(8):
        out += [e for e in tick() if e[0] in ("post", "set")]
    expect("  a double press on locked 2: no kit load, no recall", out, [])
    r, lg = kit_press(PTN_SELECT)
    held.clear()
    expect("  PTN SELECT + KIT on locked 2: memory off", lg, [("ptn2", 0, 0), ("text", " OFF")])
    ticks()
    expect("  and unlocked", newest_rec(2)[3], 0)

expect("flash written inside the log only",
       sorted({a for op, a, *_ in flash.ops if op in (2, 0x20) and not LOG <= a < LOG + AREA}), [])

print("ALL PASS" if not kitemu.fails else f"{kitemu.fails} FAILED")
sys.exit(1 if kitemu.fails else 0)
