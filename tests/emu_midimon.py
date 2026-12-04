#!/usr/bin/env python3
"""Emulate the MIDI monitor (patches/midimon/midimon.c, docs/MIDIMON.md) in the patched image.

  python3 tests/emu_midimon.py work/patched_midimon/appA.bin

Each case puts a SysEx message into the firmware's receive ring (4-byte USB-MIDI packets, as the
MIDI assign task leaves it) and runs the stock dispatcher FUN_60007FE6 on it. The send function
FUN_60006C5A is a stub that records the reply. So the test runs the firmware's own dispatcher,
byte reader and Identity Reply code with the payload in place.
"""
import json, os, struct, sys
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE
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
uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
uc.mem_map(0x60000000, 0x02000000); uc.mem_write(0x60000000, img)
uc.mem_map(0x01000000, 0x28000); uc.mem_write(0x01000000, IRAM_PATTERN)
uc.mem_map(0x20000000, 0x7000); uc.mem_write(0x20000000, TCM_PATTERN)
uc.mem_map(0x70000000, 0x10000); RET = 0x7000F000; uc.mem_write(RET, b"\xfe\xe7")
sent, seen = [], []
def hook(uc, addr, size, _):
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

def run(fn, *args, count=200000):
    for reg, v in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args):
        uc.reg_write(reg, v)
    uc.reg_write(UC_ARM_REG_SP, 0x7000E000); uc.reg_write(UC_ARM_REG_LR, RET | 1)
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
expect("RTOS pool start moved to 0x60291988 (above the monitor)",
       hex(struct.unpack_from("<I", img, 0x600104A8 - 0x60000000)[0]), "0x60291988")
expect("payload inside the image (grown)", len(img) >= (FN & ~1) - 0x60000000 + 468, True)
identity = bytes.fromhex("F0 7E 10 06 02 41 7D 02 00 00 00 03 01 00 F7")
expect("Identity Request: stock reply, same port", dispatch(bytes.fromhex("F0 7E 7F 06 01 F7")),
       [(identity, 3, 4)])
expect("Identity Request: FUN_60007F62 still runs", seen, ["207f"])
expect("other SysEx (Yamaha id): no reply", dispatch(bytes.fromhex("F0 43 10 4C 00 00 7E 00 F7")), [])
expect("other SysEx: FUN_60007F62 still runs", seen, ["207f"])
expect("7D but not 'T8': passed on, no reply", dispatch(H[:3] + b"\x39\x01\xF7"), [])
expect("7D but not 'T8': FUN_60007F62 runs", seen, ["207f"])

# Ping
expect("ping", dispatch(H + b"\x01\xF7", ports=1), [(H + b"\x41\x01\xF7", 3, 1)])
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
expect("unknown command 05: error 3", one(H + b"\x05\xF7"), err(5, 3))
expect("no command: error 1", one(H + b"\xF7"), err(0, 1))
expect("no F7 in 16 bytes: error 1", one(H + b"\x02" + bytes(20) + b"\xF7"), err(0, 1))

# The longest reply must fit the firmware's packet buffer (0x56 packets, assert in midi_tx.cpp)
rep = read_rep(0x60000000, img_at(0x60000000, 32))
uc.mem_write(0x7000A000, rep)
n = run(PACKETS, 0x7000A000, len(rep), 0x7000B000, 1)
expect(f"longest reply ({len(rep)} bytes) -> packets within 0x56", (n, n <= 0x56), (n, True))
print("FAILED" if fails else "ALL PASS"); sys.exit(1 if fails else 0)
