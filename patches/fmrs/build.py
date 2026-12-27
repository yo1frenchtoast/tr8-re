#!/usr/bin/env python3
"""Rebuild payload.json (main processor) and payload_b.json (second processor) from fmrs.s, panel.s and second.s (docs/FMRS.md).

    python3 -I patches/fmrs/build.py CLONE

CLONE = a clone of github.com/enorrmann/roland-plugout-reveng (MIT): its assembler is used for the DSP program. Needs clang and
ld.lld (LLVM). The patcher itself needs none of them."""
import json, os, struct, subprocess, sys, tempfile
if len(sys.argv) != 2:
    sys.exit(__doc__)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(sys.argv[1], "asm"), os.path.join(HERE, "../../tools")]
import asm
import tr8patch

END = [0x1A03, 0xFF70, 0x00F8, 0x0001]       # the end words of the stock tones
r = asm.Assembler().assemble(open(os.path.join(HERE, "fmrs.s")).read())
if r.errors:
    sys.exit(f"fmrs.s: {r.errors}")
words = r.words + END
if len(words) % 2:                           # the stock loader sends whole 32-bit words
    sys.exit(f"fmrs.s: {len(words)} words: not even")
program = b"".join(struct.pack("<I", words[i] << 16 | words[i + 1]) for i in range(0, len(words), 2))


def link(source, at, symbols, defines=(), extra=()):
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "program.bin"), "wb") as f:
            f.write(program)
        path = lambda n: os.path.join(d, n)
        subprocess.run(["clang", "--target=thumbv7m-none-eabi", "-mcpu=cortex-m3", "-x", "assembler-with-cpp", "-Wno-invalid-pp-token",
                        *defines, f'-DPROGRAM_FILE="{path("program.bin")}"', "-c", os.path.join(HERE, source), "-o", path("o")], check=True)
        subprocess.run(["ld.lld", f"-Ttext=0x{at:x}", "-e", symbols[0], *extra, path("o"), "-o", path("elf")], check=True)
        subprocess.run(["llvm-objcopy", "-O", "binary", "-j", ".text", path("elf"), path("bin")], check=True)
        names = {n: int(a, 16) for a, _, n in (x.split() for x in subprocess.run(
            ["llvm-nm", path("elf")], check=True, capture_output=True, text=True).stdout.splitlines())}
        return open(path("bin"), "rb").read(), {n: names[n] | 1 for n in symbols}


def write(name, section, at, code, symbols):
    with open(os.path.join(HERE, name), "w") as f:
        json.dump({"regions": [{"section": section, "addr": at, "data": code.hex()}], "symbols": symbols}, f, indent=1)
        f.write("\n")
    print(f"{name}: {len(code)} bytes at 0x{at:08x}")


at = tr8patch.FMRS_IMAGE[0]
write("payload.json", ".fmrs", at, *link("panel.s", at, ["rs_last", "rs_read"], extra=["--defsym=stock_read=0x6000F845"]))
at = tr8patch.FMRS_B_IMAGE[0]
write("payload_b.json", ".fmrs_b", at, *link("second.s", at, ["rs_select", "rs_kit"], defines=[f"-DPROGRAM_BYTES={len(program)}"]))
print(f"DSP program: {len(program)} bytes")
