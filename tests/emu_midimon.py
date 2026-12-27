#!/usr/bin/env python3
"""Emulate the MIDI monitor (patches/midimon/midimon.c, docs/MIDIMON.md) in the patched image.

  python3 tests/emu_midimon.py work/patched_midimon/appA.bin

It also calls the three trace hooks through the firmware's own code (the sound-engine thunk,
FUN_6000F920, Roland's printf) and checks the records. Each SysEx case puts a SysEx message into the firmware's receive ring (4-byte USB-MIDI packets, as the
MIDI assign task leaves it) and runs the stock dispatcher FUN_60007FE6 on it. The send function
FUN_60006C5A is a stub that records the reply. So the test runs the firmware's own dispatcher,
byte reader and Identity Reply code with the payload in place.
"""
import json, os, struct, sys
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_CODE
from unicorn.arm_const import UC_CPU_ARM_CORTEX_M3
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
                               UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
pay = json.load(open(os.path.join(ROOT, "patches/midimon/payload.json")))
FN = pay["symbols"]["midimon_sysex"]
DISPATCH, SEND, H207F, PACKETS = 0x60007FE6, 0x60006C5A, 0x60007F62, 0x60006D14
RING, SITE = 0x60129C64, 0x60007FF8
TCM_PATTERN = bytes((i * 7 + 3) & 0xFF for i in range(0x6250))
IRAM_PATTERN = bytes((i * 13 + 5) & 0xFF for i in range(0x28000))

img = open(sys.argv[1], "rb").read()
uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)   # M-profile: mrs primask, cpsid, ipsr
uc.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_M3)
uc.mem_map(0x60000000, 0x02000000); uc.mem_write(0x60000000, img)
uc.mem_map(0x01000000, 0x28000); uc.mem_write(0x01000000, IRAM_PATTERN)
uc.mem_map(0x20000000, 0x7000); uc.mem_write(0x20000000, TCM_PATTERN)
uc.mem_map(0x70000000, 0x10000); RET = 0x7000F000; uc.mem_write(RET, b"\xfe\xe7")
uc.mem_map(0xE000E000, 0x1000); uc.mem_write(0xE000E018, struct.pack("<I", 0x1234))   # SysTick VAL
sent, seen, reached = [], [], []
STUBS = {}           # address -> r0 to return: functions that the hook tests stop at
def hook(uc, addr, size, _):
    if addr in STUBS:
        reached.append((addr, [uc.reg_read(x) for x in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2,
                                                        UC_ARM_REG_R3, UC_ARM_REG_SP)]))
        uc.reg_write(UC_ARM_REG_R0, STUBS[addr])
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR) | 1)
        return
    if addr == SEND:
        r = [uc.reg_read(x) for x in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)]
        sent.append((bytes(uc.mem_read(r[0], r[1])), r[2], r[3]))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR) | 1)
    elif addr == H207F:
        seen.append("207f")
uc.hook_add(UC_HOOK_CODE, hook)

def ring(msg):
    """The message as USB-MIDI packets: CIN 4 = start/continue, 5/6/7 = end with 1/2/3 bytes."""
    words = []
    for i in range(0, len(msg), 3):
        chunk = msg[i:i + 3]
        cin = 4 if i + 3 < len(msg) else 4 + len(chunk)
        words.append(struct.unpack("<I", bytes([cin]) + chunk + bytes(3 - len(chunk)))[0])
    words += [0xDEAD00F7] * 8                      # stale packets after the message
    return struct.pack("<II", len(words), 0) + b"".join(struct.pack("<I", w) for w in words)

def run(fn, *args, count=200000, sp=0x7000E000):
    for reg, v in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args):
        uc.reg_write(reg, v)
    uc.reg_write(UC_ARM_REG_SP, sp); uc.reg_write(UC_ARM_REG_LR, RET | 1)
    uc.emu_start(fn | 1, RET, count=count)
    return uc.reg_read(UC_ARM_REG_R0)

def dispatch(msg, ports=4):
    uc.mem_write(RING, bytes(0x40C)); uc.mem_write(RING, ring(bytes(msg)))
    sent.clear(); seen.clear()
    run(DISPATCH, RING, 3, ports)
    return list(sent)

fails = 0
def expect(name, got, want):
    global fails; ok = got == want; fails += not ok
    show = lambda v: v.hex(" ") if isinstance(v, bytes) else v
    print(f"{'PASS' if ok else 'FAIL'} {name}: {show(got)}" + ("" if ok else f"  (want {show(want)})"))

H = bytes([0xF0, 0x7D, 0x54, 0x38])
def addr7(a): return bytes((a >> s) & 0x7F for s in (28, 21, 14, 7, 0))
def read_req(a, n): return H + b"\x02" + addr7(a) + bytes([n]) + b"\xF7"
def read_rep(a, data):
    return H + b"\x42" + addr7(a) + bytes([len(data)]) + \
        b"".join(bytes([b >> 4, b & 15]) for b in data) + b"\xF7"
def err(cmd, code): return H + bytes([0x7F, cmd, code, 0xF7])
def one(msg, ports=4):
    s = dispatch(msg, ports)
    return s[0][0] if len(s) == 1 else s

# The hook site and the stock path
sys.path.insert(0, os.path.join(ROOT, "tools")); from tr8patch import thumb_bl
expect("site 0x60007FF8 calls the payload", img[SITE - 0x60000000:SITE - 0x60000000 + 4],
       thumb_bl(SITE, FN & ~1))
expect("RTOS pool start moved to 0x602A2988 (above the monitor)",
       hex(struct.unpack_from("<I", img, 0x600104A8 - 0x60000000)[0]), "0x602a2988")
end = max(r["addr"] + len(r["data"]) // 2 for r in pay["regions"])
expect("payload inside the image (grown), below the pool", (len(img) >= end - 0x60000000,
       end <= 0x602A2988), (True, True))
SYM = pay["symbols"]
TRACE = SYM["mm_trace"]
NREC = 160
expect(f"trace header in the image: TRCE, version 1, 8 words, {NREC} records, seq 0, mask = kind 3",
       struct.unpack_from("<6I", img, TRACE - 0x60000000), (0x45435254, 1, 8, NREC, 0, 8))
from tr8patch import thumb_mov16
expect("sound-engine thunk jumps to mm_tr_dsp", img[0x4BCBE:0x4BCC6],
       thumb_mov16(12, SYM["mm_tr_dsp"] & 0xFFFF) + thumb_mov16(12, SYM["mm_tr_dsp"] >> 16, True))
expect("parameter write site 0x6000F930 calls mm_tr_prm", img[0xF930:0xF934],
       thumb_bl(0x6000F930, SYM["mm_tr_prm"] & ~1))
expect("printf site 0x60049F8E calls mm_tr_txt", img[0x49F8E:0x49F92],
       thumb_bl(0x60049F8E, SYM["mm_tr_txt"] & ~1))
identity = bytes.fromhex("F0 7E 10 06 02 41 7D 02 00 00 00 03 01 00 F7")
expect("Identity Request: stock reply, same port", dispatch(bytes.fromhex("F0 7E 7F 06 01 F7")),
       [(identity, 3, 4)])
expect("Identity Request: FUN_60007F62 still runs", seen, ["207f"])
expect("other SysEx (Yamaha id): no reply", dispatch(bytes.fromhex("F0 43 10 4C 00 00 7E 00 F7")), [])
expect("other SysEx: FUN_60007F62 still runs", seen, ["207f"])
expect("7D but not 'T8': passed on, no reply", dispatch(H[:3] + b"\x39\x01\xF7"), [])
expect("7D but not 'T8': FUN_60007F62 runs", seen, ["207f"])

# Ping
expect("ping: version 3", dispatch(H + b"\x01\xF7", ports=1), [(H + b"\x41\x03\xF7", 3, 1)])
expect("ping: FUN_60007F62 not called", seen, [])
expect("ping with an extra byte", one(H + b"\x01\x00\xF7"), err(1, 1))

# Read
img_at = lambda a, n: img[a - 0x60000000:a - 0x60000000 + n]
for a, n in [(0x60000000, 4), (0x60007FE6, 32), (0x601309E0 - 1, 1)]:
    expect(f"read {n} at {a:#x} (image)", one(read_req(a, n)), read_rep(a, img_at(a, n)))
args = bytearray(img_at(0x6007E05C, 16)); args[0] = 3; args[12:16] = struct.pack("<I", 4)
expect("read 16 at 0x6007E05C: the dispatcher's arguments 3 and ports 4", one(read_req(0x6007E05C, 16)),
       read_rep(0x6007E05C, bytes(args)))
expect("read 32 at 0x20000000 (TCM)", one(read_req(0x20000000, 32)), read_rep(0x20000000, TCM_PATTERN[:32]))
expect("read 8 at 0x20006248 (TCM end)", one(read_req(0x20006248, 8)), read_rep(0x20006248, TCM_PATTERN[0x6248:0x6250]))
expect("read 16 at 0x01020010 (internal RAM)", one(read_req(0x01020010, 16)),
       read_rep(0x01020010, IRAM_PATTERN[0x20010:0x20020]))
uc.mem_write(0x61FFFFE0, bytes(range(32)))
expect("read 32 at 0x61FFFFE0 (SDRAM end)", one(read_req(0x61FFFFE0, 32)), read_rep(0x61FFFFE0, bytes(range(32))))

# Refused reads
for a, n, why in [(0x03000000, 4, "serial flash window"), (0x40029800, 4, "MIDI UART register"),
                  (0x02003000, 4, "ROM table"), (0x20006249, 8, "crosses the TCM end"),
                  (0x61FFFFE1, 32, "crosses the SDRAM end"), (0x01028000, 1, "after internal RAM"),
                  (0xE000ED00, 4, "system control space")]:
    expect(f"read {a:#x} ({why}): error 2", one(read_req(a, n)), err(2, 2))
expect("read 0 bytes: error 1", one(read_req(0x60000000, 0)), err(2, 1))
expect("read 33 bytes: error 1", one(read_req(0x60000000, 33)), err(2, 1))
expect("read, a4 = 0x10: error 1", one(H + b"\x02\x10\x00\x00\x00\x00\x04\xF7"), err(2, 1))
expect("read, short: error 1", one(H + b"\x02\x06\x00\x00\x00\x04\xF7"), err(2, 1))
expect("unknown command 07: error 3", one(H + b"\x07\xF7"), err(7, 3))
# Button (06): the event that the switch driver's callback posts, then the panel's own pop routine on that event
POST, PRESS, RELEASE, POP, HMI = 0x60001A2E, 0x60013CE0, 0x60013BC2, 0x6001406C, 0x60013CBA
def button(i, st):
    STUBS.update({POST: 0}); reached.clear()
    r = one(H + bytes([6, i, st]) + b"\xF7")
    ev = [bytes(uc.mem_read(a[0], 2)) for f, a in reached if f == POST]
    del STUBS[POST]
    if len(ev) != 1:
        return r, ev, None
    STUBS.update({PRESS: 0, RELEASE: 0, HMI: 0}); reached.clear()
    uc.mem_write(0x7000A000, ev[0] + b"\xAA\x55")
    run(POP, 0, 0x7000A000)
    got = [(f, a[0]) for f, a in reached if f != HMI]
    for f in (PRESS, RELEASE, HMI):
        del STUBS[f]
    return r, ev, got
for i in (0, 0x0F, 0x16, 0x21, 0x2E):
    expect(f"button {i:#x} press: one event, and the panel's press function gets the id", button(i, 1),
           (H + bytes([0x46, i, 1, 0xF7]), [bytes([2, i])], [(PRESS, i)]))
    expect(f"button {i:#x} release: the same with the release function", button(i, 0),
           (H + bytes([0x46, i, 0, 0xF7]), [bytes([1, i])], [(RELEASE, i)]))
for bad in (b"\x06\x2F\x01", b"\x06\x7F\x01", b"\x06\x00\x02", b"\x06\x00", b"\x06\x00\x01\x00", b"\x06"):
    STUBS[POST] = 0; reached.clear()
    r = one(H + bad + b"\xF7")
    expect(f"button: bad request {bad.hex()} posts nothing, error 1", (r, reached[:]), (err(6, 1), []))
    del STUBS[POST]
expect("no command: error 1", one(H + b"\xF7"), err(0, 1))
expect("no F7 in 16 bytes: error 1", one(H + b"\x02" + bytes(20) + b"\xF7"), err(0, 1))

# Fast read (03): 7 bytes per group, a first byte with their bit 7
def fast_req(a, n): return H + b"\x03" + addr7(a) + bytes([n >> 7, n & 0x7F]) + b"\xF7"
def unpack(p):
    out = bytearray()
    for i in range(0, len(p), 8):
        g = p[i:i + 8]
        out += bytes(b | ((g[0] >> k) & 1) << 7 for k, b in enumerate(g[1:]))
    return bytes(out)
def fast(a, n):
    r = one(fast_req(a, n))
    if not isinstance(r, bytes) or r[:5] != H + b"\x43" or r[5:12] != fast_req(a, n)[5:12]:
        return r
    return unpack(r[12:-1])
for a, n, want in [(0x60000000, 1, img_at(0x60000000, 1)), (0x60007FE6, 7, img_at(0x60007FE6, 7)),
                   (0x60007FE6, 8, img_at(0x60007FE6, 8)), (0x60000000, 203, img_at(0x60000000, 203)),
                   (0x01020010, 100, IRAM_PATTERN[0x20010:0x20074]),
                   (0x20006250 - 203, 203, TCM_PATTERN[-203:])]:
    expect(f"fast read {n} at {a:#x}", fast(a, n), want)
expect("fast read: every byte value survives the packing", fast(0x61FFFF00, 203) ==
       bytes(uc.mem_read(0x61FFFF00, 203)), True)
uc.mem_write(0x61FFFF00, bytes(range(256)))
expect("fast read 203 bytes 0x00..0xCA", fast(0x61FFFF00, 203), bytes(range(203)))
uc.mem_write(0x61FFFF00, bytes(range(255, -1, -1)))
expect("fast read 203 bytes 0xFF..0x35", fast(0x61FFFF00, 203), bytes(range(255, 52, -1)))
expect("fast read 0 bytes: error 1", one(fast_req(0x60000000, 0)), err(3, 1))
expect("fast read 204 bytes: error 1", one(fast_req(0x60000000, 204)), err(3, 1))
expect("fast read, crosses the TCM end: error 2", one(fast_req(0x20006250 - 202, 203)), err(3, 2))
expect("fast read, serial flash window: error 2", one(fast_req(0x03000000, 8)), err(3, 2))
expect("fast read, short: error 1", one(H + b"\x03\x06\x00\x00\x00\x00\x08\xF7"), err(3, 1))

# Trace: address (04) and mask (05)
expect("trace address", one(H + b"\x04\xF7"), H + b"\x44" + addr7(TRACE) + b"\xF7")
def mask(m): return one(H + b"\x05" + addr7(m) + b"\xF7")
word = lambda a: struct.unpack("<I", uc.mem_read(a, 4))[0]
expect("mask 0xFFFFFFFF keeps the kinds 1-5 and bit 8", (mask(0xFFFFFFFF), word(TRACE + 20)),
       (H + b"\x45" + addr7(0x13E) + b"\xF7", 0x13E))
expect("mask, short: error 1", one(H + b"\x05\x00\xF7"), err(5, 1))

def record(seq):
    r = struct.unpack("<8I", uc.mem_read(TRACE + 32 + 32 * ((seq - 1) % NREC), 32))
    return r
def last():
    return record(word(TRACE + 16))

# Kind 1: the thunk logs, then jumps on with the registers it got
DSP = 0x01007752
STUBS[DSP] = 0x77
mask(0x08)
seq0 = word(TRACE + 16)
r0 = run(0x6004BCBE, 11, 22, 33, 44)
expect("kind 1 off: the thunk still reaches 0x01007752, no record",
       (reached[-1][0], reached[-1][1][:4], word(TRACE + 16) - seq0, r0), (DSP, [11, 22, 33, 44], 0, 0x77))
mask(0x0E)
reached.clear()
r0 = run(0x6004BCBE, 11, 22, 33, 44)
expect("kind 1: same registers and stack at 0x01007752", (reached[-1][1], r0),
       ([11, 22, 33, 44, 0x7000E000], 0x77))
expect("kind 1: the record", last(), (seq0 + 1, 1, 22, 33, 44, RET | 1, 0x1234, 0))
# The firmware's own accent-row setter (MIDI note 12): it writes P[0x20] and calls the thunk
P = 0x6014A164
uc.mem_write(P, struct.pack("<I", 0x5A))
reached.clear()
run(0x60026B48, P, 0, 0xFFFF)
rec = last()
expect("FUN_60026B48(P, 0, 0xFFFF): P[0x20] = 0xFFFF, one kind-1 record from inside it",
       (word(P + 0x80), rec[1], rec[2], 0x60026B48 < rec[5] < 0x60026B6E), (0xFFFF, 1, 0x5A, True))

# Kind 2: FUN_6000F920(ctx, id, value) logs, then calls FUN_6000F694(ctx)
STUBS[0x6000F694] = 0                      # "no": FUN_6000F920 then returns 0
CTX = 0x7000C000
uc.mem_write(CTX, struct.pack("<II", 0x7000C100, 0x00002501))
reached.clear()
run(0x6000F920, CTX, 0x82, 200)
# FUN_6000F694(ctx, id, value) is the range check: it reads r1 and r2, so the hook must hand on
# r0-r2 as FUN_6000F920 left them, and the same stack (on the unit a clobbered r1/r2 hung the boot)
expect("kind 2: FUN_6000F694 gets (ctx, id, value) and the stock stack",
       (reached[-1][0], reached[-1][1][:3], reached[-1][1][4]), (0x6000F694, [CTX, 0x82, 200], 0x7000E000 - 32))
rec = last()
expect("kind 2: the record (ctx + 4, id, value, caller)", rec[1:6], (2, 0x2501, 0x82, 200, RET | 1))

# Kind 5: the return addresses on the stack above FUN_6000F920's frame (mask bit 5)
A1 = 0x6001BD8C | 1     # after "bl 0x6000FA2C" at 0x6001BD88: kept
A2 = 0x6001BD8E | 1     # after a 16-bit cbz: not a call
A3 = 0x6001BD8C         # even: not a return address
A4 = 0x6000F934 | 1     # after the hooked "bl" at 0x6000F930: kept
SP0 = 0x01020000        # internal RAM (an allowed range), as a task stack
def chain_run(sp, words, m):
    uc.mem_write(sp - 32, bytes(min(32 + 4 * 140, 0x01028000 - (sp - 32))))
    uc.mem_write(sp, b"".join(struct.pack("<I", w) for w in words))
    mask(m)
    seq = word(TRACE + 16)
    run(0x6000F920, CTX, 0x82, 200, sp=sp)
    return [record(q) for q in range(seq + 1, word(TRACE + 16) + 1)]
recs = chain_run(SP0, [A1, A2, A3, 0x7000F001, A4], 0x24)
expect("kind 5: a kind-2 record, then the chain: calls only, nearest first",
       [r[1:8] for r in recs], [(2, 0x2501, 0x82, 200, RET | 1, 0x1234, 0), (5, A1, A4, 0, 0, 0, 0)])
recs = chain_run(SP0, [A1] * 8, 0x24)
expect("kind 5: at most 6 addresses", recs[-1][1:8], (5, A1, A1, A1, A1, A1, A1))
recs = chain_run(SP0, [A1, A4], 0x04)
expect("kind 5 off (mask 0x04): only the kind-2 record", [r[1] for r in recs], [2])
# sp near the end of internal RAM: the search stops at 0x01028000 (the emulator maps nothing
# above, so a read past it would stop the run with an error)
END = 0x01028000
recs = chain_run(END - 16, [A4, A1], 0x24)
expect("kind 5: never reads past the end of the allowed range", recs[-1][1:4], (5, A4, A1))
uc.mem_write(0x01020000 - 32, IRAM_PATTERN[0x20000 - 32:0x20000 + 4 * 140])
uc.mem_write(END - 48, IRAM_PATTERN[0x28000 - 48:])
mask(0x0E)                                 # back to the kinds the next tests expect

# Kind 3: Roland's printf logs its format and first arguments, then prints
VPRINT = 0x6004AC2C
STUBS[VPRINT] = 5
fmt = img.index(b"CTPrmPrmChg fifo full") + 0x60000000
reached.clear()
run(0x60049F84, fmt, 7, 8, 9)
va = reached[-1][1][2]
expect("kind 3: FUN_6004AC2C(fmt, sink, va) still runs with the arguments",
       (reached[-1][1][0], struct.unpack("<3I", uc.mem_read(va, 12))), (fmt, (7, 8, 9)))
expect("kind 3: the record", last()[1:6], (3, fmt, 7, 8, 9))
mask(0x00)
run(0x60049F84, fmt, 7, 8, 9)
expect("mask 0: no record", last()[1:6], (3, fmt, 7, 8, 9))

# Kind 4: each engine thunk logs (target, r2, r3, first stack argument; caller in word 6), then
# reaches its own target with r0-r3, the stack and the stack arguments as it got them
from tr8patch import MIDIMON_ENGINE
expect("eight engine thunks", len(MIDIMON_ENGINE), 8)
for n, (thunk, target) in enumerate(MIDIMON_ENGINE):
    expect(f"engine thunk {thunk:#x} jumps to mm_tr_e{n}", img[thunk - 0x60000000:thunk - 0x60000000 + 8],
           thumb_mov16(12, SYM[f"mm_tr_e{n}"] & 0xFFFF) + thumb_mov16(12, SYM[f"mm_tr_e{n}"] >> 16, True))
uc.mem_write(0x7000E000, struct.pack("<2I", 0x5555, 0x6666))       # the 5th and 6th arguments
for m in (0x0E, 0x1E):
    mask(m)
    for n, (thunk, target) in enumerate(MIDIMON_ENGINE):
        STUBS[target & ~1] = 0x40 + n
        reached.clear()
        seq0 = word(TRACE + 16)
        r0 = run(thunk, 0x7000C000, 0x11, 0x22 + n, 0x3F800000)
        at = reached[-1] if reached else (None, [])
        stack = struct.unpack("<2I", uc.mem_read(0x7000E000, 8))
        ok = (at[0], at[1], r0, stack) == (target & ~1, [0x7000C000, 0x11, 0x22 + n, 0x3F800000, 0x7000E000],
                                          0x40 + n, (0x5555, 0x6666))
        if m == 0x0E:
            expect(f"kind 4 off, thunk {thunk:#x}: target reached as stock, no record",
                   (ok, word(TRACE + 16) - seq0), (True, 0))
        else:
            expect(f"kind 4, thunk {thunk:#x}: target reached as stock", ok, True)
            expect(f"kind 4, thunk {thunk:#x}: record (r1, r2, r3, [sp], caller, routine << 16)",
                   last()[1:8], (4, 0x11, 0x22 + n, 0x3F800000, 0x5555, RET | 1, (target & 0xFFFF) << 16))
        del STUBS[target & ~1]

# Kind 4 filter: a call is logged only when its r3 changed for the same thunk and r2
thunk, target = MIDIMON_ENGINE[0]
STUBS[target & ~1] = 0
def eng(r2, r3, r1=0x11):
    seq0 = word(TRACE + 16)
    run(thunk, 0x7000C000, r1, r2, r3)
    return word(TRACE + 16) - seq0
mask(0x10)
expect("filter: the first call of a key is logged, the same again is not, a new r3 is",
       [eng(0x3B, 1), eng(0x3B, 1), eng(0x3B, 2), eng(0x3C, 2), eng(0x3C, 2), eng(0x3B, 2)],
       [1, 0, 1, 1, 0, 0])
expect("filter: the same r2 and r3 for another r1 (instrument) is logged", [eng(0x3B, 2, 0x12),
       eng(0x3B, 2, 0x12), eng(0x3B, 2)], [1, 0, 0])
eng(0x3B, 2, 0x11 + 0x100)
expect("filter: r1 differing only above bit 8 is another key", eng(0x3B, 2, 0x11 + 0x100), 0)
mask(0x10)
for k in range(12):                        # the 11 instruments' keys of the 500 Hz loop, and one
    eng(0x3B + k, 1, 0)
expect("filter: 12 keys called again with the same values log nothing",
       sum(eng(0x3B + k, 1, 0) for k in range(12) for _ in range(3)), 0)
mask(0x10)
expect("filter: a mask change empties it", eng(0x3B, 2), 1)
mask(0x110)
expect("filter off (mask bit 8): every call is logged", [eng(0x3B, 2), eng(0x3B, 2)], [1, 1])
mask(0x10)
for k in range(300):                       # more keys than slots: collisions log, never hide
    eng(0x1000 + k, 7)
expect("filter: 300 keys, each logged once, then each change logged",
       (sum(eng(0x1000 + k, 8) for k in range(300))), 300)
del STUBS[target & ~1]

# The ring wraps: record seq s is at index s % NREC, seq + 1 in its first word
mask(0x0E)
for i in range(200):
    run(0x6004BCBE, 0, i, 0, 0)
s = word(TRACE + 16)
expect(f"ring: the last {NREC} records are the last {NREC} calls",
       [record(k)[0:4] for k in (s - NREC + 1, s)], [(s - NREC + 1, 1, 200 - NREC, 0), (s, 1, 199, 0)])

# The longest replies must fit the firmware's packet buffer (0x56 packets, assert in midi_tx.cpp)
for rep in (read_rep(0x60000000, img_at(0x60000000, 32)), one(fast_req(0x60000000, 203))):
    uc.mem_write(0x7000A000, rep)
    n = run(PACKETS, 0x7000A000, len(rep), 0x7000B000, 1)
    expect(f"reply of {len(rep)} bytes -> packets within 0x56", (n, n <= 0x56), (n, True))
print("FAILED" if fails else "ALL PASS"); sys.exit(1 if fails else 0)
