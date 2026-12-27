# FM bass drum in place of BD tone 3 (experiment)

A test build for [issue #7](https://github.com/yo1frenchtoast/tr8-re/issues/7): does a TR-8 run a DSP program that
we wrote? The request for more drum engines is from [**wtkdwc**](https://github.com/wtkdwc), the idea of an FM engine from
[**yesfuckingplease**](https://github.com/yesfuckingplease). [**cold-inferno**](https://github.com/cold-inferno) found the DSP programs in the firmware, which instruction set they use
and what hangs the chip, and runs their own engine on a TR-8. [**enorrmann**](https://github.com/enorrmann) documented that instruction set; their
assembler and emulator ([roland-plugout-reveng](https://github.com/enorrmann/roland-plugout-reveng), MIT) made this voice possible.

**Status: runs on a TR-8** (owner's unit, build 56, 2026-12-27): the checks below pass by measurement, ten minutes of play included, and the owner hears it play normally, without a click. Only one unit ran it. Build 60 changed its level only (Level, below): measured and accepted by the owner; the ten minutes of play are those of build 56. **Beta** in the web flasher: <https://yo1frenchtoast.github.io/tr8-re/beta/fm-bd/>.
On the unit it ran with the monitor only; with the other mods it is checked in emulation.

## What changes

BD tone 3 (model 2) becomes a two-operator FM bass drum. **The stock sound of BD tone 3 is not available with this build.**
Nothing else changes. The first version (build 54) used BD tone 7, which only a unit with the 7X7 can select; tones 1 to 3 are on every unit.

| Knob | Effect |
|---|---|
| TUNE | pitch, the same range as the stock tone |
| DECAY | length, about the same range as the stock tone |
| ATTACK | FM depth: 0 = a sine with a pitch sweep, maximum = the most harmonics |
| LEVEL, COMP | as stock |

The modulator ratio (1.4) and the pitch sweep are fixed.

## Use

1. Turn your speakers down. Press INST (DRUM SELECT), the BASS DRUM button, then pad 3.
2. Start a pattern with some BD steps.
3. Turn ATTACK: more or less FM.
4. Turn TUNE (pitch) and DECAY (length).
5. To go back, press INST, BASS DRUM and another pad. The kit stores each choice at once.

## How it works

| Address | Original | New |
|---|---|---|
| `0x600871C4` | DSP program of BD model 2, 954 bytes, 103 instructions | our program, 568 bytes, 86 instructions with the end words; the rest of the stock bytes stay, unused |
| `0x600875A0` | its length in the program record, 954 | 568 |

- **No ARM code and no hook**, so no task, no flash access and no shared variable. The stock loader sends the program
  to the DSP when the tone is selected, and the stock knob functions write its parameters.
- **Program:** `patches/fmbd/fmbd.s`. Trigger `A100`, parameters `C007` (TUNE), `C008` (ATTACK), `C004` (DECAY), `C009` (LEVEL), output `A107` (FINDINGS section 10, "The
  interface of a tone"). Its state is in the DSP words `0083`-`0090`, which the stock tone uses too.
- **Care for the chip:** no jump, no condition flag, no reciprocal, at most one calculation per instruction, and only
  instruction forms that Roland's TR-8 programs use (all 75 were compared with the 43 programs of `appA`; build 54 had two that they do not use). It is shorter than every stock BD tone.
- **Fast hits:** both envelopes are smoothed (0.7 ms), and the phase starts again only when the last hit is nearly silent. The sharpest step in a roll at
  maximum DECAY goes from 57% to 1% of the peak [unit]. With DECAY in the middle it stays at 3%: there the phase does start again, on the end of the tail.
- **Stored data:** none. A kit stores the tone number as before. After a stock reflash or with another build,
  the same kit plays the stock tone 3. A power cut loses nothing.
- **Combines** with every other build (`--patch motion --patch fmbd`): it uses no free memory.

## Build

`python3 -I tools/tr8patch.py TR8_UPD.BIN OUT.BIN --patch fmbd-midimon` (with the monitor) or `--patch fmbd`.
To rebuild `payload.json` after a change of `fmbd.s`: `python3 -I patches/fmbd/build.py CLONE`.

## Tests

- `tests/emu_fmbd.py` (in `run_all.sh`): only the program and its length change in the image; the stock loader sends
  exactly our 568 bytes to core B at `0x0500`; the stock knob functions write the parameters that the program reads.
- `tools/dsp/emu_tr8.py`: the sound, in enorrmann's emulator, beside the stock tone (journal 6.36). It needs a
  clone of their repository with `tools/dsp/emu_tr8.patch`.
- **Not covered:** the real DSP. The emulator follows measurements made on a SYSTEM-1 and a SYSTEM-8.

## Hardware checklist

**Risk:** a bad DSP program can hang the sound engine. The updater does not depend on it: hold step [1] at power-on and
flash the stock file (docs/UPDATE.md, "Recovery"). Keep that file ready before you start.

**Before you start:** select a kit whose BD tone is not 3, and that you can change. **The panel stores the tone in the kit:** after
the selection of BD tone 3, the stored kit had it too, without a kit change or a save [unit, 2026-12-27]. So the unit can load the program at the next
start. To undo it, select the former tone again. Turn the volume of your speakers down.

1. The unit starts, and a pattern plays as before with BD tone 1.
2. Stop. Select BD tone 3. The panel still answers, and nothing sounds.
3. Turn the BD level down, press the BD pad, then raise the level: a bass drum.
4. TUNE, DECAY and ATTACK, each from minimum to maximum: pitch, length, brightness.
5. Play a pattern with accents and all 11 instruments, then with reverb, delay and scatter: no dropout, no hang.
6. Long DECAY and fast BD steps: is there a click at each new hit?
7. Change between tone 3 and the other BD tones, stopped and while playing: no burst, no lasting sound.
8. Ten minutes of play on tone 3: no hang.

If something fails, note the check number and what still answers (panel, sequencer, sound), then recover.

## Level against the stock tones

The loudest 100 ms with K-weighting (ITU-R BS.1770, one channel), notes by MIDI, COMP 0, the other knobs in the middle, velocity 100 unless given.
Stock: build 59, no FM patch [unit, 2026-12-27]. FM before: build 58 [unit]. FM now: build 60 [unit, 2026-12-27].

| Case | Stock tone 1 | Stock tone 2 | Stock tone 3 (replaced) | FM before | FM now |
|---|---|---|---|---|---|
| knobs in the middle | -42.2 | -39.6 | -41.6 | -40.8 | -41.9 |
| DECAY 0 | -48.1 | -40.0 | -47.2 | -41.8 | -46.8 |
| DECAY max | -41.0 | -39.1 | -40.3 | -34.1 | -41.1 |
| velocity 60 | -50.9 | -49.2 | -50.1 | -56.2 | -51.6 |
| velocity 127 | -39.5 | -35.1 | -39.0 | -35.8 | -39.0 |

So the level now depends on DECAY (0.875 in the middle, about 0.5 at both ends) and follows the trigger as `0.144 + 0.065 x trigger`, at most 1.

## Results on the unit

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
