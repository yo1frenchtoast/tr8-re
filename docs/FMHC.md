# FM shaker on HC pad 8 (experiment)

A shaker with FM synthesis for [issue #7](https://github.com/yo1frenchtoast/tr8-re/issues/7). [**h7g8yf7n6t-alt**](https://github.com/h7g8yf7n6t-alt) asked for it. The request for more
drum engines is from [**wtkdwc**](https://github.com/wtkdwc), the idea of an FM engine from [**yesfuckingplease**](https://github.com/yesfuckingplease).
[**cold-inferno**](https://github.com/cold-inferno) found the DSP programs in the firmware. [**enorrmann**](https://github.com/enorrmann) documented the
instruction set and wrote the assembler and the emulator ([roland-plugout-reveng](https://github.com/enorrmann/roland-plugout-reveng), MIT).
The idea of a shaker as many small random impacts is that of Perry Cook's PhISEM model; the code is ours.

**Status: runs on a TR-8** (owner's unit, builds 72 and 73, 2026-12-28, without the 7X7), checked by measurement (Results, below).
The owner accepted the sound, the kit change and the power cycle on build 73. **Beta** in the web flasher, with the other FM drums: <https://yo1frenchtoast.github.io/tr8-re/beta/fm-bd/>.

## What changes

HC pad 8 selects a shaker. **All the stock tones stay**: seven for HC (three without the 7X7).

| Knob | Effect |
|---|---|
| TUNE | brightness: centre of the sound at 6.4 kHz (left), 8.6 (middle), 13.2 (right) |
| DECAY | length to -20 dB: 0.05 / 0.12 / 0.44 s |
| LEVEL | as stock |

A hard hit is louder and starts a little faster.

## How it works

**The voice** (`patches/fmhc/fmhc.s`, 74 instructions with the end words; the longest stock program of HC has 146). A sine of 3.4 to 11 kHz whose phase is modulated by noise, multiplied by grains of
0.5 ms over a soft bed, with an attack of 5 to 9 ms. Each sample, a draw starts a grain or not, with a random strength: about 1700 grains per second are heard.
The draw adds the noise to a phase that wraps, so the number of grains does not depend on the size or the shape of the noise: we know only its level (FINDINGS section 10, "The interface of a tone").

Input: trigger `A102`, noise `6016`, `C022` LEVEL, `C023` and `C026` DECAY, `C027` TUNE. Output `A109`. State: DSP words `0214`-`0221`, which the stock tones use too.

| Address | Original | New |
|---|---|---|
| `0x6008FD48` | empty entry 8 of the table of HC programs | our record (`0x6029FB10`) |
| `0x6008FD6C` | empty entry 8 of the table of start values | those of HC tone 2 |
| eight `cmp #7` before the `tbb` tables of HC, from `0x6002386A` (`_HC_TBB` in `tools/tr8patch.py`) | tones 1 to 7 | tones 1 to 8 |
| the padding byte after each of these tables | 0 | the byte of tone 2: its knob functions |
| four calls of `FUN_6001AB08` | last tone of the panel | `tone_last` |
| `0x600510FA` | writes tone 1 over a tone above the limit | `tone_keep` |

- **A place for one more tone only:** each table has one padding byte. A second FM tone on HC would need other tables.
- **Tasks:** `tone_last` and `tone_keep` (`patches/fmhc/pads.s`) run in the task of their stock callers, as in [FMSD.md](FMSD.md). They read registers and the caller's stack only. No flash access, no
  variable. The stock loader sends the program to the DSP when the tone is selected.
- **Memory:** 580 of the 768 bytes at `0x6029FAC8` in the add-on region (`FMHC_IMAGE`).
- **Stored data:** none. A kit stores the tone number as before, now 8. After a stock reflash, a firmware update or with another build, the number stays in the kit. Without the 7X7, the kit then plays
  tone 1. With the 7X7, the kit load reads an empty address [code]: the sound can stop. **Choose another tone before you flash** ([FMDRUMS.md](FMDRUMS.md), "Going back"). A power cut loses nothing.
- **Combines** with every other build. With the other FM drums of the main processor, use `--patch fmbd-fmsd-fmhc`: they share the pad code. All the FM drums: `--patch fmdrums`.

## Build

`python3 -I tools/tr8patch.py TR8_UPD.BIN OUT.BIN --patch fmhc`. To rebuild the payloads after a change of `fmhc.s` or `pads.s`: `python3 -I patches/fmhc/build.py CLONE`.

## Tests

- `tests/emu_fmhc.py`: the records, the program, the listed sites and nothing else; the stock loader sends exactly our 496 bytes to core B at `0x3D00`; the stock knob functions write the parameters that
  the program reads.
- `tests/emu_fmpad.py` (`hc`): the panel, the kit load, the knobs and the tone change. `tests/emu_fm7x7.py`: the same beside the tones of the 7X7.
- `tools/dsp/emu_fmhc.py`: the sound in enorrmann's emulator: each knob, velocities, noise of other sizes and shapes, fast hits, cells full of another tone's values. `tools/dsp/check_forms.py`: every
  instruction has a form that Roland uses.
- The stock HC tone 2 does not run in the emulator (an instruction that it does not decode), so the level was set by measurement.

## Results on the unit

Owner's unit, without the 7X7, notes by MIDI, USB audio [unit, 2026-12-28]. Level = loudest 100 ms with K-weighting, LEVEL in the middle.

| | HC 1 | HC 2 | Shaker, build 72 | Shaker, build 73 |
|---|---|---|---|---|
| Velocity 20 | -43.7 | -50.2 | -76.3 | -44.2 |
| Velocity 60 | -43.1 | -44.6 | -58.2 | -42.5 |
| Velocity 100 | -36.8 | -38.3 | -43.2 | -36.4 |
| Velocity 127 | -30.5 | -33.1 | -38.4 | -32.0 |

- Build 72: the sound agrees with the emulator, but it was 6 dB too quiet, and its weak hits were nearly silent. Build 73 has a new velocity curve and 4.6 dB more.
- Pads 1, 2, 3 and 8 select a tone, the others do nothing. LEVEL at 0 is silent.
- Tone changes while playing: no silent hit. Four minutes of play with ten other FM sounds, knob changes, reverb, delay and scatter: no dropout.
- One reading with TUNE at 0 gave the brightness of the middle position. Four more readings were correct; the cause is not known [hyp: the unit's own knob replaced the CC value].
- The owner accepts the sound; HC stays on pad 8 after a kit change and after a power cycle.
- **Not done:** a unit with the 7X7; the sequencer's own weak and accented steps.
