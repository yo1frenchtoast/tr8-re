# FM crash and ride on CC pad 7 and RC pad 9 (experiment)

A crash and a ride with FM synthesis, on the second processor of the TR-8, for
[issue #7](https://github.com/yo1frenchtoast/tr8-re/issues/7). The request for more drum engines is from
[**wtkdwc**](https://github.com/wtkdwc), the idea of an FM engine from [**yesfuckingplease**](https://github.com/yesfuckingplease).
**Andrei Dabrakou** ([**andrdobr666**](https://github.com/andrdobr666)) found how to add a tone on the second processor, in
[tr8-samples](https://github.com/andrdobr666/tr8-samples) (MIT): this patch uses their method and their place in the memory.
[**cold-inferno**](https://github.com/cold-inferno) found the DSP programs in the firmware. [**enorrmann**](https://github.com/enorrmann) documented the
instruction set and wrote the assembler and the emulator ([roland-plugout-reveng](https://github.com/enorrmann/roland-plugout-reveng), MIT).

**Status: runs on a TR-8** (owner's unit, build 68, 2026-12-28, without the 7X7), checked by measurement (Results, below). The owner accepts the sound.
**Beta** in the web flasher, with the other FM drums: <https://yo1frenchtoast.github.io/tr8-re/beta/fm-bd/>.

## What changes

CC pad 7 selects an FM crash and RC pad 9 an FM ride, with and without the 7X7. **All the stock tones stay:** CC has six and RC eight (two each without the 7X7).

| Knob (figures in emulation; the unit agrees, Results) | Crash | Ride |
|---|---|---|
| TUNE | pitch of all operators, x 0.52 to 1.3 | x 0.7 to 1.6 |
| DECAY, time to -20 dB | 130, 460, 1420 ms (left, middle, right) | 160, 630, 1330 ms |
| LEVEL | as stock | as stock |

## How it works

- **Common core:** the two operators of the FM hi-hats (FMHH.md), 1210 and 1873 Hz, which modulate each other with a depth of 3.
- **Crash** (`patches/fmcy/crash.s`): the sum modulates 7300 Hz for a bright part of 45 ms (6 to 11 kHz). The difference modulates 4100 Hz for a darker part (2.8 to 8 kHz) with the length from DECAY.
- **Ride** (`patches/fmcy/ride.s`): the sum modulates 6100 Hz for the metal part (4.5 to 10 kHz). A "ping" (5293 Hz modulates 3350 Hz) is 2.3 times shorter and brighter on strong hits.
- **Velocity:** the level of a hit is 0.28 + 0.0588 x trigger, as for the FM hi-hats: 14 to 15 dB from velocity 20 to 127. The stock cymbals have 11 to 17 dB [unit].
- **Limit:** the output is limited after the mix, because the memory can have another tone's values when the tone is loaded.
- **Size:** 148 instructions each, with the end words. The longest stock programs have 220 (CC) and 151 (RC) [code]. All instructions have a form that Roland's programs use.
  State: 36 words from `0190` (CC) and 34 from `0226` (RC), inside the cells of the stock tones.

Main processor (`appA`): the two sites of `fmrs` (FMRS.md), with `fm_last` and `fm_read`, which open one tone for each instrument (a table of 12 bytes).

Second processor (`appB`):

| Address | Original | New |
|---|---|---|
| `0x60008CD6`, `0x6000901A` | limit check of the tone change of CC, RC | `cc_select`, `rc_select` |
| `0x60008CDA`, `0x6000901E` | `movs r4, #0` | `nop` |
| `0x60006E7A` | two instructions of the kit load | `pad6_kit`: the selectors for the tones of the kit |
| `0x6000443C`, `0x601017AC` | start of the RTOS memory pool | `0x60112000` |
| `0x60110000` | after the image | our code and the DSP programs, 2.0 KB (4.4 KB with the clave and the hi-hats) |

- **The selectors** put our program record in the place of the record of CC tone 6 (`0x60039EC4`) or RC tone 1 (`0x60039EE0`), in RAM, and go on with that tone, so its knob functions run. Any other tone puts the
  stock record back. The ninth entry of the stock RC table is empty [code].
- **Tasks:** the same as `fmrs`: the panel and kit-load code reads registers and the caller's stack only; the selectors run in the task of `appB` that receives the parameters, the only one that reads
  these table entries [code]. No flash access.
- **Stored data:** none. A kit stores the tone number, now 7 or 9. Without the 7X7, another build or the stock firmware plays tone 1. **With the 7X7, choose another tone in these kits before you flash a build without this patch:** nothing checks the number there, and
  the stock firmware loads a wrong program or an empty address (FMDRUMS.md, "Going back"). A power cut loses nothing.
- **Combines** with every other build. With the FM clave and the FM hi-hats, use one patch: `fmrs-fmcy`, `fmhh-fmcy` or `fmrs-fmhh-fmcy`; add `-fmtom` for the FM toms (FMTOM.md). It does not combine with tr8-samples (same memory).

## Build

`python3 -I tools/tr8patch.py TR8_UPD.BIN OUT.BIN --patch fmcy` (or one of the names above; `-midimon` for the monitor).
To rebuild the payloads: `python3 -I patches/fmhh/build.py CLONE` (enorrmann's repository; needs clang and ld.lld). It builds the hi-hats and the cymbals.

## Tests

- `tests/emu_fmhh.py ... fmcy` (in `run_all.sh`): the second processor's own tone change, kit load and knob functions, in emulation, for each drum and each combination in a kit.
- `tests/emu_fmpad.py ... cc rc` (in `run_all.sh`): the panel opens only these pads and the kit load keeps them, with and without the 7X7.
- `tools/dsp/emu_fmcy.py`: the sound in enorrmann's emulator: length, fast hits, and cells left full by another tone.
- **Not covered:** the real DSP; the time budget of the core that plays HT, RS, CC and RC.

## Level against the stock tones

Loudest 100 ms with K-weighting, velocity 100, knobs in the middle. Stock: the owner's unit [unit, 2026-12-28]. FM: [emulation].

| CC 1 | CC 2 | FM crash | RC 1 | RC 2 | FM ride |
|---|---|---|---|---|---|
| -45.2 | -47.5 | -46.3 | -55.7 | -56.1 | -55.5 |

## Results on the unit

Build 68 (`fmbd-fmsd-midimon` + `usbmidi` + `fmrs-fmhh-fmcy`), 2026-12-28, a unit without the 7X7, from the computer with the monitor. All [unit].

| Case | Crash, loudest 100 ms | Crash, ms to -20 dB | Ride, loudest 100 ms | Ride, ms to -20 dB |
|---|---|---|---|---|
| middle, velocity 100 | -45.7 | 433 | -54.4 | 616 |
| DECAY 0 | -46.4 | 128 | -58.1 | 152 |
| DECAY max | -45.8 | 1254 | -53.5 | 1322 |
| TUNE 0 | -46.9 | 386 | -55.0 | 606 |
| TUNE max | -46.2 | 468 | -54.7 | 602 |

| Check | Result |
|---|---|
| All 11 instruments | sound after the flash |
| LEVEL at 0 | silence (-142 for both) |
| Velocity 20 / 60 / 100 / 127, DECAY at 0 | crash -55.2 / -53.4 / -46.4 / -43.1; ride -67.0 / -64.8 / -58.4 / -54.6 |
| CC 2 and RC 2 after the FM tones | the same level as before |
| Tone changes while playing | 24 for each drum between tones 1, 2 and the FM tone, no silent hit |
| Play | four minutes with FM on BD, RS, CH, OH, CC and RC, LT, MT and HT on tone 2, knob changes, reverb, delay and scatter: no hang, sound throughout, -101 dB 5 s after STOP |
| Stored kits and patterns | unchanged after the original tones were selected again |
| Sound by ear; kit change and back; power cycle (owner, 2026-12-28) | Pass: the kit keeps the FM tones on both |
| 7X7, stock reflash | not checked yet |

## Hardware checklist

**Risk:** the same as [FMRS.md](FMRS.md): an error on the second processor can silence eight instruments. Keep Roland's file ready (docs/UPDATE.md, "Recovery"). Turn your speakers down.

1. The unit starts, and a pattern plays as before with all 11 instruments.
2. INST, CC, pad 7 and INST, RC, pad 9: the pads light. The other closed pads do nothing.
3. CC and RC steps play the FM sounds. Compare their levels with tones 1 and 2.
4. TUNE, DECAY and LEVEL of both, from minimum to maximum. LEVEL at 0: silence.
5. Tones 1 and 2 have their stock sounds again after the FM tones.
6. Play with accents, weak steps, reverb, delay and scatter, with HT and RS on their heaviest tones: no dropout, no hang.
7. Another kit and back; off and on: the kit keeps the FM tones.
8. Ten minutes of play: no hang.
