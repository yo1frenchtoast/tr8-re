# The FM drums: overview and test record

Twenty-one FM sounds on the eleven instruments, calculated live by the DSP of the TR-8, for [issue #7](https://github.com/yo1frenchtoast/tr8-re/issues/7).
[**wtkdwc**](https://github.com/wtkdwc) asked for more drum engines, and [**yesfuckingplease**](https://github.com/yesfuckingplease) had the idea of an FM engine.
[**cold-inferno**](https://github.com/cold-inferno) found the DSP programs in the firmware and told us how the sequencer triggers a voice.
[**enorrmann**](https://github.com/enorrmann) documented the instruction set and wrote the assembler and the emulator
([roland-plugout-reveng](https://github.com/enorrmann/roland-plugout-reveng), MIT). **Andrei Dabrakou** ([**andrdobr666**](https://github.com/andrdobr666)) found how to
add a tone on the second processor ([tr8-samples](https://github.com/andrdobr666/tr8-samples), MIT). [**h7g8yf7n6t-alt**](https://github.com/h7g8yf7n6t-alt) asked for the sine tom with sub bass, for the zap and for the shaker.

**Status (2026-12-28): experimental, in the public beta** <https://yo1frenchtoast.github.io/tr8-re/beta/fm-bd/>, not in `main`. All run on one TR-8, the owner's, without the 7X7.

## The sounds

No stock tone is replaced. Choose a sound with INST, the instrument, the pad.

| Sound | Pad | Patch | Knobs of stock tone | Instructions (longest stock program) | Document |
|---|---|---|---|---|---|
| Bass drum | BD 8 | `fmbd` | 3 | 88 (169) | [FMBD.md](FMBD.md) |
| Industrial bass drum | BD 9 | `fmbd` | 3 | 117 (169) | [FMBD.md](FMBD.md) |
| Snare drum | SD 8 | `fmsd` | 2 | 97 (346) | [FMSD.md](FMSD.md) |
| Clave and bell | RS 6 | `fmrs` | 3 | 98 (120) | [FMRS.md](FMRS.md) |
| Closed hi-hat | CH 6 | `fmhh` | 5 | 119 (137) | [FMHH.md](FMHH.md) |
| Open hi-hat, cut by CH | OH 6 | `fmhh` | 5 | 135 (176) | [FMHH.md](FMHH.md) |
| Crash | CC 7 | `fmcy` | 6 | 148 (220) | [FMCY.md](FMCY.md) |
| Ride | RC 9 | `fmcy` | 1 | 148 (151) | [FMCY.md](FMCY.md) |
| Toms, sine with sub bass | LT, MT, HT 10 | `fmtom` | 9 | 92 (210) | [FMTOM.md](FMTOM.md) |
| Toms, FM attack | LT, MT, HT 11 | `fmtom` | 9 | 111 (210) | [FMTOM.md](FMTOM.md) |
| Zaps, sine | LT, MT, HT 12 | `fmtom` | 9 | 90 (210) | [FMTOM.md](FMTOM.md) |
| Zaps, laser | LT, MT, HT 13 | `fmtom` | 9 | 111 (210) | [FMTOM.md](FMTOM.md) |
| Shaker | HC 8 | `fmhc` | 2 | 74 (146) | [FMHC.md](FMHC.md) |

**Two places for a new tone.** BD and SD have complete stock tones that no pad selects: our program takes the place of one of them. HC has an empty entry after its last tone, in each table. The instruments of the second processor have none: a selector puts our
program record in the place of a stock tone's record, in RAM, while our tone is selected.

**Which patches to combine.** Patches that share a hook or memory have one common patch: `fmbd-fmsd`, or `fmbd-fmsd-fmhc` with the shaker, for the main processor; for the second one, the names in the order `fmrs`, `fmhh`, `fmcy`, `fmtom`
(`fmrs-fmhh`, `fmhh-fmcy`, `fmrs-fmhh-fmcy`...). The web flasher has one mod, "FM drums", with all of them; on the command line that is
`--patch fmdrums`, the same as `--patch fmbd-fmsd-fmhc --patch fmrs-fmhh-fmcy-fmtom`. The single patches are on the command line only.

## Test record

Each result has its table in the document of the sound. All on the owner's unit, without the 7X7, with the monitor and the USB audio.

| Build | Date | Contents that were new | Result |
|---|---|---|---|
| 54 | 2026-12-27 | first FM bass drum | no pad reached it in this build; replaced by 55 |
| 55 | 2026-12-27 | BD in the place of tone 3 | plays, with a click |
| 56 | 2026-12-27 | click removed | all checks and ten minutes of play pass |
| 57 | 2026-12-27 | FM snare | plays, much too loud |
| 58, 60 | 2026-12-27 | levels of BD and SD | 60: set against the stock tones; accepted |
| 59 | 2026-12-27 | no FM: measurement of the stock tones | reference levels |
| 61 | 2026-12-27 | BD and SD on pad 8, stock tones back | **fail:** tone 1 after a power cycle |
| 62 | 2026-12-27 | correction of the kit load | power cycle passes; weakest BD step 8 dB too quiet |
| 63 | 2026-12-27 | weak steps of BD | within 1 dB of the stock tone 3 |
| 64 | 2026-12-27 | industrial BD on pad 9 | passes, accepted |
| 65 | 2026-12-27 | clave on RS pad 6, first change of the second processor | passes, but weak hits 10 to 15 dB too loud |
| 66 | 2026-12-27 | weak hits of RS | within 0.7 dB of the stock tone 3; accepted |
| 67 | 2026-12-27 | hi-hats | passes, accepted (2026-12-28) |
| 68 | 2026-12-28 | cymbals | passes, accepted |
| 69 | 2026-12-28 | toms on pads 10 and 11 | passes, but LT 4 dB too quiet, MT and HT 2.5 dB too loud |
| 70 | 2026-12-28 | one velocity curve for the toms | passes, accepted |
| 71 | 2026-12-28 | zaps on pads 12 and 13 | passes, accepted |
| 72 | 2026-12-28 | shaker on HC pad 8 | passes, but 6 dB too quiet, and weak hits nearly silent |
| 73 | 2026-12-28 | level and velocity curve of the shaker | passes, accepted |

What each sound passed:

| Check | BD 8 | BD 9 | SD 8 | RS 6 | CH 6, OH 6 | CC 7, RC 9 |
|---|---|---|---|---|---|---|
| Level against the stock tones, knobs at their ends, velocities | yes | yes | yes | yes | yes | yes |
| Steps of the sequencer, measured one by one | yes | yes | yes | no | no | no |
| Tone changes while playing, no silent hit | yes | yes | yes | yes | yes | yes |
| Play with effects, four minutes or more | yes | yes | yes | yes | yes | yes |
| Kit change and back; power cycle (owner) | yes | yes | yes | yes | yes | yes |
| Sound by ear (owner) | yes | yes | yes | yes | yes | yes |
| A unit with the 7X7 | no | no | no | no | no | no |
| Roland's file flashed again over a kit with this tone | no | no | no | no | no | no |

**Heaviest load tested** (build 68, four minutes): FM on BD (pad 9), RS, CH, OH, CC and RC, LT, MT and HT on tone 2, with knob changes, reverb, delay and scatter. The FM snare was not selected in this test.
Build 69, four minutes: the same with the FM snare and the FM toms. Build 73, four minutes: an FM sound on all eleven instruments.

**In emulation:** `tests/run_all.sh`, 121 jobs, 0 failed (2026-12-28): each patch alone, the sets, and all of them with every other mod.

### The 7X7 in emulation

`tests/emu_fm7x7.py` and `tests/emu_fmpad.py`, on the build with every mod, against the stock image, with Setup[5] = 1 given to the stock functions [emulation, 2026-12-28]. All pass:

| Test | Amount |
|---|---|
| The panel opens our pads and all pads of the 7X7, no other | all 16 pads of 11 instruments |
| Tone changes, every tone after every other one, FM drums included | 11 instruments, 3,120 calls |
| Kit load on each processor: kits that mix the tones of the 7X7 and the FM drums | 540 kits |
| Kits, tone changes and knobs in any order, without a restart | 3,000 events on each processor |
| The correction after a kit load keeps every tone of a mixed kit | 60 kits |

"Pass" = the same program records and the same writes to the DSP as stock, with our program in the place of the tone whose knobs we use. Six builds with a deliberate error fail the test.
**Not covered:** the sound, the DSP's time, the display, the storage of kits, and how the firmware sets Setup[5]. One object that SD tone 1 calls is replaced by an empty one, because the start of the firmware is not emulated.

## What is not known

- **The 7X7.** The stock tables have more tones there. In emulation they work beside our sounds (above). No unit has confirmed it.
- **The free time of each DSP core.** We only keep each voice shorter than the longest stock program of the same instrument.
- **What a TR-8 with the 7X7 does in the case below, "Going back".** Known from the code only.
- **The sequencer's own weak and accented steps** on RS, HC, CH, OH, CC and RC: measured with MIDI notes only.

## Going back

A kit keeps the number of the tone after a flash. **Before you flash a build without these sounds, or Roland's file, choose other tones in the kits that use them.** Else [code; the last column in emulation]:

| Kit set to | Without the 7X7 | With the 7X7 |
|---|---|---|
| BD 8, BD 9, SD 8 | tone 1 | Roland's own hidden tone, a complete one |
| RS 6, CH 6, OH 6, CC 7 | tone 1 | the kit load reads the next table: the program of another instrument |
| LT, MT, HT 10 to 13 | tone 1 | the kit load reads the next table: a block of 8 bytes of data of one of the same tom's tones 1 to 4, not a program |
| RC 9, HC 8 | tone 1 | the kit load reads an empty address |

The last three rows are not tried on a unit. The sound can stop, or the unit can hang. andrdobr666 saw hangs with numbers above the tables (FINDINGS section 10, "Tone numbers"). To repair it: start with step [1] held, flash
the build with the FM drums again, choose other tones in these kits, then flash the other file.

## To write another voice

[DEVELOPING.md](DEVELOPING.md) section 5, "Voices for the DSP": the method, the limits and the mistakes that we made.
