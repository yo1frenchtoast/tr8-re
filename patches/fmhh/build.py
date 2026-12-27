#!/usr/bin/env python3
"""Rebuild the payloads of the FM hi-hats, alone and with the FM clave (docs/FMHH.md), from fmhh.s, panel.s, second.s and ../fmrs/fmrs.s.

    python3 -I patches/fmhh/build.py CLONE

CLONE = a clone of github.com/enorrmann/roland-plugout-reveng (MIT): its assembler is used for the DSP programs. Needs clang and
ld.lld (LLVM). The patcher itself needs none of them."""
import json, os, struct, subprocess, sys, tempfile
if len(sys.argv) != 2:
    sys.exit(__doc__)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(sys.argv[1], "asm"), os.path.join(HERE, "../../tools"), HERE]
import asm
import hh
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


P = {d: program(d, hh.source(d)) for d in hh.DRUMS}
RS = {"RS": program("RS", open(os.path.join(HERE, "../fmrs/fmrs.s")).read())}
A, B = tr8patch.FMRS_IMAGE[0], tr8patch.FMRS_B_IMAGE[0]
for tail, more, pads, flags in (("", {}, 1 << 7 | 1 << 8, []), ("_fmrs_fmhh", RS, 1 << 5 | 1 << 7 | 1 << 8, ["-DWITH_RS=1"])):
    write(f"payload{tail}.json", ".fmhh", A, *link("panel.s", A, ["pad6_last", "pad6_read"], defines=[f"-DPADS={pads}"],
                                                  extra=["--defsym=stock_read=0x6000F845"]))
    write(f"payload{tail}_b.json", ".fmhh_b", B, *link("second.s", B, ["ch_select", "oh_select", "pad6_kit", *(["rs_select"] if more else [])],
                                                        {**P, **more}, flags))
