# FM hi-hats on CH and OH pad 6 (experiment)

A closed and an open hi-hat with FM synthesis, on the second processor of the TR-8, for
[issue #7](https://github.com/yo1frenchtoast/tr8-re/issues/7). The request for more drum engines is from
[**wtkdwc**](https://github.com/wtkdwc), the idea of an FM engine from [**yesfuckingplease**](https://github.com/yesfuckingplease).
**Andrei Dabrakou** ([**andrdobr666**](https://github.com/andrdobr666)) found how to add a tone on the second processor, in
[tr8-samples](https://github.com/andrdobr666/tr8-samples) (MIT): this patch uses their method, their hook sites and their place in the memory.
[**cold-inferno**](https://github.com/cold-inferno) found the DSP programs in the firmware. [**enorrmann**](https://github.com/enorrmann) documented the
instruction set and wrote the assembler and the emulator ([roland-plugout-reveng](https://github.com/enorrmann/roland-plugout-reveng), MIT).

**Status: runs on a TR-8** (owner's unit, build 67, 2026-12-27, without the 7X7), checked by measurement (Results, below). The owner accepts the sound.
**Beta** in the web flasher, with the other FM drums: <https://yo1frenchtoast.github.io/tr8-re/beta/fm-bd/>.

## What changes

CH pad 6 and OH pad 6 select two FM hi-hats with the same sound and two lengths, with and without the 7X7. **All the stock tones stay:** each instrument has five
(two without the 7X7), and this is a sixth.

| Knob (figures in emulation; the unit agrees, Results) | CH | OH |
|---|---|---|
| TUNE | pitch of the three operators, x 0.52 to 1.3; left is also denser | the same |
| DECAY, time to 10% | 16, 42, 134 ms (left, middle, right) | 106, 354, 750 ms |
| LEVEL | as stock | as stock |

**CH cuts OH**, whatever the tone of CH: the sound ends in about 5 ms. When both come on the same step, only CH sounds.

## How it works

- **Sound** (`patches/fmhh/fmhh.s`, one text for both; `hh.py` makes the two programs): two operators at 1210 and 1873 Hz modulate each other with a depth of 3, which gives a dense spectrum,
  almost a noise. Both modulate a third operator at 7300 Hz (depth 1.5). Then two high-passes at 5 kHz and two low-passes at 10 kHz. Separate pairs of operators gave a bell, not a hi-hat.
- **Choke:** Roland's OH programs read the trigger of CH (`6012`) themselves (FINDINGS section 10, "CH and OH on the second processor"), and so does ours. Nothing to patch in the ARM code.
- **Velocity:** the level of a hit is 0.28 + 0.0588 x trigger, the curve of the stock tones 2, measured on the unit (below). The stock hi-hats follow the velocity much less than RS or BD.
- **Limit:** the output is limited to 0.5 before the amplitude. Without it, the filters could give a burst of about 19 (full scale: 1) when the memory still has another tone's values [emulation].
- **Size:** 119 (CH) and 135 (OH) instructions with the end words; the longest stock programs have 137 and 176 [code]. All instructions have a form that Roland's programs use.
  State: 30 words from `01F4` (CH) and `02BC` (OH), inside the cells of the stock tones.

Main processor (`appA`): the two sites of `fmrs` (FMRS.md), with `pad6_last` and `pad6_read`, which open tone 6 for a set of instruments.

Second processor (`appB`):

| Address | Original | New |
|---|---|---|
| `0x60008504`, `0x60008918` | limit check of the tone change of CH, OH | `ch_select`, `oh_select` |
| `0x60008508`, `0x6000891C` | `movs r4, #0` | `nop` |
| `0x60006E7A` | two instructions of the kit load | `pad6_kit`: the selectors for the tones of the kit |
| `0x6000443C`, `0x601017AC` | start of the RTOS memory pool | `0x60111000` |
| `0x60110000` | after the image | our code and the DSP programs, 1.7 KB (2.4 KB with the clave) |

- **The selectors** put our program record in the place of tone 5's (`0x60039E70`, `0x60039E98`, in RAM) and go on with tone 5, so the knob functions are those of tone 5. Any other tone puts the stock record back.
- **Tasks:** the same as `fmrs`: the panel and kit-load code reads registers and the caller's stack only; the selectors run in the task of `appB` that receives the parameters, the only one that reads
  these table entries [code]. No flash access.
- **Stored data:** none. A kit stores the tone number, now 6. Without the 7X7, another build or the stock firmware plays tone 1. **With the 7X7, choose another tone in these kits before you flash a build without this patch:** nothing checks the number there, and
  the stock firmware loads a wrong program or an empty address (FMDRUMS.md, "Going back"). A power cut loses nothing.
- **Combines** with every other build. With the FM clave, use `--patch fmrs-fmhh`: the two share the kit-load hook and the pad code. With the FM cymbals: `fmhh-fmcy` or `fmrs-fmhh-fmcy` (FMCY.md); add `-fmtom` for the FM toms (FMTOM.md). It does not combine with tr8-samples (same memory).

## Build

`python3 -I tools/tr8patch.py TR8_UPD.BIN OUT.BIN --patch fmhh` or `--patch fmrs-fmhh` (`-midimon` for the monitor).
To rebuild the payloads: `python3 -I patches/fmhh/build.py CLONE` (enorrmann's repository; needs clang and ld.lld). Run it after a change of `patches/fmrs/fmrs.s` too.

## Tests

- `tests/emu_fmhh.py` (in `run_all.sh`): the second processor's own tone change, kit load and knob functions, in emulation, for each drum and each combination in a kit.
- `tests/emu_fmpad.py ... ch oh` (in `run_all.sh`): the panel opens only these pads and the kit load keeps them, with and without the 7X7.
- `tools/dsp/emu_fmhh.py`: the sound in enorrmann's emulator: length, spectrum, the choke, fast hits, and cells left full by another tone.
- **Not covered:** the real DSP; the time budget of the core that plays LT, MT, CH and OH.

## Level against the stock tones

Loudest 100 ms with K-weighting, notes by MIDI, knobs in the middle. Stock: the owner's unit [unit, 2026-12-27]. FM: [emulation], with the triggers that these velocities give for RS tone 3.

| Velocity | CH 1 | CH 2 | FM CH | OH 1 | OH 2 | FM OH |
|---|---|---|---|---|---|---|
| 20 | -59.4 | -65.9 | -61.2 | -50.6 | -61.2 | -55.0 |
| 45 | -59.0 | -63.2 | -60.6 | -50.2 | -58.6 | -54.4 |
| 60 | -57.0 | -60.2 | -58.3 | -48.2 | -55.6 | -52.1 |
| 100 | -51.0 | -52.5 | -50.6 | -41.6 | -47.9 | -44.4 |
| 127 | -48.8 | -48.7 | -46.6 | -39.4 | -44.0 | -40.4 |

## Results on the unit

Build 67 (`fmbd-fmsd-midimon` + `usbmidi` + `fmrs-fmhh`), 2026-12-27, a unit without the 7X7, from the computer with the monitor. All [unit].

| Case | CH, loudest 100 ms | CH, ms to 10% | OH, loudest 100 ms | OH, ms to 10% |
|---|---|---|---|---|
| middle, velocity 100 | -49.9 | 46 | -43.5 | 367 |
| DECAY 0 | -54.3 | 14 | -47.5 | 108 |
| DECAY max | -44.9 | 139 | -42.3 | 749 |
| TUNE 0 | -51.1 | 45 | -44.7 | 349 |
| TUNE max | -50.1 | 45 | -43.9 | 364 |
| velocity 20 | -58.9 | 44 | -52.3 | 349 |
| velocity 45 | -58.4 | 44 | -51.8 | 347 |
| velocity 60 | -56.2 | 44 | -50.2 | 356 |
| velocity 127 | -46.0 | 45 | -39.7 | 344 |

| Check | Result |
|---|---|
| All 11 instruments | sound after the flash |
| LEVEL at 0 | silence (CH -143, OH -105) |
| CH cuts OH, DECAY of OH at max, LEVEL of CH at 0 | from -41 to -107 dB in the next 10 ms, then silence |
| CH 2 and OH 2 after tone 6 | the same level as before |
| Tone changes while playing | 24 for each drum between tones 1, 2 and 6, no silent hit |
| Play | four minutes with FM on BD, RS, CH and OH, LT, MT and HT on tone 2 (their longest program), knob changes, reverb, delay and scatter: no hang, sound throughout, silence after STOP |
| Stored kits and patterns | unchanged after the original tones were selected again |
| Sound by ear; kit change and back; power cycle (owner, 2026-12-28) | Pass: the kit keeps tone 6 on both |
| 7X7, stock reflash | not checked yet |

## Hardware checklist

**Risk:** the same as [FMRS.md](FMRS.md): an error on the second processor can silence eight instruments. Keep Roland's file ready (docs/UPDATE.md, "Recovery"). Turn your speakers down.

1. The unit starts, and a pattern plays as before with all 11 instruments.
2. INST, CH, pad 6 and INST, OH, pad 6: the pads light. Pads 3 to 5 (without the 7X7) and 7 to 16 do nothing.
3. CH and OH steps play the FM sounds. Compare their levels with tones 1 and 2.
4. TUNE, DECAY and LEVEL of both, from minimum to maximum. LEVEL at 0: silence.
5. A CH step cuts a long OH, also with a stock CH, and with the LEVEL of CH at 0.
6. Tones 1 and 2 have their stock sounds again after tone 6.
7. Play with accents, weak steps, reverb, delay and scatter, with LT and MT on their heaviest tones: no dropout, no hang.
8. Another kit and back; off and on: the kit keeps tone 6 on both.
9. Ten minutes of play: no hang.
