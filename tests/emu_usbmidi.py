#!/usr/bin/env python3
"""Emulate the USB MIDI send with and without the add-on (patches/usbmidi, docs/USBMIDI.md).

  python3 tests/emu_usbmidi.py work/patched_usbmidi/appA.bin [work/patched_stock/appA.bin]

The firmware's own send functions and USB interrupt handler run against a model of the USB FIFO (two
banks of 16 packets) and of a computer that reads a bank each millisecond, or reads nothing. Without a second image,
the stock behaviour is run from the first one, with the two hook sites put back. The model of the FIFO is
a guess from the code: the timing on the unit is a separate check.
"""
import json, os, struct, sys
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
from unicorn.arm_const import *

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import tr8patch as T

BASE, RUN, IMG, RET = 0x60000000, 0x01000400, 0x601265EC, 0x7000F000
IO, RING, ONE, MANY = 0x40010000, 0x60129A34, 0x600087C6, 0x600087E0
IRQ, GET_TIM, WAIT, SIGNAL = 0x6012EF7E - IMG + RUN, 0x6004BA2A, 0x6004BA5C, 0x60127394 - IMG + RUN
SITES = (0x600087CA, 0x600087E6)
img = open(sys.argv[1], "rb").read()
stock = bytearray(open(sys.argv[2], "rb").read() if len(sys.argv) > 2 else img)
for s in SITES:
    stock[s - BASE:s - BASE + 4] = T.thumb_bl(s, 0x600087A4)
fails = 0


def check(name, ok, got=""):
    global fails
    fails += not ok
    print(("PASS " if ok else "FAIL ") + name + (f"  [{got}]" if got != "" else ""))


class Unit:
    def __init__(self, image):
        self.uc = uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        for a, n in ((BASE, 0x400000), (0x20000000, 0x20000), (0x01000000, 0x20000), (0x40000000, 0x100000),
                     (0x42000000, 0x200000), (0x70000000, 0x10000), (0xE0000000, 0x10000)):   # 0x42: bit-band
            uc.mem_map(a, n)
        uc.mem_write(BASE, bytes(image))
        uc.mem_write(RUN, bytes(image[IMG - BASE:IMG - BASE + 0xA274]))
        uc.mem_write(RET, b"\xfe\xe7")
        self.ms, self.waited, self.reading, self.got, self.plugged = 0, 0, True, [], True
        self.banks, self.staged, self.signal, self.parked, self.flushes, self.busy = [], [], False, None, 0, False
        self.io(0x210, 64 << 19)
        self.io(0x11C, 1 << 28)
        uc.mem_write(RING, struct.pack("<BxxxIIB", 1, 0x20004514, 0x20004514, 0))
        uc.hook_add(UC_HOOK_CODE, self.code)
        uc.hook_add(UC_HOOK_MEM_WRITE, self.write, begin=IO, end=IO + 0xFFF)
        uc.hook_add(UC_HOOK_MEM_READ, self.read, begin=IO, end=IO + 0xFFF)

    def io(self, off, v=None):
        if v is None:
            return struct.unpack("<I", self.uc.mem_read(IO + off, 4))[0]
        self.uc.mem_write(IO + off, struct.pack("<I", v))

    def read(self, uc, _t, addr, _n, _v, _d):
        if addr - IO == 0x124:
            self.io(0x124, 4 if len(self.banks) < 2 else 0)
        if addr - IO == 8:
            self.io(8, 0x100000 if self.plugged else 0)

    def write(self, uc, _t, addr, _n, v, _d):
        off = addr - IO
        if off == 0x190:
            self.staged.append(v & 0xFFFFFFFF)
        elif off == 0x124:                                  # commit what was written to the port
            assert len(self.banks) < 2 and len(self.staged) <= 16
            self.banks.append(self.staged)
            self.staged = []
        elif off == 0x120 and v & 0x8000:                   # clear the FIFO
            self.banks, self.staged = [], []

    def code(self, uc, a, _n, _d):
        if a == 0x600087A4 and not self.plugged:
            self.ret(0)
        elif a == 0x600087A4:
            self.ret(1)
        elif a == GET_TIM:
            uc.mem_write(uc.reg_read(UC_ARM_REG_R0), struct.pack("<II", 0, self.ms))
            self.ret(0)
        elif a == SIGNAL:
            self.signal = True
            self.ret(0)
        elif a == WAIT:                                     # leave the emulation, run the time, come back
            self.parked = uc.reg_read(UC_ARM_REG_R1)
            uc.emu_stop()
        elif a == 0x600521D8:
            self.flushes += 1

    def ret(self, v):
        self.uc.reg_write(UC_ARM_REG_R0, v)
        self.uc.reg_write(UC_ARM_REG_PC, self.uc.reg_read(UC_ARM_REG_LR))

    def irq(self):
        """The USB interrupt, while it is enabled (mask bit 0x10 clear) and a bank is free."""
        for _ in range(8):
            if self.io(0x14) & 0x10 or len(self.banks) >= 2:
                return
            ctx = self.uc.context_save()
            self.run(IRQ, (), 0x7000C000)
            self.uc.context_restore(ctx)

    def tick(self):
        self.ms += 1
        if self.reading and self.plugged and self.banks:
            self.got += self.banks.pop(0)
        self.irq()

    def run(self, fn, args, sp):
        uc = self.uc
        for i, v in enumerate(args):
            uc.reg_write(UC_ARM_REG_R0 + i, v)
        uc.reg_write(UC_ARM_REG_SP, sp)
        uc.reg_write(UC_ARM_REG_LR, RET | 1)
        pc = fn
        while True:
            self.parked = None
            uc.emu_start(pc | 1, RET, count=100000)
            if self.parked is None:
                break
            limit, ctx, n, self.signal = self.parked, uc.context_save(), 0, False
            while not self.signal and n < limit:
                self.tick()
                n += 1
            self.waited += n
            ok = self.signal
            uc.context_restore(ctx)
            uc.reg_write(UC_ARM_REG_R0, 0 if ok else 0xFFFFFFCE)       # E_TMOUT
            pc = uc.reg_read(UC_ARM_REG_LR) & ~1
        assert uc.reg_read(UC_ARM_REG_PC) == RET, hex(uc.reg_read(UC_ARM_REG_PC))
        return uc.reg_read(UC_ARM_REG_R0)

    def send(self, packets):
        self.uc.mem_write(0x70001000, b"".join(struct.pack("<I", p) for p in packets))
        if len(packets) == 1:
            r = self.run(ONE, (0, 0x70001000), 0x7000E000)
        else:
            r = self.run(MANY, (0, 0x70001000, len(packets)), 0x7000E000)
        self.irq()
        return r

    def play(self, secs, n0=0, every=10):
        """A packet each `every` ms (MIDI clock on two ports at 125 BPM is about 100 a second); the longest wait."""
        worst, end, k = 0, self.ms + int(secs * 1000), 0
        while self.ms < end:
            w = self.waited
            self.send([n0 + k])
            worst = max(worst, self.waited - w)
            k += 1
            for _ in range(every):
                self.tick()
        return worst, k


sym = json.load(open(os.path.join(ROOT, "patches/usbmidi/payload.json")))["symbols"]["um_ready"]
for s in SITES:
    check(f"hook at 0x{s:08X} calls um_ready", img[s - BASE:s - BASE + 4] == T.thumb_bl(s, sym & ~1))

for name, image in (("stock", stock), ("patched", img)):
    new = name == "patched"
    u = Unit(image)
    worst, n = u.play(5)
    check(f"{name}, the computer reads: every packet arrives, in order, without a wait", worst == 0 and u.got == list(range(n)),
          f"{len(u.got)} of {n}")
    u.got = []
    u.send(list(range(1000, 1087)))
    burst = u.waited
    for _ in range(50):
        u.tick()
    check(f"{name}, the computer reads: 87 packets at once (a long SysEx) arrive whole", u.got == list(range(1000, 1087)),
          f"waited {burst} ms")
    u = Unit(image)
    u.reading = False
    worst, n = u.play(20)
    if new:
        check("patched, nobody reads for 20 s: no wait at all", u.waited == 0, f"{u.waited} ms")
    else:
        check("stock, nobody reads for 20 s: the bug is there, waits of 200 ms", worst == 200, f"{u.waited} ms in all, longest {worst}")
    u.reading, u.got = True, []
    worst, n = u.play(2, 50000)
    fresh = [p for p in u.got if p >= 50000]
    check(f"{name}, the computer starts to read: the clock is back, in order", worst == 0 and fresh == list(range(50000, 50000 + n)),
          f"{len(fresh)} of {n}, {len(u.got) - len(fresh)} old packets first")
    if new:
        u = Unit(image)
        u.reading = False
        worst, n = u.play(5, every=2)
        check("patched, nobody reads, 500 packets a second (knobs): no wait", u.waited == 0, f"{u.waited} ms")
        u = Unit(image)
        u.play(1)
        u.plugged = False
        check("patched, USB not ready: nothing is sent", u.send([7]) == 0 and not u.staged)
        for _ in range(5000):
            u.tick()
        u.plugged, u.got = True, []
        worst, n = u.play(1, 90000)
        check("patched, USB back: the packets arrive", worst == 0 and len([p for p in u.got if p >= 90000]) == n)
        u = Unit(image)
        u.uc.reg_write(UC_ARM_REG_BASEPRI, 0)
        u.reading = False
        u.play(1)
        check("patched: BASEPRI is as before", u.uc.reg_read(UC_ARM_REG_BASEPRI) == 0)
        u = Unit(image)                                     # a computer that pauses for less than the limits
        for k in range(200):
            u.reading = k % 10 != 0
            u.send([k])
            for _ in range(8):
                u.tick()
        u.reading = True
        for _ in range(20):
            u.tick()
        check("patched, a computer that misses 8 ms now and then: nothing is lost", u.got == list(range(200)), f"{len(u.got)} of 200")
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(fails > 0)
