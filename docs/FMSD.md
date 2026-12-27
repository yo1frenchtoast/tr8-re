# FM snare drum in place of SD tone 2 (experiment)

The second drum voice that we wrote for the DSP of the TR-8, after the [FM bass drum](FMBD.md), for
[issue #7](https://github.com/yo1frenchtoast/tr8-re/issues/7). The request for more drum engines is from
[**wtkdwc**](https://github.com/wtkdwc), the idea of an FM engine from [**yesfuckingplease**](https://github.com/yesfuckingplease).
[**cold-inferno**](https://github.com/cold-inferno) found the DSP programs in the firmware. [**enorrmann**](https://github.com/enorrmann) documented the
instruction set; their assembler, emulator and drum examples ([roland-plugout-reveng](https://github.com/enorrmann/roland-plugout-reveng), MIT) made this
voice possible. The recipe (two shell modes at 1 : 1.47, a short pitch drop, noise for the wires) is that of the synthetic snare of
[Mutable Instruments Plaits](https://github.com/pichenettes/eurorack) by **Emilie Gillet** ([pichenettes](https://github.com/pichenettes), MIT), read in enorrmann's port.

**Status: runs on a TR-8** (owner's unit, build 57, 2026-12-27), checked by measurement in part (Results below). The owner likes the sound, but found it much too loud: the level is 12 dB lower since build 58, and follows the stock tone 2 since build 60 (Level, below).
**Beta** in the web flasher, with the bass drum: <https://yo1frenchtoast.github.io/tr8-re/beta/fm-bd/>. The owner accepts the level (2026-12-27).

## What changes

SD tone 2 (model 1) becomes an FM snare drum. **The stock sound of SD tone 2 is not available with this build.** Nothing else
changes. A unit without the 7X7 has only SD tones 1 and 2, so tone 1 is its only stock snare with this build.

| Knob | Effect |
|---|---|
| TUNE | pitch of the shell, 125 to 249 Hz in emulation |
| SNAPPY | level of the noise: 0 = the shell alone |
| DECAY | length of the noise and, less, of the shell |
| LEVEL, COMP | as stock |

The FM depth is fixed. It is highest at the start of each hit, and an accent makes it higher.

## How it works

| Address | Original | New |
|---|---|---|
| `0x6008B088` | DSP program of SD model 1, 2832 bytes, 346 instructions | our program, 636 bytes, 97 instructions with the end words; the rest of the stock bytes stay, unused |
| `0x6008BBC4` | its length in the program record, 2832 | 636 |

- **No ARM code and no hook**, so no task, no flash access and no shared variable. The stock loader sends the program
  to the DSP when the tone is selected, and the stock knob functions write its parameters.
- **Program:** `patches/fmsd/fmsd.s`. Trigger `A101`, noise `6016`, parameters `C013` (TUNE), `C016` (DECAY), `C017` (SNAPPY), `C018` (LEVEL),
  output `A108` (FINDINGS section 10, "The interface of a tone"). Its state is in the DSP words `014B`-`0160`, which the stock tone uses too.
- **DSP time:** 249 instructions per sample fewer than the stock tone.
- **Care for the chip:** the same rules as the FM bass drum. All 95 instructions have a form that the 43 programs of `appA` use.
- **Stored data:** none. A kit stores the tone number as before. After a stock reflash or with another build,
  the same kit plays the stock tone 2. A power cut loses nothing.
- **Combines** with every other build, `fmbd` included: it uses no free memory.

The emulator does not model the instruction that makes the noise `6016`. On the unit it has the level of white noise in -1..1.

## Build

`python3 -I tools/tr8patch.py TR8_UPD.BIN OUT.BIN --patch fmsd-midimon` (with the monitor) or `--patch fmsd`.
To rebuild `payload.json` after a change of `fmsd.s`: `python3 -I patches/fmsd/build.py CLONE`.

## Tests

- `tests/emu_fmsd.py` (in `run_all.sh`): only the program and its length change in the image; the stock loader sends
  exactly our 636 bytes to core B at `0x2100`; the stock knob functions write the parameters that the program reads.
- `tools/dsp/emu_fmsd.py`: the sound, in enorrmann's emulator, over the range of each knob: peak, length, pitch, a roll, fast hits, and cells
  left full by another tone.
- **Not covered:** the real DSP and the real noise.

## Hardware checklist

**Risk:** a bad DSP program can hang the sound engine. The updater does not depend on it: hold step [1] at power-on and
flash the stock file (docs/UPDATE.md, "Recovery"). Keep that file ready before you start.

**Before you start:** if a kit already uses SD tone 2, the unit loads the program at power-on. Select SD tone 1 in the kit that you
use, before you flash. The panel stores the tone in the kit at once. Turn the volume of your speakers down.

1. The unit starts, and a pattern plays as before with SD tone 1.
2. Stop. Select SD tone 2 (INST, SNARE DRUM, pad 2). The panel still answers, and nothing sounds.
3. Turn the SD level down, press the SD pad, then raise the level: a snare drum. Compare its level with tone 1.
4. TUNE, SNAPPY and DECAY, each from minimum to maximum. SNAPPY at 0: no noise.
5. Play a pattern with accents and all 11 instruments, then with reverb, delay and scatter: no dropout, no hang.
6. Fast SD steps with a long DECAY: is there a click at each new hit?
7. Change between tones 1 and 2, stopped and while playing: no burst, no lasting sound.
8. Ten minutes of play on tone 2: no hang.

## Level against the stock tones

The loudest 100 ms with K-weighting (ITU-R BS.1770, one channel), notes by MIDI, COMP 0, the other knobs in the middle, velocity 100 unless given.
Stock: build 59, no FM patch [unit, 2026-12-27]. FM before: build 58 [unit]. FM now: build 60 [unit, 2026-12-27].

| Case | Stock tone 1 | Stock tone 2 (replaced) | FM before | FM now |
|---|---|---|---|---|
| knobs in the middle | -52.3 | -41.9 | -41.4 | -42.7 |
| DECAY 0 | -51.6 | -42.3 | -46.0 | -47.1 |
| DECAY max | -50.5 | -41.8 | -40.7 | -42.0 |
| SNAPPY max | -45.5 | -37.2 | -34.4 | -36.3 |
| velocity 60 | -67.3 | -53.6 | -48.8 | -53.0 |
| velocity 127 | -47.4 | -35.6 | -41.5 | -38.2 |

The stock tone 1 is 10 dB quieter than the stock tone 2: beside tone 1 the FM snare stays loud, as the tone that it replaces. Before, a trigger above 15.6 gave no more
level (notes give up to 36.5). Now the level follows the trigger; the pitch and FM envelope does not, so that the character stays.

## Results on the unit

Build 57 (`fmbd` + `fmsd` + monitor), 2026-12-27. Notes, CC and buttons by MIDI, sound from the USB audio, 96 kHz, reverb and delay at 0. All [unit].

| Knob (CC value) | 0 | 32 | 64 | 96 | 127 | Emulator, 0 / middle / max |
|---|---|---|---|---|---|---|
| TUNE, Hz | 125 | 158 | 190 | 218 | 248 | 125 / 190 / 249 |
| SNAPPY, dB above 1 kHz | -21.7 | -10.5 | -5.7 | -2.3 | -1.2 | -24.8 / -6.2 / -1.4 |
| DECAY, ms to 10% | 60 | 154 | 228 | 274 | 296 | 60 / 228 / 318 |

| Check | Result |
|---|---|
| 1 | The unit starts; a pattern plays with SD tone 1 |
| 2 | Pass: silence during the selection of tone 2 |
| 3 | Pass; silence at level 0. **Louder than tone 1**: about 17 to 20 dB with both LEVEL knobs in the middle. The stock tone 2 was not measured |
| 4 | Pass |
| 5 | Pass (build 58): 5 min with the kit's pattern, snare notes by MIDI, reverb, delay, scatter and knob changes: no hang |
| 6 | Pass, SNAPPY at 0: sharpest step 6 to 7% of the peak in a roll, 6% for one hit |
| 7 | Pass: 30 changes between tones 1 and 2 stopped (build 57), 30 while playing (build 58) |
| 8 | Pass (build 58): ten minutes of play with tone 2 selected, the second half with the snare playing four times a second: no hang |
| Level, build 58 | 6 to 7 dB above tone 1 with the same knobs (-39.5 and -46 dBFS) |

**Pitfall:** the SNAPPY knob of this unit moves by itself between 160 and 166 of 255, and then replaces a value sent by CC. The first rolls had noise at "SNAPPY 0" for this
reason. Read the parameter again after each measurement.
