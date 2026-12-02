"""Emulation harness of the pattern state payloads (patches/kitlink), shared by
tests/emu_kitlock.py (lock and recall) and tests/emu_kitlink.py (pattern memory, branch beta/kitlink). Importing it
loads the image given as the first argument and the payload given with --payload; docs/KITLOCK.md "Tests" lists what runs on the firmware's own code and
what is stubbed.
"""
import struct, sys, json, os
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE
from unicorn.arm_const import *

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAYLOAD = sys.argv[sys.argv.index("--payload") + 1] if "--payload" in sys.argv else "patches/kitlink/payload_lock.json"
pay = json.load(open(os.path.join(ROOT, PAYLOAD)))
S = pay["symbols"]
app = open(sys.argv[1], "rb").read()

uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
uc.mem_map(0x60000000, 0x00400000)
uc.mem_write(0x60000000, app)
uc.mem_map(0x70000000, 0x10000)
RET = 0x7000F000
uc.mem_write(RET, b"\xfe\xe7")

SETUP_DB, SYSTEM_DB, KIT_DB, EFX_DB = 0x60149F38, 0x6007ED20, 0x6007ED14, 0x6007ED28
SETUP = 0x60143DBC                             # area 1 slot 0: Setup[n] = word n
KIT, KN = 0x60144004, 0x37                     # area 3
EFX, EN = 0x60143F38, 3                        # area 2
PTN2, PN = 0x60146930, 0x28                    # area 6
PANEL = 0x60149B8C
PTN_SELECT, KIT_BTN = 0x12, 0x15
r32 = lambda a: struct.unpack("<I", uc.mem_read(a, 4))[0]
w32 = lambda a, v: uc.mem_write(a, struct.pack("<I", v & 0xFFFFFFFF))

def slot(base, n, s):
    return list(struct.unpack(f"<{n}I", uc.mem_read(base + 4 * n * s, 4 * n)))
def set_slot(base, n, s, vals):
    uc.mem_write(base + 4 * n * s, struct.pack(f"<{n}I", *vals))
def setup(i, v=None):
    if v is not None:
        w32(SETUP + 4 * i, v)
    return struct.unpack("<i", uc.mem_read(SETUP + 4 * i, 4))[0]

log, held, SYSTEM, posted = [], set(), {}, []
STUBS = {0x60000CC0: "post", 0x6001A27C: "modal", 0x60013242: "screen_ev", 0x60013F6A: "apply",
         0x60013168: "held", 0x6001B12E: "setup_get", 0x600186FA: "set", 0x6001B432: "system_get",
         0x6001D432: "ptn2_set", 0x60015980: "text", 0x60013972: "screen",
         0x6001AA3C: "kit_commit", 0x6001BDD0: "efx_commit",
         0x6001774E: "led", 0x60050F70: "f", 0x60010148: "notify", 0x6000F0F0: "f", 0x60051098: "f", 0x6001AE5C: "engine"}

def hook(uc, addr, size, _):
    name = STUBS[addr]
    r0, r1, r2 = (uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
    ret = 0
    if name == "post":
        posted.append((r0, r1))
        log.append(("post", r0, r1))
    elif name == "apply":
        log.append(("apply", r0, r1))
    elif name == "led":
        log.append(("led", r0, r1))
    elif name == "held":
        ret = int(r0 in held)
    elif name == "setup_get":
        assert r0 == SETUP_DB, hex(r0)
        ret = r32(SETUP + 4 * r1)
    elif name == "system_get":
        ret = SYSTEM.get(r1, 0)
    elif name == "set":
        r3 = uc.reg_read(UC_ARM_REG_R3)
        log.append(("set", "setup" if r0 == SETUP_DB else "system" if r0 == SYSTEM_DB else hex(r0), r1, r2, r3))
        if r0 == SETUP_DB:
            w32(SETUP + 4 * r1, r2)
        elif r0 == SYSTEM_DB:
            SYSTEM[r1] = r2
    elif name == "ptn2_set":
        log.append(("ptn2", r1, r2))
        w32(PTN2 + 4 * r1, r2)
    elif name == "text":
        log.append(("text", bytes(uc.mem_read(r1, 4)).decode()))
    elif name == "screen":
        log.append(("screen", r0))
    elif name in ("kit_commit", "efx_commit"):
        base, n = (KIT, KN) if name == "kit_commit" else (EFX, EN)
        assert r0 == (KIT_DB if name == "kit_commit" else EFX_DB)
        set_slot(base, n, r1 + 1, slot(base, n, 0))
        log.append((name, r1))
    elif name in ("notify", "engine"):
        log.append((name,))
    uc.reg_write(UC_ARM_REG_R0, ret)
    uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR) | 1)
for a in STUBS:
    uc.hook_add(UC_HOOK_CODE, hook, begin=a, end=a)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from periph import RomApi, SerialFlash, PowerCut
rom = RomApi(uc)
flash = SerialFlash(uc, rom)
flash.protect_all()
FL = flash.mem
LOG, NBLK, SPB, SLOT, RECW = 0x3BA000, 8, 16, 256, 16
AREA = NBLK * 0x1000
BUSY = 0x6027F558
uc.mem_write(BUSY, b"\x00")

def call(fn, *args):
    for reg, v in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args):
        uc.reg_write(reg, v & 0xFFFFFFFF)
    uc.reg_write(UC_ARM_REG_SP, 0x7000E000)
    uc.reg_write(UC_ARM_REG_LR, RET | 1)
    uc.emu_start(fn | 1, RET, count=40000000)
    assert uc.reg_read(UC_ARM_REG_PC) == RET, f"0x{fn:08x} did not return"
    assert uc.reg_read(UC_ARM_REG_SP) == 0x7000E000, f"0x{fn:08x}: stack not balanced"
    return uc.reg_read(UC_ARM_REG_R0)

fails = 0
def expect(name, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name}: {got}" + ("" if ok else f"  (want {want})"))

def tick():
    log.clear()
    w32(SETUP + 4 * 0x15, 0x5A)                # the value the tick's own call reads (playing)
    r = call(S["kitlink_tick"], SETUP_DB, 0x15, 0)
    expect("  the tick returns the firmware's value", r, 0x5A)
    out = [e for e in log if e[0] not in ("notify", "engine")]
    if posted:                                 # the panel task then applies the posted events
        deliver()
    return out

def kit_press(*buttons):
    """KIT pressed with `buttons` held, through the firmware's global button handler."""
    log.clear()
    held.clear()
    held.update(buttons + (KIT_BTN,))
    w32(0x6007ECE8 + 0xC, 0)                   # FUN_6001961E returns at once while this is set
    r = call(0x6001961E, 0x70002000, KIT_BTN)
    return r, [e for e in log if e[0] not in ("notify", "engine")]

def kit_values(k):                             # kit k: recognisable values
    return [(k << 8) | i for i in range(KN)]


CTRL_VALUE = 0x6014894C                        # + id * 8, s16
EVENT = 0x70003000
def ctrl(i, v=None):
    if v is not None:
        uc.mem_write(CTRL_VALUE + 8 * i, struct.pack("<h", v))
    return struct.unpack("<h", uc.mem_read(CTRL_VALUE + 8 * i, 2))[0]
ADC = {0: 0x60126588, 1: 0x601269D6, 2: 0x6007DC1C}
def phys(i, v):
    t, idx = struct.unpack("<II", app[0x544D0 + 8 * i:0x544D0 + 8 * i + 8])
    uc.mem_write(ADC[t & 0xFF] + 2 * idx, struct.pack("<H", v))
def event(i, v):
    """A control event as the panel FIFO hands it over: through the firmware's own handler."""
    uc.mem_write(EVENT, struct.pack("<hhh", 10, i, v))
    log.clear()
    call(0x60013892, EVENT)
    return [e for e in log if e[0] == "apply"]
def move(i, v):
    """The user moves a control to v."""
    phys(i, v)
    return event(i, v)
def deliver():
    """The panel task applies the posted events (the recall)."""
    q = posted[:]
    posted.clear()
    for i, v in q:
        event(i, v)
    return q
def set_all(vals, volume=None):
    for i in range(1, 49):
        ctrl(i, vals[i])
        phys(i, vals[i])
    if volume is not None:
        ctrl(0, volume)
        phys(0, volume)
def posts(lg):
    return [e[1:] for e in lg if e[0] == "post"]

def bl_target(a):
    h1, h2 = struct.unpack("<HH", app[a - 0x60000000:a - 0x60000000 + 4])
    s = (h1 >> 10) & 1
    j1, j2 = (h2 >> 13) & 1, (h2 >> 11) & 1
    i1, i2 = ~(j1 ^ s) & 1, ~(j2 ^ s) & 1
    off = (s << 24) | (i1 << 23) | (i2 << 22) | ((h1 & 0x3FF) << 12) | ((h2 & 0x7FF) << 1)
    off -= (1 << 25) if s else 0
    return a + 4 + off, bool(h2 & 0x4000)
def rec_sum(w):
    h = 0x811C9DC5
    for i, x in enumerate(w):
        if i != 3:
            h = ((h ^ x) * 0x01000193) & 0xFFFFFFFF
    return h
def records():
    out = []
    for i in range(NBLK * SPB):
        w = struct.unpack_from(f"<{RECW}I", FL, LOG + i * SLOT)
        if w[0] == 0x314D4C4B and (w[2] & 0xFF) < 16 and w[2] >> 8 <= 1 and w[3] == rec_sum(w):
            out.append((w[1], w[2] & 0xFF, bytes(FL[LOG + i * SLOT + 16:LOG + i * SLOT + 64]), w[2] >> 8))
    return out
def newest_rec(k):
    """The newest record of pattern k: (sequence, pattern, 48 control bytes, lock bit)."""
    r = [x for x in records() if x[1] == k]
    return max(r) if r else None
def newest(k):
    r = [x for x in records() if x[1] == k]
    return max(r)[2] if r else None
def ticks(n=3):
    for _ in range(n):
        tick()
def writes():
    return sum(op in (0x02, 0x20) for op, *_ in flash.ops)
BSS = [r for r in pay["regions"] if r["section"] in (".kitlink_bss", ".kitlink_data")]
def boot():
    """Power cycle. Patterns 10 and 11 were saved by the firmware with their link (kit 1 + 1)."""
    for p in (10, 11):
        w32(PTN2 + 4 * PN * (p + 1), 2)
    flash.power_cycle()
    for r in BSS:
        uc.mem_write(r["addr"], bytes.fromhex(r["data"]))
    tick()

