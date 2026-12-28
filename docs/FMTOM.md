# FM toms on LT, MT and HT pads 10 and 11 (experiment)

Two toms with FM synthesis, on the second processor of the TR-8, for [issue #7](https://github.com/yo1frenchtoast/tr8-re/issues/7).
[**h7g8yf7n6t-alt**](https://github.com/h7g8yf7n6t-alt) asked for an FM tom with a sine wave and sub bass. The request for more drum engines is from
[**wtkdwc**](https://github.com/wtkdwc), the idea of an FM engine from [**yesfuckingplease**](https://github.com/yesfuckingplease).
**Andrei Dabrakou** ([**andrdobr666**](https://github.com/andrdobr666)) found how to add a tone on the second processor, and added tones 10 and up to the toms, in
[tr8-samples](https://github.com/andrdobr666/tr8-samples) (MIT): this patch uses their method and their place in the memory.
[**cold-inferno**](https://github.com/cold-inferno) found the DSP programs in the firmware. [**enorrmann**](https://github.com/enorrmann) documented the
instruction set and wrote the assembler and the emulator ([roland-plugout-reveng](https://github.com/enorrmann/roland-plugout-reveng), MIT).

**Status: runs on a TR-8** (owner's unit, builds 69 and 70, 2026-12-28, without the 7X7), checked by measurement (Results, below).
The owner accepted the sound, the kit change and the power cycle on build 70.

## What changes

**All the stock tones stay**: nine for each tom (three without the 7X7). Each tom has its own choice.

| Pad | Voice |
|---|---|
| 10 | A: a sine with a pitch drop and sub bass |
| 11 | B: the same with an FM attack |

| Knob (figures in emulation; the unit agrees, Results) | LT | MT | HT |
|---|---|---|---|
| TUNE, left / middle / right | 45 / 63 / 80 Hz | 68 / 92 / 115 Hz | 100 / 135 / 170 Hz |
| DECAY, time to -20 dB | 0.16 / 0.44 / 1.2 s | 0.14 / 0.4 / 1.0 s | 0.12 / 0.34 / 0.9 s |
| LEVEL | as stock | as stock | as stock |

The lowest stock pitches on the owner's unit are 58, 78 and 101 Hz, the longest times 0.37, 0.24 and 0.23 s [unit] (FINDINGS section 10, "LT, MT and HT on the second processor").

## How it works

- **Program** `patches/fmtom/fmtom.s`, one source for the six programs; `tom.py` gives the addresses and constants. A sine carrier, a pitch drop of 18 ms, a soft saturation `s (1.5 - 0.5 s s)`.
  Voice B adds a modulator at 1.41 times the pitch, with the same 18 ms envelope and a depth that grows with the hit.
- **Velocity:** the level of a hit follows stock tone 2: 0.081 + 0.044 x trigger, at most 1.25, the same for the three toms. The sequencer sends
  the same strength to all instruments (4 for a normal step, up to 12.25) [code]. A MIDI note at velocity 100 acts as 12.25 on all three toms [unit, build 69: from the level of a voice with a known curve].
- **No click:** amplitude and level are smoothed (0.7 ms), and the phase does not start again on a loud tail.
- **Size:** 92 (A) and 111 (B) instructions with the end words; the longest stock program of each tom has 210 [code]. State: 18 words from `0064` (LT, HT) and `012C` (MT), inside the cells of the stock tones.

Main processor (`appA`): the two sites of `fmrs` (FMRS.md), with `tom_last` and `tom_read` (84 bytes at `0x6029FDC8`), which open a set of tones for each instrument.

Second processor (`appB`):

| Address | Original | New |
|---|---|---|
| `0x60007420`, `0x60007892`, `0x60007D1E` | limit check of the tone change of LT, MT, HT | `lt_select`, `mt_select`, `ht_select` |
| `0x60007424`, `0x60007896`, `0x60007D22` | `movs r4, #0` | `nop` |
| `0x60006E7A` | two instructions of the kit load | `pad6_kit`: the selectors for the tones of the kit |
| `0x6000443C`, `0x601017AC` | start of the RTOS memory pool | `0x60113000` |
| `0x60110000` | after the image | our code and the DSP programs, 4.1 KB (8.5 KB with all the FM drums) |

- **The selectors** put our program record in the place of the record of tone 9 (`0x60039D80`, `0x60039DC8`, `0x60039E10`), in RAM, and go on with tone 9, so its knob functions run. Any other tone puts
  the stock record back.
- **Tasks:** the same as `fmrs`: the panel and kit-load code reads registers and the caller's stack only; the selectors run in the task of `appB` that receives the parameters [code]. No flash access.
- **Stored data:** none. A kit stores the tone number, now 10 or 11. Without the 7X7, another build or the stock firmware plays tone 1. **With the 7X7, choose another tone in these kits before you flash a
  build without this patch:** nothing checks the number there, and the stock firmware reads a small data block in the place of a program [code] (FMDRUMS.md, "Going back"). A power cut loses nothing.
- **Combines** with every other build. With the other FM drums of the second processor use one patch, with the names in the order `fmrs`, `fmhh`, `fmcy`, `fmtom` (`fmhh-fmtom`,
  `fmrs-fmhh-fmcy-fmtom`...). It does not combine with tr8-samples (same tones, same memory).

## Build

`python3 -I tools/tr8patch.py TR8_UPD.BIN OUT.BIN --patch fmtom` (or one of the names above; `-midimon` for the monitor).
To rebuild the payloads: `python3 -I patches/fmhh/build.py CLONE` (enorrmann's repository; needs clang and ld.lld). It builds all the FM drums of the second processor.

## Tests

- `tests/emu_fm7x7.py ... fmtom` (in `run_all.sh`): programs and records, tone changes in every order, kits, knobs and long sessions on both processors, against the stock image.
- `tests/emu_fmpad.py ... lt mt ht` (in `run_all.sh`): the panel opens only these pads and the kit load keeps them, with and without the 7X7.
- `tests/emu_fmhh.py` with the name of the patch (in `run_all.sh`): the rest of both images stays as stock; the other FM drums in the same build.
- `tools/dsp/emu_fmtom.py`: the sound in enorrmann's emulator: pitch, length, level, fast hits, and cells left full by another tone. `tools/dsp/check_forms.py`: forms and constants.
- **Not covered:** the real DSP; the time budget of the two cores.

## Level against the stock tones

Loudest 100 ms with K-weighting, velocity 100, knobs in the middle. Stock: the owner's unit [unit, 2026-12-28]. FM: [emulation].

| | Tone 1 | Tone 2 | Tone 3 | FM A | FM B |
|---|---|---|---|---|---|
| LT | -41.6 | -44.3 | -41.9 | -41.9 | -42.1 |
| MT | -42.5 | -44.7 | -42.9 | -41.2 | -41.3 |
| HT | -41.5 | -44.3 | -45.1 | -41.0 | -41.1 |

## Results on the unit

Build 70 (`fmbd-fmsd-midimon` + `usbmidi` + `fmrs-fmhh-fmcy-fmtom`), 2026-12-28, a unit without the 7X7, from the computer with the monitor. All [unit]. Velocity 100, the other knobs in the middle.
Level = loudest 100 ms with K-weighting; time = to -20 dB.

| Case | LT, A / B | MT, A / B | HT, A / B |
|---|---|---|---|
| middle | -41.5 / -41.7, 447 ms, 65 Hz | -41.1 / -41.3, 383 ms, 95 Hz | -40.6 / -40.7, 313 ms, 139 Hz |
| DECAY 0 | -44.0 / -44.3, 152 ms | -44.1 / -44.4, 130 ms | -44.0 / -44.2, 106 ms |
| DECAY max | -40.5 / -40.7, 1219 ms | -40.0 / -40.1, 1032 ms | -39.2 / -39.3, 860 ms |
| TUNE 0 | -43.0 / -43.1, 47 Hz | -41.8 / -42.0, 70 Hz | -41.0 / -41.1, 103 Hz |
| TUNE max | -40.7 / -40.9, 83 Hz | -40.7 / -40.9, 119 Hz | -40.4 / -40.5, 175 Hz |

| Velocity, DECAY 0 | 20 | 45 | 60 | 80 | 100 | 127 |
|---|---|---|---|---|---|---|
| LT, FM A | -58.4 | -57.6 | -53.9 | -49.5 | -44.1 | -39.5 |
| LT, stock tone 2 | -64.9 | -58.5 | -54.3 | -50.1 | -45.6 | -41.8 |

MT and HT have the same curve as LT within 0.3 dB. The softest notes are 6 dB louder than on stock tone 2.

| Check | Result |
|---|---|
| All 11 instruments | sound after the flash |
| Pads (pads 1 to 16 in build 69) | 1, 2, 3, 10 and 11 select a tone, the others do nothing |
| LEVEL 0 (build 69) | silence (-114 to -144) |
| Tone changes while playing (build 69) | 20 for each tom between tones 1, 2, 10 and 11, no silent hit |
| Play (build 69) | four minutes with FM on all ten instruments that have it, toms changing between A and B, knob changes, reverb, delay and scatter: no hang, sound throughout, silence after STOP |
| Stored kits and patterns | unchanged after the original tones were selected again |
| Steps of the sequencer, measured one by one | not done |
| Sound by ear; kit change and back; power cycle | accepted by the owner |
| 7X7, stock reflash | not checked yet |

Build 69 had another velocity curve for LT than for MT and HT: LT was 4 dB too quiet and the others 2.5 dB too loud. The number of instructions is the same in build 70.

## Hardware checklist

**Risk:** the same as [FMRS.md](FMRS.md): an error on the second processor can silence eight instruments. Keep Roland's file ready (docs/UPDATE.md, "Recovery"). Turn your speakers down.

1. The unit starts; all 11 instruments sound.
2. INST, LT, pad 10, then pad 11; the same for MT and HT. Pads 1 to 3 still play the stock tones; the other pads do nothing without the 7X7.
3. TUNE, DECAY and LEVEL at both ends; soft and loud notes; a pattern with normal, weak and accented steps.
4. Fast hits with a long DECAY: no click.
5. Tone changes while playing; a kit change and back; four minutes of play with all FM drums.
6. Power off and on: the kit keeps tone 10 or 11.
7. A unit with the 7X7; Roland's file flashed again.
