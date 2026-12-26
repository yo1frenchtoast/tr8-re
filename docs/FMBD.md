# FM bass drum in place of BD tone 7 (experiment)

A test build for [issue #7](https://github.com/yo1frenchtoast/tr8-re/issues/7): does a TR-8 run a DSP program that
we wrote? The request for more drum engines is from **wtkdwc**, the idea of an FM engine from
**yesfuckingplease**. **cold-inferno** found the DSP programs in the firmware, which instruction set they use
and what hangs the chip, and runs their own engine on a TR-8. **enorrmann** documented that instruction set; their
assembler and emulator ([roland-plugout-reveng](https://github.com/enorrmann/roland-plugout-reveng), MIT) made this voice possible.

**Status: passes in emulation, never run on a unit.** Not in the web flasher.

## What changes

BD tone 7 (model 6) becomes a two-operator FM bass drum. **The stock sound of BD tone 7 is not available with this build.**
Nothing else changes.

| Knob | Effect |
|---|---|
| TUNE | pitch, the same range as the stock tone |
| DECAY | length, about the same range as the stock tone |
| ATTACK | FM depth: 0 = a sine with a pitch sweep, maximum = the most harmonics |
| LEVEL, COMP | as stock |

The modulator ratio (1.4) and the pitch sweep are fixed.

## How it works

| Address | Original | New |
|---|---|---|
| `0x6008F218` | DSP program of BD model 6, 880 bytes, 90 instructions | our program, 360 bytes, 60 instructions with the end words; the rest of the stock bytes stay, unused |
| `0x6008F5A8` | its length in the program record, 880 | 360 |

- **No ARM code and no hook**, so no task, no flash access and no shared variable. The stock loader sends the program
  to the DSP when the tone is selected, and the stock knob functions write its parameters.
- **Program:** `patches/fmbd/fmbd.s`. Trigger `A100`, parameters `C002`-`C005`, output `A107` (FINDINGS section 10, "The
  interface of a tone"). Its state is in the DSP words `0083`-`008C`, which the stock tone uses too.
- **Care for the chip:** no jump, no condition flag, no reciprocal, one operation per instruction, and only
  operation forms that Roland's TR-8 programs use. It is shorter than every stock BD tone.
- **Stored data:** none. A kit stores the tone number as before. After a stock reflash or with another build,
  the same kit plays the stock tone 7. A power cut loses nothing.
- **Combines** with every other build (`--patch motion --patch fmbd`): it uses no free memory.

## Build

`python3 -I tools/tr8patch.py TR8_UPD.BIN OUT.BIN --patch fmbd-midimon` (with the monitor) or `--patch fmbd`.
To rebuild `payload.json` after a change of `fmbd.s`: `python3 -I patches/fmbd/build.py CLONE`.

## Tests

- `tests/emu_fmbd.py` (in `run_all.sh`): only the program and its length change in the image; the stock loader sends
  exactly our 360 bytes to core B at `0x0500`; the stock knob functions write the parameters that the program reads.
- `tools/dsp/emu_tr8.py`: the sound, in enorrmann's emulator, beside the stock tone (journal 6.34). It needs a
  clone of their repository with `tools/dsp/emu_tr8.patch`.
- **Not covered:** the real DSP. The emulator follows measurements made on a SYSTEM-1 and a SYSTEM-8.

## Hardware checklist

**Risk:** a bad DSP program can hang the sound engine. The updater does not depend on it: hold step [1] at power-on and
flash the stock file (docs/UPDATE.md, "Recovery"). Keep that file ready before you start.

**Before you start:** select a kit whose BD tone is not 7. **Do not save a kit with BD tone 7** before check 8
passes: the unit would load the program at every start. Turn the volume of your speakers down.

1. The unit starts, and a pattern plays as before with BD tone 1.
2. Stop. Select BD tone 7. The panel still answers, and nothing sounds.
3. Turn the BD level down, press the BD pad, then raise the level: a bass drum.
4. TUNE, DECAY and ATTACK, each from minimum to maximum: pitch, length, brightness.
5. Play a pattern with accents and all 11 instruments, then with reverb, delay and scatter: no dropout, no hang.
6. Long DECAY and fast BD steps: is there a click at each new hit?
7. Change between tone 7 and the other BD tones, stopped and while playing: no burst, no lasting sound.
8. Ten minutes of play on tone 7: no hang.

If something fails, note the check number and what still answers (panel, sequencer, sound), then recover.
