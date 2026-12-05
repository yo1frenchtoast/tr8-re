#!/usr/bin/env python3
"""Check firmware facts on a real TR-8: send MIDI to the unit, read its RAM with the MIDI monitor,
compare with what docs/FINDINGS.md says. Needs a `<build>-midimon` build (docs/MIDIMON.md).

  python3 -I tools/unitcheck.py --port hw:4,0,1                 # every check
  python3 -I tools/unitcheck.py --port hw:4,0,1 cc scatter      # some checks
  python3 -I tools/unitcheck.py --list

--port is the TR-8's USB port "TR-8 MIDI 2" (requests, replies and the MIDI sent to the unit).
The `echo` check also needs --din-in and --din-out (a MIDI interface on the DIN jacks).

The checks change sound parameters and the kit for a moment, then put back the values they
read first (a CC has 128 steps, so a value can come back 1 off on a 0-255 scale). They do not
press buttons and do not write memory; the kit change (`pc`) saves the kit in use to flash, as a
kit change on the panel does. Run with the unit stopped (not playing).
"""
import argparse, json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # python3 -I drops it
import midimon as M  # noqa: E402

# CC -> global parameter id, from the MIDI receive switch FUN_60004966 [code]. The value is
# v * max / 127 (FUN_60004804), max from the parameter table.
CC_TO_ID = {
    12: 0x88, 13: 0x87, 16: 0x85, 17: 0x83, 18: 0x84,
    20: 0x45, 21: 0x46, 22: 0x48, 23: 0x47, 24: 0x49,
    25: 0x4C, 26: 0x4D, 27: 0x4F, 28: 0x4E, 29: 0x50,
    46: 0x53, 47: 0x54, 48: 0x55, 49: 0x58, 50: 0x59, 51: 0x5A,
    52: 0x5D, 53: 0x5E, 54: 0x5F, 55: 0x62, 56: 0x63, 57: 0x64,
    58: 0x67, 59: 0x68, 60: 0x69, 61: 0x6C, 62: 0x6D, 63: 0x6E,
    71: 0x86, 80: 0x71, 81: 0x72, 82: 0x73, 83: 0x76, 84: 0x77, 85: 0x78,
    86: 0x7B, 87: 0x7C, 88: 0x7D, 89: 0x80, 90: 0x81, 91: 0x82,
}
PRM_TABLE = 0x6005D3EC          # 16 bytes per id: min, max, default, flags
AREA0 = (0x60143C6C, 0x00, 0x2A)  # base, first id, count (slot 0 only)
AREA1 = (0x60143DBC, 0x2A, 0x5F)
KIT_AREA = (0x60144004, 0x37)    # area 3: base, ids per slot; slot 0 = kit in use, n+1 = kit n
SCATTER_OBJ = 0x6014A130
PLAYER = 0x6014A164
SEQ = 0x6007E100
SYX_FLAGS = (0x6007E060, 0x6007E064)


def scatter_scale(v):
    return (v * 18 // 127 + 1) >> 1


class RawLink(M.Link):
    """A Link that keeps every byte (for the echo check)."""
    def feed(self, data):
        self.messages.extend(data)

    def take(self, wait):
        end = time.monotonic() + wait
        while time.monotonic() < end:
            self._read(end - time.monotonic())
        out, self.messages = list(self.messages), []
        return out


class Unit:
    def __init__(self, port, channel, settle):
        self.link = M.Link(port)
        self.ch = channel - 1
        self.settle = settle

    def close(self):
        self.link.close()

    def words(self, a, n, signed=True):
        d = M.read_block(self.link, a, 4 * n)
        return [int.from_bytes(d[4 * i:4 * i + 4], "little", signed=signed) for i in range(n)]

    def word(self, a, signed=True):
        return self.words(a, 1, signed)[0]

    def send(self, msg, wait=None):
        self.link.send(msg)
        time.sleep(self.settle if wait is None else wait)

    def cc(self, n, v, wait=None):
        self.send([0xB0 | self.ch, n, v], wait)

    def pc(self, n, wait=None):
        self.send([0xC0 | self.ch, n], wait)

    def prm(self, pid):
        return self.words(PRM_TABLE + 16 * pid, 4)

    def setup(self, pid):
        return AREA1[0] + 4 * (pid - AREA1[1])


class Report:
    def __init__(self):
        self.rows = []

    def add(self, check, name, ok, detail=""):
        tag = {True: "PASS", False: "FAIL", None: "INFO"}[ok]
        self.rows.append({"check": check, "name": name, "result": tag, "detail": detail})
        print(f"{tag} {check}: {name}" + (f"  ({detail})" if detail else ""), flush=True)


CHECKS = {}


def check(name, doc):
    def deco(f):
        CHECKS[name] = (f, doc)
        return f
    return deco


def nearest_cc(target, scale):
    return min(range(128), key=lambda c: (abs(scale(c) - target), c))


@check("cc", "every CC of the receive switch sets its id in area 1 to v * max / 127, and only it")
def check_cc(u, r, args):
    area = lambda: u.words(AREA1[0], AREA1[2])
    for cc, pid in CC_TO_ID.items():
        lo, hi, default, _ = u.prm(pid)
        addr = u.setup(pid)
        orig = u.word(addr)
        scale = lambda v: v * hi // 127
        seen, other = [], set()
        before = area()
        for v in (0, 127, 64, 37):
            u.cc(cc, v)
            now = area()
            seen.append(now[pid - AREA1[1]])
            other |= {AREA1[1] + i for i, (x, y) in enumerate(zip(before, now))
                      if x != y and i != pid - AREA1[1]}
            before = now
        want = [scale(v) for v in (0, 127, 64, 37)]
        u.cc(cc, nearest_cc(orig, scale))
        back = u.word(addr)
        detail = f"id {pid:#04x} @ {addr:#010x}, max {hi}: got {seen}, want {want}"
        if other:
            detail += ", other ids changed: " + " ".join(f"{i:#04x}" for i in sorted(other))
        detail += f"; restored {back} (was {orig})"
        r.add("cc", f"CC {cc}", seen == want and not other, detail)


@check("shuffle", "CC 9 writes Setup 0x14 (id 0x3E) directly, 0..100; above 100 is ignored")
def check_shuffle(u, r, args):
    addr = u.setup(0x3E)
    orig = u.word(addr)
    got = []
    for v in (0, 50, 100, 120):
        u.cc(9, v)
        got.append(u.word(addr))
    u.cc(9, orig)
    r.add("shuffle", "CC 9 -> id 0x3E", got == [0, 50, 100, 100],
          f"{addr:#010x}: CC 0, 50, 100, 120 gave {got}; restored {u.word(addr)} (was {orig})")


@check("scatter", "CC 68/69/70 set the scatter type, depth and ON (Setup 0xB, 0xC, 9), the copy "
       "in System 0x12 and the scatter object")
def check_scatter(u, r, args):
    a_on, a_type, a_depth = u.setup(0x33), u.setup(0x35), u.setup(0x36)
    a_sys = AREA0[0] + 4 * 0x12
    orig = {k: u.word(a) for k, a in (("on", a_on), ("type", a_type), ("depth", a_depth))}
    rows = []
    for v in (0, 127, 64, 20):
        u.cc(68, v)
        so = u.words(SCATTER_OBJ, 13)
        rows.append((v, u.word(a_type), u.word(a_sys), so[0xB]))
    ok = all(t == s == obj == scatter_scale(v) for v, t, s, obj in rows)
    r.add("scatter", "CC 68 -> type: Setup 0xB, System 0x12, object +0x2C", ok,
          "(CC, Setup, System, object) = " + str(rows) + " want " +
          str([scatter_scale(v) for v, *_ in rows]))
    rows = []
    for v in (0, 127, 64, 20):
        u.cc(69, v)
        rows.append((v, u.word(a_depth), u.words(SCATTER_OBJ, 13)[0xC]))
    ok = all(d == obj == scatter_scale(v) for v, d, obj in rows)
    r.add("scatter", "CC 69 -> depth: Setup 0xC, object +0x30", ok,
          "(CC, Setup, object) = " + str(rows))
    rows = []
    for v in (127, 0, 64, 63):
        u.cc(70, v)
        rows.append((v, u.word(a_on), u.words(SCATTER_OBJ, 13)[2]))
    ok = [x[1] for x in rows] == [1, 0, 1, 0]
    r.add("scatter", "CC 70 -> ON: Setup 9 = v >= 64", ok,
          "(CC, Setup 9, object word 2) = " + str(rows))
    u.cc(68, nearest_cc(orig["type"], scatter_scale))
    u.cc(69, nearest_cc(orig["depth"], scatter_scale))
    u.cc(70, 127 if orig["on"] else 0)
    back = {k: u.word(a) for k, a in (("on", a_on), ("type", a_type), ("depth", a_depth))}
    r.add("scatter", "restored", back == orig, f"{back} (was {orig})")


@check("pc", "Program Change n selects kit n: Setup[1] and System 0xE = n, area 3 slot 0 = a copy "
       "of slot n+1, the old kit saved to its slot (FINDINGS section 6, \"Kits\")")
def check_pc(u, r, args):
    if u.word(0x6007E102) & 0xFF:
        r.add("pc", "skipped: the sequencer is playing", None)
        return
    slot = lambda n: u.words(KIT_AREA[0] + 4 * KIT_AREA[1] * n, KIT_AREA[1])
    a_kit, a_sys = u.setup(0x2B), AREA0[0] + 4 * 0xE
    old = u.word(a_kit)
    cur = slot(0)
    new = (old + 1) % 16
    u.pc(new, wait=0.8)
    got = (u.word(a_kit), u.word(a_sys))
    r.add("pc", f"PC {new}: Setup[1] and System 0xE", got == (new, new), f"{got}, was kit {old}")
    r.add("pc", f"PC {new}: area 3 slot 0 = slot {new + 1}", slot(0) == slot(new + 1))
    r.add("pc", f"PC {new}: the old kit {old} was saved to slot {old + 1}", slot(old + 1) == cur)
    u.pc(old, wait=0.8)
    back = (u.word(a_kit), u.word(a_sys))
    r.add("pc", f"PC {old}: back to the first kit", back == (old, old) and slot(0) == cur,
          f"Setup[1], System 0xE = {back}")


@check("transport", "MIDI Start, clocks and Stop drive the sequencer on USB port 1 and DIN, not on "
       "USB port 2; the word +0x28 with an external clock (open question 13)")
def check_transport(u, r, args):
    if u.word(0x6007E102) & 0xFF:
        r.add("transport", "skipped: the sequencer is playing", None)
        return
    running = lambda: u.word(0x6007E102) & 0xFF
    for name, port in (("USB port 2 (--port)", None), ("--clock-port " + args.clock_port,
                                                       args.clock_port)):
        out = M.Link(port) if port else u.link
        try:
            out.send([0xFA])
            time.sleep(0.05)
            rows, ok = [], True
            for k in range(1, 49):          # 2 beats at 120 BPM, 24 clocks per beat
                out.send([0xF8])
                time.sleep(0.0208)
                if k % 12 == 0:
                    s = u.words(SEQ, 13)
                    rows.append((k, running(), s[6], s[8], s[10], s[12]))
            out.send([0xFC])
            time.sleep(0.3)
            stopped = (running(), u.word(SEQ + 24))
        finally:
            if port:
                out.close()
        detail = "(clocks, running, step, tick, +0x28, ticks per step) = " + str(rows)
        if port is None:
            r.add("transport", f"{name}: Start and clocks are ignored",
                  all(x[1] == 0 for x in rows), detail)
            continue
        want = [(k, 1, (k - 1) // t, (k - 1) % t, 0x32, t) for k, _, _, _, _, t in rows]
        r.add("transport", f"{name}: the first clock after Start is step 0 tick 0, then one "
              "tick per clock; +0x28 stays 0x32", rows == want, detail)
        r.add("transport", f"{name}: Stop stops and keeps the step",
              stopped == (0, rows[-1][2]), f"(running, step) after Stop = {stopped}")


@check("notes", "notes 12 and 19 (not in the MIDI chart) force the accent row to every step and to "
       "none while held; the player keeps the mask at +0x80 (FINDINGS section 10, \"Notes\")")
def check_notes(u, r, args):
    out = M.Link(args.clock_port)       # notes, like Start, on USB port 1
    acc = lambda: u.word(PLAYER + 0x80, False)
    try:
        rows = [("rest", acc())]
        for msg, tag in (([0x90, 12, 100], "12 on"), ([0x90, 19, 100], "19 on"),
                         ([0x80, 19, 0], "19 off"), ([0x80, 12, 0], "12 off"),
                         ([0x90, 12, 100], "12 on"), ([0x90, 12, 0], "12 velocity 0"),
                         ([0x91, 12, 100], "12 on, next channel"), ([0x81, 12, 0], "off")):
            msg = [msg[0] | ((u.ch + (1 if "next" in tag or msg[0] == 0x81 else 0)) % 16)] + msg[1:]
            out.send(msg)
            time.sleep(u.settle)
            rows.append((tag, acc()))
    finally:
        out.close()
    pat = rows[0][1]
    want = [pat, 0xFFFF, 0, pat, pat, 0xFFFF, pat, pat, pat]
    r.add("notes", "accent mask: 12 on = all steps, 19 on = none, released = the pattern's, other "
          "channel ignored", [v for _, v in rows] == want,
          ", ".join(f"{t} {v:#06x}" for t, v in rows))


@check("echo", "which messages the TR-8 echoes from DIN IN to DIN OUT (open question 14)")
def check_echo(u, r, args):
    if not (args.din_in and args.din_out):
        r.add("echo", "skipped: give --din-in and --din-out", None)
        return
    raw = RawLink(args.din_in, args.din_out)
    try:
        raw.take(0.3)
        addr = u.setup(CC_TO_ID[91])
        hi = u.prm(CC_TO_ID[91])[1]
        orig = u.word(addr)
        c = nearest_cc(orig, lambda v: v * hi // 127)
        tests = [("CC 91", [0xB0 | u.ch, 91, c]),
                 ("Note On + Off", [0x90 | u.ch, 36, 1, 0x80 | u.ch, 36, 0]),
                 ("Program Change", None),
                 ("CC on another channel", [0xB0 | ((u.ch + 1) % 16), 91, c])]
        for name, msg in tests:
            if msg is None:
                cur = u.word(u.setup(0x2C))
                if u.word(0x6007E102) & 0xFF:
                    continue
                msg = [0xC0 | u.ch, cur]
            raw.send(msg)
            got = [b for b in raw.take(0.3) if b < 0xF8]
            r.add("echo", name, None, f"sent {bytes(msg).hex(' ')}, DIN OUT gave "
                  f"{bytes(got).hex(' ') or 'nothing'}")
        r.add("echo", "CC 91 value unchanged", u.word(addr) == orig, f"{u.word(addr)} (was {orig})")
    finally:
        raw.close()


@check("syx207f", "the flags of the 00 20 7F SysEx handler at rest (open question 12)")
def check_syx(u, r, args):
    r.add("syx207f", "flags", None, ", ".join(f"{a:#010x} = {u.word(a, False):#010x}"
                                               for a in SYX_FLAGS))


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", help='USB port "TR-8 MIDI 2", e.g. hw:4,0,1')
    ap.add_argument("--channel", type=int, default=12, help="the TR-8's MIDI channel (12)")
    ap.add_argument("--settle", type=float, default=0.15, help="seconds after each message")
    ap.add_argument("--clock-port", help="transport: a port that takes Start and clock (USB "
                    "port 1 or DIN); default: --port with subdevice 0")
    ap.add_argument("--din-in", help="echo: the interface port that receives the TR-8's MIDI OUT")
    ap.add_argument("--din-out", help="echo: the interface port that drives its MIDI IN")
    ap.add_argument("--json", help="write the results to this file")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("checks", nargs="*")
    args = ap.parse_args()
    if args.list:
        for k, (_, doc) in CHECKS.items():
            print(f"{k:10} {doc}")
        return
    if not args.port:
        ap.error("give --port")
    if not args.clock_port:
        args.clock_port = args.port.rsplit(",", 1)[0] + ",0"
    names = args.checks or list(CHECKS)
    for n in names:
        if n not in CHECKS:
            ap.error(f"unknown check {n} (--list)")
    u, r = Unit(args.port, args.channel, args.settle), Report()
    try:
        M.ping(u.link)
        for n in names:
            CHECKS[n][0](u, r, args)
    except M.MidiError as e:
        sys.exit(str(e))
    finally:
        u.close()
    fails = sum(x["result"] == "FAIL" for x in r.rows)
    if args.json:
        json.dump({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "rows": r.rows},
                  open(args.json, "w"), indent=1)
    print("FAILED" if fails else "ALL PASS", f"({len(r.rows)} results, {fails} failed)")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
