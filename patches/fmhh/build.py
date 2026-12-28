#!/usr/bin/env python3
"""Rebuild the payloads of the FM hi-hats (docs/FMHH.md), of the FM cymbals (docs/FMCY.md) and of the FM toms (docs/FMTOM.md), alone and with the other FM drums of the second processor,
from fmhh.s, panel.s, second.s, ../fmrs/fmrs.s, ../fmcy/{crash,ride,panel}.s and ../fmtom/{fmtom,zap,panel}.s.

    python3 -I patches/fmhh/build.py CLONE

CLONE = a clone of github.com/enorrmann/roland-plugout-reveng (MIT): its assembler is used for the DSP programs. Needs clang and
ld.lld (LLVM). The patcher itself needs none of them."""
import itertools, json, os, struct, subprocess, sys, tempfile
if len(sys.argv) != 2:
    sys.exit(__doc__)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(sys.argv[1], "asm"), os.path.join(HERE, "../../tools"), HERE, os.path.join(HERE, "../fmcy"), os.path.join(HERE, "../fmtom")]
import asm
import cy
import hh
import tom
import tr8patch

END = [0x1A03, 0xFF70, 0x00F8, 0x0001]       # the end words of the stock tones


def program(name, text):
    r = asm.Assembler().assemble(text)
    if r.errors:
        sys.exit(f"{name}: {r.errors}")
    w = r.words + END
    if len(w) % 2:                           # the stock loader sends whole 32-bit words: one more zero word
        w.append(0)
    print(f"DSP program {name}: {len(w) * 2} bytes")
    return b"".join(struct.pack("<I", w[i] << 16 | w[i + 1]) for i in range(0, len(w), 2)), 2 * len(r.words + END)


def link(source, at, symbols, programs=None, defines=(), extra=()):
    with tempfile.TemporaryDirectory() as d:
        path = lambda n: os.path.join(d, n)
        for name, (data, size) in (programs or {}).items():
            open(path(name), "wb").write(data)
            defines = [*defines, f"-D{name}_BYTES={size}", f"-D{name}_FILE={path(name)}"]
        subprocess.run(["clang", "--target=thumbv7m-none-eabi", "-mcpu=cortex-m3", "-x", "assembler-with-cpp", "-Wno-invalid-pp-token",
                        *defines, "-c", os.path.join(HERE, source), "-o", path("o")], check=True)
        with open(path("ld"), "w") as f:
            f.write(f"SECTIONS {{ . = 0x{at:x}; .text : {{ *(.text) *(.programs) }} /DISCARD/ : {{ *(.ARM.*) }} }}\n")
        subprocess.run(["ld.lld", "-T", path("ld"), "-e", symbols[0], *extra, path("o"), "-o", path("elf")], check=True)
        subprocess.run(["llvm-objcopy", "-O", "binary", "-j", ".text", path("elf"), path("bin")], check=True)
        names = {n: int(a, 16) for a, _, n in (x.split() for x in subprocess.run(
            ["llvm-nm", path("elf")], check=True, capture_output=True, text=True).stdout.splitlines())}
        return open(path("bin"), "rb").read(), {n: names[n] | 1 for n in symbols}


def write(name, section, at, code, symbols):
    with open(os.path.join(HERE, name), "w") as f:
        json.dump({"regions": [{"section": section, "addr": at, "data": code.hex()}], "symbols": symbols}, f, indent=1)
        f.write("\n")
    print(f"{name}: {len(code)} bytes at 0x{at:08x}")


HH = {d: program(d, hh.source(d)) for d in hh.DRUMS}
RS = {"RS": program("RS", open(os.path.join(HERE, "../fmrs/fmrs.s")).read())}
CY = {d: program(d, cy.source(d)) for d in cy.DRUMS}
TM = {d + v: program(d + v, tom.source(d, v)) for d in tom.DRUMS for v in "ABCD"}
A, B = tr8patch.FMRS_IMAGE[0], tr8patch.FMRS_B_IMAGE[0]
READ = ["--defsym=stock_read=0x6000F845"]
SYMBOLS = {"HH": ["ch_select", "oh_select"], "RS": ["rs_select"], "CY": ["cc_select", "rc_select"], "TM": ["lt_select", "mt_select", "ht_select"]}


def second(path, section, **groups):
    names = sum((SYMBOLS[g] for g in groups), [])
    write(path, section, B, *link("second.s", B, names[:2] + ["pad6_kit"] + names[2:],
                                  {k: v for g in groups.values() for k, v in g.items()}, [f"-DWITH_{g}=1" for g in groups]))


for tail, pads, groups in (("", 1 << 7 | 1 << 8, dict(HH=HH)), ("_fmrs_fmhh", 1 << 5 | 1 << 7 | 1 << 8, dict(HH=HH, RS=RS))):
    write(f"payload{tail}.json", ".fmhh", A, *link("panel.s", A, ["pad6_last", "pad6_read"], defines=[f"-DPADS={pads}"], extra=READ))
    second(f"payload{tail}_b.json", ".fmhh_b", **groups)
for tail, groups in (("", dict(CY=CY)), ("_fmrs_fmcy", dict(RS=RS, CY=CY)), ("_fmhh_fmcy", dict(HH=HH, CY=CY)), ("_fmrs_fmhh_fmcy", dict(HH=HH, RS=RS, CY=CY))):
    tones = [f"-DWITH_{g}_TONE={5 if g in groups else 255}" for g in ("RS", "HH")]
    write(f"../fmcy/payload{tail}.json", ".fmcy", A, *link("../fmcy/panel.s", A, ["fm_last", "fm_read"], defines=tones, extra=READ))
    second(f"../fmcy/payload{tail}_b.json", ".fmcy_b", **groups)
for n in range(4):
    for others in itertools.combinations((("fmrs", "RS", RS), ("fmhh", "HH", HH), ("fmcy", "CY", CY)), n):
        tail = "".join("_" + x[0] for x in others) + "_fmtom" if others else ""
        on = [x[1] for x in others]
        write(f"../fmtom/payload{tail}.json", ".fmtom", tr8patch.FMTOM_IMAGE[0], *link("../fmtom/panel.s", tr8patch.FMTOM_IMAGE[0], ["tom_last", "tom_read"],
              defines=[f"-DWITH_{g}={int(g in on)}" for g in ("RS", "HH", "CY")], extra=READ))
        second(f"../fmtom/payload{tail}_b.json", ".fmtom_b", **{x[1]: x[2] for x in others}, TM=TM)
