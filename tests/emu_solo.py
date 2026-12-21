#!/usr/bin/env python3
"""Emulate the solo add-on (patches/solo, docs/SOLO.md) in a patched v1.61 image.

  python3 tests/emu_solo.py work/patched_solo/appA.bin [--payload patches/solo/payload.json]

Checks the hook sites in the image, then runs the payload's hooks with stubs for the firmware
functions they call: the button state, the Setup getter and setter (MUTE mode, mutes), the stock press, release and leave handlers of INST PLAY
and INST REC (picked by the screen object's vtable), the mute gain function, the pad colour
setter, the row button LED painter and the button LED setter.
"""
import json, os, struct, sys
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE
from unicorn.arm_const import *

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from tr8patch import thumb_bl

PAYLOAD = sys.argv[sys.argv.index("--payload") + 1] if "--payload" in sys.argv else "patches/solo/payload.json"
S = json.load(open(os.path.join(ROOT, PAYLOAD)))["symbols"]
with open(sys.argv[1], "rb") as f:
    app = f.read()

uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
uc.mem_map(0x60000000, 0x00400000)
uc.mem_write(0x60000000, app)
uc.mem_map(0x70000000, 0x10000)
RET = 0x7000F000
uc.mem_write(RET, b"\xfe\xe7")
r32 = lambda a: struct.unpack("<I", uc.mem_read(a, 4))[0]
r16 = lambda a: struct.unpack("<H", uc.mem_read(a, 2))[0]
w16 = lambda a, v: uc.mem_write(a, struct.pack("<H", v & 0xFFFF))
r8 = lambda a: uc.mem_read(a, 1)[0]

SETUP_DB, TAP_STATE, PANEL, CTX = 0x60149F38, 0x60149F28, 0x60149B8C, 0x6012FB60
TAP, CLEAR, LAST_STEP, BTN0 = 0x2E, 0x1C, 0x1A, 0x21
PLAY_SCR, REC_SCR = 0x60149000, 0x60149100      # screen objects: word 0 = the screen's vtable
uc.mem_write(PLAY_SCR, struct.pack("<I", 0x6007C6CC))
uc.mem_write(REC_SCR, struct.pack("<I", 0x6007BEB0))
SCREEN = PLAY_SCR
MUTES = [0x20, 0x27] + [0x2C + 5 * i for i in range(9)]   # Setup index of each mute (FUN_6001B238)
setup = {}
STUBS = {0x60013168: "held", 0x6001B12E: "get", 0x600186FA: "set", 0x6000DF2A: "gain", 0x6001774E: "led",
         0x60015EFA: "rows", 0x60017722: "led3",
         0x6004F21C: "play_press", 0x6004F054: "play_release", 0x6004F470: "play_exit",
         0x6004D94C: "rec_press", 0x6004D8A0: "rec_release", 0x6004DC2C: "rec_exit"}
log, held = [], set()

def hook(uc, addr, size, _):
    name = STUBS[addr]
    r0, r1 = uc.reg_read(UC_ARM_REG_R0), uc.reg_read(UC_ARM_REG_R1)
    ret = 0
    if name == "held":
        ret = int(r0 in held)
    elif name in ("get", "set"):
        assert r0 == SETUP_DB, hex(r0)
        if name == "get":
            ret = setup.get(r1, 0)
        else:
            assert uc.reg_read(UC_ARM_REG_R3) == 0
            setup[r1] = uc.reg_read(UC_ARM_REG_R2)
    elif name == "rows":
        log.append(("rows",))
    elif name == "led3":
        log.append(("led3", r0, r1, uc.reg_read(UC_ARM_REG_R2)))
    elif name == "gain":
        log.append(("gain", r0, r1))
    elif name == "led":
        log.append(("led", r0, r1))
    elif name.endswith("exit"):
        log.append((name, r0))
    else:
        log.append((name, r0, r1))
        ret = 7                                   # the stock handler's answer, passed back
    uc.reg_write(UC_ARM_REG_R0, ret)
    uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR) | 1)
for a in STUBS:
    uc.hook_add(UC_HOOK_CODE, hook, begin=a, end=a)

def call(fn, *args):
    for reg, v in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args):
        uc.reg_write(reg, v & 0xFFFFFFFF)
    uc.reg_write(UC_ARM_REG_SP, 0x7000E000)
    uc.reg_write(UC_ARM_REG_LR, RET | 1)
    uc.emu_start(fn | 1, RET, count=100000)
    assert uc.reg_read(UC_ARM_REG_PC) == RET, f"0x{fn:08x} did not return"
    assert uc.reg_read(UC_ARM_REG_SP) == 0x7000E000, f"0x{fn:08x}: stack not balanced"
    return uc.reg_read(UC_ARM_REG_R0)

fails = 0
def expect(name, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name}" + ("" if ok else f"  got {got!r}, want {want!r}"))

mask = lambda: r16(S["solo_mask"])
mode = lambda: r8(S["solo_mode"])
SCR = {"play": PLAY_SCR, "rec": REC_SCR}
def press(id, *mods, scr="play"):
    held.clear(); held.update(mods); held.add(id); log.clear(); w16(PANEL, 0)
    return call(S["solo_press"], SCR[scr], id)
def release(id, scr="play"):
    held.clear(); log.clear()
    return call(S["solo_release"], SCR[scr], id)
def tap(id, *mods, scr="play"):
    r = press(id, *mods, scr=scr), list(log), r16(PANEL)
    q = release(id, scr=scr), list(log)
    return r, q
def reset():
    call(S["solo_exit"], PLAY_SCR)
    w16(S["solo_mask"], 0)

# -------------------------------------------------------------------------------- hook sites
w = lambda a: struct.unpack_from("<I", app, a - 0x60000000)[0]
for slot, sym in ((0x6007C6E0, "solo_exit"), (0x6007C6E4, "solo_press"),
                  (0x6007C6E8, "solo_release"), (0x6007BEC4, "solo_exit"),
                  (0x6007BEC8, "solo_press"), (0x6007BECC, "solo_release")):
    expect(f"vtable word 0x{slot:08X} -> {sym}", hex(w(slot)), hex(S[sym] | 1))
for site in (0x6004C658, 0x6004C684):
    expect(f"b.w at 0x{site:08X} -> solo_gain", app[site - 0x60000000:site - 0x60000000 + 4],
           thumb_bl(site, S["solo_gain"] & ~1, link=False))
for site in (0x600165FA, 0x60016654, 0x600166FC, 0x60016754):
    expect(f"bl at 0x{site:08X} -> solo_led", app[site - 0x60000000:site - 0x60000000 + 4],
           thumb_bl(site, S["solo_led"] & ~1))
expect("bl at 0x60016C70 -> solo_rows", app[0x16C70:0x16C74], thumb_bl(0x60016C70, S["solo_rows"] & ~1))

# -------------------------------------------------------------------------------- stock paths
reset()
(r, l, _), (q, lq) = tap(0)
expect("bare pad 1: the stock press, its answer passed back", (r, l), (7, [("play_press", SCREEN, 0)]))
expect("bare pad 1: the stock release", (q, lq), (7, [("play_release", SCREEN, 0)]))
(r, l, _), _ = tap(15)
expect("step 16 alone, no SOLO mode: the stock MUTE mode toggle", l, [("play_press", SCREEN, 15)])
(r, l, _), _ = tap(BTN0 + 2)
expect("instrument button, no SOLO mode: stock", l, [("play_press", SCREEN, BTN0 + 2)])
(r, l, _), _ = tap(15, TAP, LAST_STEP)
expect("LAST STEP + TAP + step 16: stock (length gesture)", (l, mode()), ([("play_press", SCREEN, 15)], 0))

# -------------------------------------------------------------------------------- SOLO mode
w16(TAP_STATE, 1)                                # the TAP press armed the tap tempo
(r, l, p), (q, lq) = tap(15, TAP)
expect("TAP + step 16: SOLO mode on, taken", (r, l, mode()), (1, [], 1))
expect("TAP + step 16: the tap tempo forgets the TAP press", r16(TAP_STATE), 0)
expect("TAP + step 16: the pads and the row buttons are repainted", p & 0x14, 0x14)
expect("TAP + step 16: its release is taken too", (q, lq), (1, []))
(r, l, _), (q, lq) = tap(2)
expect("SOLO mode, pad 3: LT soloed, taken", (r, l, mask()), (1, [], 0x004))
expect("SOLO mode, pad 3: release taken (no pad hit end)", (q, lq), (1, []))
tap(0); tap(BTN0 + 10)
expect("SOLO mode, pad 1 and RC button: BD and RC soloed", mask(), 0x405)
tap(BTN0 + 2)
expect("SOLO mode, LT button: LT solo off again", mask(), 0x401)
(r, l, _), _ = tap(11)
expect("SOLO mode, pad 12 (roll): stock", (l, mask()), ([("play_press", SCREEN, 11)], 0x401))
(r, l, _), _ = tap(3, CLEAR)
expect("SOLO mode, CLEAR + pad 4: stock (clear the row)", (l, mask()), ([("play_press", SCREEN, 3)], 0x401))
(r, l, _), (q, lq) = tap(15)
expect("SOLO mode, step 16: SOLO mode off, the solos stay", (r, l, mode(), mask()), (1, [], 0, 0x401))
expect("SOLO mode, step 16: release taken", (q, lq), (1, []))
(r, l, _), _ = tap(2)
expect("out of SOLO mode, pad 3: stock, solos unchanged", (l, mask()), ([("play_press", SCREEN, 2)], 0x401))
(r, l, _), (q, lq) = tap(15, CLEAR)
expect("CLEAR + step 16: every solo cleared, taken", (r, l, mask(), mode()), (1, [], 0, 0))
expect("CLEAR + step 16: release taken", (q, lq), (1, []))

# CLEAR + step 16 and the stock mutes (the mute index comes from the firmware's own table)
def clear(mute_mode, solo_mode, solos, scr="play"):
    reset(); setup.clear()
    setup.update({m: 1 for m in MUTES}); setup[0x0D] = mute_mode; setup[0x0E] = 5
    if solo_mode:
        tap(15, TAP, scr=scr)
    w16(S["solo_mask"], solos)
    (r, l, p), (q, lq) = tap(15, CLEAR, scr=scr)
    expect(f"  ... taken, repainted (MUTE {mute_mode}, SOLO {solo_mode}, solos {solos:#x})", (r, l, p & 0x1C, q, lq), (1, [], 0x1C, 1, []))
    expect("  ... MUTE mode, SOLO mode and the rolls as before", (setup[0x0D], mode(), setup[0x0E]), (mute_mode, solo_mode, 5))
    return sum(setup[m] for m in MUTES), mask(), len(setup)
for scr in ("play", "rec"):
    expect(f"{scr}: MUTE mode, CLEAR + step 16: the 11 mutes cleared, nothing else written", clear(1, 0, 0, scr), (0, 0, 13))
    expect(f"{scr}: MUTE mode with solos on: only the mutes cleared", clear(1, 0, 0x401, scr), (0, 0x401, 13))
    expect(f"{scr}: SOLO mode: only the solos cleared", clear(0, 1, 0x401, scr), (11, 0, 13))
    expect(f"{scr}: SOLO mode without a solo: the mutes stay", clear(0, 1, 0, scr), (11, 0, 13))
    expect(f"{scr}: SOLO mode over the MUTE mode: only the solos cleared", clear(1, 1, 0x401, scr), (11, 0, 13))
    expect(f"{scr}: out of both modes, solos on: the solos first", clear(0, 0, 0x401, scr), (11, 0, 13))
    expect(f"{scr}: out of both modes, no solo: the mutes", clear(0, 0, 0, scr), (0, 0, 13))
setup.clear()

# a press taken, then the screen is left before the release
reset()
tap(15, TAP)
press(5)
log.clear(); w16(PANEL, 0); call(S["solo_exit"], SCREEN)
expect("leaving INST PLAY: SOLO mode off, stock leave called", (mode(), log), (0, [("play_exit", SCREEN)]))
expect("leaving INST PLAY: the stock LEDs are repainted", r16(PANEL) & 0x14, 0x14)
expect("leaving INST PLAY: the solos stay", mask(), 0x020)
q = release(5)
expect("leaving INST PLAY: a later release goes to the stock", (q, log), (7, [("play_release", SCREEN, 5)]))

# INST REC: the same rules on its own stock handlers
reset()
(r, l, _), _ = tap(0, scr="rec")
expect("INST REC, bare pad 1: its stock press", l, [("rec_press", REC_SCR, 0)])
(r, l, _), _ = tap(15, TAP, scr="rec")
expect("INST REC, TAP + step 16: SOLO mode on", (r, l, mode()), (1, [], 1))
tap(7, scr="rec")
expect("INST REC, pad 8: CH soloed", mask(), 0x080)
log.clear(); call(S["solo_exit"], REC_SCR)
expect("leaving INST REC: SOLO mode off, its stock leave", (mode(), log), (0, [("rec_exit", REC_SCR)]))
q = release(0, scr="rec")
expect("INST REC, a release not taken: its stock release", log, [("rec_release", REC_SCR, 0)])

# -------------------------------------------------------------------------------- the sound
def gain(m):
    log.clear(); call(S["solo_gain"], CTX, m)
    return log
reset()
expect("no solo: the stock mute mask as it is", gain(0x005), [("gain", CTX, 0x005)])
w16(S["solo_mask"], 0x004)
expect("LT soloed: every other instrument muted", gain(0x000), [("gain", CTX, 0x7FB)])
expect("LT soloed and muted by the user: LT stays silent", gain(0x004), [("gain", CTX, 0x7FF)])
w16(S["solo_mask"], 0x401)
expect("BD and RC soloed, SD muted: BD and RC play", gain(0x002), [("gain", CTX, 0x3FE)])
expect("bits above the 11 instruments pass unchanged", gain(0xF800), [("gain", CTX, 0xFBFE)])
w16(S["solo_mask"], 0)
expect("solos cleared: the user's mutes are back", gain(0x002), [("gain", CTX, 0x002)])

# -------------------------------------------------------------------------------- LEDs
def led(n, c):
    log.clear(); call(S["solo_led"], n, c)
    return log[0][2]
reset()
expect("no solo: pad colours unchanged", [led(0x1D + i, 0x12) for i in (0, 10, 15)], [0x12] * 3)
w16(S["solo_mask"], 0x401)
expect("solo on, MUTE mode off: step 16 green", led(0x2C, 0x15), 0x2A)
expect("solo on, MUTE mode off: pads unchanged", led(0x1D, 0x12), 0x12)
expect("solo on, MUTE mode on: step 16 as the stock paints it", led(0x2C, 0x14), 0x14)
tap(15, TAP)
expect("SOLO mode: soloed pads green", [led(0x1D, 0x12), led(0x1D + 10, 0x2D)], [0x2A, 0x2A])
expect("SOLO mode: other instrument pads white (the MUTE mode's muted colour)",
       [led(0x1D + 1, 0x12), led(0x1D + 9, 0x14)], [0x15, 0x15])
expect("SOLO mode: step 16 green", led(0x2C, 0x15), 0x2A)
expect("SOLO mode: roll pads 12-15 unchanged", [led(0x1D + i, 0x12) for i in (11, 14)], [0x12, 0x12])
expect("the led id is passed unchanged", (log[0][1]), 0x1D + 14)
w16(S["solo_mask"], 0)
expect("SOLO mode, no solo: every instrument pad white", [led(0x1D + i, 0x12) for i in range(11)], [0x15] * 11)

# -------------------------------------------------------------------------------- row buttons
def rows():
    log.clear(); call(S["solo_rows"])
    return log
reset()
expect("out of SOLO mode: the stock row LEDs only", rows(), [("rows",)])
w16(S["solo_mask"], 0x401)
expect("solos out of SOLO mode: the stock row LEDs only", rows(), [("rows",)])
tap(15, TAP)
expect("SOLO mode: the stock LEDs, then only the soloed instrument buttons lit",
       rows(), [("rows",)] + [("led3", 0x0F + i, int(i in (0, 10)), 9) for i in range(11)])

print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
