#!/usr/bin/env python3
"""Rebuild payload.json (the FM shaker) and payload_fmbd_fmsd_fmhc.json (with the FM bass drums and snare) from fmhc.s and pads.s (docs/FMHC.md).

    python3 -I patches/fmhc/build.py CLONE          (after patches/fmbd/build.py and patches/fmsd/build.py)

CLONE = a clone of github.com/enorrmann/roland-plugout-reveng (MIT): its assembler is used. Needs clang and ld.lld (LLVM). The patcher itself needs none of them."""
import json, os, struct, subprocess, sys, tempfile
if len(sys.argv) != 2:
    sys.exit(__doc__)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(sys.argv[1], "asm"), os.path.join(HERE, "../../tools")]
import asm, tr8patch

r = asm.Assembler().assemble(open(os.path.join(HERE, "fmhc.s")).read())
if r.errors:
    sys.exit(f"fmhc.s: {r.errors}")
words = r.words + [0x1A03, 0xFF70, 0x00F8, 0x0001]           # the end words of the stock tones
size = 2 * len(words)
words += [0] * (len(words) % 2)                              # the stock loader sends whole 32-bit words
program = b"".join(struct.pack("<I", words[i] << 16 | words[i + 1]) for i in range(0, len(words), 2))
AT = tr8patch.FMHC_IMAGE[0]


def link(bd, sd):
    with tempfile.TemporaryDirectory() as d:
        path = lambda n: os.path.join(d, n)
        with open(path("dsp"), "wb") as f:
            f.write(program)
        with open(path("ld"), "w") as f:
            f.write(f"SECTIONS {{ . = 0x{AT:x}; .text : {{ *(.text) }} /DISCARD/ : {{ *(.ARM.*) }} }}\n")
        subprocess.run(["clang", "--target=thumbv7m-none-eabi", "-mcpu=cortex-m3", "-x", "assembler-with-cpp", "-Wno-invalid-pp-token", f"-DBD_LAST={bd}",
                        f"-DSD_LAST={sd}", f"-DHC_BYTES={(size + 3) & ~3}", f'-DHC_FILE="{path("dsp")}"', "-c", os.path.join(HERE, "pads.s"), "-o", path("o")], check=True)
        subprocess.run(["ld.lld", "-T", path("ld"), "-e", "tone_last", "--defsym=stock_last=0x6001AB09", "--defsym=stock_set=0x6000FA2D",
                        path("o"), "-o", path("elf")], check=True)
        subprocess.run(["llvm-objcopy", "-O", "binary", "-j", ".text", path("elf"), path("bin")], check=True)
        nm = subprocess.run(["llvm-nm", path("elf")], check=True, capture_output=True, text=True).stdout
        names = {n: int(a, 16) for a, _, n in map(str.split, nm.splitlines())}
        code = open(path("bin"), "rb").read()
    at = names["hc_code"] - AT
    assert code[at:] == program and names["hc_record"] == tr8patch.FMHC_RECORD, hex(names["hc_record"])
    return [{"section": ".fmhc", "addr": AT, "data": code[:at].hex()}, {"section": ".dsp_hc", "addr": AT + at, "data": program.hex()}], \
        {"tone_last": names["tone_last"] | 1, "tone_keep": names["tone_keep"] | 1}


drums = [x for x in json.load(open(os.path.join(HERE, "../fmsd/payload_fmbd_fmsd.json")))["regions"] if x["section"] != ".tonepad"]
for name, others, last in (("payload.json", [], (0, 0)), ("payload_fmbd_fmsd_fmhc.json", drums, (8, 7))):
    regions, symbols = link(*last)
    with open(os.path.join(HERE, name), "w") as f:
        json.dump({"regions": others + regions, "symbols": symbols}, f, indent=1)
        f.write("\n")
print(f"DSP program: {size} bytes; pads and record: {len(regions[0]['data']) // 2} bytes")
