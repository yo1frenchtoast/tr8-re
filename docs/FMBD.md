# FM bass drums on BD pads 8 and 9 (experiment)

A test build for [issue #7](https://github.com/yo1frenchtoast/tr8-re/issues/7): does a TR-8 run a DSP program that
we wrote? The request for more drum engines is from [**wtkdwc**](https://github.com/wtkdwc), the idea of an FM engine from
[**yesfuckingplease**](https://github.com/yesfuckingplease). [**cold-inferno**](https://github.com/cold-inferno) found the DSP programs in the firmware, which instruction set they use
and what hangs the chip, and runs their own engine on a TR-8. [**enorrmann**](https://github.com/enorrmann) documented that instruction set; their
assembler and emulator ([roland-plugout-reveng](https://github.com/enorrmann/roland-plugout-reveng), MIT) made this voice possible.

**Since build 61 the drum is on BD pad 8 and every stock tone stays.** This place runs on the owner's unit, without the 7X7 (Results, builds 61 to 63), and it is in the public beta since 2026-12-27; the first beta had it on BD tone 3.

**Pad 9, the industrial drum, runs on the same TR-8** (build 64, 2026-12-27), checked by measurement (Results, build 64), and the owner accepts the sound; in the public beta since 2026-12-27. The results of the other builds are those of pad 8.

**Status of the sound on pad 8: runs on a TR-8** (owner's unit, build 56, 2026-12-27): the checks below pass by measurement, ten minutes of play included, and the owner hears it play normally, without a click. Only one unit ran it. Build 60 changed its level only (Level, below): measured and accepted by the owner; the ten minutes of play are those of build 56. **Beta** in the web flasher: <https://yo1frenchtoast.github.io/tr8-re/beta/fm-bd/>.
On the unit it ran with the monitor only; with the other mods it is checked in emulation.

## What changes

BD pad 8 selects a two-operator FM bass drum, with and without the 7X7. **All the stock tones that the panel can select stay.** The program takes the place of the stock
BD tone 8, a complete tone that no pad selects (FINDINGS section 10, "Tone numbers"). Builds 55 to 60 used BD tone 3 and removed its stock sound; build 54 used BD tone 7.

| Knob | Effect |
|---|---|
| TUNE | pitch, the same range as the stock tone |
| DECAY | length, about the same range as the stock tone |
| ATTACK | FM depth: 0 = a sine with a pitch sweep, maximum = the most harmonics |
| LEVEL, COMP | as stock |

The modulator ratio (1.4) and the pitch sweep are fixed.

### The industrial drum

BD pad 9 selects a second FM bass drum, `patches/fmbd/fmbd_hard.s`, in the place of the stock BD tone 9, which no pad selects either. The knobs have the same functions. The differences:

- The ratio is 2.76, which is not harmonic, and the modulator modulates itself.
- The FM depth is about twice that of pad 8 at its maximum (3 against 1.5), and one quarter of it stays for the whole note. At ATTACK 0 a little FM stays.
- A drive of 3 goes into a soft limiter. The level of the hit is applied after it, so a soft hit stays soft.

Level, loudest 100 ms with K-weighting, in the emulator [emulation]. For pad 8 with the knobs in the middle, the emulator and the unit both give -41.9.

| Case | Pad 8 | Pad 9 | Energy of pad 9 from 2.5 to 10 kHz | The same for pad 8 |
|---|---|---|---|---|
| knobs in the middle | -41.9 | -41.8 | -21 dB | -72 dB |
| ATTACK 0 | -41.7 | -42.2 | -33 dB | -73 dB |
| ATTACK max | -41.5 | -40.7 | -16 dB | -66 dB |
| DECAY 0 | -46.9 | -46.6 | -22 dB | -71 dB |
| DECAY max | -41.1 | -42.9 | -21 dB | -59 dB |
| trigger 4 (normal step) | -49.6 | -49.2 | -21 dB | -76 dB |
| trigger 0.5 (weakest step) | -53.0 | -52.3 | -21 dB | -77 dB |

## Use

1. Turn your speakers down. Press INST (DRUM SELECT), the BASS DRUM button, then pad 8, or pad 9 for the industrial drum.
2. Start a pattern with some BD steps.
3. Turn ATTACK: more or less FM.
4. Turn TUNE (pitch) and DECAY (length).
5. To go back, press INST, BASS DRUM and another pad. The kit stores each choice at once.

## How it works

| Address | Original | New |
|---|---|---|
| `0x60087610` | DSP program of BD tone 8 (model 7), 966 bytes | our program, 580 bytes, 88 instructions with the end words; the rest of the stock bytes stay, unused |
| `0x600879F8` | its length in the program record, 966 | 580 |
| `0x60087A68` | DSP program of BD tone 9 (model 8), 1004 bytes | our program, 756 bytes, 117 instructions with the end words |
| `0x60087E74` | its length in the program record, 1004 | 756 |
| 18 words from `0x6002379E` (`FMBD_KNOBS`, `FMBD9_KNOBS`) | the knob functions of tones 8 and 9 | those of tone 3 |
| four calls of `FUN_6001AB08` | last tone of the panel | `tone_last` |
| `0x600510FA` | writes tone 1 over a tone above the limit | `tone_keep` |

- **The pad:** `tone_last` (26 bytes at `0x6029FE48`, `patches/fmbd/tonepad.py`) takes the place of the four calls of `FUN_6001AB08`, the last tone that
  the panel can select: `0x60016808` (pad light), `0x6001AB68` and `0x6001AB9C` (tone group and colour), `0x6004DE6E` (pad press). It answers with the tone that is asked for when
  that is tone 8 or 9 of BD, and calls the stock function in all other cases.
- **The kit load:** `tone_keep` (36 bytes after it) takes the place of the call at `0x600510FA`. Without the 7X7, `FUN_60051098` puts every tone above the panel's limit back to
  tone 1 after each kit load, power-on included. `tone_keep` leaves out this write when the tone is BD 8 or 9. Build 61 did not have it: the drum was lost at the next kit load [unit].
- **Tasks:** both functions run in the task of their stock callers. They read registers and the caller's stack only, so they share nothing with another task.
  No flash access, no variable. The stock loader sends the program to the DSP when the tone is selected.
- **The knobs:** tones 8 and 9 of the stock firmware have their own knob functions. One byte for each tone in each of nine `tbb` tables gives them those of BD tone 3, which these programs were made for.
- **Program:** `patches/fmbd/fmbd.s`. Trigger `A100`, parameters `C007` (TUNE), `C008` (ATTACK), `C004` (DECAY), `C009` (LEVEL), output `A107` (FINDINGS section 10, "The
  interface of a tone"). Its state is in the DSP words `0083`-`0090`, which the stock tone uses too. `fmbd_hard.s` has the same inputs and output; its state is in `0083`-`0096`, also words of the stock tones.
- **Care for the chip:** no jump, no condition flag, no reciprocal, at most one calculation per instruction, and only
  instruction forms that Roland's TR-8 programs use (all 75 were compared with the 43 programs of `appA`; build 54 had two that they do not use). It is shorter than every stock BD tone. The same rules hold for `fmbd_hard.s` (117 instructions with the end words, all in forms of Roland's programs), but it is longer than several stock BD tones; the longest stock BD tone has 170, counted in the same way with the end words.
- **Fast hits:** both envelopes are smoothed (0.7 ms), and the phase starts again only when the last hit is nearly silent. The sharpest step in a roll at
  maximum DECAY goes from 57% to 1% of the peak [unit]. With DECAY in the middle it stays at 3%: there the phase does start again, on the end of the tail.
- **Stored data:** none. A kit stores the tone number as before, now 8 or 9. After a stock reflash or with another build, the number stays in
  the kit: without the 7X7 the kit plays tone 1; with the 7X7 it plays the stock firmware's own tone 8 or 9, a complete tone that no pad selects [code]. Choose another tone. A power cut loses nothing.
- **Combines** with every other build (`--patch motion --patch fmbd`): it is an add-on with 64 bytes of the add-on region (`TONEPAD_IMAGE`). With the FM snare, use `--patch fmbd-fmsd`: the two share `tone_last`.

## Build

`python3 -I tools/tr8patch.py TR8_UPD.BIN OUT.BIN --patch fmbd-midimon` (with the monitor) or `--patch fmbd`.
To rebuild `payload.json` after a change of `fmbd.s` or `fmbd_hard.s`: `python3 -I patches/fmbd/build.py CLONE`, then `python3 -I patches/fmsd/build.py CLONE`.

## Tests

- `tests/emu_fmbd.py` (in `run_all.sh`): only the two programs, their lengths and the listed sites change in the image; the stock loader sends
  exactly our 580 or 756 bytes to core B at `0x0500`; the stock knob functions write the parameters that the programs read.
- `tests/emu_fmpad.py` (in `run_all.sh`): without and with the 7X7, only pads 8 and 9 open (light, colour, press) and the other pads and instruments stay as stock; a kit load keeps
  tones 8 and 9 and corrects all other numbers as stock; the
  knobs and the tone change write the same DSP registers as the stock tone 3; the other nine tones keep their programs and knobs.
- `tools/dsp/emu_tr8.py`: the sound, in enorrmann's emulator, beside the stock tone (journal 6.36). It needs a
  clone of their repository with `tools/dsp/emu_tr8.patch`.
- **Not covered:** the real DSP. The emulator follows measurements made on a SYSTEM-1 and a SYSTEM-8.

## Hardware checklist

**Risk:** a bad DSP program can hang the sound engine. The updater does not depend on it: hold step [1] at power-on and
flash the stock file (docs/UPDATE.md, "Recovery"). Keep that file ready before you start.

**Before you start:** select a kit that you can change. **The panel stores the tone in the kit:** after
the selection of BD tone 3 (build 55), the stored kit had it too, without a kit change or a save [unit, 2026-12-27]. So the unit can load the program at the next
start. To undo it, select the former tone again. Turn the volume of your speakers down.

1. The unit starts, and a pattern plays as before with BD tone 1.
2. Stop. Select BD pad 8. The panel still answers, pad 8 lights, and nothing sounds. Pads 4 to 7 (without the 7X7) and 10 to 16 still do nothing.
3. Turn the BD level down, press the BD pad, then raise the level: a bass drum.
4. TUNE, DECAY and ATTACK, each from minimum to maximum: pitch, length, brightness.
5. Play a pattern with accents and all 11 instruments, then with reverb, delay and scatter: no dropout, no hang.
6. Long DECAY and fast BD steps: is there a click at each new hit?
7. Change between tone 8 and the other BD tones, stopped and while playing: no burst, no lasting sound.
8. Ten minutes of play on tone 8: no hang.
9. BD tone 3 has its stock sound again.
10. Select another kit and come back, then turn the unit off and on: the kit still has tone 8, with the FM drum.

11. The same checks with pad 9, the industrial drum.

If something fails, note the check number and what still answers (panel, sequencer, sound), then recover.

## Level against the stock tones

The loudest 100 ms with K-weighting (ITU-R BS.1770, one channel), notes by MIDI, COMP 0, the other knobs in the middle, velocity 100 unless given.
Stock: build 59, no FM patch [unit, 2026-12-27]. FM before: build 58 [unit]. FM now: build 60 [unit, 2026-12-27].

| Case | Stock tone 1 | Stock tone 2 | Stock tone 3 (the model for the level) | FM before | FM now |
|---|---|---|---|---|---|
| knobs in the middle | -42.2 | -39.6 | -41.6 | -40.8 | -41.9 |
| DECAY 0 | -48.1 | -40.0 | -47.2 | -41.8 | -46.8 |
| DECAY max | -41.0 | -39.1 | -40.3 | -34.1 | -41.1 |
| velocity 60 | -50.9 | -49.2 | -50.1 | -56.2 | -51.6 |
| velocity 127 | -39.5 | -35.1 | -39.0 | -35.8 | -39.0 |

So the level now depends on DECAY (0.875 in the middle, about 0.5 at both ends) and follows the trigger as `0.144 + 0.065 x trigger`, at most 1.

### Steps of the sequencer

[cold-inferno](https://github.com/cold-inferno) told us that the sequencer does not use the trigger routines of MIDI notes, and to test weak steps too (issue #7). `FUN_600262F2` sends the
strength of each step itself [code]: 4.0 for a normal step, 4.12 to 12.25 with accent (ACCENT knob), and for a weak step of this tone about 0.42 x that value - 1.2, so 0.5 to 4.
Same measurement as above, steps of a pattern, builds 62 and 63 [unit, 2026-12-27]:

| Step | Strength | Stock tone 3 | FM, build 62 | FM, build 63 |
|---|---|---|---|---|
| accent, ACCENT max | 12.25 | -40.0 | -39.6 | -39.6 |
| accent, ACCENT 0 (about a normal step) | 4.12 | -47.5 | -47.1 | -47.1 |
| weak, ACCENT max | 4.0 | -48.3 | -47.3 | -47.3 |
| weak, ACCENT 1/4 | 1.4 | -50.6 | -52.3 | -50.6 |
| weak, ACCENT 0 | 0.5 | -50.9 | **-58.7** | -50.6 |

So build 63 has a lower limit of 0.28125 for the level. Every step is now within 1 dB of the stock tone.

## Results on the unit

### Build 64: pad 9, the industrial drum

2026-12-27, a unit without the 7X7, `fmbd-fmsd-midimon` + `usbmidi`, all from the computer with the monitor. All [unit]. Loudest 100 ms with K-weighting, COMP 0, the other knobs in the middle, velocity 100 unless given.

| Case | Stock tone 3 | Pad 8 | Pad 9 | Pad 9, ms to 10% | Pad 9, energy from 2.5 to 10 kHz (pad 8) |
|---|---|---|---|---|---|
| knobs in the middle | -41.6 | -41.9 | -41.7 | 121 | -21 dB (-73) |
| DECAY 0 | -48.0 | -46.8 | -46.3 | 97 | -22 dB (-60) |
| DECAY max | -40.1 | -41.1 | -42.7 | 728 | -21 dB (-71) |
| ATTACK 0 | -42.3 | -41.7 | -42.0 | 120 | -32 dB (-74) |
| ATTACK max | -41.9 | -41.7 | -40.4 | 121 | -16 dB (-69) |
| TUNE 0 | -43.8 | -43.3 | -42.4 | 122 | -25 dB (-76) |
| TUNE max | -40.9 | -41.2 | -40.9 | 120 | -19 dB (-71) |
| velocity 60 | -50.3 | -50.6 | -49.5 | 95 | -20 dB (-77) |
| velocity 127 | -39.0 | -39.0 | -38.9 | 121 | -20 dB (-71) |

The emulator gave the same levels within 0.6 dB.

| Check | Result |
|---|---|
| Steps of the sequencer | accent at ACCENT max -39.4 (stock tone 3: -40.1); normal -46.5 (-48.0); weak at ACCENT 0 -49.8 (-51.3 to -52.3) |
| LEVEL 0 | no sound |
| Tone changes while playing | 24 between the tones 1, 3, 8 and 9, no silent hit |
| Play | four minutes of pads 9 (BD) and 8 (SD), knob changes, reverb, delay and scatter: no hang, silence after STOP |
| Stored kits and patterns | unchanged after the original tones were selected again |
| Sound by ear (owner) | accepted |
| Power cycle and kit change with pad 9 (owner, build 66) | Pass: the kit keeps tone 9 |
| 7X7 | not checked yet |

### Build 61: pad 8

2026-12-27, a unit without the 7X7, all from the computer with the monitor. All [unit].

| Check | Result |
|---|---|
| Pads 1 to 16 pressed | 1, 2, 3 and 8 select a tone; the other pads leave the tone as it is |
| Level on pad 8 against build 60 | within 0.1 dB in eight cases (knobs in the middle and at their ends, velocity 127) |
| BD tone 3, stock sound | back: within 0.3 dB of build 59 in the same eight cases |
| Tone changes while playing | 24 between the tones, no silent hit |
| Play | five minutes with both FM drums, knob changes, reverb, delay and scatter: no hang, silence after STOP |
| Stored kits | unchanged after the original tones were selected again |
| Pattern change (owner) | the drum stays |
| Power cycle with tone 8 in the kit (owner) | **Fail**: BD tone 1 in the working kit, while the stored kit keeps tone 8. Corrected in build 62: the unit starts on the FM drums [unit, owner] |
| 7X7, stock reflash, lights by eye | not checked yet |

### Build 56

2026-12-27, same method, all from the computer with the monitor's panel buttons ([MIDIMON.md](MIDIMON.md)). All [unit].

| Knob (CC value) | 0 | 32 | 64 | 96 | 127 |
|---|---|---|---|---|---|
| TUNE, Hz | 41.7 | 49.1 | 57.1 | 64.5 | 72.5 |
| DECAY, ms to 10% | 62 | 68 | 78 | 140 | 507 |
| ATTACK, dB above 300 Hz | -29.4 | -26.3 | -24.0 | -20.3 | -11.8 |

| Check | Result |
|---|---|
| 2 | Pass: digital silence with tone 3 selected |
| 3, 4 | Pass; no sound at level 0 |
| 6 | Pass at maximum DECAY: sharpest step 0.8% of the peak. DECAY in the middle: 3.1%, as in build 55 (a single hit: 1.1%). By ear (owner): no click |
| 7 | Pass while playing: 50 changes between tones 1, 2 and 3, one per second. No beat of tone 3 is more than 2 dB above the loudest of the other two |
| 8 | Pass: ten minutes of a pattern on tone 3, with TUNE, ATTACK and DECAY changed every 2.5 s, reverb, delay and scatter: no hang, peak steady within 1 dB, silence after STOP |

### Build 55

Build 55, 2026-12-27. Notes and CC by MIDI, sound from the TR-8's own USB audio, 96 kHz, reverb and delay at 0. All [unit].

| Knob (CC value) | 0 | 32 | 64 | 96 | 127 | Emulator, 0 / middle / max |
|---|---|---|---|---|---|---|
| TUNE, Hz | 41.7 | 49.1 | 57.1 | 64.5 | 72.5 | 42.0 / 57.1 / 72.3 |
| DECAY, ms to 10% | 62 | 62 | 78 | 130 | 507 | 57 / 73 / 510 |
| ATTACK, dB above 300 Hz | -29.1 | -25.5 | -22.5 | -17.6 | -10.8 | not measured |

| Check | Result |
|---|---|
| 1 | Pass |
| 2 | The panel answers. Silence not proven: other sounds played during the selection |
| 3 | Pass; no sound at level 0. Peak 3 dB below BD tone 2 with the same knobs |
| 4 | Pass |
| 5 | Pass: one minute of a pattern with reverb, delay and scatter; the same hit before and after |
| 6 | **Click**: hits every 125 ms with DECAY at maximum give a step of 57% of the peak (3% with DECAY in the middle). The phase starts again at each hit |
| 7 | Not done, except one change from tone 1 to tone 3 |
| 8 | Not done: about three minutes in all, no hang |
