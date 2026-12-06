#!/usr/bin/env python3
"""Emulate the hidden delay types feature (patches/efx/efx.c, docs/EFX.md) in the patched image.

  python3 tests/emu_efx_pads.py work/patched_efx/appA.bin [work/patched_stock/appA.bin]
      [--payload patches/fxcc/payload_efx_fxcc.json] [--pick 16,13,14,8,9,10,11,12]

Runs the firmware's own step pad handler FUN_6004DDF0 for the 16 pads, with two stubs: the edit
mode (FUN_6001B12E returns the mode) and the setter FUN_600186FA (records index and value). The
range comes from the patched parameter table, read by the firmware's own code. Then the range
check FUN_6000F694 and the delay type callback in the payload. With a stock image as second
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
    return img, st, run

fails = 0
def expect(name, got, want):
    global fails; ok = got == want; fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name}: {got}" + ("" if ok else f"  (want {want})"))

img, st, run = machine(ARGS[0])
rec = lambda i: struct.unpack_from("<4i", img, 0x5D3EC + 16 * i)[:3]
expect("range of id 0x8A (delay type): -1..15, default 0", rec(0x8A), (-1, 15, 0))
expect("ids 0x89 (reverb) and 0x8B (side chain) keep -1..7", (rec(0x89), rec(0x8B)), ((-1, 7, 0),) * 2)
expect("table word points to the payload", struct.unpack_from("<I", img, SLOT - 0x60000000)[0], FN | 1)
expect("pad table efx_pick in the image", list(img[SYMS["efx_pick"] - 0x60000000:][:8]), PICK)

# Pads in the delay type selection (edit mode 2 = Efx index 1 = id 0x8A)
st["mode"] = 2
got = [run(HANDLER, THIS, key)[1] for key in range(16)]
expect("delay mode: pad n stores the value n - 1 (pads 1-16)", got,
       [[("set", 1, k)] for k in range(16)])
for mode, name in ((1, "reverb"), (3, "side chain")):
    st["mode"] = mode
    got = [run(HANDLER, THIS, key)[1] for key in range(16)]
    expect(f"{name} mode: pads 1-8 store 0..7, pads 9-16 do nothing (stock)", got,
           [[("set", mode - 1, k)] for k in range(8)] + [[]] * 8)

# The range check of the store (FUN_6000F694(ctx, id, value) -> 1 = in range)
check = lambda i, v: run(RANGE_CHECK, 0, i, v & 0xFFFFFFFF)[0]
expect("range check, delay type: -1..15 in, 16 out",
       [check(0x8A, v) for v in (-2, -1, 0, 8, 15, 16)], [0, 1, 1, 1, 1, 0])
expect("range check, reverb type: 8 still out", (check(0x89, 7), check(0x89, 8)), (1, 0))

# The callback: value -> type
types = [run(FN, 0, v)[1] for v in range(16)]
expect(f"callback: values 0..7 -> types 0..7, 8..15 -> {PICK}", types,
       [[("type", 0, t)] for t in list(range(8)) + PICK])
expect("callback, mode 1: mapped too", run(FN, 1, 14)[1], [("type", 1, PICK[6])])
expect("callback: -1 and 16 go on unchanged", (run(FN, 0, 0xFFFFFFFF)[1], run(FN, 0, 16)[1]),
       ([("type", 0, 0xFFFFFFFF)], [("type", 0, 16)]))

if len(ARGS) > 1:          # the stock image: the reason for the patch
    _, st0, run0 = machine(ARGS[1])
    st0["mode"] = 2
    got = [run0(HANDLER, THIS, key)[1] for key in range(16)]
    expect("stock image, delay mode: pads 9-16 do nothing", got,
           [[("set", 1, k)] for k in range(8)] + [[]] * 8)
print("FAILED" if fails else "ALL PASS"); sys.exit(1 if fails else 0)
