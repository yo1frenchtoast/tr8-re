#!/usr/bin/env python3
"""Emulate the effects-by-MIDI-CC hook (patches/fxcc/fxcc.c, docs/FXCC.md) in the patched image.

  python3 tests/emu_fxcc.py work/patched_fxcc/appA.bin [--efx]

The hook runs with the firmware's own parameter code: the getter context FUN_6000F80E, the
write context FUN_6000F9E0 and the write FUN_6000FA2C -> FUN_6000F920 with its range check.
Stubs: the change notification FUN_60010166(dispatcher, id) of FUN_6000F920, the commit
FUN_6000FA20 and the stock CC receive FUN_60004966 record their calls; FUN_6000066E, the
message post of FUN_6000F920 (an RTOS call), returns at once; FUN_60050F70 (it builds the
dispatcher object on its first call) returns that object, 0x601264C8. The values are read back from the parameter areas in RAM (area 2 =
Efx, area 3 = kit, slot 0). --efx: the image also has the efx patch (delay type range -1..15, reverb -1..14).
"""
import json, os, struct, sys
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EFX = "--efx" in sys.argv
pay = json.load(open(os.path.join(ROOT, "patches/fxcc/payload_efx_fxcc.json" if EFX
                                  else "patches/fxcc/payload.json")))
FN = pay["symbols"]["fxcc_receive"]
COMMIT, STOCK_CC, SITE, POST, NOTIFY = 0x6000FA20, 0x60004966, 0x600050CA, 0x6000066E, 0x60010166
DISPATCHER = 0x60050F70
BANK0 = {2: 0x60143F38, 3: 0x60144004}           # slot 0 of area 2 (Efx) and 3 (kit)
FIRST = {2: 0x89, 3: 0x8C}

img = open(sys.argv[1], "rb").read()
uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
uc.mem_map(0x60000000, 0x00400000); uc.mem_write(0x60000000, img)
uc.mem_map(0x70000000, 0x10000); uc.mem_write(0x7000F000, b"\xfe\xe7")
calls = []
def hook(uc, addr, size, _):
    if addr == DISPATCHER:
        uc.reg_write(UC_ARM_REG_R0, 0x601264C8)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR) | 1)
    elif addr == POST:
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR) | 1)
    elif addr == NOTIFY:
        calls.append(("notify", uc.reg_read(UC_ARM_REG_R1)))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR) | 1)
    elif addr in (COMMIT, STOCK_CC):
        r0 = uc.reg_read(UC_ARM_REG_R0)
        calls.append(("commit",) if addr == COMMIT else ("stock", *uc.mem_read(r0, 4)))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR) | 1)
uc.hook_add(UC_HOOK_CODE, hook)

def val(area, gid):
    return struct.unpack("<i", uc.mem_read(BANK0[area] + 4 * (gid - FIRST[area]), 4))[0]
def setval(area, gid, v):
    uc.mem_write(BANK0[area] + 4 * (gid - FIRST[area]), struct.pack("<i", v))
def cc(n, v):
    uc.mem_write(0x70008000, bytes([0xBB, 0, n, v]))
    uc.reg_write(UC_ARM_REG_R0, 0x70008000)
    uc.reg_write(UC_ARM_REG_SP, 0x7000E000); uc.reg_write(UC_ARM_REG_LR, 0x7000F001)
    calls.clear(); uc.emu_start(FN | 1, 0x7000F000, count=200000)
    return list(calls)

fails = 0
def expect(name, got, want):
    global fails; ok = got == want; fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name}: {got}" + ("" if ok else f"  (want {want})"))

def bl_target(addr):
    h1, h2 = struct.unpack_from("<HH", img, addr - 0x60000000)
    s = (h1 >> 10) & 1; j1 = (h2 >> 13) & 1; j2 = (h2 >> 11) & 1
    off = (s << 24) | ((1 - (j1 ^ s)) << 23) | ((1 - (j2 ^ s)) << 22) | ((h1 & 0x3FF) << 12) | ((h2 & 0x7FF) << 1)
    return addr + 4 + (off - (1 << 25) if s else off)
expect("the CC receive call (0x600050CA) goes to the hook", bl_target(SITE), FN & ~1)

# Effect types: CC 102, 103, 104 = ids 0x89, 0x8A, 0x8B (area 2)
for n, gid in ((102, 0x89), (103, 0x8A), (104, 0x8B)):
    for a, gid2 in ((2, 0x89), (2, 0x8A), (2, 0x8B)):
        setval(a, gid2, 0)
    got = cc(n, 5)
    expect(f"CC {n} 5: id {gid:#x} = 5, notified, one commit, the others unchanged",
           (val(2, gid), got, sorted(val(2, g) for g in (0x89, 0x8A, 0x8B))),
           (5, [("notify", gid), ("commit",)], [0, 0, 5]))
setval(2, 0x8A, 3)
expect("same value again: nothing written, no commit (no reload of the effect)", cc(103, 3), [])
top = 14 if EFX else 7
cc(102, top)
expect(f"CC 102 {top}: the last reverb type ({'efx range -1..14' if EFX else 'stock range -1..7'})", val(2, 0x89), top)
setval(2, 0x89, 0)
expect(f"CC 102 {top + 1}: out of range, the value stays", (cc(102, top + 1), val(2, 0x89)), ([("commit",)], 0))
setval(2, 0x8A, 0)
cc(103, 15)
expect(f"CC 103 15: delay type {'15 (efx range -1..15)' if EFX else 'unchanged (stock range -1..7)'}",
       val(2, 0x8A), 15 if EFX else 0)
setval(2, 0x8A, 0)
cc(103, 16)
expect("CC 103 16: out of range in both, unchanged", val(2, 0x8A), 0)

# Sends: delay CC 105-115 -> _SE 0xB8-0xC2, reverb CC 116-119 + 72-78 -> _GR 0xAD-0xB7 (area 3)
SE = {105 + i: 0xB8 + i for i in range(11)}
GR = {**{116 + i: 0xAD + i for i in range(4)}, **{72 + i: 0xB1 + i for i in range(7)}}
for name, table in (("delay", SE), ("reverb", GR)):
    ok_off = ok_on = True
    for n, gid in table.items():
        for g in range(0xAD, 0xC3):
            setval(3, g, 1)
        cc(n, 63)
        ok_off &= val(3, gid) == 0 and sum(val(3, g) for g in range(0xAD, 0xC3)) == 21
        cc(n, 64)
        ok_on &= val(3, gid) == 1 and sum(val(3, g) for g in range(0xAD, 0xC3)) == 22
    expect(f"{name} sends: value 63 turns off only its instrument's send", ok_off, True)
    expect(f"{name} sends: value 64 turns it on again", ok_on, True)
expect("CC 116 = BD reverb send, CC 72 = HT, CC 78 = RC; CC 105 = BD delay send, CC 115 = RC",
       (GR[116], GR[72], GR[78], SE[105], SE[115]), (0xAD, 0xB1, 0xB7, 0xB8, 0xC2))

# Every other CC goes to the stock receive, with the message unchanged
others = [n for n in range(128) if n not in SE and n not in GR and n not in (102, 103, 104)]
expect("every other CC (0-71, 79-101, 120-127) goes on to FUN_60004966 unchanged",
       all(cc(n, 77) == [("stock", 0xBB, 0, n, 77)] for n in others), True)
expect(f"{len(others)} CCs passed on", len(others), 128 - 3 - 22)
print("FAILED" if fails else "ALL PASS"); sys.exit(1 if fails else 0)
