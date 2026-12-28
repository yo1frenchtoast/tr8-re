# tr8-re

Unofficial custom firmware for the **Roland TR-8** drum machine (system v1.61, not the TR-8S): a
free patcher that adds new features, and the reverse engineering behind it.

- **Sequencer:** motion recording and step locks, a length per instrument (polyrhythm), a bar chain
  of up to 8 bars, conditional trigs (A:B and probability).
- **Patterns and kits:** each pattern remembers its kit and its knob and fader values; lock a
  state and come back to it in one gesture.
- **Effects:** hidden delay and reverb types, effects by MIDI CC, FX focus (one track into the
  reverb or delay while you hold its button).
- **Live playing:** solo, steady timing when USB is connected.

**Web flasher: <https://yo1frenchtoast.github.io/tr8-re/>**. Tick one or more mods, drop Roland's
official update, download the patched `TR8_UPD.BIN`. Everything runs in the browser. What changed
in each release: [CHANGELOG.md](CHANGELOG.md).

This repository contains **no Roland code**. You download the official update from Roland; the
patcher checks that it is exactly v1.61 and writes a modified copy that the TR-8's own updater
accepts.

> Not affiliated with or endorsed by Roland. Flashing modified firmware is at your own risk. The
> update never rewrites the boot loader or the updater, so the original firmware can always be
> flashed again ([docs/UPDATE.md](docs/UPDATE.md)), except after a power cut during the flash.

## Credits

- **Bar chain** ([docs/CHAIN.md](docs/CHAIN.md)): designed and written by Andrei Dabrakou
  ([andrdobr666](https://github.com/andrdobr666)), including the flash log, the image build that
  combines it with motion and poly, and its tests
  ([pull request #1](https://github.com/yo1frenchtoast/tr8-re/pull/1)).
- **Copy between A and B, both ways**, in the bar chain ([docs/CHAIN.md](docs/CHAIN.md)): request by
  [Marizu](https://github.com/Marizu): copy variation A to B or B to A, to make the sections of a
  song without using up patterns ([issue #6](https://github.com/yo1frenchtoast/tr8-re/issues/6)).
- **Conditional trigs** ([docs/COND.md](docs/COND.md)): idea and request by
  [jkanizzle](https://github.com/jkanizzle): Elektron-style A:B and probability per step, quick to
  set while playing ([issue #4](https://github.com/yo1frenchtoast/tr8-re/issues/4)).
- **Pattern memory** ([docs/KITLINK.md](docs/KITLINK.md)): idea and request by
  [Guntheriscariot](https://github.com/Guntheriscariot): each pattern remembers its kit and the
  values of its knobs and faders, as on an Electribe, with PTN SELECT + KIT to switch it on or off
  ([issue #5](https://github.com/yo1frenchtoast/tr8-re/issues/5)).
- **Hidden delay and reverb types** ([docs/EFX.md](docs/EFX.md)): idea and request by
  [h7g8yf7n6t-alt](https://github.com/h7g8yf7n6t-alt): a high-pass filter in the effects for
  cuts, drops and transitions, and hidden types on the REVERB side ([issue #8](https://github.com/yo1frenchtoast/tr8-re/issues/8)).
- **Solo** ([docs/SOLO.md](docs/SOLO.md)): idea and request by
  [yesfuckingplease](https://github.com/yesfuckingplease): the same as the mute, but it solos one
  or more instruments, with TAP + MUTE (step 16) and CLEAR + MUTE to clear
  ([issue #9](https://github.com/yo1frenchtoast/tr8-re/issues/9)).
- **FX focus** ([docs/FXFOCUS.md](docs/FXFOCUS.md)): idea and request by
  [yesfuckingplease](https://github.com/yesfuckingplease): hold an instrument button and turn the
  delay or reverb up, so that only that track goes into the effect, for transitions and drops; and
  the rules (the knob decides the effect, several buttons, the other tracks unchanged)
  ([issue #10](https://github.com/yo1frenchtoast/tr8-re/issues/10)).

- **Steady timing over USB** ([docs/USBMIDI.md](docs/USBMIDI.md)): cause found by [amplogik](https://github.com/amplogik),
  who described it in [tr8-bridge](https://github.com/amplogik/tr8-bridge): the sequencer is late when no program on the
  computer reads the TR-8's USB MIDI. tr8-bridge solves it on Linux without a change of the firmware.

- **Sample tones and `appB`** ([docs/FINDINGS.md](docs/FINDINGS.md), section 10): found by Andrei
  Dabrakou ([andrdobr666](https://github.com/andrdobr666)) for their own project
  [tr8-samples](https://github.com/andrdobr666/tr8-samples), which plays your WAV files as tones:
  which tone of each instrument is a PCM sample, the code that plays it on both processors, and
  the first changes to the second processor's program that run on a TR-8.

- **The DSP programs** ([docs/FINDINGS.md](docs/FINDINGS.md), section 10): found by
  [cold-inferno](https://github.com/cold-inferno), who runs their own sound engine on a TR-8 and
  shared where the programs are, which instruction set they use and what hangs the chip
  ([issue #7](https://github.com/yo1frenchtoast/tr8-re/issues/7)). The instruction set was documented by
  [enorrmann](https://github.com/enorrmann) in
  [roland-plugout-reveng](https://github.com/enorrmann/roland-plugout-reveng).

- **FM bass drum** ([docs/FMBD.md](docs/FMBD.md)), an experiment that runs on one TR-8: request for more drum
  engines by [wtkdwc](https://github.com/wtkdwc), idea of an FM engine by
  [yesfuckingplease](https://github.com/yesfuckingplease)
  ([issue #7](https://github.com/yo1frenchtoast/tr8-re/issues/7)); made possible by cold-inferno and enorrmann (above).

- **FM snare drum** ([docs/FMSD.md](docs/FMSD.md)), the second experiment, thanks to the same people: [wtkdwc](https://github.com/wtkdwc),
  [yesfuckingplease](https://github.com/yesfuckingplease), [cold-inferno](https://github.com/cold-inferno) and
  [enorrmann](https://github.com/enorrmann). Its recipe is that of the synthetic snare of Mutable Instruments Plaits by Emilie Gillet
  ([pichenettes](https://github.com/pichenettes)).

- **FM clave and bell** ([docs/FMRS.md](docs/FMRS.md)), the third experiment: [andrdobr666](https://github.com/andrdobr666) (Andrei Dabrakou) found how to add a tone on
  the second processor; idea and request by [yesfuckingplease](https://github.com/yesfuckingplease) and [wtkdwc](https://github.com/wtkdwc); made possible by
  [cold-inferno](https://github.com/cold-inferno) and [enorrmann](https://github.com/enorrmann).

- **FM hi-hats** ([docs/FMHH.md](docs/FMHH.md)), the fourth experiment, thanks to the same people: [andrdobr666](https://github.com/andrdobr666) (Andrei Dabrakou),
  [yesfuckingplease](https://github.com/yesfuckingplease), [wtkdwc](https://github.com/wtkdwc), [cold-inferno](https://github.com/cold-inferno) and
  [enorrmann](https://github.com/enorrmann).

- **FM cymbals** ([docs/FMCY.md](docs/FMCY.md)), the fifth experiment, thanks to the same people: [andrdobr666](https://github.com/andrdobr666) (Andrei Dabrakou),
  [yesfuckingplease](https://github.com/yesfuckingplease), [wtkdwc](https://github.com/wtkdwc), [cold-inferno](https://github.com/cold-inferno) and
  [enorrmann](https://github.com/enorrmann).
- **FM toms and zaps** ([docs/FMTOM.md](docs/FMTOM.md)), the sixth experiment: request by [h7g8yf7n6t-alt](https://github.com/h7g8yf7n6t-alt), and thanks to the same people: [andrdobr666](https://github.com/andrdobr666) (Andrei Dabrakou),
  [yesfuckingplease](https://github.com/yesfuckingplease), [wtkdwc](https://github.com/wtkdwc), [cold-inferno](https://github.com/cold-inferno) and
  [enorrmann](https://github.com/enorrmann).
- **FM shaker** ([docs/FMHC.md](docs/FMHC.md)), the seventh experiment: request by [h7g8yf7n6t-alt](https://github.com/h7g8yf7n6t-alt), and thanks to
  [yesfuckingplease](https://github.com/yesfuckingplease), [wtkdwc](https://github.com/wtkdwc), [cold-inferno](https://github.com/cold-inferno) and
  [enorrmann](https://github.com/enorrmann).

## Request a feature

Something you would like your TR-8 to do?
[Open a feature request](https://github.com/yo1frenchtoast/tr8-re/issues/new?template=feature_request.yml)
(also linked at the bottom of the web flasher). No programming needed, and ideas that become
features are credited.

## Status

| Topic | State |
|---|---|
| Update file format, compression, checks | Decoded; modules can be rebuilt |
| Boot loader, updater, recovery path | Decoded; recovery confirmed in use |
| Sequencer, controls, buttons, panel mode, sound parameter path | Mapped ([docs/FINDINGS.md](docs/FINDINGS.md)) |
| **Motion recording** | **Works on a real TR-8**: hold TR-REC to record, hold CLEAR to erase. 16 steps per variation (8 before v1.4). RAM only, one global buffer |
| **Motion v2: step locks, motion per pattern** | **Experimental**: in TR-REC, hold a step pad and turn a control to set a value on that step; live recording as motion v1; one motion per pattern, kept in flash. Emulation; the last fix is not yet checked on a TR-8: report any bug in an issue. Combines with every mod except motion v1 ([docs/MOTION2.md](docs/MOTION2.md)) |
| **MIDI monitor** (developer tool) | **Works on a real TR-8**: read the unit's RAM over USB or DIN MIDI while it plays, with any build (`--patch <build>-midimon`, `tools/midimon.py`). Not in the web flasher ([docs/MIDIMON.md](docs/MIDIMON.md)) |
| **Per-instrument length** | **Works on a real TR-8**: hold LAST STEP + an instrument, press a pad. In TR-REC, LAST STEP blinks while the selected instrument has its own length. Saved with each pattern ([docs/POLY.md](docs/POLY.md)) |
| **Motion + per-instrument length together** | **Works on a real TR-8** ([docs/COMBO.md](docs/COMBO.md)) |
| **Bar chain (more than two bars)** | Hold A or B + a pad 1..8 to paint a bar and set that side's length (`A/B + CLEAR + pad n` shrinks it), A+B + pad sets both. Each side plays its own bars in order and A+B plays A then B. The step view follows the bar you hear; while A or B is held the pads show that side's bars. Saved with each pattern. **Works on a real TR-8**, alone and together with motion and poly (one firmware), and is in the web flasher. A/B + tap LAST STEP expands a side (steps 4 -> 8 -> 16, then bars 1 -> 2 -> 4 -> 8), A+B + tap LAST STEP copies A to B ([docs/CHAIN.md](docs/CHAIN.md)) |
| **Bar chain + motion, + poly, or both** | One firmware, one payload and one set of hook sites; the chain no longer takes the developer-dump region ([docs/CHAIN.md](docs/CHAIN.md), [docs/COMBO.md](docs/COMBO.md)) |
| **Conditional trigs** | **Works on a real TR-8**, alone and with all the other mods: in TR-REC, hold TAP, turn SCATTER to choose A:B or a probability, press a pad; while TAP is held the pads show the conditions. Saved in flash. Combines with the other mods (per bar with the chain, per loop with the per-instrument length) ([docs/COND.md](docs/COND.md)) |
| **Lock and recall** | Hold CLEAR, press KIT: the pattern's kit and the values of its knobs and faders (all but the master volume) are locked. Play a drop or a build-up, then hold TAP and press KIT: the locked kit and values come back; a knob or fader acts again once it reaches the recalled value. Nothing is saved while locked; the lock is kept in flash. **Works on a real TR-8**, alone and with all the other mods ([docs/KITLOCK.md](docs/KITLOCK.md)) |
| **Pattern memory** | Hold PTN SELECT, press KIT: the pattern keeps the kit in use (several patterns can share a kit) and the values of the knobs and faders (all but the master volume). Changing to it loads its kit and brings each control back; a knob or fader acts again once it reaches the recalled value. A double press on a pattern pad changes without the recall; in PTN SELECT the pads of the patterns with memory are green. Combines with every other mod, and with lock and recall. Tested on one TR-8 (unit) ([docs/KITLINK.md](docs/KITLINK.md)) |
| **Solo** | In INST PLAY or INST REC, TAP + step 16 opens a SOLO mode; pads 1-11 (or the instrument buttons) solo instruments; CLEAR + step 16 clears every solo, or in the MUTE mode every mute. A solo keeps the stock mutes. **Works on a real TR-8**. Combines with every mod ([docs/SOLO.md](docs/SOLO.md)) |
| **FX focus** | While the pattern plays, hold an instrument button and turn REVERB or DELAY: that track goes into the effect on every step until you release the button; the other tracks keep their effect steps. **Works on a real TR-8**. Combines with every mod ([docs/FXFOCUS.md](docs/FXFOCUS.md)) |
| **FM bass drum** | **Experimental, beta**: new sounds on BD pad 8 and, industrial, pad 9, calculated by the DSP; every stock sound stays; ATTACK = amount of FM. Pad 9 ran on one TR-8, checked by measurement and by ear. The sound of pad 8 ran on one TR-8, checked by measurement and by ear; pad 8 by measurement, without the 7X7 ([docs/FMBD.md](docs/FMBD.md)) |
| **FM snare drum** | **Experimental, beta**: a new sound on SD pad 8, calculated by the DSP; every stock sound stays; SNAPPY = noise. The sound ran on one TR-8, checked by measurement and by ear; pad 8 by measurement, without the 7X7 ([docs/FMSD.md](docs/FMSD.md)) |
| **FM clave and bell** | **Experimental, beta**: a new sound on RS pad 6, checked by measurement and by ear on one TR-8, without the 7X7; DECAY = from a dry clave to a bell; every stock sound stays. The first patch of the second processor's image ([docs/FMRS.md](docs/FMRS.md)) |
| **FM hi-hats** | **Experimental, beta**: new sounds on CH and OH pad 6, checked by measurement and by ear on one TR-8, without the 7X7; CH cuts OH; every stock sound stays ([docs/FMHH.md](docs/FMHH.md)) |
| **FM cymbals** | **Experimental, beta**, checked by measurement and by ear on one TR-8 without the 7X7: an FM crash on CC pad 7, an FM ride on RC pad 9; every stock sound stays ([docs/FMCY.md](docs/FMCY.md)) |
| **FM toms and zaps** | **Experimental**, measured on one TR-8 without the 7X7: four new sounds for LT, MT and HT, a sine with sub bass on pad 10, the same with an FM attack on pad 11, a zap on pad 12 and a laser on pad 13; every stock sound stays ([docs/FMTOM.md](docs/FMTOM.md)) |
| **FM shaker** | **Experimental, beta**, checked by measurement and by ear on one TR-8 without the 7X7: a shaker made of random grains on HC pad 8; every stock sound stays ([docs/FMHC.md](docs/FMHC.md)) |
| **Steady timing over USB** | With USB connected and no program that reads the TR-8's MIDI, the stock sequencer is uneven (358-684 ms between hits instead of 480 ms); with this mod 479-481 ms. **Works on a real TR-8**. Combines with every mod ([docs/USBMIDI.md](docs/USBMIDI.md)) |
| Web flasher | Same output as `tr8patch.py`, byte for byte (`tests/site_check.mjs`) |
| Per-pattern saved motion, more than two bars | Both implemented: motion v2 ([docs/MOTION2.md](docs/MOTION2.md)) and the bar chain ([docs/CHAIN.md](docs/CHAIN.md)) |

## Use a patch

The easiest way is the [web flasher](https://yo1frenchtoast.github.io/tr8-re/): tick any
combination of the mods and it builds the firmware for exactly that set. With Python 3
instead:

1. Download the TR-8 system program v1.61 from Roland and unzip it (`tr8_sys_v161/TR8_UPD.BIN`).
2. Build the patched file:
   ```sh
   python3 -I tools/tr8patch.py tr8_sys_v161/TR8_UPD.BIN TR8_UPD_motion.BIN               # motion
   python3 -I tools/tr8patch.py tr8_sys_v161/TR8_UPD.BIN TR8_UPD_poly.BIN --patch poly   # lengths
   python3 -I tools/tr8patch.py tr8_sys_v161/TR8_UPD.BIN TR8_UPD_chain.BIN --patch chain # bar chain
   python3 -I tools/tr8patch.py tr8_sys_v161/TR8_UPD.BIN TR8_UPD_both.BIN --patch motion-poly
   python3 -I tools/tr8patch.py tr8_sys_v161/TR8_UPD.BIN TR8_UPD_motion_chain.BIN --patch motion-chain
   python3 -I tools/tr8patch.py tr8_sys_v161/TR8_UPD.BIN TR8_UPD_poly_chain.BIN --patch poly-chain
   python3 -I tools/tr8patch.py tr8_sys_v161/TR8_UPD.BIN TR8_UPD_all.BIN --patch motion-poly-chain
   python3 -I tools/tr8patch.py tr8_sys_v161/TR8_UPD.BIN TR8_UPD_kitlock.BIN --patch kitlock # lock and recall
   ```
3. Back up your patterns and kits, then flash the file you built, renamed to `TR8_UPD.BIN`,
   with Roland's normal procedure: [docs/UPDATE.md](docs/UPDATE.md).
4. How to use them: [docs/MOTION.md](docs/MOTION.md), [docs/POLY.md](docs/POLY.md),
   [docs/COMBO.md](docs/COMBO.md), [docs/CHAIN.md](docs/CHAIN.md), [docs/COND.md](docs/COND.md),
   [docs/KITLOCK.md](docs/KITLOCK.md). Every combination has its own `--patch` name
   (`tools/tr8patch.py --list`), and the web flasher offers the same builds.

## Branches

- `main` is the stable version. The web flasher is built from it, and each release (`v1.0` to
  `v1.11`) is a tag on it. Use it, and start your own work from it.
- `beta/<name>` is one feature under test, for example `beta/<feature>`. It is `main` with that feature
  on top, and it has its own web flasher at `https://yo1frenchtoast.github.io/tr8-re/beta/<name>/`,
  listed on the main page. Its history can be rewritten when `main` moves: do not start work from
  it. When the feature has passed its tests on a TR-8, it is merged into `main` and the branch is
  deleted.
- To contribute, make a branch from `main` and open a pull request against `main`
  ([docs/DEVELOPING.md](docs/DEVELOPING.md)).

## Write your own feature

Start with [docs/DEVELOPING.md](docs/DEVELOPING.md). It covers the tools, how a patch hooks the
firmware, the known firmware functions (`patches/include/tr8_v161.h`), testing in emulation, and
testing on the unit. Quick start:

```sh
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt
mkdir -p firmware && unzip tr8_sys_v161.zip -d firmware
F=firmware/tr8_sys_v161/TR8_UPD.BIN
python3 -I tools/tr8fw.py info "$F"
python3 -I tools/tr8fw.py extract "$F" work          # work/appA.bin and .elf: the application
GHIDRA_HOME=/path/to/ghidra tools/analyze.sh work/appA.elf analysis/appA
patches/motion/build.sh                              # needs clang + ld.lld
tests/run_all.sh "$F"                                # build every patch, run all emulation tests
```

## Documents

| File | Content |
|---|---|
| [docs/UPDATE.md](docs/UPDATE.md) | Flash, check the version, recover, test checklist for the unit |
| [docs/MOTION.md](docs/MOTION.md) | Motion recording: use, how it works, variants, test history |
| [docs/COMBO.md](docs/COMBO.md) | Motion + per-instrument length together: memory layout, hardware checklist |
| [docs/POLY.md](docs/POLY.md) | Per-instrument length (polyrhythm): use, how it works, storage per pattern, test history |
| [docs/CHAIN.md](docs/CHAIN.md) | Bar chain (more than two bars): gestures, display, how it works, storage, test history |
| [docs/COND.md](docs/COND.md) | Conditional trigs: use, combinations, how it works, storage, hardware checklists |
| [docs/SOLO.md](docs/SOLO.md) | Solo: gestures, how it works, tasks, hardware checklist |
| [docs/FXFOCUS.md](docs/FXFOCUS.md) | FX focus: gestures, how it works, tasks, hardware checklist |
| [docs/FMDRUMS.md](docs/FMDRUMS.md) | The FM drums: overview, test record, what is not known; then [FMBD](docs/FMBD.md), [FMSD](docs/FMSD.md), [FMRS](docs/FMRS.md), [FMHH](docs/FMHH.md), [FMCY](docs/FMCY.md), [FMTOM](docs/FMTOM.md), [FMHC](docs/FMHC.md) |
| [docs/USBMIDI.md](docs/USBMIDI.md) | Steady timing over USB: the bug, how the patch works, tasks, results on the unit |
| [docs/DEVELOPING.md](docs/DEVELOPING.md) | Guide for writing new features |
| [docs/MIDIMON.md](docs/MIDIMON.md) | MIDI monitor: read the unit's memory over MIDI, for research and unit tests |
| [docs/CPUPROBE.md](docs/CPUPROBE.md) | CPU probe: a research build that measures the free CPU time (issue #7) |
| [docs/FINDINGS.md](docs/FINDINGS.md) | Firmware reference: file format, boot, memory map, sequencer, controls, buttons, parameters, display, code space |
| [docs/FEASIBILITY.md](docs/FEASIBILITY.md) | Assessment of further features |

## Layout

| Path | Content |
|---|---|
| `tools/tr8fw.py` | Update file tool: `info`, `extract` (LZSS + ELF wrappers), `pack` (recompress a module, fix size and byte-sum) |
| `tools/tr8patch.py` | Patcher: checks the input, applies a patch, rebuilds and re-checks the file (`--list`, `--check`) |
| `tools/elf2payload.py` | Linked payload ELF -> `payload.json` for the patcher |
| `tools/build_site.py` | Patch table -> `site/patches.json` for the web flasher |
| `tools/site_pages.mjs` | Head, static list, French page and sitemap of the web flasher |
| `tools/merge_payloads.py` | Union of separately linked payloads (chain + motion/poly) |
| `tools/callgraph.py` | Callers, callee lists and pointer references in your local disassembly (which task can run a site) |
| `tools/midimon.py` | Talk to a unit with the MIDI monitor, over USB or DIN: `ping`, `identity`, `read`, `dump`, and `snap`, `diff`, `watch` to find a variable (needs alsa-lib) |
| `tools/unitcheck.py` | Check firmware facts on a unit with the monitor: it sends MIDI (CCs, Program Change, Start and clock) and compares the RAM with FINDINGS.md |
| `tools/analyze.sh`, `tools/*.java` | Ghidra headless: decompile every function and list strings |
| `patches/include/tr8_v161.h` | Known firmware addresses and functions, with confidence tags |
| `patches/motion/` | Motion recording: `motion.c`, hardware probe `probe.c`, `link.ld`, `build.sh`, generated `payload*.json` |
| `patches/poly/` | Per-instrument length: `poly.c`, `link.ld`, `build.sh`, generated `payload.json` |
| `patches/chain/` | Bar chain (image build): `chain.c`, `link.ld`, `probe.c`/`probe.ld`, `build.sh`, generated `payload*.json` (chain and its combinations) |
| `patches/cond/` | Conditional trigs: `cond.c`, `store.c`, `cond.h`, `link*.ld`, `build.sh`, generated `payload*.json` (cond and its combinations) |
| `patches/midimon/` | MIDI monitor: `midimon.c`, `midimon.ld`, `build.sh`, generated `payload.json` |
| `patches/combo/` | Motion + poly: `ram.c` (patch RAM), `link.ld`, `build.sh`, generated `payload.json` |
| `site/` | Web flasher (static page, `tr8patch.js` = JS port of the patcher) |
| `tests/` | Unicorn emulation tests, `site_check.mjs` (web flasher = Python output) and `run_all.sh` |

`firmware/`, `work/` and `analysis/` are git-ignored: they hold Roland code or output derived from
it and must never be committed.

## License

MIT, see [LICENSE](LICENSE). This covers the code and documentation in this repository only.
Roland's firmware is not included and is not covered by this license; "Roland" and "TR-8" are
trademarks of Roland Corporation.
