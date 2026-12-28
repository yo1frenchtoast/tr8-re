# Handover: state of the work, how to continue, what went wrong and why

This document is for the next person or AI agent who continues this project, possibly without
the original machine. It records the state of every branch, the environment to rebuild, the
working rules the owner gave, and the successes and failures with their causes. It does not
repeat the firmware facts ([FINDINGS.md](FINDINGS.md)), the developer guide
([DEVELOPING.md](DEVELOPING.md)) or the feature documents; it points to them.

Last update: 2026-12-28. Update it at the end of each piece of work (section 9).

## 1. Where things are

| Thing | Where | Kept if the local machine is lost? |
|---|---|---|
| Sources, documents, tests, payload JSON | `github.com/yo1frenchtoast/tr8-re` (`main`, `beta/*`) | Yes |
| Web flasher (stable) | <https://yo1frenchtoast.github.io/tr8-re/> (GitHub Pages from `main`) | Yes |
| Web flasher (betas) | `https://yo1frenchtoast.github.io/tr8-re/beta/<name>/`, one per remote `beta/*` branch | Yes |
| Releases | git tags `v1.0` to `v1.11` (sources only, see CHANGELOG) | Yes |
| Requests and replies | GitHub issues #2-#10, pull request #1 | Yes |
| Roland firmware `TR8_UPD.BIN` v1.61 | Roland's site (`tr8_sys_v161.zip`); never in git | Download again |
| `work/` (extracted modules, built images), `analysis/` (Ghidra output) | git-ignored, rebuilt by the commands in DEVELOPING.md section 1 | Rebuild |
| MIDI links on the owner's machine | TR-8 USB: `hw:4,0,1` = "TR-8 MIDI 2", the monitor's best port (2026-12-05). ESI MIDIMATE eX (DIN): `hw:2,0,0` = from the TR-8's MIDI OUT, `hw:2,0,1` = to its MIDI IN. The numbers can change (`amidi -l`; 2026-12-28: `hw:3,0,1`). TR-8 on MIDI channel 10 since 2026-12-11 (12 before) | - |
| Test firmwares given to the owner | `~/Téléchargements/tr8-tests/` on the owner's machine (`0_stock_TR8_UPD.BIN` is the stock file; `N_<label>_<patch>_TR8_UPD.BIN` are builds for hardware tests) | No: rebuild with `tools/tr8patch.py` |
| Branches on GitHub | `main` and `beta/fm-bd` (the FM drums, 2026-12-28; locally `beta/fm-sd` is the same commit). Before (2026-12-26: local `beta/copy-ba` merged for v1.10 and deleted; 2026-12-21: `beta/fxfocus` merged for v1.9 and deleted, `beta/solo` merged for v1.8 and deleted; 2026-12-16: `beta/efx-all` merged for v1.7 and deleted; 2026-12-11: `beta/efx` merged for v1.6 and deleted; `beta/kitlink` merged for v1.5 and deleted, `beta/efx-pick` merged into `beta/efx` and deleted; 2026-12-04: local `beta/motion-fix` and `beta/midimon` merged into `main` for v1.4, then deleted; cleaned 2026-12-02: `beta/kitlock` merged then deleted, `archive/kitlock-on-kitlink` deleted, local `animated-tutorials` deleted, it was merged). The branch rules for everyone are in the README, "Branches" | Yes |
| GitHub "About" box (description, website, topics) | Repository settings, set with `gh repo edit --description ... --homepage ... --add-topic ...`. Update the description when a feature is released | Yes |
| Branch `poly-euclid` (WIP euclidean fill, commit `829767a`, 2026-11-19) | Local only, never pushed; set aside by the owner (2026-12-02), maybe resumed later | **No** |
| Branch `beta/samples` (four commits, 2026-12-03: tr8-samples by andrdobr666 integrated here, with the web flasher port `site/samples.js`) | Local only, never pushed; kept by the owner (2026-12-21), but no longer the way to start (section 6, "Contributions to tr8-samples") | **No** |
| PDF manuals (Owner's Manual e02, MIDI chart v1.11, cheatsheet, EFX list) | Owner's downloads; sources in section 7 | Download again |

## 2. State of each feature (2026-12-28)

| Feature | Branch | State | Unit tests | Requested by |
|---|---|---|---|---|
| Motion recording (`motion`) | `main` | Released (v1.0) | Passed (MOTION.md) | - |
| Per-instrument length (`poly`) | `main` | Released | Passed (POLY.md) | - |
| Motion + poly (`motion-poly`) | `main` | Released | Passed (COMBO.md) | - |
| Bar chain (`chain`), expand, copy A to B and B to A | `main` | Released (copy B to A: v1.10, 2026-12-26) | Passed (CHAIN.md) | andrdobr666 (author, PR #1); Marizu (copy both ways, issue #6) |
| Conditional trigs (`cond`) | `main` | Released (v1.2) | `cond` and `motion-poly-chain-cond` reported working as a whole, no result per check; the other combinations emulation only | jkanizzle (issue #4) |
| Lock and recall (`kitlock`) | `main` (merged 2026-12-02) | Released (v1.3); validated by the owner, shown as tested in the flasher (after v1.3) | Tests 21-26 passed on the owner's TR-8 | The owner (not credited, at their request) |
| Pattern memory (`kitlink`) | `main` (merged 2026-12-11) | Released (v1.5), with all combinations and the lock | Tests 1-20 passed on the owner's unit (build 40 on v1.4's motion, 2026-12-11, with test 16) | Guntheriscariot (issue #5) |
| Motion fix: 16 positions per variation (`motion` and every build with it) | `main` (merged 2026-12-04) | Released (v1.4) | Passed on the owner's TR-8 (MOTION.md, History 7, build 19 = `motion-midimon`) | The owner (not credited) |
| MIDI monitor (`midimon`, `<build>-midimon`), a research tool | `main` (merged 2026-12-04) | Released (v1.4). Not in the web flasher (tools only) | Passed on the owner's TR-8 (MIDIMON.md, builds 17-19) | The owner (not credited) |
| Monitor over USB; `tools/midimon.py` on alsa-lib, reads in flight, `snap`/`diff`/`watch`; `tools/unitcheck.py` | `main` | Merged (the local research branches are deleted) | Tool checked on the owner's TR-8 over USB and DIN, 2026-12-05 (MIDIMON.md, hardware tests 5-6); `tests/check_midimon_tool.py` | The owner (not credited) |
| Monitor version 2: fast read (203 bytes a request) and trace (debug text, parameter writes, sound-engine writes, eight other engine calls with a change filter); region 8 KB | `main` | Merged (the local research branches are deleted) | Passed on the owner's TR-8 (MIDIMON.md, hardware tests 7-15, builds 20-30; build 20 did not boot, fixed) | The owner (not credited) |
| Effects by MIDI CC (`fxcc`, `efx-fxcc`) | `main` (v1.6, 2026-12-11) | CC 102-104 = effect types, CC 105-115 = delay sends, CC 116-119 + 72-78 = reverb sends; hook on the CC receive call `0x600050CA`, stock parameter write; 168 bytes in the cave (docs/FXCC.md). Owner's idea (2026-12-06): full effect control by MIDI, also to measure the effects with the audio capture | Emulation (`tests/emu_fxcc.py`); builds 37/38 run on the unit; every CC writes the right parameter, out of range refused, stock CCs pass [unit] (monitor trace); sends and types heard in the USB capture [unit]; release build 41 passed 2026-12-11 (sends, types in the USB capture; owner: pads, LED, kit save); CC 104 by ear not checked | (owner) |
| Hidden delay types (`efx`) and the effects probe (`efx-probe`), issue #8 | `main` (v1.6, 2026-12-11; v1.7, 2026-12-16: with every mod, in the add-on region, and REVERB pads 9-15 = hidden reverb types 8-14) | Feature `efx` (2026-12-06): DELAY step pads 9-16 select the types 8-11, 13-16 (range max of id `0x8A` 7 -> 15, callback map 12..15 -> 13..16; first in the cave, since v1.7 in the add-on region); flasher card `efx` (tested). The probe stays for research | Emulation (`tests/emu_efx_pads.py`, `tests/emu_efx.py`, `tests/emu_midimon.py`); `efx` works on the owner's unit (2026-12-06, builds 34/35; stock reflash with a hidden type not checked). Probe flashed by the owner 2026-12-06 (builds 31, 32): all 9 hidden types heard, type 16 = resonant high-pass filter on the whole mix (EFX.md, hardware test). Build 33 adds the monitor kind `stk` (call chain of a parameter write); on the unit it found the type pad handler `FUN_6004DDF0`: pads above the range max (7) are ignored (EFX.md) | h7g8yf7n6t-alt (issue #8) |
| FM snare drum (`fmsd`), an experiment, issue #7 | `beta/fm-bd` (2026-12-27; local `beta/fm-sd` is the same commit) | SD pad 8 = our own DSP program, stock tones kept (builds 61 to 63; journal 6.42); in the public beta (FMSD.md) | Builds 57, 58 and 60 on the unit; sound and level accepted by the owner | yesfuckingplease (FM), wtkdwc (issue #7) |
| FM bass drum (`fmbd`), an experiment, issue #7 | `beta/fm-bd` (pushed 2026-12-27, <https://yo1frenchtoast.github.io/tr8-re/beta/fm-bd/>) | BD pad 8 = our own DSP program, stock tones kept (builds 61 to 63; journal 6.42); in the public beta (FMBD.md). BD pad 9 = industrial drum, build 64, on the unit, in the public beta (journal 6.44) | Build 56 on the unit 2026-12-27: all checks pass by measurement, 10-minute test included; the owner hears it work normally, no click | wtkdwc (request), yesfuckingplease (FM idea); made possible by cold-inferno and enorrmann |
| FM clave and bell (`fmrs`), an experiment, issue #7 | `beta/fm-bd` (2026-12-27) | RS pad 6 = our own DSP program, a sixth tone on the second processor (FMRS.md, journal 6.45); in the public beta | Builds 65 and 66 on the unit; sound, kit change and power cycle accepted by the owner | yesfuckingplease (FM), wtkdwc (issue #7); method by andrdobr666 (tr8-samples) |
| FM hi-hats (`fmhh`, `fmrs-fmhh`), an experiment, issue #7 | `beta/fm-bd` (2026-12-28) | CH and OH pad 6 = our own DSP programs, CH cuts OH (FMHH.md, journal 6.47); in the public beta | Build 67 on the unit; sound, kit change and power cycle accepted by the owner | yesfuckingplease (FM), wtkdwc (issue #7); method by andrdobr666 (tr8-samples) |
| FM cymbals (`fmcy`, and with `fmrs`, `fmhh`), an experiment, issue #7 | `beta/fm-bd` (2026-12-28) | CC pad 7, RC pad 9 = our own DSP programs (FMCY.md, journal 6.49); in the public beta | Build 68 on the unit; sound, kit change and power cycle accepted by the owner | yesfuckingplease (FM), wtkdwc (issue #7); method by andrdobr666 (tr8-samples) |
| FM toms (`fmtom`, and with `fmrs`, `fmhh`, `fmcy`), an experiment, issue #7 | `beta/fm-bd` (2026-12-28) | LT, MT, HT pads 10 and 11 = toms, 12 and 13 = zaps, our own DSP programs (FMTOM.md, journal 6.53 and 6.55); in the public beta | Builds 70 and 71 on the owner's unit: levels, sound, kit change and power cycle pass; no unit with the 7X7 yet |
| FM shaker (`fmhc`, and `fmbd-fmsd-fmhc`), an experiment, issue #7 | `beta/fm-bd` (2026-12-28) | HC pad 8 = our own DSP program (FMHC.md, journal 6.57); in the public beta | Build 73 on the owner's unit: levels, sound, kit change and power cycle pass; no unit with the 7X7 yet | h7g8yf7n6t-alt (shaker), yesfuckingplease (FM), wtkdwc (issue #7) |
| Pads of your choice for the hidden delay types (`efx-pick` table) | `main` (v1.6; made on `beta/efx-pick`, then `beta/efx`) | Owner's idea (2026-12-06): the type of each DELAY pad 9-16 is chosen at build time. `efx_pick` = 8 bytes in the efx payload (32 bytes now, 200 with fxcc); `tables` in the patch spec and in `site/patches.json`; `--efx-pick` in the patcher; a list per pad under the cards in the flasher (EN/FR, kept in the browser). Effect sheets page (claude.ai, private) to collect the descriptions | Emulation (`emu_efx_pads.py --pick`, `site_check.mjs` with a table and two refusals); flasher seen in headless Firefox. Build 39 = `efx-fxcc-midimon --efx-pick 16,9,10,11,13,14,15,8` (pads 9 and 16 swapped) passed on the owner's unit 2026-12-11: table read by the monitor, pad values traced, pad 9 = type 16 and pad 16 = type 8 measured in the USB capture (EFX.md) | (owner) |
| Solo (`solo`), issue #9 | `main` (v1.8, 2026-12-21) | Add-on: INST PLAY/REC, TAP + step 16 = SOLO mode, pads 1-11 solo, CLEAR + step 16 clears; on top of the stock mutes (docs/SOLO.md) | Builds 47, 48 and 49 passed on the unit | yesfuckingplease (issue #9) |
| Steady timing over USB (`usbmidi`) | `main` (v1.11, 2026-12-27) | Add-on without a gesture: no 200 ms waits when nobody reads the USB MIDI (USBMIDI.md) | Build 58: timing passed on the unit; DAW clock, cable and DIN open | amplogik found the cause (tr8-bridge) |
| Euclidean fill (poly) | `poly-euclid` (local) | WIP, set aside by the owner (2026-12-02) | None | - |
| FX focus (`fxfocus`), per-track live effects, issue #10 | `main` (v1.9, 2026-12-21) | Add-on: instrument button(s) held + REVERB/DELAY knob = those tracks in the effect on every step, the others keep their effect steps (FXFOCUS.md); 1 KB at `0x602A0388`, after solo | Emulation (`tests/emu_fxfocus.py`, `addon-fxfocus-full`); build 50 passed on the owner's unit (2026-12-21). Pushed 2026-12-21, beta page `beta/fxfocus/`. The requester has no TR-8 yet; beta link and the answers (several buttons yes, ASSIGNABLE OUTs no) posted on the issue | yesfuckingplease (issue #10) |

Open requests:
- **#5 (pattern memory).** Guntheriscariot said on 2026-12-01 that they would try the double
  press "tomorrow". On 2026-12-02, at the owner's request, `beta/kitlink` was rebuilt on top of
  `main` (shared core) so that its beta page also offers the lock; the pattern memory's behaviour
  did not change (`tests/emu_kitlink.py` unchanged), but its build is new for the testers. The
  reply that explains this, lock and recall (v1.3) and what to test was posted on 2026-12-02
  (<https://github.com/yo1frenchtoast/tr8-re/issues/5#issuecomment-7360430994>). Wait for their
  result before you change the pattern memory again.
- **#6 (copy A to B, and B to A).** Answered: A to B exists in the bar chain (A+B + tap LAST STEP).
  B to A (LAST STEP + B held + tap A, section 6.30) passed on the owner's unit (build 52) and is
  **released in v1.10 (2026-12-26)**, without a public beta, at the owner's request. Marizu has a
  TR-8 and can still report on it.
  Release reply posted (<https://github.com/yo1frenchtoast/tr8-re/issues/6#issuecomment-8093621068>); issue closed 2026-12-26.
- **#7 (more drum engines).** **State (2026-12-28): twenty FM sounds on ten instruments, in the public beta `beta/fm-bd`** ([FMDRUMS.md](FMDRUMS.md): sounds, test record, what is not known).
  Last announcement: the zaps (journal 6.55). Waiting for a report from a unit with the 7X7. History: our first answer was that a new synthesis engine is not possible (the ACB
  sounds are on the DSP side; FINDINGS, "limits for new sound engines"). andrdobr666 made a
  sample-based experiment outside this repository (`github.com/andrdobr666/tr8-samples`).
  wtkdwc may test it. 2026-12-14: their findings are in FINDINGS section 10 ("Sample tones and the
  wave servers", "Tone numbers: range and tables"). The owner contributes to their repository
  and does not integrate it here for now: see journal, "Contributions to tr8-samples".
  2026-12-26: yesfuckingplease asks there for an FM engine shaped with the knobs and saved as new
  machines. Studied the same day (FEASIBILITY section F, journal 6.32): not possible in the ACB, not
  excluded on the ARM; the CPU time left must be measured first. Our reply of 2026-11-30 said that no
  path from the ARM to the audio was known: the reply posted on 2026-12-26 corrects it
  (<https://github.com/yo1frenchtoast/tr8-re/issues/7#issuecomment-8097592403>). Issue open.
  Next: run build 53 (`cpuprobe-midimon`, [CPUPROBE.md](CPUPROBE.md)) on the owner's unit and write
  the figures in FINDINGS ("The audio interrupt") and FEASIBILITY section F.
  **2026-12-26, later: cold-inferno answered** (<https://github.com/yo1frenchtoast/tr8-re/issues/7#issuecomment-8103032140>):
  the DSP's program format is known (enorrmann's SYSTEM-8 / SYSTEM-1 work) and they run their own engine
  on a TR-8. Confirmed in our image (journal 6.33), and an FM voice works in an emulator (6.34; patch `fmbd`, 6.35). The DSP is now the first way to study, so
  build 53 is less urgent. **2026-12-27:** the voice runs on the owner's unit (6.36, 6.37), and the reply
  that thanks them and corrects our "no" is posted. Wait for their answer.

- **#8 (new effects, high-pass filter).** Asked by h7g8yf7n6t-alt (has a TR-8, can test). The
  stock already has filters on the effect sound (reverb 8 "High Pass", Plate and Filter, the Bit
  Crusher cutoff), not on the dry mix. The code has 17 delay types and the pads reach 8
  ([EFX.md](EFX.md)). Released in v1.6 (2026-12-11): pads 9-16 give the hidden types, pad 16 is
  a resonant high-pass on the whole mix; credited everywhere; issue closed without the tester's
  answer. **Reopened 2026-12-12**: they wait for the hidden types with poly and motion, and asked
  (2026-12-13) for hidden reverb types or the distortion on the reverb side. Branch `beta/efx-all`
  (pushed 2026-12-13, <https://yo1frenchtoast.github.io/tr8-re/beta/efx-all/>): the add-on region (build 42 passed) + `main` + reverb pads 9-15 (types 8-14,
  measured on the unit 2026-12-13 with `fxmeasure.py hidden-reverb`, build 46: all seven work; the
  high-pass does not filter the reverb tail). The distortion cannot go to the reverb (EFX.md). The owner's checks of
  build 46 all passed (EFX.md, checklist). Reply posted 2026-12-13
  (<https://github.com/yo1frenchtoast/tr8-re/issues/8#issuecomment-7679122711>). On 2026-12-16 the
  requester said they cannot test and agreed to the release: **merged into `main` and released in
  v1.7 (2026-12-16)**, `beta/efx-all` deleted, issue answered and closed. Motion v2 was not in
  this branch: it stays uncommitted on `beta/step-lock`, to rebase on v1.7.

- **#9 (solo).** Asked by yesfuckingplease on 2026-12-20 (did not tick "I have a TR-8"). Owner's
  choices (2026-12-21): a SOLO mode as the requester proposed (INST PLAY / INST REC, TAP + step 16,
  pads 1-11 or instrument buttons, step 16 leaves, CLEAR + step 16 clears), solo on top of the
  stock mutes (the mutes are kept). Done on branch `beta/solo` (from `main`, pushed 2026-12-21,
  <https://yo1frenchtoast.github.io/tr8-re/beta/solo/>): add-on `solo` ([SOLO.md](SOLO.md)), the
  1 KB below fxfocus's in the add-on region, credited everywhere, `site/beta.json`.
  Reply posted 2026-12-21 (<https://github.com/yo1frenchtoast/tr8-re/issues/9#issuecomment-7911360904>),
  asking about the silence of non-soloed instruments and HC/RS. Build 47 passed every check on
  the owner's unit (2026-12-21); the owner asked for LEDs like the MUTE mode (pads white, green
  when soloed; only the soloed instruments' buttons lit): done, build 48 passed too.
  Then CLEAR + step 16 for the stock mutes: done, build 49 passed too.
  **Merged into `main` and released in v1.8 (2026-12-21)**, `beta/solo` deleted. The requester is
  looking for a TR-8 and will test when they have one.
  Release reply posted (<https://github.com/yo1frenchtoast/tr8-re/issues/9#issuecomment-7926436974>), issue closed 2026-12-21.

## 3. Next steps, in order

**FM drums (issue #7), 2026-12-28:**
1. Requests of [h7g8yf7n6t-alt](https://github.com/h7g8yf7n6t-alt) on issue #7 (2026-12-28): all done: the sine FM tom with sub bass and the zap (`fmtom`, 6.53 and 6.55), the shaker (`fmhc`, 6.57).
2. A report from a unit with the 7X7, before a release. Think about a check of the tone numbers in every build, as proposed in tr8-samples pull request 1.
3. On the owner's unit, not done yet: Roland's file over a kit with an FM tone; the sequencer's own weak and accented steps on RS, HC, CH, OH, CC and RC.
4. New sounds, if the owner wants them: a clap. HC has no simple place left (FMHC.md).
5. The measuring scripts for the unit are not in the repository, only their method (DEVELOPING.md section 5, "Voices for the DSP").

**Older items:**

0. **Research.**
   Use the MIDI monitor for every unit question: it reads RAM over USB MIDI at about 25 KB/s
   (MIDIMON.md); `watch` shows which bytes change when the owner turns a knob or presses a button.
   The monitor version 2 works on the unit (build 26, stock + monitor). Still to do: a
   `motion-midimon` build of version 2 on the unit. Leads opened by the trace (FINDINGS):
   - the sound-engine parameter table at `0x60061714` (91 descriptors of `0x18` bytes): name each
     entry with `trace dsp` while one knob, one instrument or one effect changes; then the
     16-byte data that each one points to (an address in the engine? [hyp]);
   - the per-instrument parameters (`0x600618AC` and `0x600618C4` + `0x30 * i`, panel order,
     confirmed with MIDI notes): what the values are (22.1 or 9 at velocity 100; 12.25 from the
     sequencer); try other velocities and the instrument level knobs;
   - knobs to engine calls (FINDINGS section 10, "Knobs to sound-engine calls"): BD, SD, HC,
     OH tune and the effects call `0x01006F71` with a parameter number; LT, MT, HT, RS, CH, OH
     (decay, level), CC and RC call none of the eight traced routines. Next: find their path
     (answered: `appB` plays them [code], FINDINGS section 10; the link is the `cmni` task
     (parameters, type 1 messages, a `0x77` byte at start) and carries no notes [unit]; the link is
     serial channel 0 `0x40029C00` + DMA `0x40003000`; `appB`'s receive has no note message type
     (types 1, 3 system, 4-11 parameters) [code], so notes go another way (DSP to DSP? [hyp]); DSP program search
     (FINDINGS section 10, "Search for the DSP program"): no program image found, a PCM sample
     bank `0x600910E0`-`0x60126000` with routines that send it to ports `0x40101420`+; on the
     unit their state stays zero while all 11 instruments play, and they are not in the RAM
     vector table (`0x01000000`) [unit]: not used by that kit; next: the per-model tables
     `0x60080448`-`0x60091000` (DSP code fragments? [hyp]);
     `appB`'s fast code is at image `0x600FE740`); effects (FINDINGS section 10, "Effects to engine calls"): types in area 2
     (`0x89` reverb, `0x8A` delay), a reverb type change rewrites 19 DSP delay lengths [hyp];
     reverb presets: table `0x60068BC0`, 8 words per type; word 2 = low cut (first-order
     high-pass, 17 Roland "Low Cut" frequencies 20-800 Hz, pad 8 = 800 Hz), word 3 = high cut
     (biquad low-pass); checked on the unit 2026-12-06 (FINDINGS section 10); a probe that sweeps this
     low cut was dropped (owner, 2026-12-06: no use for the feature, little research value);
     the scatter on the unit (ids `0x33`-`0x36` as in the Setup table; ON = engine
     coefficient `0x60062460`; the depth makes no engine call); the scatter writes its step tables
     straight into the DSP memory `0x40101000` (depth = loop length 16..1 steps, then 1/2..1/16
     of a step) [code; unit for type 1: rates traced, loop lengths heard by the owner]; next: the other algorithms, the other effect types; the 500 Hz on/off is the mute (checked with the owner,
     BD, LT, CH): the main engine mutes the second processor's instruments too, so their audio
     probably passes through it [hyp]; id `0x37` is the MUTE mode (INST PLAY, step 16) [unit];
   - the debug text goes to the ITM: nothing else to read at boot than the USB host DMA lines;
   - the ACCENT knob reading that moves by itself (hardware noise, or a worn knob?).
   The effects (`beta/efx`) are set aside (owner, 2026-12-05): the work now is to check FINDINGS
   on the unit with `tools/unitcheck.py` and to open new research with the monitor (journal
   6.13). **2026-12-11:** a MIDI note needs a gate of 10 ms or more (FINDINGS section 10); the
   scripts and `fxmeasure.py` sent Note On and Off together, which cost a factory reset of the
   owner's unit. Next candidates: notes 14/16 heard (they give the reverb/delay to MIDI notes, FINDINGS section 6, "Effects in the USB capture"); the effects can now be measured from the USB capture; the reverb with the sequencer stopped (FINDINGS section 6: works while playing; stopped, it depends on a state not found yet; a power cycle gives a working state, one bar of the sequencer ends it, the RAM diff shows nothing: the state is in the sound processor [hyp]; for measurements use the sequencer running, ideally on an empty pattern chosen by the owner); the mute ids
   while the owner mutes an instrument; the 0..127 id that CC 120/123 clear (one per instrument), the meaning of
   +0x28, the step trigger and player object while playing, area 4/6 pattern data against a
   pattern written with known steps. When a payload changes, rebuild `motion` first, then
   `combo`, `chain`, `cond`, `kitlink` (their build scripts merge `motion/payload.json`; a wrong
   order made `run_all.sh` fail on 2026-12-04).
1. **Step automation (`beta/step-lock`, the owner's idea, 2026-12-11).** In TR-REC, hold a step
   pad and turn a control: the value is set for that step only (motion's per-step slots, written
   without playing). The owner chose (2026-12-11): first a region of its own, then the data per
   pattern and kept in flash (option "B", not motion's single RAM buffer).
   - Done (emulation, `run_all.sh`): the **add-on region** `0x60290988`-`0x602A0988`
     (FINDINGS section 12). `efx`, `fxcc`, `efx-fxcc` moved there (group `"addon"`) and combine
     with every build: `--patch <build> --patch efx-fxcc`, ticked together in the flasher. The
     pool start takes the higher move (`POOL_SITE` in both patchers, `tests/check_addon.py`). The
     monitor moved up to `0x602A0988`. Build 42 (every mod + `efx-fxcc-midimon`) passed on the
     owner's unit 2026-12-11: features by the owner, code regions and pool start read back and
     equal, CC 103 traced from the add-on region.
   - Then: watch a step pad press and release in TR-REC with the monitor (the stock toggles the
     step on press?), decide where motion's code and tables go (the add-on region has 63.7 KB
     left), and the flash log per pattern (below block `0x3BA`: lower `KEEP_FROM`; a build
     older than this one wipes it on reflash). About 1.8 KB per pattern (49 controls x 32 slots
     + masks), 16 patterns.
   - Decided (owner, 2026-12-11): **option 1**, the step automation is a new version of motion:
     motion leaves the cave for the add-on region and becomes an add-on (no more `motion-*`
     combinations), with its data per pattern in flash, live recording and step locks.
     **Gesture**: in TR-REC, a short press of a step pad (released before ~300 ms, no control
     moved) toggles the step as stock, at the release; a long press, or a control moved while
     the pad is held, is a lock: no toggle, and each control moved while held writes its value
     to that step (every held step). Hooks: the TR-REC screen's press and release words
     (`0x6007B718`, `0x6007B71C`, FINDINGS "The TR-REC screen"), motion's control and step
     sites, and the free tick call `0x60019F64` for the flash saves (panel task).
   - Done (emulation): `patches/motion2` (docs/MOTION2.md), patch `motion2`, an add-on after
     efx/fxcc; log at `0x3AE000` (`KEEP_FROM` 0x3AE). `tests/emu_motion2.py`. Builds 43-45 on the
     unit (2026-12-12): 43 and 44 failed test 5 (a lock heard one step late), build 45 fixes it in
     emulation, its unit result is not known.
   - **Merged into `main` as experimental (2026-12-16, the owner's choice)**: flasher card
     `motion2` (status experimental, `excludes: ["motion"]`), tutorial EN+FR, several add-ons in
     one build in the flasher (`patchesFor`), the docs ask users to open an issue on a bug.
     Released in v1.8 (2026-12-21), still experimental. Next: the owner's unit test of build 45 or of the full build
     `poly-chain-cond-kitlink-kitlock` + `efx-fxcc` + `motion2`; an animated scene for the card;
     then replace motion v1 (drop the `motion-*` builds, rebuild the merged payloads), a light
     for the locked steps.
   efx and fxcc (v1.6): check CC 104 by ear and a hidden-type kit after a stock reflash.
   Rebase method used for v1.6 (33 commits, 5 files in conflict): merge `main` into the old tip
   in a scratch worktree, resolve by hand, then rebase with `-X theirs` and replace the tree by
   the resolved one (`git read-tree -u --reset <tree>`) in one commit; nothing of `main` is lost.
2. **Pattern memory (kitlink)**: merged and released in v1.5 (2026-12-11) without the
   requester's answer, at the owner's decision; build 40 passed on the owner's unit (tests 1-3, 9,
   10, 13-19, the lock). Issue #5 answered and closed. Apply any later request from Guntheriscariot
   on `main`.
3. **cond**: per-check results on the unit were never written down; the six other combinations
   are emulation only.

## 4. Rebuilding the environment from nothing

```sh
git clone https://github.com/yo1frenchtoast/tr8-re && cd tr8-re
python3 -m venv ~/venv-tr8 && ~/venv-tr8/bin/pip install -r requirements-dev.txt   # unicorn
# clang, ld.lld, llvm-objdump (LLVM), node (site tests), gh (GitHub CLI)
mkdir -p firmware && unzip tr8_sys_v161.zip -d firmware      # from Roland
python3 -I tools/tr8patch.py firmware/tr8_sys_v161/TR8_UPD.BIN --check
PYTHON=~/venv-tr8/bin/python3 tests/run_all.sh firmware/tr8_sys_v161/TR8_UPD.BIN
```

- The system Python on the owner's machine has no `unicorn`: always pass `PYTHON=<venv>` to
  `run_all.sh`. The patcher itself needs only Python 3.
- `tests/run_all.sh` takes about 3 minutes with its parallel jobs (25 minutes with `-j 1`; section
  6.21). Do not start a second copy (both write `work/`), and do not
  rebuild payloads while it runs (it reads them: the result is then worthless).
- A file named `TR8_UPD.BIN` is not always stock. `--check` says so (SHA-256 of the application).
- Research setup (Ghidra headless, `analysis/appA.c`): DEVELOPING.md section 1.
- Site checks without a browser: `node tests/site_check.mjs <stock BIN> [built BINs...]`
  (byte-for-byte equality of the web flasher and the patcher) and `node tests/scene_check.mjs`
  (animated tutorials). For screenshots, use `playwright-core` with the installed Chromium; plain
  headless Chrome `--screenshot` gave a black image here.

## 5. Working rules given by the owner

Rules written in [CLAUDE.md](../CLAUDE.md) and DEVELOPING.md apply first. In addition, from the
owner's instructions during the work:

- **Language.** The owner writes in French. Answer them in French. Everything in the repository
  (code, documents, commit messages, issue replies) is in English, in simple technical English
  (short sentences, one meaning per word). Every user-visible string of the web flasher exists
  in English and French (also the messages of `site/tr8patch.js`, translated in `site/app.js`).
- **Credits.** Permanent rule (CLAUDE.md). Exception: the owner (`yo1frenchtoast`) is not
  credited for their own ideas (asked 2026-12-02).
- **Publishing needs the owner's go.** Do not post an issue or pull request reply, push to
  `main`, push a `beta/*` branch (it republishes the public beta) or tag a release without the
  owner's explicit agreement. Draft the reply, show it, then post.
- **Beta first.** A new feature goes on `beta/<name>` with `site/beta.json`, is published as a
  beta, tested on the unit (and by the requester when possible), and only then merged. At the
  merge, delete `site/beta.json` and the beta branch (DEVELOPING.md "Beta builds").
- **Unit tests are the owner's.** The owner has one TR-8 and flashes the builds themselves
  from `~/Téléchargements/tr8-tests/`. Give numbered files (`12_lock_kitlock_TR8_UPD.BIN`), say
  which one to flash first, and give a numbered checklist. Record the result in the feature's
  "Hardware test" section with the date and the build, and change a tag to `[unit]` only for
  what was tested.
- **Web flasher style.** Tutorials sit under the ticked mod cards (at selection time). Sober
  styling: plain outlines, no clipped or glowing decoration. Check a change with a screenshot,
  also on a narrow (mobile) width.
- **Do not change a beta under its tester.** While a requester tests a beta, do not push to it
  unless they asked for the change.
- **Show the tests as they run** (asked 2026-12-11). Run `tests/run_all.sh -v` (every check;
  `-vv` warnings, `-vvv` info, `-vvvv` debug) with its output in a log file. When a test run goes
  to the background, give the owner the command to follow it (`tail -f <log>`) at once. Say what
  the run covers before it starts, show the log at useful points, and at the end list the groups
  and each failure with its detail, not only a count. With parallel jobs, a job's lines come when
  it ends; `-j 1` shows each line as it comes.
- **Put back what a test changes on the unit.** Read a value before a test changes it, and do not
  read it while `midimon.py trace` holds the port (2026-12-11: a read failed there, and the
  delay type was set to 0 instead of 10 until fixed by hand).
- **Do not edit a script while it runs.** Bash reads a script as it runs: change
  `tests/run_all.sh` in a copy and put it in place after the run ends.

## 6. Journal: what worked, what failed, and why

Each feature document has its own "History" and "Hardware test" sections with the details. This
is the cross-cutting summary, with what each failure teaches.

### 6.1 Motion (2026-11-11)
- Failed twice on the unit: nothing was recorded. Cause: the capture hook was on
  `FUN_6001446A`, which only some screens use. The decompiler made it look like the only path.
  Fix: hook the control-event handler (`0x600138C8`) and run the firmware's own handler in the
  emulation test. Lesson: check the callers and dispatchers before you trust one path.
- A diagnostic build (`motion-diag`, `motion-probe`) that shows what the firmware sees found the
  wrong condition quickly. Lesson: when a unit test fails without a clue, flash a probe build
  that displays internal values.

### 6.2 Poly, combo (2026-11-12/13)
- Worked first time on the unit for the fixed lengths; the panel gesture, LEDs, per-pattern save
  followed. The RTOS pool move (+64 KB of code space, literal `0x600104A8`) was proved safe on
  the unit with `motion-poly`.
- Issue #2 (edits lost at a pattern change) was **not** a mod bug: the stock Pattern Lock
  (PTN SELECT + TEMPO, System `0x27`) blocks every pattern save. Lesson: before you blame a mod,
  check the stock settings on the unit; the owner's unit had the lock on.

### 6.3 Bar chain (2026-11-13/15, andrdobr666)
- The unit froze when the chain sent the firmware's observer notification from the press
  dispatch. Fix: repaint from the panel object instead. Any patch that loads a slot with
  `FUN_6000F3EC` must do it from a context where the observers can run (screen tick, or as the
  stock KIT screen does).
- VARI is 0/1/**2** (A+B): reducing it with `& 1` broke A+B on the unit. Now a review pitfall
  (DEVELOPING.md section 5).
- A reflash erased the bars: the updater rewrites every block of its range. Fix: every built
  file ends the update range below the patches' logs (`keep_log`, now block `0x3B9`).

### 6.4 Conditional trigs (2026-11-28/29, issue #4)
- Choices of the owner: with the chain, conditions are per bar; with poly, A:B counts the
  instrument's own loops. Reason: one counter per pattern loop would make some conditions never
  play on a chain.
- Flash log design (magic, sequence, checksum, ring with one erased block, read-back) became the
  storage contract (DEVELOPING.md section 7) and is reused by kitlink/kitlock.

### 6.5 Web flasher (2026-11-12 to 2026-12-02)
- GitHub Pages caches files for 10 minutes: `patches.json` is always revalidated; a hard refresh
  may still be needed after a deploy.
- Only `main` may deploy to the `github-pages` environment. So a push to `beta/*` only starts
  `pages.yml` on `main` (`.github/workflows/beta.yml`), and `tools/assemble_pages.py` builds every
  beta page from the remote branches. A beta page exists exactly while its branch exists.
- The corner ribbon (top right) links to the beta list and shows only when at least one beta
  exists. On a phone it shows a short label (the long one was cut). A direct `#betas` link did
  not scroll because the list loads later: the page scrolls after the list is drawn.
- A card's `status` in `tools/build_site.py` is `"tested"` (tag "Tested on a TR-8", ticked by
  default if it combines with the others, 6.19) or `"experimental"` (tag "Experimental", not ticked). A feature goes to `"tested"`
  when the owner validates it after the unit tests (kitlock: 2026-12-02, after v1.3).
- The first tutorial step numbers (clipped hexagons) rendered badly: replaced by plain ones at
  the owner's request.

### 6.6 Pattern memory, kitlink (2026-11-30, issue #5)
- First version linked pattern N to kit N; changed the same day to a stored kit number so several
  patterns share a kit (owner's request). Tests 1-8 passed.
- Guntheriscariot explained that they wanted the full state per pattern, as on a Korg Electribe:
  added the control snapshot, the recall through the firmware's control path, the catch, and the
  flash log at `0x3BA000`. Tests 9-15 passed, no glitch heard while playing.
- They then asked to choose at each change whether the state comes back. "KIT + pattern number"
  was not possible (KIT + pad already selects a kit), so: a double press on the pattern pad
  (within 0.3 s) is a stock change, and pads of patterns with memory are green in PTN SELECT.
  Cost: when stopped, the recall comes 0.3 s after the press. Tests 17-20 passed.
- Emulation pitfall: new tests appended in the middle of `emu_kitlink.py` changed the state that
  the later storage checks expected. Put new scenarios at the end, with a fresh setup.

### 6.7 Lock and recall, kitlock (2026-12-02)
- The owner wanted to freeze a state and come back to it after a drop. Choices: state = 48
  controls + kit; locking freezes the pattern's memory; CLEAR + KIT locks, TAP + KIT recalls;
  the recall uses the catch.
- The owner first rejected doing it inside kitlink: the work had to be a separate mod, because
  kitlink was under test by its requester. Decision: a shared **core** (`core.c`, `store.c`)
  with one file per feature (`link.c`, `lock.c`) and three builds (link, lock, both). "The first
  feature merged brings the core to `main`." On 2026-12-02 kitlock was merged first, without
  `link.c`.
- Mistake made and corrected: the stacked branch `beta/kitlock` contained all kitlink commits,
  and the agent first said kitlock could not go to `main` without kitlink. The owner pointed out
  that the core design exists to avoid that. The merge was done by taking only the core, lock and
  shared files from the stacked branch onto a branch from `main` (the lock payloads rebuilt there
  are byte-identical to the tested ones).
- On 2026-12-02, after kitlock was on `main`, `beta/kitlink` was rebuilt on top of `main` at the
  owner's request, so that its beta page offers the lock too (it showed only the pattern memory,
  in v1.2, because a beta page is the site of its own branch). The owner asked to keep the
  history: the kitlink commits were replayed on `main` with `git cherry-pick -X theirs`, then one
  commit sets the tree to the tested state. The replayed commits are history only and may not
  build; the tip is the tested state. The stacked branch `archive/kitlock-on-kitlink` that held
  the original commits was then deleted at the owner's request.
- Code size: the split into files grew the code by about 300 bytes. Fix: link-time optimization
  (`-flto`). LTO then removed `kitlink_kit_c` and `kitlink_ctl_c`, which only naked inline-asm
  stubs call: keep them with `-u`. The "both" payload was still 36 bytes too big: the region now
  starts at `0x6028F750` (cond's region ends there; cond's own payloads did not move).
- Design bug found while writing tests: a kit edited on a locked pattern and carried to another
  pattern would have been saved into the locked kit at the next change. Fix: `kit_locked()` and
  `save_kit(kit, force)`. The test was checked to fail without the fix (6 checks).
- Second bug: the lock-only build honoured links left by a pattern memory build. Fix: at boot,
  without `KL_LINK`, keep only the links of locked patterns. Tested.
- TAP is the tap tempo: one TAP press arms it, the third changes the tempo. TAP + KIT writes 0 to
  the tap state (`0x60149F28`), so repeated recalls never change the tempo (unit test 23).
- Flash record: the lock is bit 8 of the key word. An older pattern memory build rejects such a
  record and falls back to the older one (documented in the "what is lost" table).

### 6.8 Tooling incidents (avoid them)
- `pkill -f <pattern>` killed its own shell, because the pattern was in its own command line.
  Use `pgrep` and check the PIDs, or stop background tasks by their ID.
- `site_check.mjs` failed with "unknown patch patched-kitlink-kitlock" because of files
  `work/TR8_UPD_patched_*.BIN` left by ad-hoc tests: `run_all.sh` passed `work/TR8_UPD_*` globs
  to it. Since the parallel jobs (2026-12-16) it passes the list declared with `site_ref`, so stray
  files no longer matter.
- Rebuilding payloads while `run_all.sh` ran gave a meaningless result: stop it and rerun.
- `gh issue view` refuses `--comments` together with `--json`: use `--json comments`.
- The `pkill -f` mistake happened twice (2026-12-02 again: it killed the agent's own waiting
  shell, exit 144). Do not use `pkill -f` with a pattern that is in your own command line.
- A beta page is the site of its own branch, not of `main`: after a release on `main`, a beta
  branch based on an older `main` still shows the older flasher (the owner saw the lock
  "replaced" on the kitlink beta page). Rebase the beta branches after each release.
- `tests/kitemu.py` loads `patches/kitlink/payload_lock.json` when no `--payload` is given (on
  `main` there is no pattern memory payload). A test of another payload must pass `--payload`:
  `emu_kitlink.py` without it failed on 2026-12-02 (`KeyError: 'kitlink_pad'`), and `run_all.sh`
  stopped there.
- A rebase commit kept conflict markers in `tools/tr8patch.py` (2026-12-06, `beta/efx`): the
  conflict list was cut by `head`. After a rebase, run
  `git grep -n -e '^<<<<<<< ' -e '^>>>>>>> '` before `git rebase --continue`.

### 6.9 Effects research, issue #8 (2026-12-03)
- The delay type callback `FUN_600216E2` bounds the type at 16, not 7: that led to the two
  jump tables and the 12 distinct DSP programs. Reading the bound of a callback is a cheap way to
  find hidden values.
- The callback is reached through a word of the parameter-change table, not by a `bl`. The patcher
  had no way to change a pointer to a payload symbol: `"ptr:symbol"` was added to `apply()` in
  `tools/tr8patch.py` (the web flasher's `site/tr8patch.js` does not know it yet; add it there
  before a site build uses it).
- `tools/credits.py` cannot take a credit before the feature has a flasher card
  (`check_credits.py`); the probe documents the credit in EFX.md only.

### 6.10 MIDI monitor (2026-12-04)
- The owner asked whether the agent could talk to the TR-8 directly. The firmware has a SysEx path
  that the MIDI chart does not list (FINDINGS section 10): the stock Identity Request answered on
  the unit before any patch, which proved the path. The monitor hooks the first call of that
  dispatcher and answers read requests; everything else passes on.
- The agent's first capture of the MIDI OUT timestamped each message when the *next* status byte
  arrived (`amidi -d` ends a line only then). It made a cable-plug glitch (`FC`) look like a Stop
  sent before a note. Use `amidi -d -T realtime` for timing, or read raw bytes.
- The first build put the code in the developer-dump cave; it did not fit next to `motion`.
  The monitor got its own 4 KB above the 64 KB (pool start `0x60291988`), so it combines with
  every build; that pool move is now [unit].
- `tools/midimon.py` blocked once after ~2700 reads (a lost reply). It now waits in short slices
  with a deadline and repeats a request three times; reads are harmless to repeat.
- Its first use found the motion bug (6.11) and corrected the sequencer facts of FINDINGS
  section 7.

### 6.11 Motion had 8 positions, not 16 (2026-12-04)
- Found with the MIDI monitor (6.10), which reads the unit's RAM over MIDI: on a
  16-step pattern the sequencer counter goes 0..15, one count per step, in all four SCALE
  settings. FINDINGS, the header and `motion.c` said "half steps" [unit]. The tag came from the
  motion patch "working" on the unit: it worked with 8 positions per 16 steps, and nobody heard
  the difference. Lesson: a feature that works is not a measurement of the fact it relies on
  (now in DEVELOPING.md section 5).
- The monitor then read the motion table directly: slots 0-7 only before the fix, 0-15 after.
  Reading the patch's own RAM made the unit test exact, with no listening.
- Second defect seen once: a value in variation B with VARI on A, at the end of a pattern. The
  knob event (panel task) read the variation word; the fix takes the variation of the step that
  the sequencer task played (`m_last`). The cause of the transient value is [hyp].
- `motion/build.sh` moved from `-Os` to `-Oz`: with the fix, `motion-mode` overflowed the cave
  by 17 bytes. Every other payload was already `-Oz`.
- Before rebuilding, check that the compiler reproduces the committed payloads (it did, clang 23):
  then only the changed code moves.

### 6.12 The monitor over USB, and a tool to find variables (2026-12-05)
- The owner connected the TR-8's USB port too and asked for a way to talk to the firmware. The
  USB port shows two MIDI ports; both reach the dispatcher, and port 2 does not echo (FINDINGS
  section 10). `lsusb -v`: four vendor-class interfaces (control only, audio out, audio in,
  MIDI); no debug interface.
- The tool spent most of its time starting `amidi` for each request (170 reads/s). On alsa-lib
  with up to 8 reads in flight it reads 25 KB/s; more than 4 in flight is not faster.
- The first `watch` printed hundreds of changes with the unit at rest: two rings of USB-MIDI
  packets in TCM fill slowly, so 10 s of learning does not see all their bytes. They are now
  hidden by name (`KNOWN_NOISE`), and a change is printed only when it stays for two passes.
  After that, 30 s at rest printed 3 bytes.
- The knobs do not need the owner: most have a CC (FINDINGS section 8), and a CC sent on USB
  port 2 reaches the sound engine. CC 91 at 0, 127, 64, 20, 100, ... and a snapshot after each
  gave one word that follows it: the reverb level in parameter area 1, where the formula of
  FINDINGS section 6 puts it. So any parameter with a CC can be read by its id, without a scan.
  A first scan with 3 values let ~200 bytes through (stacks, counters); repeating values and
  keeping only the bytes that give the same value for the same CC left one.
- A run of changed bytes was grouped across two ranges (`tcm` then `iram`, so a negative
  distance) and printed a negative length; `tests/check_midimon_tool.py` has the case.

### 6.13 Checking FINDINGS on the unit with MIDI (2026-12-05)
- The owner put the effects aside and asked to use the monitor to check FINDINGS and open new
  research. `tools/unitcheck.py` sends MIDI over USB and reads the RAM: 64 results passed. New
  `[unit]` facts: the CC -> id map of the receive switch (46 CCs, all in area 1), shuffle,
  scatter down to the scatter object, the kit select by Program Change (4 steps), the external
  clock (step and tick per clock; +0x28 is still 0x32), the echo is a soft thru on every channel.
- New research from the code, then checked: eight MIDI notes that the chart does not list (12-24)
  force the AC, RV, EC, SC rows to every step or none while held; the unit confirmed notes 12
  and 19 on the accent mask (the others go to the sound engine only: the owner can listen).
  The ids between the knob ids of each instrument are the mute (0..1) and an unknown 0..127.
- The first `pc` check expected a pattern change: FINDINGS had said "kit" for a long time, the
  check was wrong. Read the section before writing the check.
- Start and clock on USB port 2 do nothing; CCs on port 2 work. The transport check sends the
  clock on USB port 1 (`--clock-port`).
- The tool hung twice: `Link.drain` waited for a quiet port, and USB port 1 and DIN get the
  TR-8's clock all the time. Fixed with a time limit and a test.
- After a reboot of the PC the ALSA card numbers changed (TR-8 = card 0) and `/dev/snd` belonged
  to the login screen session until the owner gave the agent access (`setfacl`, in a real
  terminal: `sudo` cannot ask for a password through the agent).

### 6.14 Monitor version 2: fast read and trace (2026-12-05)
- The owner asked to improve the monitor itself (not a separate tool) now that USB is fast.
  Version 2 adds a fast read (03: 7 bytes in 8, 203 bytes a request, 82 packets, under the
  0x56 assert), the trace address (04) and mask (05), and three hooks that write a ring of 192
  records in the payload's own data: the sound-engine thunk at `0x6004BCBE` (a new kind of
  patch site, `movw12:`/`movt12:` in `tools/tr8patch.py`), `FUN_6000F920` at `0x6000F930`, and
  Roland's printf at `0x60049F8E`. The region grew to 8 KB (pool start `0x60292988`); the
  data is in the image, so the boot loads an empty trace.
- `tests/emu_midimon.py` failed with "invalid instruction" on `mrs primask`: unicorn ran an
  A-profile CPU. It now runs on `UC_MODE_MCLASS` with the Cortex-M3 model (from
  `unicorn.arm_const`).
- The naked hooks were dropped by `--gc-sections` (nothing calls them in the payload): the
  build keeps them with `-u`.
- `tools/midimon.py` asks the version and uses the fast read with version 2; `trace KINDS`
  prints the records and puts the mask back to `txt` on exit.
- **Build 20 did not boot** (all dark; recovered with step [1] and the stock update). Builds
  with part of the sites, flashed one by one (21 no hook, 22 `txt`, 23 `prm`, 24 `dsp`), found
  the `prm` hook in four flashes: it handed on r0 only, but `FUN_6000F694` is the range check
  `(ctx, id, value)` and reads r1 and r2. The emulation test had a stub that checked r0 only.
  Fixed; the test now checks r0-r2 and sp at the callee (it fails on the old code); the pitfall
  is in DEVELOPING.md section 5 and CLAUDE.md. Build 26 (all hooks, fixed) boots and works.
  Lesson: when a hook replaces a `bl`, read the callee; and on a new hook set, keep a build
  without hooks ready to tell the region from the hooks.
- On the unit: the fast read gives 79 KB/s (3.2 times the 02 read); the debug text prints four
  lines at boot; notes 12, 14, 19 reach the sound engine; the ACCENT knob reading moves.
- `timeout` stopped `trace` with SIGTERM and left the mask set; the tool now handles SIGTERM.
- First research with the trace (build 26): the four boot lines are the USB host DMA driver
  waiting for its registers; Roland's printf writes to the ITM (lost without a probe); a
  pattern played from MIDI clock gives 677 engine writes in 3 s, none lost: the step position,
  a step pulse, a beat pulse, play/stop, and one parameter per instrument at each half step.
- Kind `eng` (builds 27-30): the eight thunks into the fast code that the sound engine's driver
  calls most, with the same `movw12`/`movt12` sites. Build 27 (no filter) overflowed: the firmware
  calls `0x01006F71` 5500 times a second at rest with the same values. Build 28 added a filter
  (record only a changed r3 per key); build 29 recorded r1 and the routine but two keys of that
  loop shared a slot and threw each other out (1000 records a second); build 30 looks in 4 slots
  (a test reproduces the loop and fails with one slot). With build 30, a script moved each knob
  CC by 2 steps and back, one at a time, and read the trace after each: the map in FINDINGS.
  The knob values were saved first; the CC resolution is 2 (0-255 in steps of 2), so ten odd
  values came back 1 lower (BD attack 250, LT tune 172, HT tune 58, CC tune 156, CC decay 0,
  CC 89 98, CC 90 172, CC 17 106, CC 13 2, ACCENT 168).
- Why LT and the others made no call: the sound driver's `{id, set, get}` table (`0x6007ED88`)
  has no set function for them, and `appB` has a table of the same format with exactly those.
  The parameter write posts `{4, area, 0, flag, id, value}` to a ring that a task sends out on
  the `0x40003000` block; seen on the unit with an LT tune change (ring at `0x6027B540`). The
  model switches of BD, SD and HC read `0x6009106C + 4 x instrument` (the unit: 1 1 1 2 2 1 1 0
  1 1 1). Correction: `0x010081DB` takes (engine, 0); the `0x40101000` in the trace was a
  leftover r2 (the DSP memory that the code before wrote), not an argument.

### 6.15 fxcc on the unit, and the USB capture (2026-12-06)

- Build 37 (`efx-fxcc`) runs. MIDI notes play; CC 56/57 (RS decay, level) still change the sound
  through the hook [unit].
- The agent tried to check the effect CCs with the USB capture. It failed: the captured mix has no
  reverb or delay tail, even at level 127 with the sends on. Use the ear or the monitor (build 38,
  trace `prm`) for the effect CCs.
- The PipeWire `pro-audio` profile gave 14 silent channels. `arecord -D hw:4,0 -c 14` with the
  card profile off works (mix on 1-2, BD on 3) but drops the first seconds.
- Build 38 with `midimon.py trace prm` checked every CC of the table [unit] (docs/FXCC.md). The
  trace record is taken before the range check: to see a refusal, send a valid value next and
  see that nothing is written.

- `tools/fxmeasure.py` (docs/FXCC.md, "Measuring the effects") turns the scratch measurement
  scripts into a tool, with `tests/check_fxmeasure.py` in `run_all.sh` (needs numpy, now in
  `requirements-dev.txt`). Its first unit run stopped when the TR-8's USB audio went silent (all
  channels zero, MIDI still fine): power cycle the unit and run it again.
- The owner asked for a form to describe the effects found: a private claude.ai page, "TR-8
  effect sheets" (https://claude.ai/artifact/XEoN8YPtQuizF2Km3kPd9T), one sheet per type with the
  known facts and fields (name, sound, each knob, usefulness, similar to, notes), answers kept per
  person. The owner decides whether to share it (for example with the issue #8 tester).

### 6.16 Effects measured from the USB capture (2026-12-06)

- The owner asked to go on exploring the firmware with the unit. The agent drove the TR-8 alone:
  MIDI notes and CCs on USB port 1, `pw-record` from the TR-8's stereo node, numpy analysis.
- The capture has the effects; they were missing at first because MIDI notes get the reverb or
  delay only while note 14 or 16 is held (effect step rows). The reverb also needs GATE >= 120 and,
  after a GATE change, a reverb type change (FINDINGS section 6).
- `pw-record` sometimes starts too late and misses the hit: check that the direct peak is there.
- Gate and sequencer (same day): `seq.py`-style driving works by writing Start, clock (24 per
  beat) and Stop to `/dev/snd/midiC4D0`. During play the reverb and its gate behave; with the
  sequencer stopped the reverb for MIDI notes comes and goes with a state not identified.
- `pw-record` sometimes writes a file of zeros (not a TR-8 fault): retry when no hit is found.
  To measure during play, set the pattern's instruments to level 0 by CC (find them from the
  `dsp` trace, `0x600618AC` + `0x30` x i) and play an instrument the pattern does not use.
- Full measurement (74 takes): reverb and delay types measured during play (FINDINGS section 6,
  EFX.md on `beta/efx`). Pitfalls met: the owner's faders came back between runs (check silence
  before each hit, set the levels again before each take, put the owner's values back at the end);
  TIME 127 keeps the reverb's tail (flush with TIME 0 before each take). The scripts were in the
  scratchpad; making them a tool (`tools/fxmeasure.py`) is still to do.
- A waiter `while pgrep -f "<name>"` finds itself when the name is in its own command line: use
  `pgrep -f` on a pattern the waiter does not contain, or wait on the PID.

### 6.17 Pads of your choice for the hidden delay types (2026-12-06, `beta/efx-pick`)

- The owner asked whether the effect sheets could lead to a custom firmware, and chose the
  flasher option on a new branch. A table in the payload is the simplest form: the code does not
  change with the choice, and the patcher and the flasher write the same 8 bytes after the
  payload, with the same checks. `tests/site_check.mjs` takes `ref.BIN:patch=table=v1,...`.
- The `-midimon` builds are made from the spec of their base: they need `tables` too, or
  `--efx-pick` is ignored there without a word (caught by hand, then fixed).
- A headless Firefox screenshot needs `--no-remote --profile <empty dir>` when Firefox is
  already open, and the page's `load` event comes before `patches.json` is read: a hidden iframe
  on a slow local URL holds the event until the page is drawn.
- Unit check of build 39 (2026-12-11) without the owner at the panel, except three pad
  presses: the trace shows the pad value (8..15), not the type, because the table acts in the
  callback; the type is seen with `fxmeasure.py delay`, since CC 103 goes through the same
  callback. fxmeasure needs numpy: a venv with numpy (system Python has none).
- Hidden types with the knobs (2026-12-11, EFX.md "Measured with the knobs"): 47 of 50 takes;
  type 16 = resonant high-pass (TIME = cutoff, FEEDBACK = resonance) is solid; the others are
  [hyp]. Notes need a 20 ms gate (FINDINGS section 10); `fxmeasure.py` now sends one.
- USB audio to the TR-8 (2026-12-11): a burst played to its USB output made the capture go
  silent until a power cycle (FXCC.md). Test signals must come from the TR-8's own sounds.

### 6.18 Releases v1.5 and v1.6 (2026-12-11)

- The owner closed issues #5 and #8 without the testers' answers: each feature merged after a
  unit test of its release candidate (build 40 kitlink, build 41 efx-fxcc), one release each.
- The kitlink rebase with `-X theirs` dropped a `main` sentence in FINDINGS (seen with
  `git merge-tree`). For efx (33 commits) the tree came from a real three-way merge instead
  (section 3, step 1). The merge put efx CHANGELOG lines inside the v1.5 entry: read the
  CHANGELOG diff against `main` after such a merge.
- A script that resolves conflict markers must anchor them at line start: HANDOVER quotes
  `<<<<<<< ` in its text.
- Unused branches deleted on GitHub at the owner's request: `docs/midimon-usb`,
  `research/midimon-trace`, `research/unitcheck`, `tools/midimon-snap` (all in `main`).

### 6.19 The flasher's build button stayed off after v1.6 (2026-12-12)

- **Failure:** h7g8yf7n6t-alt reported on issue #8 that the web flasher built nothing. The page
  ticked every mod with the status `tested`. v1.6 set `efx` and `fxcc` to `tested`, and they
  combine with no other mod, so no patch matched the first choice: the button stayed off, without
  a reason, for every visitor who did not untick mods.
- **Why no test saw it:** `site_check.mjs` tests the builds, not the page. The efx page was only
  seen with efx ticked by hand.
- **Fix:** `defaultMods()` in `site/app.js` keeps only mods that build together, and a line under
  the button gives the reason when it is off. `tests/site_default.mjs` (in `run_all.sh`) checks
  both. Checked in headless Chromium with Roland's zip: first choice and `efx` + `fxcc` build.
- The first message gave two lists of mods, and the owner could not see which one was the cause.
  Now `culprits()` names the mod with few partners, its card gets a red frame with the mods it
  conflicts with, and two buttons (on the card and under the build button) repair the choice. The
  card also says what the mod combines with before it is ticked. All of it is computed from `patches.json`.
- **Rule:** when a mod is added or its status changes, open the page as a new visitor and build
  without a change to the ticked mods.
- `beta/step-lock` changes `pickPatch` into `pickPatches` (add-ons combine with every build): when
  it takes this fix, `patchFor` must use the add-on rule too.

### Contributions to tr8-samples (2026-12-14, issue #7)
- **Rule (owner):** this repository gets documentation only for this work. Code, tests and data go
  to the fork `github.com/yo1frenchtoast/tr8-samples`. It is andrdobr666's project: what to merge
  and what to test on a TR-8 are their decisions. The fork is public: nothing from Roland.
- **Goal (owner):** help andrdobr666 import their own samples, with a tool that is as stable and as
  easy to use as possible, and do not get in the way of their work.
- **Branches of the fork.** `test-data` is stacked on `saved-tone-guard`; the others are
  independent. All of them merge together without conflict:

  | Branch | Content | State |
  |---|---|---|
  | `saved-tone-guard` | Range checks on saved tone numbers, `rescue` build, HC at kit load | Pull request 1, open |
  | `resample-filter` | Band-limited resampling of WAV files | Pull request 2, open |
  | `clear-input-errors` | Float WAV files read correctly, clear messages for bad files and folders | Pull request 3, open |
  | `test-data` (on `saved-tone-guard`) | Compact chip 1 layout, samples on top of other patches (`--on-top`), wave servers run in emulation, free test sounds, address map, reference sums | No pull request yet: propose it after number 1 is accepted, and ask andrdobr666 first |

- **Wait for their answer** before any new pull request: three are open, with no reply as of
  2026-12-14. Ideas to ask about then, not started: a small assembler in Python instead of
  `clang` (easier to install, above all on Windows), then a web page that builds the file. The
  list of checks for a unit is in `docs/VERIFIED.md` on `test-data`.
- **What it changes for an integration here.** Their tool can now work on a file that
  `tr8patch.py` made: the mods first, then the samples. It keeps the update range, so the mods'
  logs stay. The local branch `beta/samples` (a changed copy of their code) is then no longer the
  way to start: call their `build.patch_images()` instead. The web flasher port
  (`site/samples.js`) exists only on `beta/samples`, and it has the old layout.
- **Checked in emulation only.** 11 builds of `main` (`952e4d6`) with samples: the tests of this
  repository pass, except the checks of the exact pool start, which the samples move to
  `0x60340000`. Results: `data/README.md` in the fork. The add-on region with every mod, and
  motion v2, also passed from the working tree of `beta/step-lock`.
- **Limits.** Above the add-on region there is room for two samples each on BD, SD and HC. The
  image then ends near `0x6033C000`; the largest that ran on andrdobr666's unit ended at
  `0x6032C000`.
- **Lesson.** A test that compares the pool start with one exact value fails as soon as another
  tool moves it. The tests on `beta/step-lock` already accept a higher start in most places.

### 6.20 Release v1.7 (2026-12-16)

- h7g8yf7n6t-alt could not test `beta/efx-all` and agreed to the release (issue #8). The owner
  decided to release on build 46 (all mods, unit 2026-12-13), as for v1.5 and v1.6.
- `main` had moved (three docs commits on tr8-samples): a real merge with `--no-ff` in the
  `tr8-re-efx-all` worktree, one conflict in the CHANGELOG `Unreleased` section (both entries
  kept, efx first). The main checkout (motion v2, uncommitted) was not touched.
- Release edits as for v1.6: `RELEASE`, `site/patches.json` (rebuilt), README tag range, EFX
  status, CHANGELOG title, `site/beta.json` removed.

### 6.21 Parallel tests (2026-12-16, merged into `main` the same day)

- The owner's idea: run the tests in parallel and by section, also for a CI that runs only the
  tests a change concerns. `run_all.sh` now declares 82 jobs (`job NAME SECTIONS COMMAND`), runs
  them with `-j` (first default: every processor; now 3/4, see below), keeps the output order, and has `--only`,
  `--changed REF` and `--list` (DEVELOPING.md section 4, "Testing").
- Measured: the full suite with `-j 20` in 188 s, same 243 groups ALL PASS as the
  sequential run before it (which took more than 15 minutes). A failure (a fake `emu_chain.py`)
  is shown in its job, the other jobs go on, the run lists the failed jobs and exits 1.
- `periph` used the images of the `motion` and `motion-poly-chain` jobs: it builds its own copies
  now (a job must not read another job's files). The `site` job builds the reference images
  that the selected jobs did not build (files older than `work/.run_start`).
- Measured on the owner's PC (i5-14600KF: 6 P-cores with 2 threads, 8 E-cores, 20 threads, 31
  GB): full suite -j 1 1487 s, -j 4 390 s, -j 8 251 s, -j 14 195 s, -j 20 180 s, 243 groups ALL
  PASS each time. CPU time grows from 1478 s (-j 1) to 2747 s (-j 20): shared cores and a lower
  turbo. The longest jobs are the chain + cond builds (43 s alone, up to 94 s at -j 20); `site`
  waits for all and starts at 165 s of 180. Each job writes its start and end to
  `work/logs/<job>.time`. Next: start the longest jobs first.
- **Failure: desktop freezes** at the start of the -j 20 runs (owner, 2026-12-16). Not memory
  (tests at most 2 GB, 21 GB left), not the disk (0.2 s of full stall): CPU saturation, 28 s of
  CPU pressure stall per `--only cond` run. Fix: the script puts itself in `SCHED_IDLE` and
  `ionice` idle (the jobs inherit it), and the default `-j` is 3/4 of the processors. A
  normal-priority 1 ms-slice load (its work in 30 s; worst gap between slices): alone 919 M, 2 ms;
  -j 20 normal 270 M, 12 ms; -j 20 idle 288 M, 5 ms; -j 14 idle 473 M, 2 ms; -j 8 idle 535 M,
  2 ms. The priority fixes the gaps; the lost work is the shared cores and turbo, which only
  fewer jobs give back. The freeze itself is not measured: the owner must say if it is gone.
- CI limit: GitHub cannot have the Roland file, so a hosted CI can only run what does not need it
  (credits, tools); the emulations need a self-hosted runner with the file, or stay local.

### 6.22 Motion v2 merged, add-ons together (2026-12-16)

- The owner chose to merge motion v2 as experimental before its last unit check, with a request
  for bug reports in the docs, the card and the tutorial.
- The flasher built one add-on at most (a group check in `site/tr8patch.js`). It now picks the
  fewest add-ons that give the ticked features and refuses a patch's `excludes`.
- **Failure found on the way:** `tr8patch.py --patch efx --patch fxcc` wrote fxcc over efx
  without an error (both at the start of the add-on region). The group check had hidden it in the
  flasher. `apply_all` and the JS `build` now refuse overlapping payloads (DEVELOPING.md,
  pitfalls; `tests/check_addon.py`, `tests/site_check.mjs`).
- Also fixed: the tutorials of kitlink, efx and fxcc still said "Beta" after their release.

### 6.23 Solo, issue #9 (2026-12-21, `beta/solo`, released in v1.8)

- The stock mute ends in one function, `FUN_6000DF2A(ctx, mask)` (gain 0.0/1.0 per instrument),
  reached only by two `b.w` tail calls: one hook site pair gives the solo without writing the
  stock mute state, so "solo on top of the mutes" costs nothing (FINDINGS "Mute gain mask").
- The press and release sites before the screen (`0x60013842`, `0x600137D2`) are chain's and
  cond's, and the free tick call is motion2's: an add-on cannot use them. The INST PLAY and INST
  REC screens' own vtable words (press, release, leave) were free, as the TR-REC ones were for
  motion2. The screen table entry's word 0 points to the factory pointer; the vtable is the
  factory's literal (FINDINGS "INST PLAY and INST REC screens").
- Two traps: the instrument bits of the mute mask are in panel order (no RS/HC swap, unlike the
  player masks); the stock MUTE mode indexes the instrument buttons with `id - 0x21`, the pad
  table, so the HC button (0x26) indexes RS [code]. Solo copies the stock; unit check 4 in
  SOLO.md says which is right.
- My mistake, caught by the patcher: `0x602A0988 - 0x200` written as `0x6029F988` in the linker
  script; the patcher refused the region ("outside the free regions"). Motion2's payload did not
  change when its region end moved (`cmp` of `payload.json`).
- The flasher already built several add-ons (6.22): nothing to change there beyond the card.
- MOTION2.md gave old sizes (2337/30563 bytes): fixed to the payload's 2754/31185.
- The test venv was missing on the machine: `~/venv-tr8` rebuilt from `requirements-dev.txt`.
- Build 47 passed on the unit. The owner then asked for the MUTE mode's look: pads white
  (`0x15`, the muted colour), green when soloed, and only the soloed instrument buttons lit. The
  row button LEDs come from `FUN_60015EFA` (one call, `0x60016C70`): a new hook. The payload then
  overflowed its 512 bytes, and the 512 below are fxfocus's on `beta/fxfocus`: one press, release
  and leave handler for both screens (the stock one picked by the screen object's vtable word),
  the stock pad-16 colour instead of a Setup read, `noinline` on shared helpers: 504 bytes.
- CLEAR + step 16 for the mutes (owner, after build 48) did not fit in 512 bytes: solo moved to
  1 KB below fxfocus (`0x6029FF88`), taken from motion v2's unused end. **At the merge with
  `beta/fxfocus`**: keep both `SOLO_IMAGE` and `FXFOCUS_IMAGE`, `MOTION2_IMAGE` ends at
  `SOLO_IMAGE[0]`; the last 512 bytes are free.
- The owner's copy was on `beta/fxfocus` (another session): this work was done in the worktree
  `../tr8-re-solo` on `beta/solo`, so as not to touch it.

### 6.24 Per-track live effects, issue #10: feasibility (2026-12-21, `research/fxfocus`)

- The owner first thought the step lock (motion v2) already did it. It does not: it locks the 49
  panel controls, and the effect knobs are global. Which instruments feed an effect is the kit's
  per-instrument send, on which steps the RV/EC row (one for all).
- Found: the 22 sends have engine set functions in the sound-driver table (FINDINGS "Sends per
  instrument"), so a patch can switch a send in the engine without a kit write. The rows can be
  forced as MIDI notes 14/16 do, but `FUN_6000E152` sends them again at every pattern wrap.
- The blocker before code: every release or tick hook site is taken (chain, cond, motion2, solo).
  Either the patcher chains two add-ons on one site, or a new periodic call must be found.
- Report: FEASIBILITY.md section E. Reply posted on the issue (2026-12-21) with two questions; the owner then decided the first (the focus follows the knob turned, each effect turned during the hold joins it), posted as a follow-up with the report link. Left: several buttons = several tracks.
- Development (same day, `beta/fxfocus`): the requester wants the other tracks to keep their
  effect steps, so the sends change at each step (row forced to every step, sends = 1 for the
  held tracks, the kit's send on the pattern's row steps, else 0). Free sites found: the
  sequencer's clock tick call `0x600090D0` (sequencer task only: it owns the focus state and sees
  the release), the step number call `0x60026374` (before the hits; r7 = the step, read by a naked
  stub), the run flag call `0x600268C4` (restore at a stop) and the tail call `0x600138D8` (the
  knob, panel). No wrapper on the 22 send set functions: a kit change during a focus is corrected
  at the next step.
- My mistake, caught by the test: the step argument is 0-based (bit i of the row = step i + 1);
  the first test passed step numbers counted from 1.
- Space: motion v2's region ended at the top of the add-on region but its payload ends at
  `0x60298F1D`; FX focus takes 1 KB before solo's 512 bytes and motion v2's region shrinks.
- Build 50 (every mod but motion v1, with the monitor) passed on the owner's unit the same day, as
  a whole; no separate note on the tail after a release or on clicks (FXFOCUS.md).

### 6.25 Release v1.8 (2026-12-21)

- Solo (builds 47-49, unit) and motion v2, still experimental, which had waited on `main` since
  2026-12-16. Merge of `beta/solo` with `--no-ff` in the `tr8-re-efx-all` worktree; one conflict
  here (journal entries 6.23 and 6.24, both kept). `beta/solo` deleted.
- `beta/fxfocus` rebased on v1.8 the same day: both `SOLO_IMAGE` and `FXFOCUS_IMAGE` kept, the
  three payloads did not change, and `addon-fxfocus-full` now holds solo too. Trap: git merged
  fxfocus's CHANGELOG entry into the released v1.8 section without a conflict; it is back under
  "Unreleased". After a release, check there first when a beta is rebased.

### 6.26 Release v1.9 (2026-12-21)

- FX focus (build 50, unit). Merge of `beta/fxfocus` with `--no-ff` in the `tr8-re-efx-all`
  worktree, no conflict (rebased on v1.8 before). `site/beta.json` removed, branch deleted.
- The anchor of FEASIBILITY.md section E changed with its title: the link in the first
  follow-up on issue #10 opens the file, not the section.
- Release reply posted (<https://github.com/yo1frenchtoast/tr8-re/issues/10#issuecomment-7927164109>), issue #10 closed. The requester will test when they
  have a TR-8.

### 6.27 Space for new features (2026-12-21, `tools/addon-space`, merged into `main`)

- The owner asked where new features can go. Measured (FINDINGS section 12, "Space budget"): flash
  and SDRAM are not short; the limits are the bounds of our own regions, the 21 hook sites that
  several patches share, and the 149 builds that come from them.
- Done: `MOTION2_IMAGE` ends at `0x60299A88` and `ADDON_FREE` (25856 bytes) is the space for new
  add-ons, checked by `tests/check_addon.py`. The motion v2
  payload did not change, and the fullest build is the same file, byte for byte, as `main`'s (`cmp`).
  `run_all.sh`: 88 jobs, 0 failed. Not flashed again: build 51 (with the
  monitor) is the same file as build 50, which passed on the owner's unit.
- Proposed next, in this order (the owner has not decided): move `cond_tab` (44 KB) to the pool; drop
  motion v1 after motion v2 is validated; one dispatcher for the shared sites, so that poly,
  chain, cond and kitlink become add-ons; lower `KEEP_FROM` only when a log needs it.
- tr8-samples puts its tones above our regions and the pool start at `0x60340000`: growth upwards
  takes its room, so use the space inside the regions first.
- Lesson: the first dead-code search called 2673 of 3452 functions unused, then 780, with the
  sequencer among them. The causes were a parser that misread 32-bit instructions, and function
  starts that Ghidra had missed. Check such a list against functions known to run.
- Local branches already in `main` deleted: `beta/efx-all`, `beta/step-lock`, `research/fxfocus`,
  `research/midimon-trace`. Kept: `poly-euclid`, `beta/samples`.

### 6.28 Web flasher: "Keep" in a conflict (2026-12-21)

- Found by the owner: with every mod ticked, "Keep only: Motion v2" also removed the mods that
  combine with it. Cause: the button kept only the mods named as the problem. Now `keeping()` in
  `site/app.js` starts from those and adds back every ticked mod that still builds with them
  (`tests/site_pick.mjs`).
- The owner asked for separators by state: `sections()` groups the cards by `status`
  (`tested`, `experimental`, `untested` in `tools/build_site.py`); only sections with mods show.
- Then the cards became a compact list (the owner's choice, 2026-12-21): the page grew too long with
  11 mods. `LINES` in `tools/build_site.py` holds the family and the short sentence of each mod;
  the full text is behind "Details". The credits must stay outside the unfolded part (CLAUDE.md,
  "Permanent rule: credits").
- The texts of the hidden delay types compared with EFX.md "Measured with the knobs": type 9 had no
  knob text (added). Open: type 14, heard as an LFO filter but measured as a peak filter.

### 6.29 Search engines and shared links (2026-12-22)

- Found: the project was in none of three web searches, its exact name included; GitHub counted 4
  visitors from search engines in 14 days (11 from Reddit and Gearspace). The page had no
  text for its mods without JavaScript, no French address and no preview for shared links.
- Done: `tools/site_pages.mjs` writes the head, the static list, `site/fr/` and the sitemap
  (`run_all.sh`, "site pages"); the texts moved to `site/i18n.js`; `site/og.png` is the preview.
  A beta page keeps the stable page as its canonical address, so it is not listed twice.
- The English title broke after the hyphen of "TR-8" (seen by the owner, 2026-12-22). `TR-8` is now a
  `nowrap` element of its own, outside the `hero.title` text, which is plain text in both languages.
- Left to the owner: Google Search Console and Bing Webmaster Tools (submit
  `https://yo1frenchtoast.github.io/tr8-re/sitemap.xml`), the repository's social preview image
  (upload `site/og.png`), more GitHub topics, a short video, a message to the music press. Then one
  page per feature.

### 6.30 Copy B to A, issue #6 (2026-12-26, released in v1.10)

- The first reply on the issue said that "hold A, tap B" could not be used (stock A+B). The owner
  proposed to add LAST STEP: the stock A/B branch of `FUN_6001961E` does not test LAST STEP [code],
  and the chain only armed its gestures at the press of LAST STEP, so that order was free.
- The copy was first planned at the release of the tapped button. It runs at the release of LAST STEP
  instead: LAST STEP, hold A, tap B, then a pad is a way to set the last step, and the copy
  would have overwritten a side before the pad could cancel it.
- Lesson: "not possible" for a gesture means "not with these buttons alone"; look for a third button
  before you answer.
- Build 52 passed on the owner's unit the same day, as a whole. Merged with `--no-ff`; the branch was
  never pushed, so there was no public beta. `site/beta.json` removed, branch deleted.

### 6.31 Web flasher: "New" tag (2026-12-26)

- Asked by the owner. `NEWS` in `tools/build_site.py` holds the release that added a mod or its last
  function; the tag shows for three releases (`NEW_FOR`), so nobody has to remember to remove it. The
  bar chain is an old mod, so its tag names what is new (copy B to A).

### 6.32 FM engine, issue #7: feasibility (2026-12-26)

- The owner chose the study before the reply. No patch, nothing flashed. Results in FINDINGS
  section 10, "The audio interrupt", and FEASIBILITY section F.
- Found: the callers of the wave servers, marked "not found" since 2026-12-05. The first search
  looked for pointers to the routines; they are called by a direct `bl`. **Lesson:** before you write
  "no reference", decode the branches (`bl`, `b.w`) of the whole image, the fast code included.
- Not found: the CPU clock (set by the ROM). It decides the answer and needs a unit.
- Then the CPU probe (`patches/cpuprobe`, `tools/cpuprobe.py`, CPUPROBE.md): two pointers changed, no
  instruction. **Two traps found before the unit:** clang dropped the reads of a static table that
  nothing wrote (the timed voice was too fast: look at the section sizes), and it unrolled the idle
  loop, so its turns had different lengths (`-fno-unroll-loops`).

### 6.33 The DSP programs, issue #7 (2026-12-26)

- cold-inferno's comment, checked statically: 100 programs of 100 fit the instruction length rule
  (`tools/dspprogs.py`), 98-99% of the instructions have a documented class. Results in FINDINGS section
  10, "The DSP programs". Their unit results (hangs, 784 instructions, their engine) are not checked here.
- **Why we missed it:** since 2026-12-05 FINDINGS listed the area as "per-model tables, format not known",
  and EFX.md said that each delay type loads a DSP program from `0x6008FBE4`. The two were
  never put together, and the search was for one large image and for documents about the TR-8 or the
  ESC2 only. **Lesson:** search for work on the sister products (SYSTEM-1, SYSTEM-8, TB-3) before
  you write "not known", and never turn "not known" into "not possible" in a reply.
- Then all the programs were disassembled with enorrmann's tools (97% decoded; output not kept in git) and
  the interface of a tone was read: FINDINGS section 10, "The interface of a tone". It answers two old
  questions: the parameter numbers traced on 2026-12-05 are DSP addresses, and the notes reach `appB`
  from DSP to DSP. `tools/dspknobs.py` runs the stock BD knob functions; its values agree with that trace.
- FINDINGS said in section 4 that `0x4014xxxx`-`0x4017xxxx` were only `double` constants, and used them as DSP
  memory in section 10. Corrected. **Lesson:** when a new section contradicts an old one, fix both.
- Next at that point: a fixed two-operator FM voice in place of BD model 6 (journal 6.34).

### 6.34 An FM bass drum in the DSP emulator (2026-12-26)

- Made: `patches/fmbd/fmbd.s` (the voice), `tools/dsp/emu_tr8.py` (runs it beside the stock BD model 6),
  `tools/dsp/emu_tr8.patch` (two corrections for enorrmann's emulator, MIT). **Emulation only. Nothing was flashed.**
- The stock tone was the reference, and at first it stayed silent after a silence. Two causes. The TR-8
  code sets its condition flags without a transfer, as enorrmann found on the TB-03 (their `dsplift.md`,
  section 5.1). Instruction class `0x590` has two condition words, not one. With both corrected, the
  stock tone starts, decays with DECAY (60 / 86 / 523 ms to 10%) and follows TUNE (41.7 / 57.0 / 72.2 Hz).
- The FM voice gives 57 / 80 / 511 ms and 42.1 / 57.2 / 72.4 Hz, with a peak level at most 2 dB
  above the stock tone (trigger 22.1). A soft note (trigger 1) is about 5 dB lower than the stock tone.
- It uses no condition flag and no jump, one operation per instruction, and only operation forms that
  Roland's own TR-8 programs use. It passes enorrmann's SYSTEM-1 access rules.
- **Pitfall:** in `ph_wrap`, `ph_abs` and `ph_tri` the middle register is a part of the operation code. Write `r3`,
  as all of Roland's code does. The assembler accepts another register and encodes another operation without a message.
- A new hit resets the phase, so a hit during a loud tail makes a step in the signal. Not judged by ear.
- Not known: whether the unit runs it, the real level, and the core's free time.

### 6.35 The patch `fmbd` (2026-12-26, branch `beta/fm-bd`)

- The voice is written over the program of BD model 6, which is **BD tone 7** on the panel, with its length in
  the record `0x6008F5A4`. No ARM code, no hook, no free memory: [FMBD.md](FMBD.md).
- One change to the voice: both envelopes are limited to 1.25, because the DSP cells can hold another tone's
  values when the tone is loaded. 60 instructions, 360 bytes with the end words.
- The stock loader (`0x0100793A` -> image `0x6012C6B2`) sends a program with two DMA transfers, the 16-byte blocks and
  then the rest. A test that read only the first descriptor saw 88 words of 90. **Lesson:** follow the whole transfer.
- Passes in emulation, with the whole `run_all.sh`. Build 54 was flashed on 2026-12-27, but its voice never ran: see 6.36.

### 6.36 The FM voice moved to BD tone 3 (2026-12-27)

- Build 54 on the owner's unit: starts, sounds as before on BD tone 2, and the monitor reads our program in place [unit].
  **BD tone 7 cannot be selected**: it needs the 7X7 (FINDINGS section 10, "Tone numbers"). **Lesson:** I read the longer of two
  tables as the only one. Check that the owner can select a tone before a build that replaces it.
- The voice is now in the program of BD model 2 (BD tone 3). The knob functions of model 2 write other parameters with other
  scales (`tools/dspknobs.py`), so the voice converts them. In the emulator: 57 to 510 ms with DECAY, 42 to 72 Hz with TUNE, as before.
- **Pitfall:** the two immediates of a `mac_p1` can share bits. `#1, #-0.461` gave a coefficient of 1.19, without a message; DECAY then
  did nothing. The emulator test found it.
- Every instruction form was compared with Roland's 43 programs in `appA`. Build 54 had two forms (`max` of two registers alone) that they
  never use, although FMBD.md said the opposite. Now a store shares those instructions, and the limits are short immediates.
- The stock BD model 2 does not run well in the emulator (level and pitch jump with the trigger), so its level is not a reference.
- **The panel stores the selected tone in the kit at once** [unit]: kit 1 of the owner went from BD 1 to BD 3. I had said that a power-off loses the edit: wrong.
- **Build 55 runs on the owner's unit** [unit, 2026-12-27]: our own DSP program plays, and pitch and length are those of the emulator within 5 ms
  and 0.3 Hz (table in FMBD.md). So enorrmann's emulator is a good guide for the TR-8 too.
- **Defect:** a click when a hit cuts a loud tail (phase reset). Next: keep the phase, or fade the tail first; then checks 7 and 8.
- **Method:** record the TR-8's USB audio (`arecord`, 14 channels, 96 kHz), not the Focusrite: the computer's own sound came back there and looked like a noise of the
  unit. Only the tone selection needs the panel (DRUM SELECT INST, not INST PLAY).

### 6.37 Panel buttons by MIDI, and the FM click (2026-12-27)

- The owner asked for full control by MIDI, so that the tests need no hands. The stock has no MIDI message for a button or a tone. Monitor version 3
  adds request 06 (`midimon.py press | release | tap`): it calls the switch driver's callback `FUN_60001360`. Still no memory write ([MIDIMON.md](MIDIMON.md)). 51 bytes
  of the monitor's 8 KB are free.
- FM voice: envelopes smoothed, no phase reset on a loud tail, 3 dB more. **Pitfall:** the first try kept the last level in `r6`, which the next lines used again: the emulator's
  roll test (new in `emu_tr8.py`) still showed the click.
- Still by hand: flash, power, listening, LEDs, encoders, power-on combinations.
- **Build 56 on the owner's unit** [unit, 2026-12-27], no hand on the panel: buttons, knob sweeps, 50 tone changes while playing and ten minutes of play pass
  (tables in FMBD.md). The click at long DECAY is gone (57% to 0.8% of the peak); a 3% step stays with DECAY in the middle.
- **Pitfall:** my check of the held-button bitmap expected zeros, but the bits of ids `0x10` and `0x30` are always 1. Compare with the state before the test, not with zero.
- BD tone 1 is back in the owner's kit 1; the 16 stored kits are the same as before all the FM tests.
- Reply posted on issue #7 with the owner's agreement (<https://github.com/yo1frenchtoast/tr8-re/issues/7#issuecomment-8124861439>). It asks cold-inferno which
  instruction combinations hang the chip and where the figure of 784 instructions per sample comes from.
- The owner listened (2026-12-27): it works normally, no click [unit]. So the 3% step with DECAY in the middle needs no change.
- Beta announced on issue #7 (<https://github.com/yo1frenchtoast/tr8-re/issues/7#issuecomment-8125168629>): yesfuckingplease and wtkdwc are asked to test. Do not change the beta while they test it.
- Next: cold-inferno's answer, and reports from other units.
- **Public beta** at the owner's request (2026-12-27): card, tutorial, scene and credits; `fmbd` is built like an add-on. The document links of a beta page went to
  `main`, where a new document does not exist yet: they now go to the beta's branch.

### 6.38 FM snare drum (2026-12-27)

- Asked by the owner as the next voice after the bass drum, on its own branch so that `beta/fm-bd` stays as it is while it is tested.
- `tools/dspknobs.py` now runs the SD knobs too (`sd0`-`sd7`; the decay knob of `sd0` stops on an unmapped read). SD tone 2 was chosen: with tone 1 it is the only
  one without the 7X7, its code is used by no other tone, and it is the heaviest (346 instructions; ours has 95).
- **Pitfall:** `subxy a, b` is b - a. The shell envelope grew to its limit until the line became an `addxy`.
- **Pitfall:** the pitch and FM envelope must be smoothed like the level, or each hit in a roll makes a step (11% of the peak, 5.6% after).
- **Pitfall:** the DSP parameters `C0xx` are read-only for a program. A test must set them from outside, as the ARM does.
- The C version of the stock SD tone 2 (enorrmann's `dsplift`) does not decay in our test, so it gives no reference level. Compare with tone 1 on the unit.
- Their `dsplift --bq2` lifts and compiles all 100 programs of the TR-8, 39 without an undecoded instruction; the sound of the lifts was not checked. Lifted
  code comes from Roland's programs: never in git.
- **Before a push** (only with the owner's agreement): credits in `tools/credits.py`, README, CHANGELOG and a flasher card, as for `fmbd`; Emilie Gillet too.
- **Build 57 on the owner's unit** [unit, 2026-12-27]: runs; pitch, length and noise follow the emulator (tables in FMSD.md). Kits and knob values are as before.
- The owner likes the sound but found it much too loud: 12 dB lower in build 58, which also holds the USB timing patch of `beta/usb-midi`.
- Build 58 [unit]: 6 to 7 dB above tone 1, tone changes while playing and ten minutes of play pass. Open: the new level by ear.

### 6.39 Levels of the FM drums against the stock tones (2026-12-27)

- The owner finds the FM snare and the FM bass drum too loud and asks for the level of the stock tones.
- Measured on the unit, build 58, loudest 100 ms with K-weighting, knobs in the middle, velocity 100 [unit]: SD tone 1 -52.6 dB, FM snare -41.4; BD tones 1, 2, FM:
  -42.2, -39.6, -40.8. With DECAY at maximum the FM bass drum is 5 to 7 dB above both (-34.1 against -40.8 and -39.1).
- **Peaks mislead**: the snare is 6 dB above tone 1 by its peak, 11 dB by loudness.
- The FM snare does not follow the velocity above 60 to 100: its trigger level is limited from 15.6, notes give up to 36.5.
- Build 59 (monitor + `usbmidi`, no FM) gave the level of the replaced stock tones [unit]: SD tone 2 -41.9, BD tone 3 -41.6 dB. So with the knobs in the middle both FM
  drums already had the right level; the faults were the snare's velocity curve and the bass drum's level at both ends of DECAY. The emulator cannot give the stock levels: their output runs away with a strong trigger.
- Both corrected in build 60 and measured [unit] (tables in FMBD.md and FMSD.md): the bass drum is within 1.5 dB of the stock tone 3 in all cases, the snare within 2 dB of the stock tone 2 except DECAY 0 (-4.8), velocity 127 (-2.6) and LEVEL max (-5.7). The owner accepts the levels by ear (2026-12-27).
- `main` (v1.11, with the USB timing patch) is merged into the beta, and the snare is published on the same beta page as the bass drum.
  Announced on issue #7 on 2026-12-27 (<https://github.com/yo1frenchtoast/tr8-re/issues/7#issuecomment-8128264218>). Next: wait for the testers' reports.

### 6.40 Late sequencer over USB: the cause and a patch (2026-12-27)

- The owner's TR-8 played unevenly when USB was connected. The owner found [tr8-bridge](https://github.com/amplogik/tr8-bridge) by **amplogik** (GPL-3.0), which gives the
  cause: no program on the computer reads the USB MIDI. Reproduced on the unit (FINDINGS section 10): 480 ms +-1 with a reader, 358 to 684 ms without.
- Patch `usbmidi` ([USBMIDI.md](USBMIDI.md)) (made on `beta/usb-midi`): an add-on of 128 bytes. No code comes from tr8-bridge.
- **Pitfall for measurements:** the bug hides while the monitor or any MIDI program is open. Close every MIDI port before you measure the timing.
- **Works on the owner's unit** [unit, build 58, 2026-12-27]: 479 to 481 ms without a reader; tables in USBMIDI.md. Open: knobs by hand, a DAW's clock, the cable, DIN.
- On `main` since 2026-12-27 at the owner's request, without a public beta; **released in v1.11** the same day; amplogik credited everywhere.
- This branch has no monitor buttons (`beta/fm-bd` has them): test build 58 was made of `beta/fm-sd` and this patch.

### 6.41 FM drums on their own pads: feasibility (2026-12-27)

- The owner wants the FM drums without the loss of a stock tone. **Possible in emulation**: FM bass drum on BD pad 8, FM snare on SD pad 8, for units with and without the 7X7.
- Mock-up (scratch only, not in git): our programs in the place of those of BD tone 8 and SD tone 8, which no pad selects; in the `tbb` tables the byte of tone 8 = that of BD tone 3 / SD
  tone 2; a function of about 20 bytes at the four calls of `FUN_6001AB08` (FINDINGS section 10, "Tone numbers"). 18 table bytes change.
- Results [emulation]: only pad 8 of BD and SD opens; knobs and tone change write the same registers as the voices that run on the unit; tones 1 to 7 and their programs stay as stock.
- A kit that holds tone 8 on the stock firmware plays Roland's own tone 8, a complete tone [code]: no null pointer. No pad is lit then.
- Open: a unit test (selection, kit save, power cycle, stock reflash), a unit with the 7X7, and the move of the public beta (kits set to BD 3 / SD 2 get the stock sound back).

### 6.42 FM drums on BD and SD pad 8 (2026-12-27)

- Built as 6.41 describes. `fmbd` and `fmsd` are now add-ons with 64 bytes at `0x6029FE48` (`TONEPAD_IMAGE`) for `tone_last`. The two share it, so they need the patch `fmbd-fmsd` when
  both are chosen, as `efx-fxcc`; the flasher picks it by itself.
- New test `tests/emu_fmpad.py`. The loader test now counts whole 32-bit words: the stock BD tone 3 has 954 bytes and loses its last halfword in the stock loader too.
- Build 61 = `fmbd-fmsd-midimon` + `usbmidi`, on the owner's unit [unit]: only pads 1-3 and 8 (BD), 1-2 and 8 (SD) select a tone; FM levels as build 60; BD tone 3 and SD tone 2 are
  stock again; 48 tone changes while playing and five minutes of play with both FM drums and effects without a hang (tables in FMBD.md and FMSD.md).
- **Failure found by the owner on build 61:** tone 8 stays after a pattern change, not after a power cycle. Cause: `FUN_60051098` puts tones above the panel's limit back to tone 1
  after each kit load on a unit without the 7X7 (FINDINGS, "Tone numbers"). The stored kit was right. My unit test had only changed tones, never the kit. Corrected with `tone_keep`
  (`0x600510FA`), test in `emu_fmpad.py` that fails without it. **Lesson:** the same table can exist twice: search for its values, not only for its address.
- Build 62 = build 61 + this correction: the unit starts with the FM drums [unit, owner].
- **cold-inferno's reply on issue #7** (2026-12-27): one proven hang (a reciprocal step in the same instruction as a subtraction), another from the reciprocal seed of 0 (we use neither); 784
  is a count for the effects core, not a tested limit; drum voices stay at or below Roland's heaviest tone (169 for the kick; ours has 88); the sequencer sends its own strengths, so test
  a voice from a pattern, weak steps included.
- They were right: on build 62 the weakest BD step was 8 dB below the stock tone 3 [unit]. All other steps of BD and SD are within 1.7 dB. Corrected in `fmbd.s` (lower limit of the level), **build 63**: every BD step is within 1 dB of the stock tone 3 [unit]. Then 48 tone changes while playing and four minutes of play with both FM drums and effects, no hang, no silent hit [unit].
- **Pitfalls:** the words P[0x42 + i] of the stopped player are not the pattern's weak steps: read the stored words (area 4, `ACC_<inst>`). A note 12 or 19 did not change the accent of the steps in
  my test: use the ACCENT level (CC 71), and read the strength at P[0x4E] after each measurement, because the knob can move the value back. The stored copy of a pattern follows at the next STOP.
- 6.41 said that such a kit plays Roland's tone 8 after a stock reflash: true with the 7X7 only; without it, tone 1.
- Kit change and return with build 63: the FM drums stay [unit, owner].
- Open: lights and sound by the owner, a unit with the 7X7, stock reflash.
- Public beta updated with build 63's code and announced on issue #7 (<https://github.com/yo1frenchtoast/tr8-re/issues/7#issuecomment-8129991920>), with the owner's agreement (2026-12-27).

### 6.43 FM toms: feasibility (2026-12-27)

- The owner asks for FM synthesis on the toms. **Possible in the code, on pad 10 of LT, MT and HT, without the loss of a stock tone.** Nothing is built, nothing ran on the unit.
- The toms run on the second processor, `appB`, and have nine tones; the 7X7 uses all nine, so there is no hidden tone to replace as for BD and SD. A tenth tone on the toms is
  **andrdobr666's** work: [tr8-samples](https://github.com/andrdobr666/tr8-samples) adds sample tones 10 and up there, and they ran them on their TR-8 with the 7X7.
- Their hooks fit a DSP program too [code]: the limit check of the live tone change (`0x60007420`, `0x60007892`, `0x60007D1E`) and the kit load (`0x60006E7A`). The program tables of `appB`
  (LT `0x60039D60`, MT `0x60039DA8`, HT `0x60039DF0`) are in RAM. So a selector writes our record over the entry of a stock tone when tone 10 is asked for, the stock record otherwise, and
  goes on with that tone's number: the knob functions then need no change.
- Mock-up [emulation]: tone 10 loads our record, then tone 3 loads the stock record again; tones 1 to 9 and numbers out of range load what they load in stock. The runs stop later, in the
  knob update, in stock too, because the engine objects are not initialised in this emulation. The kit load is not emulated.
- Three programs are needed: LT reads trigger `600E` and `C005`-`C00B`, writes `2000`; MT `600F`, `C015`-`C01B`, `2001`; HT `6010`, `C004`-`C00A`, `2000`. Knobs: TUNE, DECAY and LEVEL only, so the FM
  depth is fixed or follows the hit.
- To do: patcher and flasher must write `appB` (it exists on `beta/samples`: keep andrdobr666's credit), pad 10 in `tone_last` and `tone_keep`, the knob values with initialised objects, the
  sound, the level against the stock toms. The monitor reads `appA` only. Not combinable with tr8-samples on the same toms without more work.

### 6.44 Industrial FM bass drum on BD pad 9 (2026-12-27)

- The owner chose it from a list of ideas (other ideas: BD 10 a held FM bass, BD 11 a "zap", then RS, CH and OH on the second processor). Same method as pad 8, in the patch `fmbd`: the
  program replaces that of BD tone 9 (`0x60087A68`, 1004 bytes; record `0x60087E70`), one more byte in each of the nine `tbb` tables. `tone_last` and `tone_keep` now take a last tone for BD and
  one for SD; they still fit in `TONEPAD_IMAGE` (62 of 64 bytes).
- Voice `patches/fmbd/fmbd_hard.s`: 117 instructions, 756 bytes. Ratio 2.76, modulator with feedback, drive into a soft limiter, level of the hit applied after it (FMBD.md, "The industrial drum").
- Level tuned to pad 8 in the emulator [emulation]; for pad 8 the emulator and the unit give the same figure (-41.9), for the stock tone 3 they do not.
- **Pitfall:** a change of the two constants of a `mac_p1` made the voice 4 dB too quiet, because the two share bits. Read the constants back from the disassembler.
- **Pitfall:** the largest step between two samples is no test for a click in this voice: its own FM attack gives more. `emu_tr8.py` tests the moment at which a hit cuts the last one.
- Toms, asked by the owner before this [unit]: they are not too quiet. In the owner's kit 8 the bass drum with COMP at maximum is 15 dB louder than with COMP 0, and DECAY of the toms was 0.
- Build 64 = `fmbd-fmsd-midimon` + `usbmidi`, on the owner's unit [unit]: levels as in the emulator within 0.6 dB, weak steps, tone changes and four minutes of play pass (FMBD.md).
- **Pitfall:** the owner's pattern played A+B, and my weak-step test had changed the steps of A only, so the loudest hit was a normal one of B. Measure hit by hit.
- The owner accepts the sound [unit, owner]. Power cycle and kit change with pad 9 pass with build 66 [unit, owner].

### 6.45 FM clave and bell on RS pad 6, the second processor (2026-12-27)

- Next on the owner's list after 6.44. RS has no unused stock tone, so this is a sixth one, with andrdobr666's method (tr8-samples): a selector puts our program record in the place of tone 3's.
- `tools/tr8patch.py` and `site/tr8patch.js`: a patch can have a `"b"` part for `appB`. The branch `beta/samples` has its own version of this; a merge must unite them, and the two use the same memory.
- The panel side is separate from `tone_last`/`tone_keep` of the FM drums (`rs_last` sits inside `FUN_6001AB08`, `rs_read` at the read before `tone_keep`), so `fmrs` needs no combined patches.
- The emulator matches the unit for the stock RS tone 3 within about 0.5 dB [unit and emulation], so the level of the new voice was set against it.
- **Pitfall:** button `0x26` is RS and `0x27` is HC [unit]. The header, POLY.md and `tools/midimon.py` had them the other way round, because the poly player has HC before RS. A
  measurement of "RS" had changed the owner's clap (restored). `TR8_BTN_INST` was right in its effect; only the comments changed.
- Build 65 on the owner's unit [unit]: all 11 instruments sound, levels within 1.2 dB of RS tone 3 at most settings, tone changes and play pass (FMRS.md, "Results").
- **Pitfall:** a lower limit on the level of a hit (0.125) made the weak steps with ACCENT 0 10 dB too loud. Build 66 lowers it to 0.0078. Test strength 0.5 in the emulator before a build.
- Build 66 on the unit [unit]: weak notes within 0.7 dB of RS tone 3. Sound, kit change and power cycle accepted by the owner [unit, owner].
- At the owner's request, the public beta has pad 9 and this sound since 2026-12-27. Announced on issue #7 the same day
  (<https://github.com/yo1frenchtoast/tr8-re/issues/7#issuecomment-8131831976>). Open: a unit with the 7X7. Next idea: CH/OH.

### 6.46 FM hi-hats: feasibility (2026-12-27)

- **Verdict: possible** (built: 6.47). A sixth tone for CH and for OH, with the method of 6.45, without a stock tone replaced. Facts in FINDINGS ("CH and OH on the second processor").
- Choke: our OH program must read `6012` itself, as Roland's do. Nothing to patch on the ARM side.
- Sound: separate FM pairs give isolated lines, so a bell. Two operators that modulate each other (depth 3), into a third at 7.3 kHz, a high-pass at 5 kHz and a low-pass at 10 kHz give a dense
  spectrum: flatness 0.22, stock OH tones 0.22 and 0.30, but brighter above 12 kHz [numpy model, not the DSP].
- Size estimate from `fmrs` (about 12 instructions per operator): 100 to 120 instructions; the longest stock programs have 137 (CH) and 176 (OH). To check with the real program.
- Knobs of tone 5 for both: LEVEL has the scale of RS tone 3.
- `fmrs` already uses the kit-load hook and the panel hook: the hi-hats need a common version of both, and patches `fmhh` and `fmrs-fmhh`.
- Stock levels on the unit [unit], loudest 100 ms, K-weighted, knobs in the middle: CH 1 -49.9, CH 2 -52.5, OH 1 -41.5, OH 2 -47.9.

### 6.47 FM hi-hats on CH and OH pad 6 (2026-12-27)

- Built as 6.46 describes, after the owner accepted the sound of the model. One source for both drums (`patches/fmhh/fmhh.s`, `hh.py`). `patches/fmhh/build.py` makes `fmhh` and `fmrs-fmhh`;
  `fmrs` alone keeps its own code, which has run on the unit.
- **Measure the stock velocity curve before a new voice:** the first version used the curve of the clave, and its weak hits would have been 15 to 20 dB too quiet. The stock hi-hats are much flatter.
- **Pitfall found by the test with full cells:** filters without a limit gave a burst of 19 (full scale: 1) in emulation when the memory still had another tone's values. The output is now limited.
- **Pitfall:** the assembler refuses constants of 512 and more; use two multiplications.
- Build 67 on the owner's unit [unit]: levels, lengths, choke, tone changes and loaded play pass (FMHH.md, "Results"). Sound, kit change and power cycle accepted by the owner [unit, owner, 2026-12-28]. In the public beta since 2026-12-28, at the owner's request. Announced on issue #7
  (<https://github.com/yo1frenchtoast/tr8-re/issues/7#issuecomment-8132896113>). Open: a unit with the 7X7. Next ideas: cymbals (same engine), then toms.

### 6.48 FM cymbals: feasibility (2026-12-28)

- **Verdict: possible** (built: 6.49). CC would get tone 7 (pad 7, knobs of tone 6) and RC tone 9 (pad 9, the empty entry, knobs of tone 1): no stock tone is replaced. Facts and stock levels: FINDINGS
  section 10, "CC and RC on the second processor".
- Model (not DSP code): the crash is the two cross-modulated operators of the hi-hats with two more operators, a short bright part and a long darker part. The ride is the same core with one more operator
  and a two-operator "ping". Levels set to the stock tones (CC -46, RC -55.5).
- **To check at the build:** the ride must fit in 151 instructions, the longest stock RC program (estimate: about 145). The pad code (`pad6_last`, `pad6_read`) knows only pad 6 and needs pads 7 and 9.
- The measuring script must accept any panel mode and give it back: the mode word `0x60143DBC` is 0 TR-REC, 1 PTN SELECT, 2 INST PLAY, 3 INST REC, 4 KIT, 5 INST [unit for 0, 1, 2 and 5].
- The owner accepted the sound of the model.

### 6.49 FM cymbals on CC pad 7 and RC pad 9 (2026-12-28)

- `patches/fmcy/`: `crash.s`, `ride.s`, `cy.py`, `panel.s`. `patches/fmhh/build.py` builds them too, for each set with the clave and the hi-hats; `second.s` is common. The payloads of `fmhh` and `fmrs-fmhh` did not change.
- The ride had 171 instructions, over the limit of 151. A plain parabola in the place of the sine in the noisy core, and one amplitude for the metal part, made it 148.
- **Pitfall:** `subxy r, r, #1` is 1 - r, not r - 1. With the wrong sign the DECAY of the crash did nothing.
- **Pitfall:** the assembler accepts forms that Roland's programs never use (a register-only `max` alone, `min` with a very small constant). We compare each form with Roland's programs before a build.
- **Pitfall:** the first sample after a tone change can read an amplitude of another tone. The limit must come after the mix, not before the amplitude.
- With all five drums the code is 4400 bytes, so the memory pool of `appB` starts at `0x60112000` for the builds with cymbals.
- Build 68 on the owner's unit [unit]: levels, lengths and velocities agree with the emulation within about 1 dB (FMCY.md, "Results"). Sound, kit change and power cycle accepted by the owner [unit, owner, 2026-12-28].
  In the public beta since 2026-12-28, at the owner's request. Announced on issue #7
  (<https://github.com/yo1frenchtoast/tr8-re/issues/7#issuecomment-8133572579>). Open: a unit with the 7X7. Next idea: FM toms.

### 6.50 Documentation of the FM drums (2026-12-28)

- New: [FMDRUMS.md](FMDRUMS.md) (overview, record of builds 54 to 68, what is not known) and DEVELOPING.md section 5, "Voices for the DSP" (method, limits, mistakes and their tests).
- New tool `tools/dsp/check_forms.py`: forms and constants of all eight voices against the 100 programs of `appA` and `appB`. Before, this check was a scratch script that read the 43 programs of `appA` only. All eight pass.
- **Error found while writing:** FMRS.md, FMHH.md, FMCY.md and the tutorials said that a kit with one of these tones plays tone 1 after a reflash. True without the 7X7 only. With it, the stock kit load of `appB`
  reads past its tables (FINDINGS section 10, "Tone numbers") [code, emulation]. Corrected in the documents and in the flasher. **Lesson:** a sentence that is copied from one document to the next is not checked again.
- Also corrected: the clave has 98 instructions, not 100; FEASIBILITY section F and FINDINGS section 13 still said that no FM had run on a unit or that no patch changes `appB`.

### 6.51 The FM drums with the tones of the 7X7, in emulation (2026-12-28)

- New `tests/emu_fm7x7.py`, in the job `addon-fmcy-full`; mixed kits added to `tests/emu_fmpad.py`. Results and limits: FMDRUMS.md, "The 7X7 in emulation". No fault found, so no patch changed.
- The machines keep their memory between events, because our selectors write in a table in RAM: a stale record would show only after a certain order of kits and tones. Four broken builds fail.
- The owner's unit has no 7X7. So a report from an owner of the 7X7 is still needed.

### 6.52 FM toms: stock measurements and a model (2026-12-28)

- [h7g8yf7n6t-alt](https://github.com/h7g8yf7n6t-alt) asks for a sine FM tom with sub bass (issue #7). The owner agreed to the measurements and a model; nothing is built.
- Stock toms measured, and the knobs of tone 9 read: FINDINGS section 10, "LT, MT and HT on the second processor". Tone 9 suits a new tone 10 (method of andrdobr666, 6.43).
- Model (not DSP code): sine with a pitch drop and a little saturation, LT 45-80 Hz, MT 68-115 Hz, HT 100-170 Hz. Version A has no FM, version B has a short FM attack. The owner chooses.
- Target for the build: level and velocity curve of tone 2.

### 6.53 FM toms on pads 10 and 11 (2026-12-28)

- The owner likes both voices of the model and asked for both: A on pad 10, B on pad 11, for LT, MT and HT. `patches/fmtom/` (`fmtom.s`, `tom.py`, `panel.s`), built by `patches/fmhh/build.py`; eight patches, one for
  each set with `fmrs`, `fmhh` and `fmcy`. The payloads of the earlier patches did not change.
- The pad code has a set of tones for each instrument now (84 bytes, so `FMTOM_IMAGE` = 128 bytes, and 64 bytes fewer in `ADDON_FREE`). The memory pool of `appB` starts at `0x60113000`.
- The FM attack was 4 to 6 dB weaker than in the model at velocity 100, because its depth was in proportion to the hit. Now 0.35 + 0.6 x level.
- **Pitfall:** a Hann window over the whole note hides the attack. For the attack, use a window that starts at 1.
- The emulator cannot run stock tone 2 of the toms (two instructions are not decoded), so the target is the level measured on the unit.
- Build 69 on the owner's unit [unit]: pads, pitch, length and four minutes of play with all FM drums pass. LT was 4 dB too quiet, MT and HT 2.5 dB too loud.
- **Pitfall:** I took the strength of a MIDI note from a measurement of 2026-12-05 (22.1 on LT, 9 on MT and HT). Now a note gives the three toms the same strength, about 12.25 at velocity 100. Measure it again on the day.
- Build 70, one curve for the three toms: levels within 0.6 dB of the emulator [unit] (FMTOM.md, "Results on the unit"). The owner accepts the sound, the kit change and the power cycle: into the public beta.
- Pushed to `beta/fm-bd` (commit `2ee7a1b`), online, and announced on issue #7: <https://github.com/yo1frenchtoast/tr8-re/issues/7#issuecomment-8153492405>.

### 6.54 FM zap: study and model (2026-12-28)

- Request of [h7g8yf7n6t-alt](https://github.com/h7g8yf7n6t-alt) on issue #7 ("a ZAP style sound", as in Kraftwerk's music). Study and model only; nothing is built.
- **The pitch drop is simple for the DSP:** the same number of octaves per second is one multiplication per sample, as in our envelopes. The voice is `fmtom.s` with another pitch envelope; about 95 instructions
  without FM and 115 with it [hyp].
- **Places that keep all stock tones** [code]:

| Place | Longest stock program | For and against |
|---|---|---|
| LT, MT, HT pad 12 | 210 | room for the voice, three pitches, each tom has its own choice; the selectors and the pad code of `fmtom` need a third tone |
| BD pad 10 | 169 | a complete hidden tone, the least work; but then the kit has no bass drum |
| RS pad 7 | 120 | too close to the limit with FM; the kit has no rim shot |
| HC pad 8 | 146 | the tone tables have two null words (tones 8 and 9) that could hold our records; its knob functions are not studied |

- Proposal: the toms, pad 12. The memory is enough: 8528 bytes now, about 11 KB of 12 KB (`0x60110000` to `0x60113000`) with three more programs [hyp].
- Model (not DSP code), TUNE left to right, start to end of the drop: LT 900-40 to 2600-90 Hz, MT 1800-60 to 5000-150 Hz, HT 3500-90 to 9000-260 Hz. DECAY: a drop of 50 to 600 ms. Version A has no FM, version B has
  FM at 1.41 that ends with the drop. Version B at the highest TUNE of HT has energy above 48 kHz (-34 dB in total), so it needs less depth or a lower start there. The owner chooses.

### 6.55 FM zaps on pads 12 and 13 (2026-12-28)

- The owner chose both versions, on the toms. They are a part of `fmtom` (`patches/fmtom/zap.s`, voices C and D), not a new patch: that would double the number of sets. 90 and 111 instructions.
- The selector takes four tones now (`SELECT4`). With all the FM drums the code is 12428 bytes, more than the 11 KB of the study, so the memory pool of `appB` starts at `0x60114000`. The payloads of the other patches did not change.
- The curve of TUNE is a parabola through three pitches. The amplitude envelope also sets the FM depth, which goes down where the pitch is high.
- The scratch folder was emptied during this work: the measuring scripts for the unit are now one file, `work/unit/unit.py`, outside git.
- Build 71 on the owner's unit: pads, pitch, time, level and velocity agree with the emulator, and four minutes of play pass [unit] (FMTOM.md, "Results on the unit"). The owner accepts the sound, the kit change and the power cycle: into the public beta.
- Pushed to `beta/fm-bd` (commit `5904d8e`), online, and announced on issue #7: <https://github.com/yo1frenchtoast/tr8-re/issues/7#issuecomment-8158204013>.
- **Pitfall:** in the first measurement the toms went silent. Not the build: the script pressed pads 1 to 16, and pad 16 in INST steps a stored value that switches the sound off at 2 (FINDINGS section 10, "Pad 16 in INST").
  The earlier tests did the same press and left the value 1 or 2 on the toms of kit 8 and 1 on BD and SD of kit 1. The toms of kit 8 are at 0 again (the factory value is -1).

### 6.56 The FM drums as one mod in the flasher (2026-12-28)

- Asked by the owner. The six cards (17 patches in `site/patches.json`) are one, `fmdrums`: the code of `fmbd-fmsd` and `fmrs-fmhh-fmcy-fmtom` merged by `tools/build_site.py`. `tr8patch.BUNDLES` gives the same name to the
  command line, so `site_check.mjs` compares the two outputs. The single patches and their tests stay.
- The card has the credits of the six features (`features` in `SHOWN`), each person and role once; `tests/check_credits.py` checks the role too.

### 6.57 FM shaker on HC pad 8 (2026-12-28)

- Request of [h7g8yf7n6t-alt](https://github.com/h7g8yf7n6t-alt). Two models for the owner: A, a soft breath, and B, random grains. The owner chose B.
- HC has two empty entries in its program tables and one padding byte in each of its eight switches, so an eighth tone needs no new table (FINDINGS section 10, "The switches of HC"). `patches/fmhc/`: 74 instructions.
- **Pitfall, caught by the build script:** `.balign 16` moved the code by 8 bytes against its declared address.
- Build 72: the sound agrees with the emulator, but 6 dB too quiet, and velocity 20 was 38 dB below velocity 127. The stock HC tones have 13 to 17 dB. Build 73: a new curve; level and velocities agree with the stock tones,
  four minutes of play pass [unit] (FMHC.md, "Results on the unit"). The owner accepts the sound, the kit change and the power cycle: into the public beta, announced on issue #7
  (<https://github.com/yo1frenchtoast/tr8-re/issues/7#issuecomment-8160727779>). `fmdrums` holds the shaker too: 21 sounds on all eleven instruments.

## 7. External sources

- enorrmann, "roland-plugout-reveng" (SYSTEM-8, SYSTEM-1; MIT): the DSP's instruction set, an assembler,
  a disassembler and an emulator: <https://github.com/enorrmann/roland-plugout-reveng>. Read at commit
  `83ead8f`.

- Roland TR-8 Owner's Manual (e02) and MIDI Implementation Chart v1.11 (Roland support site).
  The chart: channel 10 by default, no SysEx, CC 68/69/70 received only, Program Change received
  only (1-15).
- Nigel Brown, "Roland TR-8 Cheatsheet": <https://airainfo.org/files/tr-8_cheatsheet.pdf>
  (Pattern Lock = PTN SELECT + TEMPO; setup pads).
- TR-8 EFX Type List v1.02 (the Roland URL is dead): <https://airainfo.org/files/tr-8_fx.pdf>.
- L. Duffar, "Roland TR-8 - Aide-mémoire d'utilisation" (French guide, 2018).

## 8. How a typical feature goes (the recipe that worked)

1. Read the request; ask the owner the design questions (gesture, what is kept, what happens on
   each event) with a recommended answer each.
2. Find the firmware facts (Ghidra output, `tools/callgraph.py`), tag each `[code]`/`[hyp]`, add
   them to FINDINGS.md.
3. Branch `beta/<name>`; payload in `patches/<name>/`; sites in `tools/tr8patch.py`; combined
   builds with every other mod (`tools/merge_payloads.py`); emulation test `tests/emu_<name>.py`
   that runs the firmware's own code; `run_all.sh`; card, tutorial (EN+FR) and animated scene in
   `site/`; credits (section 6 of DEVELOPING.md); document with a hardware checklist.
4. Give the owner numbered test builds and the checklist. Record results with `[unit]`.
5. With the owner's go: push the beta, draft the issue reply, post it after approval.
6. After the requester's and the owner's tests: merge to `main`, delete `site/beta.json` and the
   beta branch, update the CHANGELOG, and this document.

## 9. Keep this document true

At the end of each piece of work, update sections 1-3 (state, branches, next steps) and add the
successes and failures to section 6 with their cause and the lesson. A document that disagrees
with the repository is a bug (CLAUDE.md).
