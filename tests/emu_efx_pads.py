#!/usr/bin/env python3
"""Emulate the hidden delay types feature (patches/efx/efx.c, docs/EFX.md) in the patched image.

  python3 tests/emu_efx_pads.py work/patched_efx/appA.bin [work/patched_stock/appA.bin]
      [--payload patches/fxcc/payload_efx_fxcc.json] [--pick 16,13,14,8,9,10,11,12]

Runs the firmware's own step pad handler FUN_6004DDF0 for the 16 pads, with two stubs: the edit
mode (FUN_6001B12E returns the mode) and the setter FUN_600186FA (records index and value). The
range comes from the patched parameter table, read by the firmware's own code. Then the range
check FUN_6000F694, the delay type callback in the payload, and the stock reverb type callback and
GATE handler for the 15 reverb presets (their sound-engine setters are stubs that record). With a stock image as second
argument, the handler is run on it too: pads 9-16 must do nothing there. --pick: the image was
built with --efx-pick, and pads 9-16 must give these types (default 8-11, 13-16).
"""
import json, os, struct, sys
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_SP, \
    UC_ARM_REG_LR, UC_ARM_REG_PC

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
PAYLOAD = sys.argv[sys.argv.index("--payload") + 1] if "--payload" in sys.argv else "patches/efx/payload.json"
PICK = sys.argv[sys.argv.index("--pick") + 1] if "--pick" in sys.argv else "8,9,10,11,13,14,15,16"
ARGS = [a for a in ARGS if a not in (PAYLOAD, PICK)]
PICK = [int(v) for v in PICK.split(",")]
SYMS = json.load(open(os.path.join(ROOT, PAYLOAD)))["symbols"]
FN = SYMS["efx_delay_type"]
HANDLER, HELD, MODE, SETTER = 0x6004DDF0, 0x60013168, 0x6001B12E, 0x6001BDA4
SET, RANGE_CHECK, SLOT, STOCK_CB = 0x600186FA, 0x6000F694, 0x6007F260, 0x600216E2
THIS = 0x70008000
# The calls of the reverb type callback: the setters of the preset's words 0..6, then word 7
RV_CALLS = (0x6002C1AC, 0x6002C554, 0x6002C57C, 0x6002C608, 0x6002C6D6, 0x6002C72E, 0x6002C794, 0x6002366A)

def machine(path):
    img = open(path, "rb").read()
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
    uc.mem_map(0x60000000, 0x00400000); uc.mem_write(0x60000000, img)
    uc.mem_map(0x70000000, 0x10000); uc.mem_write(0x7000F000, b"\xfe\xe7")
    st = {"mode": 2, "calls": []}
    def hook(uc, addr, size, _):
        r = [uc.reg_read(x) for x in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2)]
        if addr == HELD:
            ret = 0
        elif addr == MODE:
            ret = st["mode"] if r[1] == 7 else 0
        elif addr == SET:
            st["calls"].append(("set", r[1], r[2])); ret = 1
        elif addr == STOCK_CB:
            st["calls"].append(("type", r[0], r[1])); ret = 0
        elif addr in RV_CALLS:
            i = RV_CALLS.index(addr)
            st["calls"].append(("rv", i, r[1] if i == 7 else r[2])); ret = 0
        elif addr == 0x6002C75A:                        # GATE setter of the plain reverbs
            st["calls"].append(("gate", r[2])); ret = 0
        elif addr in (0x6000F80E, 0x6001F0F4, 0x6002C186, 0x6002BF70):
            ret = 0                                     # no knob to send again, no sound engine
        else:
            return
        uc.reg_write(UC_ARM_REG_R0, ret)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR) | 1)
    uc.hook_add(UC_HOOK_CODE, hook)
    def run(fn, *args):
        for reg, v in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2), args):
            uc.reg_write(reg, v)
        uc.reg_write(UC_ARM_REG_SP, 0x7000E000); uc.reg_write(UC_ARM_REG_LR, 0x7000F001)
        st["calls"].clear(); uc.emu_start(fn | 1, 0x7000F000, count=20000)
        return uc.reg_read(UC_ARM_REG_R0), list(st["calls"])
    st["write"] = lambda a, v: uc.mem_write(a, struct.pack("<I", v))
    return img, st, run

fails = 0
def expect(name, got, want):
    global fails; ok = got == want; fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name}: {got}" + ("" if ok else f"  (want {want})"))

img, st, run = machine(ARGS[0])
rec = lambda i: struct.unpack_from("<4i", img, 0x5D3EC + 16 * i)[:3]
expect("range of id 0x8A (delay type): -1..15, default 0", rec(0x8A), (-1, 15, 0))
expect("range of id 0x89 (reverb type): -1..14, default 0", rec(0x89), (-1, 14, 0))
expect("id 0x8B (side chain) keeps -1..7", rec(0x8B), (-1, 7, 0))
expect("table word points to the payload", struct.unpack_from("<I", img, SLOT - 0x60000000)[0], FN | 1)
expect("pad table efx_pick in the image", list(img[SYMS["efx_pick"] - 0x60000000:][:8]), PICK)

# Pads in the delay type selection (edit mode 2 = Efx index 1 = id 0x8A)
st["mode"] = 2
got = [run(HANDLER, THIS, key)[1] for key in range(16)]
expect("delay mode: pad n stores the value n - 1 (pads 1-16)", got,
       [[("set", 1, k)] for k in range(16)])
for mode, name, n in ((1, "reverb", 15), (3, "side chain", 8)):
    st["mode"] = mode
    got = [run(HANDLER, THIS, key)[1] for key in range(16)]
    expect(f"{name} mode: pads 1-{n} store 0..{n - 1}, the others do nothing", got,
           [[("set", mode - 1, k)] for k in range(n)] + [[]] * (16 - n))

# The range check of the store (FUN_6000F694(ctx, id, value) -> 1 = in range)
check = lambda i, v: run(RANGE_CHECK, 0, i, v & 0xFFFFFFFF)[0]
expect("range check, delay type: -1..15 in, 16 out",
       [check(0x8A, v) for v in (-2, -1, 0, 8, 15, 16)], [0, 1, 1, 1, 1, 0])
expect("range check, reverb type: -1..14 in, 15 out",
       [check(0x89, v) for v in (-2, -1, 0, 8, 14, 15)], [0, 1, 1, 1, 1, 0])
expect("range check, side chain type: 8 still out", (check(0x8B, 7), check(0x8B, 8)), (1, 0))

# The callback: value -> type
types = [run(FN, 0, v)[1] for v in range(16)]
expect(f"callback: values 0..7 -> types 0..7, 8..15 -> {PICK}", types,
       [[("type", 0, t)] for t in list(range(8)) + PICK])
expect("callback, mode 1: mapped too", run(FN, 1, 14)[1], [("type", 1, PICK[6])])
expect("callback: -1 and 16 go on unchanged", (run(FN, 0, 0xFFFFFFFF)[1], run(FN, 0, 16)[1]),
       ([("type", 0, 0xFFFFFFFF)], [("type", 0, 16)]))

# The stock reverb callback for the 15 types: its seven setters and the last call get the words of
# the preset record, and each word is a valid index of its setter's table (FINDINGS section 10).
RV_CB, RV_GATE, RV_TABLE = 0x600210C8, 0x600211A8, 0x60068BC0
RV_STATE = struct.unpack_from("<I", img, 0x21154)[0]      # the current reverb type, read by GATE
LIMITS = (9, None, 17, 14, 10, 47, 1, 1)
presets = [struct.unpack_from("<8I", img, RV_TABLE - 0x60000000 + 32 * t) for t in range(15)]
got = [run(RV_CB, 0, t)[1] for t in range(15)]
expect("reverb callback: types 0..14 send the words of their preset", got,
       [[("rv", i, w) for i, w in enumerate(p)] for p in presets])
expect("reverb presets 0..14: every word inside its setter's table",
       [t for t, p in enumerate(presets) if any(m is not None and w > m for w, m in zip(p, LIMITS))], [])
def gate(t):
    st["write"](RV_STATE, t)
    return run(RV_GATE, 0, 100)[1]
expect("reverb GATE: types 8..14 as the plain reverbs (type 0), type 15 would do nothing",
       ([gate(t) == gate(0) == [("gate", 100)] for t in range(8, 15)], gate(15)), ([True] * 7, []))

if len(ARGS) > 1:          # the stock image: the reason for the patch
    _, st0, run0 = machine(ARGS[1])
    st0["mode"] = 2
    got = [run0(HANDLER, THIS, key)[1] for key in range(16)]
    expect("stock image, delay mode: pads 9-16 do nothing", got,
           [[("set", 1, k)] for k in range(8)] + [[]] * 8)
    st0["mode"] = 1
    got = [run0(HANDLER, THIS, key)[1] for key in range(16)]
    expect("stock image, reverb mode: pads 9-16 do nothing", got,
           [[("set", 0, k)] for k in range(8)] + [[]] * 8)
print("FAILED" if fails else "ALL PASS"); sys.exit(1 if fails else 0)
