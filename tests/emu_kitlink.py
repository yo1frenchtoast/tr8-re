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
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kitemu
from kitemu import *

# ---------------------------------------------------------------- hook sites
expect("0x600196FE: b.w kitlink_kit (tail, no link)", bl_target(0x600196FE), (S["kitlink_kit"] & ~1, False))
expect("0x60019F56: bl kitlink_tick", bl_target(0x60019F56), (S["kitlink_tick"] & ~1, True))
expect("0x600138A0: bl kitlink_ctl", bl_target(0x600138A0), (S["kitlink_ctl"] & ~1, True))
expect("0x6004CE08: bl kitlink_pad", bl_target(0x6004CE08), (S["kitlink_pad"] & ~1, True))
expect("0x60016554: bl kitlink_led", bl_target(0x60016554), (S["kitlink_led"] & ~1, True))
expect("RTOS pool start moved (to 0x60290988, or higher with an add-on)", r32(0x600104A8) >= 0x60290988, True)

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

print("ALL PASS" if not kitemu.fails else f"{kitemu.fails} FAILED")
sys.exit(1 if kitemu.fails else 0)
