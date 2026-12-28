#!/usr/bin/env python3
"""Compare our DSP voices with Roland's programs before a build: instruction forms and constants.

    python3 -I tools/dsp/check_forms.py CLONE [work/appA.bin work/appB.bin]

CLONE = a clone of github.com/enorrmann/roland-plugout-reveng (MIT, commit 83ead8f): its assembler and disassembler are used.
- Form = first word, operations and kinds of operand of an instruction. The assembler accepts forms that no program of Roland uses. They run in the
  emulator, but nothing tells that the DSP does the same.
- Constants: the assembler can round a constant, or let the two of a mac_p1 share bits. Each one is read back from the disassembler (0.5 %).
docs/DEVELOPING.md section 5, "Voices for the DSP"."""
import collections, os, re, sys
if len(sys.argv) not in (2, 4):
    sys.exit(__doc__)
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")
sys.path[:0] = [os.path.join(sys.argv[1], "asm"), os.path.join(sys.argv[1], "examples/from_scratch/re"), os.path.join(ROOT, "tools"),
                os.path.join(ROOT, "patches/fmhh"), os.path.join(ROOT, "patches/fmcy"), os.path.join(ROOT, "patches/fmtom")]
import asm, cy, disasm, dspprogs, hh, isa, tom
TABLE = isa.Table.load()
read = lambda p: open(os.path.join(ROOT, "patches", p)).read()
VOICES = {**{n: read(p) for n, p in (("BD 8", "fmbd/fmbd.s"), ("BD 9", "fmbd/fmbd_hard.s"), ("SD 8", "fmsd/fmsd.s"), ("HC 8", "fmhc/fmhc.s"), ("RS 6", "fmrs/fmrs.s"))},
          "CH 6": hh.source("CH"), "OH 6": hh.source("OH"), "CC 7": cy.source("CC"), "RC 9": cy.source("RC"),
          **{f"{d} {10 + i}": tom.source(d, v) for d in tom.DRUMS for i, v in enumerate("ABCD")}}
NUMBER = r"#(-?[\d.]+(?:e-?\d+)?)"


def wrong(want, shown):
    """The disassembler prints few digits of a small constant: its last digit counts too."""
    digits, _, exp = shown.partition("e")
    last = 10.0 ** (int(exp or 0) - len(digits.partition(".")[2]))
    return abs(float(want) - float(shown)) > max(.005 * abs(float(want)), .51 * last if exp else 0)


def split(w):
    i = 0
    while i < len(w) and w[i] & 31:
        yield list(w[i:i + (w[i] & 31)])
        i += w[i] & 31


def form(ins):
    try:
        text = disasm.disassemble_insn(TABLE, ins).text
    except Exception:
        return None, "?"
    ops = []
    for op in (x.strip() for x in text.split(";")[0].split("|") if x.strip()):
        name, _, args = op.partition(" ")
        ops.append(name + ":" + "/".join("imm" if "#" in a else "mem" if "[" in a else "reg" for a in args.split(",")))
    return (ins[0], tuple(ops)), text


roland = collections.Counter()
programs = 0
for path in sys.argv[2:] or [os.path.join(ROOT, "work", n) for n in ("appA.bin", "appB.bin")]:
    image = open(path, "rb").read()
    for _, length, src in dspprogs.programs(image):
        programs += 1
        roland.update(form(i)[0] for i in split(dspprogs.stream(image, src, length)))
print(f"Roland: {programs} programs, {sum(roland.values())} instructions, {roland.pop(None, 0)} not decoded, {len(roland)} forms")
bad = 0
for name, text in VOICES.items():
    r = asm.Assembler().assemble(text)
    assert r.ok, (name, r.errors)
    mine = list(split(r.words))
    lines = [x for x in text.splitlines() if x.strip() and x[0] not in ";."]
    assert len(lines) == len(mine), (name, len(lines), len(mine))
    problems = []
    for line, ins in zip(lines, mine):
        key, shown = form(ins)
        if not roland[key]:
            problems.append(f"form not in Roland's programs: {line}")
        want, got = (re.findall(NUMBER, x.split(";")[0]) for x in (line, shown))
        if len(got) < len(want) or any(map(wrong, want, got)):
            problems.append(f"constant: {line}   ->   {shown}")
    bad += len(problems)
    print(("PASS " if not problems else "FAIL ") + f"{name}: {len(mine) + 2} instructions with the end words", *problems, sep="\n     ")
print("ALL PASS" if not bad else f"{bad} PROBLEMS")
sys.exit(bad > 0)
