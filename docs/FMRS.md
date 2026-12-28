# FM clave and bell on RS pad 6 (experiment)

The third FM drum of this project, and the first on the **second processor** of the TR-8, for
[issue #7](https://github.com/yo1frenchtoast/tr8-re/issues/7). The request for more drum engines is from
[**wtkdwc**](https://github.com/wtkdwc), the idea of an FM engine from [**yesfuckingplease**](https://github.com/yesfuckingplease).
**Andrei Dabrakou** ([**andrdobr666**](https://github.com/andrdobr666)) found how to add a tone on the second processor, in
[tr8-samples](https://github.com/andrdobr666/tr8-samples) (MIT): this patch uses their method, their hook sites and their place in the memory.
[**cold-inferno**](https://github.com/cold-inferno) found the DSP programs in the firmware. [**enorrmann**](https://github.com/enorrmann) documented the
instruction set and wrote the assembler and the emulator ([roland-plugout-reveng](https://github.com/enorrmann/roland-plugout-reveng), MIT).

**Status: runs on a TR-8** (owner's unit, builds 65 and 66, 2026-12-27, without the 7X7), checked by measurement (Results, below). The owner accepts the sound.
**Beta** in the web flasher, with the two other FM drums: <https://yo1frenchtoast.github.io/tr8-re/beta/fm-bd/>.

## What changes

RS pad 6 selects an FM percussion, with and without the 7X7. **All the stock tones stay:** RS has five (three without the 7X7), and this is a sixth.

| Knob | Effect (build 65, middle and ends [unit]) |
|---|---|
| TUNE | pitch, 625 to 2500 Hz, 1250 Hz in the middle |
| DECAY | from a dry clave (10 ms to 10%) to a bell (0.7 s); 80 ms in the middle |
| LEVEL | as stock |

An accent makes it louder and brighter: the FM depth follows the level of the hit.

## How it works

Main processor (`appA`), which has the panel and the kits:

| Address | Original | New |
|---|---|---|
| `0x6001AB40` | `ldr.w r0, [r0, r4, lsl #2]`: the last tone that the panel can select | `rs_last`: tone 6 when tone 6 of RS is asked for, else as stock |
| `0x600510E4` | call that reads a tone after a kit load, before a tone above the limit goes back to tone 1 | `rs_read`: the same read, and tone 6 of RS is allowed |
| `0x600104A8` | start of the RTOS memory pool | end of the add-on region, as all add-ons |

Second processor (`appB`), which plays RS:

| Address | Original | New |
|---|---|---|
| `0x600081AE` | `cmp r4, #5; blo`: the limit check of a tone change | `rs_select` |
| `0x600081B2` | `movs r4, #0` | `nop` (`rs_select` does it) |
| `0x60006E7A` | two instructions of the kit load | `rs_kit`: `rs_select` for the tone of the kit, then the two instructions |
| `0x6000443C`, `0x601017AC` | start of the RTOS memory pool, `0x6010D760` | `0x60111000` |
| `0x60110000` | after the image | our code and the DSP program, 676 bytes |

- **The selector:** the firmware has tables with five entries for RS. For tone 6, `rs_select` writes the address of our program record into the entry of tone 3
  (`0x60039E40`, in RAM) and goes on with tone 3. So the knob functions are those of tone 3. For all other tones it writes the stock record back.
- **Tasks:** `rs_last` runs in the tasks of its stock callers, `rs_read` in the kit load; both read registers and the caller's stack only. `rs_select` and `rs_kit` run in the task of `appB` that
  receives the parameters, the only one that reads this table entry [code]. No flash access.
- **Program:** `patches/fmrs/fmrs.s`, 98 instructions with the end words, 608 bytes; the longest stock RS program has 120 [code]. Two operators, 1 : 2.76. Trigger `6011`, parameters `C016` (TUNE),
  `C017` (DECAY), `C014` (LEVEL), output `2001`. Its state is in the words `00FA`-`0109`, which the stock RS tones use too. All instructions have a form that Roland's programs use.
- **Stored data:** none. A kit stores the tone number as before, now 6. Without the 7X7, another build or the stock firmware plays tone 1. **With the 7X7, choose another tone in these kits before you flash a build without this patch:** nothing checks the number there, and
  the stock firmware loads a wrong program or an empty address (FMDRUMS.md, "Going back"). A power cut loses nothing.
- **Combines** with every other build: it is an add-on with 64 bytes of the add-on region (`FMRS_IMAGE`), and it changes `appB`, as the FM hi-hats and the FM cymbals do: with them, use one patch, `fmrs-fmhh`, `fmrs-fmcy` or `fmrs-fmhh-fmcy`, and the same names with `-fmtom` for the FM toms (FMTOM.md). It does not combine with
  tr8-samples, which uses the same memory of `appB`.

## Build

`python3 -I tools/tr8patch.py TR8_UPD.BIN OUT.BIN --patch fmrs-midimon` (with the monitor) or `--patch fmrs`.
To rebuild `payload.json` and `payload_b.json`: `python3 -I patches/fmrs/build.py CLONE` (enorrmann's repository; needs clang and ld.lld).

## Tests

- `tests/emu_fmrs.py` (in `run_all.sh`): the second processor's own tone change, kit load and knob functions, in emulation: tones 1 to 5 as stock, tone 6 = our program with the knobs of tone 3, tone
  3 has its stock program again after tone 6; only the listed sites change in both images.
- `tests/emu_fmpad.py ... rs` (in `run_all.sh`): the panel opens RS 6 only and the kit load keeps it, with and without the 7X7.
- `tools/dsp/emu_fmrs.py`: the sound, in enorrmann's emulator, over the range of each knob: peak, length, pitch, a roll, fast hits, and cells left full by another tone.
- **Not covered:** the real DSP; the link between the two processors; the transfer of the longer `appB` to the second processor at power-on.

## Hardware checklist

**Risk:** the second processor plays LT, MT, HT, RS, CH, OH, CC and RC. An error there can silence all eight, or stop the start of the unit. The updater does not depend on it: hold step [1] at
power-on and flash the stock file (docs/UPDATE.md, "Recovery"). Keep that file ready. Turn your speakers down, and use a kit that you can change.

1. The unit starts, and a pattern plays as before with all 11 instruments.
2. INST, RS, pad 6: the pad lights. Pads 4, 5 (without the 7X7) and 7 to 16 do nothing.
3. RS steps play the FM sound. Compare its level with RS tone 3.
4. TUNE, DECAY and LEVEL, each from minimum to maximum. LEVEL at 0: silence.
5. RS tones 1, 2 and 3 have their stock sounds, also directly after tone 6.
6. Fast RS steps with a long DECAY: is there a click at each new hit?
7. Play with accents, weak steps, reverb, delay and scatter: no dropout, no hang.
8. Another kit and back: the kit keeps tone 6. Off and on: the same.
9. Ten minutes of play: no hang.

## Results on the unit

Build 65 (`fmbd-fmsd-midimon` + `usbmidi` + `fmrs`), 2026-12-27, a unit without the 7X7, from the computer with the monitor. All [unit].
Loudest 100 ms with K-weighting, notes by MIDI at velocity 100, knobs in the middle unless given.

| Case | RS tone 3 | FM (tone 6) | FM, length to 10%, strongest frequency |
|---|---|---|---|
| middle | -43.7 | -42.6 | 80 ms, 1252 Hz |
| DECAY 0 | -47.7 | -48.5 | 10 ms |
| DECAY max | -37.7 | -38.2 | 701 ms |
| TUNE 0 | -48.6 | -43.9 | 625 Hz |
| TUNE max | -41.3 | -40.9 | 2496 Hz |
| velocity 127 | -38.5 | -37.2 | |
| velocity 60 | -58.3 | -57.6 | |
| velocity 30 | -73.2 | **-58.3** | too loud: see below |

| Check | Result |
|---|---|
| All 11 instruments | sound after the flash |
| RS tone 3 after tone 6 | the same figures as before, in all eight cases |
| Tone changes while playing | 24 between tones 1, 2, 3 and 6, no silent hit |
| Play | four minutes with the FM sound, the other instruments by MIDI, knob changes, reverb, delay and scatter: no hang, sound throughout, silence after STOP |
| Stored kits and patterns | unchanged after the original tone was selected again |
| Sound by ear; kit change and back; power cycle (owner, build 66) | Pass: the kit keeps tone 6 |
| 7X7, stock reflash | not checked yet |

**Weak steps.** Build 65 had a lowest level for a hit, so a weak step with ACCENT at 0 (strength 0.5) was 10 dB louder than with tone 3. Build 66 lowers this limit. In the emulator [emulation]:

| Strength | Step | RS tone 3 | FM, build 65 | FM, build 66 |
|---|---|---|---|---|
| 0.5 | weak, ACCENT 0 | -71.1 | -60.7 | -70.5 |
| 4 | normal | -53.1 | -52.2 | -52.2 |
| 12.25 | accent, ACCENT max | -43.3 | -42.1 | -42.1 |

Build 66 on the unit, weak notes by MIDI [unit, 2026-12-27]; the other cases are as in build 65 within 0.1 dB, and all 11 instruments sound. The steps of the sequencer itself were not measured.

| Velocity | RS tone 3 | FM |
|---|---|---|
| 20 | -76.7 | -76.1 |
| 30 | -73.2 | -72.6 |
| 45 | -69.7 | -69.0 |
| 60 | -58.3 | -57.6 |
