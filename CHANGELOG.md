# Changelog

Each release is a tag of this repository. A release contains the sources only: no firmware file
is attached, because a patched `TR8_UPD.BIN` contains Roland's code. Build yours from the official
v1.61 file with the [web flasher](https://yo1frenchtoast.github.io/tr8-re/) or
`tools/tr8patch.py`. The web flasher shows the release it builds at the bottom of the page.

"Unit" means checked on a real TR-8; everything is also checked in emulation
(`tests/run_all.sh`).

## Unreleased

### FM bass drum, beta ([docs/FMBD.md](docs/FMBD.md))

Idea of an FM engine by [yesfuckingplease](https://github.com/yesfuckingplease), request for more drum engines by
[wtkdwc](https://github.com/wtkdwc) ([issue #7](https://github.com/yo1frenchtoast/tr8-re/issues/7)). Made possible by
[cold-inferno](https://github.com/cold-inferno), who found the TR-8's DSP programs, and
[enorrmann](https://github.com/enorrmann), who documented their instruction set and wrote the assembler and the emulator.

- **New, experimental:** BD pad 8 selects a two-operator FM bass drum that the sound chip calculates live. ATTACK = amount of FM.
  **BD pad 9** selects a second one, hard and industrial: more FM, inharmonic, distorted. Pad 9, unit: 2026-12-27, one TR-8 without the 7X7, by measurement and by ear.
  Every original sound stays (the first beta replaced BD tone 3): it takes the place of a sound that no pad selects. Pad 8, unit: 2026-12-27, one TR-8 without the 7X7, by measurement. The sound, unit: 2026-12-27, one TR-8, by measurement and by ear, without the other mods.

- The bass drum's level now follows DECAY and the velocity as the original BD tone 3 does (the first beta was up to 6 dB too loud at
  both ends of DECAY). Unit: 2026-12-27.

- Weak steps of the bass drum are as loud as those of the original BD tone 3. Unit: 2026-12-27. [cold-inferno](https://github.com/cold-inferno) told us to test them.

### FM snare drum, beta ([docs/FMSD.md](docs/FMSD.md))

Same idea and request ([yesfuckingplease](https://github.com/yesfuckingplease), [wtkdwc](https://github.com/wtkdwc), issue #7), made possible by
[cold-inferno](https://github.com/cold-inferno) and [enorrmann](https://github.com/enorrmann). The recipe is that of the synthetic snare of Mutable Instruments
Plaits by Emilie Gillet ([pichenettes](https://github.com/pichenettes)).

- **New, experimental:** SD pad 8 selects an FM snare drum, at the level of SD tone 2. SNAPPY = noise. Every original sound stays (the first beta
  replaced SD tone 2). Pad 8, unit: 2026-12-27, one TR-8 without the 7X7, by measurement. The sound, unit:
  2026-12-27, one TR-8, by measurement and by ear.

### FM clave and bell, beta ([docs/FMRS.md](docs/FMRS.md))

Same idea and request ([yesfuckingplease](https://github.com/yesfuckingplease), [wtkdwc](https://github.com/wtkdwc), issue #7). [andrdobr666](https://github.com/andrdobr666) (Andrei Dabrakou)
found how to add a tone on the second processor (tr8-samples); [cold-inferno](https://github.com/cold-inferno) and [enorrmann](https://github.com/enorrmann) made the DSP program possible.

- **New, experimental:** RS pad 6 selects an FM percussion: DECAY goes from a dry clave to a bell. Every original sound stays. Unit: 2026-12-27, one TR-8 without the 7X7, by measurement and by ear.
- The patcher and the web flasher can now change the image of the second processor.

### FM hi-hats, beta ([docs/FMHH.md](docs/FMHH.md))

Same idea and request ([yesfuckingplease](https://github.com/yesfuckingplease), [wtkdwc](https://github.com/wtkdwc), issue #7), with the method of [andrdobr666](https://github.com/andrdobr666)
(Andrei Dabrakou, tr8-samples), and made possible by [cold-inferno](https://github.com/cold-inferno) and [enorrmann](https://github.com/enorrmann).

- **New, experimental:** CH pad 6 and OH pad 6 select a closed and an open FM hi-hat with a metallic sound. CH cuts OH. Every original sound stays. Unit: 2026-12-27, one TR-8 without the 7X7, by measurement and by ear.

### FM cymbals, beta ([docs/FMCY.md](docs/FMCY.md))

Same idea and request ([yesfuckingplease](https://github.com/yesfuckingplease), [wtkdwc](https://github.com/wtkdwc), issue #7), with the method of [andrdobr666](https://github.com/andrdobr666)
(Andrei Dabrakou, tr8-samples), and made possible by [cold-inferno](https://github.com/cold-inferno) and [enorrmann](https://github.com/enorrmann).

- **New, experimental:** CC pad 7 selects an FM crash, RC pad 9 an FM ride. Every original sound stays. Unit: 2026-12-28, one TR-8 without the 7X7, by measurement and by ear.

### FM toms and zaps, beta ([docs/FMTOM.md](docs/FMTOM.md))

Request by [h7g8yf7n6t-alt](https://github.com/h7g8yf7n6t-alt) (issue #7). Same idea and request for an FM engine ([yesfuckingplease](https://github.com/yesfuckingplease), [wtkdwc](https://github.com/wtkdwc)), with the method of
[andrdobr666](https://github.com/andrdobr666) (Andrei Dabrakou, tr8-samples), and made possible by [cold-inferno](https://github.com/cold-inferno) and [enorrmann](https://github.com/enorrmann).

- **New, experimental:** LT, MT and HT pad 10 select a sine tom with sub bass, pad 11 the same with an FM attack. Every original sound stays. Unit: 2026-12-28, one TR-8 without the 7X7, by measurement and by ear.
- **New, experimental:** LT, MT and HT pad 12 select a zap, a sine that falls fast, and pad 13 the same with FM, like a laser. Unit: 2026-12-28, one TR-8 without the 7X7, by measurement and by ear.

### FM shaker, beta ([docs/FMHC.md](docs/FMHC.md))

Request by [h7g8yf7n6t-alt](https://github.com/h7g8yf7n6t-alt) (issue #7). Same idea and request for an FM engine ([yesfuckingplease](https://github.com/yesfuckingplease), [wtkdwc](https://github.com/wtkdwc)), made possible by [cold-inferno](https://github.com/cold-inferno) and [enorrmann](https://github.com/enorrmann).

- **New, experimental:** HC pad 8 selects a shaker made of random grains. TUNE = brightness, DECAY = length. Every original sound stays. Unit: 2026-12-28, one TR-8 without the 7X7, by measurement and by ear.

### Other changes

- Web flasher: the FM drums are one mod, with one tutorial, instead of six. On the command line: `--patch fmdrums`; the single patches are still there.
- MIDI monitor (developer tool): press and release the panel's buttons by MIDI ([docs/MIDIMON.md](docs/MIDIMON.md)). Unit: 2026-12-27.
- Web flasher: on a beta page, the links to the documents open the beta's own branch.
- FM drums: an overview with the test record ([docs/FMDRUMS.md](docs/FMDRUMS.md)), a guide to write a voice for the DSP ([docs/DEVELOPING.md](docs/DEVELOPING.md), section 5) and a check of the instruction forms
  (`tools/dsp/check_forms.py`).
- **Corrected warning for units with the 7X7:** choose other sounds in the kits that use the FM drums before you flash a build without them. The documents said that such a kit plays sound 1; that is true without the 7X7 only.

## v1.11 (2026-12-27)

The pattern now plays evenly when a computer is connected by USB.

### Steady timing over USB ([docs/USBMIDI.md](docs/USBMIDI.md))

Cause found by [amplogik](https://github.com/amplogik) ([tr8-bridge](https://github.com/amplogik/tr8-bridge)).

- **New:** the sequencer keeps its timing when USB is connected and no program on the computer reads the TR-8's MIDI. The
  stock firmware then waits up to 200 ms, again and again. An add-on, combines with every mod. Unit: 2026-12-27, by
  measurement (480 ms between hits: 358-684 ms before, 479-481 ms with the mod). Not checked yet: a DAW's clock, the
  USB cable removed while a pattern plays, DIN MIDI.

### Other changes

- Web flasher: a "New" tag in the list marks the mods added or extended in the last three releases
  (now steady timing over USB, bar chain, FX focus).

## v1.10 (2026-12-26)

As a Christmas gift: variation B can now be copied to A, too.

### Bar chain: copy B to A ([docs/CHAIN.md](docs/CHAIN.md))

Request by [Marizu](https://github.com/Marizu) in
[issue #6](https://github.com/yo1frenchtoast/tr8-re/issues/6).

- **New:** hold LAST STEP and B, tap A, then release LAST STEP: side A becomes a copy of side B
  (steps, length, bars and conditions; display `BA n`). Hold LAST STEP and A and tap B for A to B.
  The older gesture for A to B (A + B + a tap of LAST STEP) still works. In every build with the bar
  chain. Unit: 2026-12-26, with every other mod at once except motion v1.

### Other changes

- Web flasher: when two ticked mods conflict, "Keep" removes only the mods in conflict and names
  them. Before, "Keep only" removed every other ticked mod.
- Web flasher: the list of mods is split by state (tested on a TR-8, experimental, not tested yet).
- Web flasher: the mods are a compact list, one line each with a short sentence, grouped by use
  (sequencer, patterns and kits, effects, live playing). "Details" unfolds the full text; the
  credits stay on the line. New buttons tick all the compatible mods, or none.
- Web flasher: the French page has its own address (`/fr/`), the list of mods is readable without
  JavaScript, and a shared link shows a title, a description and an image.
- Web flasher: the title no longer breaks "TR-8" over two lines.
- Web flasher: the hidden delay type 9 (flanger) says what TIME and FEEDBACK do, as measured.
- Space for new add-ons: motion v2's region now ends at `0x60299A87`, which leaves 25 KB free in
  the add-on region. No payload changes, and a built file is the same as with v1.9.

## v1.9 (2026-12-21)

### FX focus ([docs/FXFOCUS.md](docs/FXFOCUS.md))

Idea and request by [yesfuckingplease](https://github.com/yesfuckingplease) in
[issue #10](https://github.com/yo1frenchtoast/tr8-re/issues/10).

- **New:** while the pattern plays, hold an instrument button and turn a REVERB or DELAY
  knob: that track goes into that effect on every step, until the button is released. Turn the
  other effect too and it goes into both; several buttons, several tracks. The other tracks keep
  their programmed effect steps. The kit is not written and nothing is stored. An add-on: it
  combines with every mod and with the other add-ons. Unit: 2026-12-21, with every other
  mod at once except motion v1.

## v1.8 (2026-12-21)

### Solo ([docs/SOLO.md](docs/SOLO.md))

Idea and request by [yesfuckingplease](https://github.com/yesfuckingplease) in
[issue #9](https://github.com/yo1frenchtoast/tr8-re/issues/9).

- **New:** in INST PLAY or INST REC, TAP + step 16 opens a SOLO mode. Pads 1-11, or the
  instrument buttons, turn the solo of an instrument on or off; step 16 leaves the mode. CLEAR +
  step 16 clears every solo. While a solo is on, only the soloed instruments sound. The stock
  mutes are kept and come back when the solos are cleared. Nothing is stored. An add-on: it
  combines with every mod and with the other add-ons. Unit: 2026-12-21, with every other
  mod at once except motion v1. In SOLO mode, pads 1-11 are white, green when soloed, and only the buttons of the
  soloed instruments are lit.
- CLEAR + step 16 also clears the stock mutes: in the MUTE mode, or out of both modes when no
  solo is on. Unit: 2026-12-21.
- Motion v2 now ends at `0x6029FF87`: solo has the 1 KB after it in the add-on region. The
  motion v2 code does not change.

### Motion v2: step locks and motion per pattern ([docs/MOTION2.md](docs/MOTION2.md))

- **New (experimental):** in TR-REC, hold a step pad and move a control: the value is set on that
  step. A short press still toggles the step (at the release). A value changes its step only: the
  next step without one has the control's own value. Each pattern has its own motion, kept in
  flash. Live recording (TR-REC held while playing) and erase (CLEAR) as in motion v1. In the web
  flasher as "Experimental": it combines with every mod except motion v1. Unit: builds 43 and 44
  (2026-12-12) found that a lock played one step late; the fix (build 45, a direct parameter
  write) passes in emulation and is **not yet checked on a TR-8**. If a lock plays on the wrong
  step, or anything else goes wrong, please [open an issue](https://github.com/yo1frenchtoast/tr8-re/issues).
- Every patched file now keeps the flash blocks from `0x3AE` on (was `0x3BA`): the motion v2 log.
  A build of v1.7 or earlier rewrites that log.
- **Web flasher:** several add-ons build together (motion v2 with the hidden delay types and the
  effects by MIDI CC); a mod that excludes another (motion v2 and motion v1) is refused with the
  reason.

### Patcher

- **Fixed:** `tools/tr8patch.py --patch efx --patch fxcc` wrote the code of fxcc over the code of
  efx without an error (the web flasher was not affected). Two patches that use the same free
  memory are now refused; use `--patch efx-fxcc`.

## v1.7 (2026-12-16)

### Hidden delay and reverb types ([docs/EFX.md](docs/EFX.md))

Idea and request by [h7g8yf7n6t-alt](https://github.com/h7g8yf7n6t-alt) in
[issue #8](https://github.com/yo1frenchtoast/tr8-re/issues/8).

- **New:** in the REVERB type selection, step pads 9-15 select seven reverb presets that the
  firmware has but the stock pads do not reach. With the effects by MIDI CC, CC 102 takes 8-14 for
  them. Unit: 2026-12-13, with every other mod at once.
- **Changed:** the hidden delay types and the effects by MIDI CC combine with every other mod
  (motion, poly, chain, cond, pattern memory, lock): their code moved from the space that motion
  and poly use to a new region of its own (the "add-on region", FINDINGS section 12). In the web
  flasher, tick them with any other mods. Unit: 2026-12-11, with every other mod at once.

### MIDI monitor ([docs/MIDIMON.md](docs/MIDIMON.md))

- **Changed:** the monitor moved 64 KB up (`0x602A0988`), above the add-on region. Unit:
  2026-12-11.

### Firmware facts: sample tones and tone numbers ([docs/FINDINGS.md](docs/FINDINGS.md), section 10)

Found by Andrei Dabrakou ([andrdobr666](https://github.com/andrdobr666)) for
[tr8-samples](https://github.com/andrdobr666/tr8-samples). Thank you!

- **Documents only:** which tone of each instrument is a PCM sample and the code that plays it on
  both processors. `appB` can be modified (docs/FEASIBILITY.md said not to). Unit (andrdobr666's
  TR-8).
- **Documents only:** what the stock firmware does with a kit that holds a tone number above the
  stock count: no range check in `appB`, and null table entries for RC 9 and HC 8 and 9. Read in
  the code, not checked on a unit.

### Web flasher

Bug report by [h7g8yf7n6t-alt](https://github.com/h7g8yf7n6t-alt) in
[issue #8](https://github.com/yo1frenchtoast/tr8-re/issues/8). Thank you!

- **Fixed:** the build button stayed off. Since v1.6 the page opened with all the mods ticked, but
  the hidden delay types and the effects by MIDI CC do not combine with the other mods, so there
  was nothing to build. The page now opens with a choice that can be built.
- **New:** when the build button is off, a line under it says why (mods that do not combine, no
  mod, no file, box not ticked). For mods that do not combine, it names the cause and offers two
  buttons (keep only these mods, or remove them). The card of the mod in conflict gets a red frame
  with the same buttons, and says what the mod combines with.

## v1.6 (2026-12-11)

### Hidden delay types ([docs/EFX.md](docs/EFX.md))

Idea and request by [h7g8yf7n6t-alt](https://github.com/h7g8yf7n6t-alt) in
[issue #8](https://github.com/yo1frenchtoast/tr8-re/issues/8). Thank you!

- **New:** in the DELAY type selection, step pads 9-16 select the delay types 8, 9, 10, 11, 13,
  14, 15 and 16, which the firmware has but the stock pads do not reach. Pad 16 is a resonant
  high-pass filter on the whole mix (TIME = cutoff, FEEDBACK = resonance, LEVEL = dry/wet). The
  type is saved with the kit like a stock type. Unit (one TR-8).
- **New:** choose the type of each pad 9-16 before you build: a list per pad in the web flasher,
  `--efx-pick` in `tools/tr8patch.py`. Any delay type 0-16, type 12 included. A kit keeps the
  pad, so it plays the type that the flashed firmware puts on that pad. Unit (one TR-8, pads 9 and
  16 swapped).
- The flasher describes each hidden type from measurements of the TR-8's USB audio (EFX.md,
  "Measured with the knobs"); only type 16 is sure, the others are best guesses.
- Does not combine with `motion` and `poly` yet (both use the same free space in the firmware).

### Effects by MIDI CC ([docs/FXCC.md](docs/FXCC.md))

- **New:** CC 102, 103, 104 set the reverb, delay and side chain type (0-7 = pad 1-8; the delay
  takes 8-15 with the hidden delay types). CC 105-115 set the delay send and CC 116-119 and 72-78
  the reverb send of the 11 instruments (64 and up = on). Unit (one TR-8): every CC writes its
  parameter (monitor trace); the types and sends are heard in the USB audio. The side chain type
  was checked by trace only.
- `tools/fxmeasure.py` measures the reverb and delay of the TR-8 from its USB audio, for
  developers (FXCC.md, "Measuring the effects").

### MIDI monitor ([docs/MIDIMON.md](docs/MIDIMON.md))

- **New:** trace kind `stk`: the call chain of each parameter write (the return addresses on
  the stack). It found the pad handler of the effect type selection on the unit (EFX.md).

### Updating from v1.5

Nothing is lost. A kit saved with a hidden delay type (pads 9-16) plays delay type 1 (pad 1)
after a flash without `efx` [code: the stock range check; not tried on a unit].

## v1.5 (2026-12-11)

### Pattern memory, "kitlink" ([docs/KITLINK.md](docs/KITLINK.md))

Idea and request by [Guntheriscariot](https://github.com/Guntheriscariot) in
[issue #5](https://github.com/yo1frenchtoast/tr8-re/issues/5). Thank you!

- **New:** hold PTN SELECT and press KIT to link the pattern in use to the kit in use; several
  patterns can share a kit. Changing to a linked pattern saves the kit in use if it was edited,
  then loads the pattern's kit (with the effect types when the setup option "effects with the
  kit" is on). Unit (one TR-8).
- **New:** the same gesture also gives the pattern a snapshot of the 48 knobs and faders (all but
  the master volume), taken when you leave the pattern or after 2 s without a move. Changing to
  the pattern brings each control back. A knob or fader whose position differs does nothing until
  it reaches the recalled value (catch). The snapshots are kept in flash at `0x3BA000`.
  Unit (one TR-8).
- **New:** a double press on a pattern pad in PTN SELECT changes to the pattern without bringing
  its state back (stock change); its snapshot is kept unless a control is moved on it. In PTN
  SELECT the pads of the patterns with memory are green. Unit (one TR-8).
- **New:** combines with every other mod (`--patch motion-poly-chain-cond-kitlink` and the 14
  others) and with lock and recall (`kitlink-kitlock` and its 15 combinations), on the shared
  core of lock and recall. Unit: the full build `motion-poly-chain-cond-kitlink-kitlock`
  (2026-12-11, with the v1.4 motion), including a reflash of another build and back: the links
  come back, the snapshots are empty.

### MIDI monitor ([docs/MIDIMON.md](docs/MIDIMON.md))

- **New:** the monitor works over the TR-8's USB port: no MIDI interface is needed. Use the
  port "TR-8 MIDI 2". Unit: 2026-12-05.
- **New:** `tools/midimon.py` reads about 25 KB/s over USB (5 times faster): it talks to ALSA
  directly and keeps several reads in flight. It needs alsa-lib instead of `amidi`, and takes
  `--port` for one USB port (`--in` and `--out` stay, for DIN).
- **New:** `snap`, `diff` and `watch`, to find where the firmware keeps a value: change it on
  the unit and see which bytes change. Unit: 2026-12-05.
- **New:** `tools/unitcheck.py` checks firmware facts on a unit: every knob CC, shuffle, scatter,
  kit select by Program Change, Start and external clock, MIDI echo, and the hidden notes 12/19.
  65 results pass on the
  owner's unit; FINDINGS.md has the new `[unit]` facts.
- **New:** monitor version 2: a fast read (203 bytes a request instead of 32) and a trace of
  what the firmware does: Roland's debug text, the parameter writes, the writes to the sound
  engine and eight other sound-engine calls, recorded when their value changes
  (`midimon.py trace txt,prm,dsp,eng`). Its region is 8 KB. Unit: 2026-12-05 (79 KB/s over
  USB; a first build did not boot because of a hook, fixed before release).
- **Fixed:** `tools/midimon.py` hung when it opened USB port 1 or DIN, which receive the TR-8's
  clock all the time.

### Updating from v1.4

- Patterns, kits, bars, lengths, conditions and locks are kept. The pattern memory starts empty:
  hold PTN SELECT and press KIT on a pattern to switch it on.

## v1.4 (2026-12-04)

### Motion recording ([docs/MOTION.md](docs/MOTION.md))

- **Fixed:** a 16-step pattern had only 8 motion positions per variation: the code took the
  sequencer counter for half steps, so two neighbouring steps shared one value. Each step now has
  its own value, in A and in B. This applies to every build with motion (`motion`,
  `motion-poly`, and every combination with the chain, conditional trigs and the lock). Unit:
  `motion` (with the MIDI monitor, which reads the motion table), 2026-12-04.
- **Fixed:** a value recorded at the end of a pattern could go to the other variation. The value
  now goes to the step and the variation that the sequencer plays. Checked in emulation; seen once
  on the unit before the fix.

### Lock and recall, "kitlock" ([docs/KITLOCK.md](docs/KITLOCK.md))

- **Changed:** the web flasher shows it as tested on a TR-8, and ticks it by default, at the
  owner's validation (2026-12-02). Unit: `kitlock` alone and with every mod (with the pattern
  memory); the other combinations are checked in emulation.

### MIDI monitor, a developer tool ([docs/MIDIMON.md](docs/MIDIMON.md))

- **New:** `--patch midimon` (stock + monitor) or `--patch <build>-midimon` (any build + monitor)
  adds a small SysEx handler that reads the TR-8's RAM over MIDI while it plays, with
  `tools/midimon.py` on a computer with a MIDI interface. Read only; it stores nothing. It is a
  research tool: the web flasher does not offer it. Unit (DIN MIDI).

### Documentation

- **Fixed:** FINDINGS section 7: the sequencer counter counts steps, not half steps, in all four
  SCALE settings; SCALE sets the ticks per step; the word +0x28 is not the scale. Measured on the
  unit with the MIDI monitor.
- **New:** FINDINGS section 10, "SysEx": the firmware answers the Universal Identity Request and
  has Roland RQ1/DT1 and "00 20 7F" handlers, which the MIDI chart does not list. The TR-8 echoes
  every received message to its MIDI OUT.

### Updating from v1.3

- Bars, lengths, conditions, locks, patterns and kits are kept. The motion is in RAM only, as
  before.

## v1.3 (2026-12-02)

### Lock and recall, "kitlock" ([docs/KITLOCK.md](docs/KITLOCK.md))

- **New:** hold CLEAR and press KIT to lock the pattern's kit and the values of its knobs and
  faders; hold TAP and press KIT to come back to them (with the catch) after a drop or a build-up.
  While a pattern is locked nothing is saved, and its kit memory is never written. The locks and
  the locked values are kept in flash at `0x3BA000`. Alone (`--patch kitlock`) and with every
  other mod (`motion-poly-chain-cond-kitlock` and the 14 others). Unit (one TR-8).
- **Changed:** every build now ends the update range at block `0x3B9` (was `0x3C1`), so flashing
  another build keeps the locks. A build made before this change erases them.
- The code is the core of the pattern memory (issue #5, in beta on `beta/kitlink`).

### Web flasher

- **New:** beta builds. A feature that is being tested gets its own flasher under `beta/<name>/`,
  listed on the main page, before it is merged (DEVELOPING.md, "Beta builds").

### Documentation

- **Fixed:** FINDINGS section 6 called `FUN_60005148` a pattern select and System `0x16`
  "effects per pattern". It is the MIDI Program Change kit select, and the option keeps the
  effects per kit.

### Updating from v1.2

- Bars, lengths, conditions, patterns and kits are kept.
- Files built from this version leave flash `0x3BA000`-`0x3DFFFF` alone. Flashing an older build
  afterwards erases the locks.

## v1.2 (2026-11-29)

### Conditional trigs, "cond" ([docs/COND.md](docs/COND.md))

Idea and request by [jkanizzle](https://github.com/jkanizzle) in
[issue #4](https://github.com/yo1frenchtoast/tr8-re/issues/4). Thank you!

- **New:** give a step a condition, A:B (B = 2 to 8) or a probability (90 to 10 %). In TR-REC,
  hold TAP, choose with the SCATTER dial, press the step's pad. While TAP is held the pads show the
  conditions of the selected instrument. Unit: passed.
- **New:** conditions are saved in flash. Unit: passed.
- **New:** combines with motion, per-instrument length and the bar chain (`--patch
  motion-poly-chain-cond` and the six others), and is in the web flasher. With the chain, each bar
  has its own conditions; with per-instrument length, an instrument counts its own loops. Unit:
  `cond` and `motion-poly-chain-cond` passed; the six other combinations are checked in
  emulation.

### Bar chain ([docs/CHAIN.md](docs/CHAIN.md))

- **Fixed:** a save or a load of the bars could fall during the TR-8's own write of patterns and
  settings, which the flash does not protect against. The chain now waits for it. Never reported
  on a unit; checked in emulation.

### Updating from v1.1

- Bars, lengths, patterns and kits are kept.
- Files built from this version leave flash `0x3C2000`-`0x3DFFFF` alone. Flashing an older build
  afterwards erases the conditions.

## v1.1 (2026-11-18)

Three display changes, all checked on the unit, and corrected documents after a full poly retest.

### Per-instrument length, "poly" ([docs/POLY.md](docs/POLY.md))

- **New:** in TR-REC, the step cursor of the selected instrument loops over its own length
  (CH on 3 steps: the cursor runs 1-2-3), in time with its sound. Other instruments and the other
  modes keep the pattern cursor. Unit: passed (hardware test 8).
- Checked on the unit: scatter keeps every instrument's loop; in the step loop (TR-REC + INST
  PLAY, hold pads) the instruments play as written and normal play resumes on release; an
  instrument's weak notes follow its loop.
- Documents corrected: holding LAST STEP + an instrument shows its length but no moving play
  position (as in the stock LAST STEP view); weak notes follow the instrument, only the AC row's
  weak level follows the pattern.

### Bar chain ([docs/CHAIN.md](docs/CHAIN.md))

- **Changed:** holding A or B on a side with no bar sequence lights pad 1 green. Before, it lit
  pad 1 yellow, the same as a one-bar sequence, which saves its steps in the chain's log instead
  of the pattern. Unit: passed.
- **Fixed:** after a change from a chained pattern to a pattern with no bars, or a stop, the
  display kept the last bar (`B1-2`). It now returns to its normal value. Unit: passed.
- Documents corrected: the bar that plays is steady yellow, it does not blink.

### Firmware notes ([docs/FINDINGS.md](docs/FINDINGS.md))

- **Pattern lock:** the stock TR-8 stops saving every pattern edit while PTN SELECT + TEMPO is
  set to `LcK`. If your edits are lost when you change pattern, turn TEMPO to the left with PTN
  SELECT held. This is not caused by the mods.
- Effects (type ids, per-pattern option, sends), scatter (where type, depth and ON are read),
  the step loop screen, the processors and peripheral map.

## v1.0 (2026-11-15)

The first release. Three mods for the TR-8 system program v1.61, in any combination, built from
your own copy of Roland's update file.

### Motion recording ([docs/MOTION.md](docs/MOTION.md))

- Hold TR-REC and move a knob or fader while the pattern plays: the movement is played back on
  every pass. Hold CLEAR and move a control to erase it.
- RAM only: the moves are lost at power off. One buffer for all patterns.
- Unit: passed.

### Per-instrument length, "poly" ([docs/POLY.md](docs/POLY.md))

- Hold LAST STEP + an instrument button and press a pad: that instrument loops over that many
  steps (polyrhythms). The same gesture again goes back to the pattern length.
- In TR-REC, LAST STEP blinks while the selected instrument has its own length.
- The firmware's restart on the fly (TAP + START/STOP while playing) keeps every instrument in
  step.
- Saved with each pattern. Unit: passed.

### Bar chain ([docs/CHAIN.md](docs/CHAIN.md))

Designed and written by Andrei Dabrakou ([andrdobr666](https://github.com/andrdobr666)). Thank
you!

- Up to eight bars per pattern, each with its own A and B steps. A plays bars 1..Na, B plays
  bars 1..Nb, A+B (hold one and press the other) plays the A bars and then the B bars.
- Hold A or B + pad 1..8 to select a bar and make the side at least that long;
  A/B + CLEAR + pad sets the exact length; A+B + pad sets both sides; A+B + CLEAR + pad resets.
- **Expand**: A or B + a tap of LAST STEP doubles that side, first its steps (4 -> 8 -> 16), then
  its bars (1 -> 2 -> 4 -> 8). **Copy A to B**: A + B + a tap of LAST STEP.
- While a pattern with bars plays, the display shows the bar and the side's length (`A1-4`), and
  the step pads show the bar you hear. Hold A or B to see that side's bars on the pads.
- The bars are saved in the TR-8's flash: they survive power off and flashing another build made
  by this project. Roland's own update file erases them. The USB backup does not contain them.
- Unit: passed, alone and with motion and poly in one firmware.

### Tools

- [Web flasher](https://yo1frenchtoast.github.io/tr8-re/), English and French, with a tutorial
  for each mod. It produces the same file as `tools/tr8patch.py`, byte for byte.
- `tools/tr8patch.py --version` prints the release.

### Known limits

- Only system v1.61 is supported, unmodified.
- Open points of the bar chain (none seen as a fault on the unit) are listed in
  [docs/CHAIN.md](docs/CHAIN.md), "Open points".
