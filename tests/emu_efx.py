#!/usr/bin/env python3
"""Emulate the effects probe (patches/efx/probe.c, docs/EFX.md) in the patched image.

  python3 tests/emu_efx.py work/patched_efx_probe/appA.bin

The stock delay type callback (FUN_600216E2) and the display (FUN_60015980) are stubs that
record their arguments: the test checks which type the firmware is given, not the sound.
"""
import json, os, struct, sys
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
pay = json.load(open(os.path.join(ROOT, "patches/efx/payload_probe.json")))
FN = pay["symbols"]["efx_delay_type"]
SLOT, STOCK, DISPLAY = 0x6007F260, 0x600216E2, 0x60015980

img = open(sys.argv[1], "rb").read()
uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
uc.mem_map(0x60000000, 0x00400000); uc.mem_write(0x60000000, img)
uc.mem_map(0x70000000, 0x10000); RET = 0x7000F000; uc.mem_write(RET, b"\xfe\xe7")
calls = []
def hook(uc, addr, size, _):
    if addr in (STOCK, DISPLAY):
        r0, r1 = (uc.reg_read(x) for x in (UC_ARM_REG_R0, UC_ARM_REG_R1))
        if addr == STOCK:
            calls.append(("type", r0, r1))
        else:
            calls.append(("text", bytes(uc.mem_read(r1, 4)).split(b"\0")[0].decode()))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR) | 1)
uc.hook_add(UC_HOOK_CODE, hook)
def call(mode, value):
    uc.reg_write(UC_ARM_REG_R0, mode); uc.reg_write(UC_ARM_REG_R1, value)
    uc.reg_write(UC_ARM_REG_SP, 0x7000E000); uc.reg_write(UC_ARM_REG_LR, RET | 1)
    calls.clear(); uc.emu_start(FN | 1, RET, count=10000); return list(calls)

fails = 0
def expect(name, got, want):
    global fails; ok = got == want; fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name}: {got}" + ("" if ok else f"  (want {want})"))

expect("table word points to the probe", struct.unpack_from("<I", img, SLOT - 0x60000000)[0], FN | 1)
for pad, t in enumerate([8, 9, 10, 11, 12, 13, 14, 16]):
    expect(f"pad {pad + 1}: type {t}, shown", call(0, pad), [("type", 0, t), ("text", f"d{t:02d}")])
expect("mode 1 (store only): mapped, nothing shown", call(1, 3), [("type", 1, 11)])
expect("value -1 goes to the firmware unchanged", call(0, 0xFFFFFFFF), [("type", 0, 0xFFFFFFFF)])
expect("value 8 goes to the firmware unchanged", call(0, 8), [("type", 0, 8)])
print("FAILED" if fails else "ALL PASS"); sys.exit(1 if fails else 0)
