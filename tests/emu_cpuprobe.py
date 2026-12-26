#!/usr/bin/env python3
"""Emulate the CPU probe (patches/cpuprobe/cpuprobe.c, docs/CPUPROBE.md) in the patched image.

  python3 tests/emu_cpuprobe.py work/patched_cpuprobe/appA.bin

Runs the firmware's own audio handler and scheduler idle loop, from the fast-code copy, with a model
of SysTick that counts one cycle per instruction. The figures are not those of the unit: the test
checks the accounting, the registers, and that the stock work is still done.
"""
import os, struct, sys
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
from unicorn.arm_const import *

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import json, cpuprobe
SYM = json.load(open(os.path.join(ROOT, "patches/cpuprobe/payload.json")))["symbols"]
FAST_IMG, FAST_RUN, FAST_LEN = 0x601264EC, 0x01000300, 0xA374
HANDLER, IDLE_LOOP, READY = 0x01005264, 0x01004CAA, 0x01010004
CSR, RVR, CVR = 0xE000E010, 0xE000E014, 0xE000E018
RET = 0x7000F000
CALLEE = [UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R7, UC_ARM_REG_R8,
          UC_ARM_REG_R9, UC_ARM_REG_R10, UC_ARM_REG_R11]

img = open(sys.argv[1], "rb").read()
uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
for a, n in ((0x60000000, 0x400000), (0x40000000, 0x200000), (0x70000000, 0x10000),
             (0x20000000, 0x10000), (0x01000000, 0x30000), (0xE0000000, 0x10000)):
    uc.mem_map(a, n)
uc.mem_write(0x60000000, img)
uc.mem_write(FAST_RUN, img[FAST_IMG - 0x60000000:FAST_IMG - 0x60000000 + FAST_LEN])   # the boot's copy
uc.mem_write(RET, b"\xfe\xe7")
r32 = lambda a: struct.unpack("<I", uc.mem_read(a, 4))[0]
w32 = lambda a, v: uc.mem_write(a, struct.pack("<I", v & 0xFFFFFFFF))

clock, stock, usb, extra = [0], [0], [0], {}
def code(_, addr, size, __):
    clock[0] += 1
    if addr == HANDLER:
        stock[0] += 1
    if addr in extra:
        clock[0] += extra[addr]()
uc.hook_add(UC_HOOK_CODE, code)
def tick(_, __, addr, *___):
    if addr == CVR:
        w32(CVR, -clock[0] & 0xFFFFFF if r32(CSR) & 1 else 0)
    elif addr == 0xE0001004:
        w32(addr, clock[0])
uc.hook_add(UC_HOOK_MEM_READ, tick, begin=0xE0000000, end=0xE000FFFF)
def usbw(_, __, addr, *___):
    usb[0] += 1
uc.hook_add(UC_HOOK_MEM_WRITE, usbw, begin=0x400101B8, end=0x400101BB)

def call(fn, r0=0, count=100000):
    for i, r in enumerate(CALLEE):
        uc.reg_write(r, 0x11110000 + i)
    uc.reg_write(UC_ARM_REG_R0, r0)
    uc.reg_write(UC_ARM_REG_SP, 0x7000E000); uc.reg_write(UC_ARM_REG_LR, RET | 1)
    uc.emu_start(fn | 1, RET, count=count)
    return (uc.reg_read(UC_ARM_REG_PC) == RET and uc.reg_read(UC_ARM_REG_SP) == 0x7000E000 and
            all(uc.reg_read(r) == 0x11110000 + i for i, r in enumerate(CALLEE)))

fails = 0
def expect(name, got, want):
    global fails; ok = got == want; fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name}: {got}" + ("" if ok else f"  (want {want})"))

STAT = SYM["cp_stat"]
rec = lambda: dict(zip(cpuprobe.FIELDS, struct.unpack("<16I", uc.mem_read(STAT, cpuprobe.SIZE))))

expect("audio handler pointer", hex(r32(0x60001CB8)), hex(SYM["cp_audio"] | 1))
expect("idle pointer, in the copy the kernel reads", hex(r32(0x6012AF40 - FAST_IMG + FAST_RUN)), hex(SYM["cp_idle"] | 1))
expect("record before the first window", (rec()["magic"], rec()["seq"], rec()["seq_end"]), (cpuprobe.MAGIC, 0, 0))

# the audio interrupt: the stock handler runs once per call, USB audio still gets its 14 words
expect("first call: registers and stack kept", call(SYM["cp_audio"]), True)
expect("SysTick on, core clock, no interrupt", (r32(CSR) & 7, r32(RVR)), (5, 0xFFFFFF))
w32(0x40010174, 0x0F000004); w32(0x4001016C, 8); w32(0x200000F4, 2)
w32(0x01010014, 4); w32(0x01010018, 1); w32(0x0101001C, 0x100)
usb[0] = 0; stock[0] = 0
expect("call with USB audio running: registers and stack kept", call(SYM["cp_audio"]), True)
expect("the stock handler ran once, 14 words to USB", (stock[0], usb[0]), (1, 14))
w32(0x40010174, 0); w32(0x4001016C, 0); w32(0x01010014, 0); w32(0x01010018, 0)

# the idle loop, run by the kernel's own code: it must come back when a task becomes ready
def irq_then_ready():                     # an interrupt of 300 cycles that makes a task ready
    irq_then_ready.n += 1
    if irq_then_ready.n == 50:
        w32(READY, 0x01010100)
        return 300
    return 0
irq_then_ready.n = 0
w32(READY, READY)                          # empty ready list
fn = SYM["cp_idle"] & ~1
import re
# hook the loop's clock read: the second read of SYST_CVR is inside the loop
reads = []
h = uc.hook_add(UC_HOOK_MEM_READ, lambda u, t, a, *x: reads.append(u.reg_read(UC_ARM_REG_PC)), begin=CVR, end=CVR + 3)
extra.clear(); call(fn, count=400)
loop_pc = max(set(reads), key=reads.count) & ~1
uc.hook_del(h)
extra[loop_pc] = irq_then_ready
uc.reg_write(UC_ARM_REG_R4, READY); uc.reg_write(UC_ARM_REG_R5, SYM["cp_idle"] | 1)
uc.reg_write(UC_ARM_REG_SP, 0x7000E000); uc.reg_write(UC_ARM_REG_LR, 0xFFFFFFFD)
t0 = clock[0]; stopped = 0x01004CBE       # 0x6012AEAA: the kernel saw a ready task
uc.emu_start(IDLE_LOOP | 1, stopped, count=100000)
expect("the kernel leaves its idle loop when a task is ready",
       (hex(uc.reg_read(UC_ARM_REG_PC)), hex(uc.reg_read(UC_ARM_REG_SP))), (hex(stopped), hex(0x7000E000)))
extra.clear()

# one full window: speed it up by shortening the count (the window is 96000 calls)
n = 0
while rec()["seq"] == 0 and n < 96010:
    if n % 1000 == 0:
        call(SYM["cp_idle"], count=200000)
    call(SYM["cp_audio"]); n += 1
r = rec()
expect("a record after 96000 periods", (r["seq"], r["seq_end"], r["calls"]), (1, 1, 96000))
expect("SysTick and CYCCNT agree", abs(r["cycles"] - r["cyccnt"]) < 0.001 * r["cycles"], True)
expect("audio time within the period", 0 < r["audio_min"] <= r["audio_sum"] / 96000 <= r["audio_max"] < r["period_max"], True)
expect("audio + idle fits in the window", 0 < r["idle"] < r["cycles"] - r["audio_sum"], True)
expect("one FM voice was timed twice", 0 < r["fm_again"] <= r["fm_first"] < 200, True)

# the interrupted turn is not idle time: 4096 turns with one interrupt of 5000 cycles in the middle
idle_total = lambda: idle_probe(None)
def idle_probe(cost):
    seen = [0]
    def once():
        seen[0] += 1
        return cost if cost and seen[0] == 100 else 0
    extra[loop_pc] = once
    a = clock[0]; ok = call(SYM["cp_idle"], count=400000); extra.clear()
    return ok, clock[0] - a
ok, spent = idle_probe(None)
expect("idle without an interrupt: it returns by itself", ok and 4096 < spent < 400000, True)
ok, spent2 = idle_probe(5000)
expect("idle returns at once after an interrupt", ok and 5000 < spent2 < 5000 + spent // 10, True)

# the tool's arithmetic: 200 MHz, 96 kHz, handler 25 %, idle 40 %
mk = lambda s: dict(zip(cpuprobe.FIELDS, (cpuprobe.MAGIC, 1, s, 96000, 200000000, 50000000, 400, 900, 2000,
                                          2200, 80000000, 14, 200000000, 90, 60, s)))
s = cpuprobe.summary([(float(i), mk(i + 1)) for i in range(5)])
expect("tool: clock, rate, shares, voices", (round(s["clock"]), round(s["rate"]), s["audio_share"], s["idle_share"],
       round(s["voices"], 2)), (200000000, 96000, 0.25, 0.4, 9.26))
try:
    cpuprobe.summary([(0.0, mk(1)), (2.0, mk(3))]); got = "accepted"
except ValueError:
    got = "refused"
expect("tool: a missed window", got, "refused")
expect("tool: a record being written", cpuprobe.parse(struct.pack("<16I", *{**mk(4), "seq_end": 3}.values())), None)
print("FAILED" if fails else "ALL PASS"); sys.exit(1 if fails else 0)
