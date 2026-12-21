# Solo (`solo`)

Play only the instruments you choose. The stock TR-8 can mute instruments (INST PLAY, step 16),
but it has no solo: to hear one instrument alone, you must mute the ten others and unmute them
after.

Idea and request by [yesfuckingplease](https://github.com/yesfuckingplease) in
[issue #9](https://github.com/yo1frenchtoast/tr8-re/issues/9): "same as mute, but it solos the
tracks", with the gesture TAP + MUTE (step 16) and CLEAR + MUTE to clear.

Status: **beta** (`beta/solo`). Build 47 passed every check of the checklist on the owner's
TR-8, and build 48 (new LEDs, asked by the owner) too (2026-12-21, "Hardware test"). An add-on: it combines with every build and with the other add-ons (`--patch <build>
--patch solo`, or ticked with the other mods in the web flasher).

## Use

In INST PLAY or INST REC (the modes of the stock MUTE mode):

| Gesture | Result |
|---|---|
| TAP held + step 16 | SOLO mode on or off |
| SOLO mode: pads 1-11, or an instrument button | The solo of that instrument on or off |
| SOLO mode: step 16 | Leave the SOLO mode; the solos stay |
| CLEAR held + step 16 | Every solo is cleared |

- While at least one instrument is soloed, only the soloed instruments sound.
- The stock mutes do not change. A muted instrument that is soloed stays silent. When the solos
  are cleared, the mutes are as before.
- In SOLO mode, pads 1-11 are green for a soloed instrument and white for the others (white is
  the MUTE mode's colour of a muted instrument), step 16 is green, and only the buttons of the
  soloed instruments are lit (none while no instrument is soloed). Out of the SOLO mode, step 16
  is green while a solo is on, except in the MUTE mode, where it shows the MUTE mode as stock.
- Another mode button ends the SOLO mode. The solos stay, also when you change the pattern.
- Pads 12-15 (rolls), CLEAR + a pad (clear the row) and LAST STEP + a pad work as stock, also in
  SOLO mode.
- The TAP press of the gesture is not counted as a tap of the tap tempo.

Example: INST PLAY, start a pattern, TAP + step 16, pads 1 and 8: only BD and CH play. Step 16:
the SOLO mode ends, BD and CH still play alone. CLEAR + step 16: every instrument plays again.

## How it works

FINDINGS.md: section 7 "Mute gain mask", section 9 "INST PLAY and INST REC screens: the MUTE
mode".

- **Sound.** The stock mute ends in `FUN_6000DF2A(ctx, mask)`, which sends the gain 0.0 or 1.0 of
  each instrument to the sound engine from the mute mask (bit i = instrument i, panel order). Its
  only two callers are tail calls (`b.w` at `0x6004C658` and `0x6004C684`). They go to
  `solo_gain`, which adds the bits of the instruments that are not soloed, then calls
  `FUN_6000DF2A`. The mask in the firmware (+0x38 of `0x6012FB60`) is not written, so the stock
  mutes stay as they are. The function runs about 500 times a second, also when the sequencer is
  stopped: a solo is heard within a few milliseconds.
- **Gesture.** The press, release and leave words of the INST PLAY and INST REC vtables go to the
  payload: one handler each for both screens, which calls the stock handler of the screen whose
  vtable is in the screen object's first word. A press that the payload takes (the gestures above) does not reach the stock handler,
  and its release is taken too: the stock release would end a pad hit that never started. Any
  other press goes to the stock handler. Pads and instrument buttons index the instruments as the
  stock MUTE mode does (`FUN_6001B238`). Leaving the screen ends the SOLO mode.
- **LEDs.** The four calls of the pad colour setter `FUN_6001774E` in the INST PLAY and INST REC
  cases of `FUN_60016386` go to `solo_led`, which changes the colour of pads 1-11 and step 16 as
  above. The row button LED painter `FUN_60015EFA` (one call, `0x60016C70`) goes to `solo_rows`,
  which calls it, then in SOLO mode sets the 11 instrument button LEDs (`0x0F + i`) to the solos.
  After a change, and when the screen is left, the payload sets the repaint bits `0x04` (pads)
  and `0x10` (row buttons) of `0x60149B8C`.

| Site | Stock | Patched | Task |
|---|---|---|---|
| `0x6007C6E0`, INST PLAY vtable +0x14 (leave) | `FUN_6004F470` | `solo_exit` | panel [code] |
| `0x6007C6E4`, INST PLAY vtable +0x18 (press) | `FUN_6004F21C` | `solo_press` | panel [code] |
| `0x6007C6E8`, INST PLAY vtable +0x1C (release) | `FUN_6004F054` | `solo_release` | panel [code] |
| `0x6007BEC4`, INST REC vtable +0x14 (leave) | `FUN_6004DC2C` | `solo_exit` | panel [code] |
| `0x6007BEC8`, INST REC vtable +0x18 (press) | `FUN_6004D94C` | `solo_press` | panel [code] |
| `0x6007BECC`, INST REC vtable +0x1C (release) | `FUN_6004D8A0` | `solo_release` | panel [code] |
| `0x6004C658`, `0x6004C684` | `b.w FUN_6000DF2A` | `b.w solo_gain` | sequencer [hyp] |
| `0x600165FA`, `0x60016654` (INST PLAY), `0x600166FC`, `0x60016754` (INST REC) | `bl FUN_6001774E` | `bl solo_led` | panel [code] |
| `0x60016C70` in the panel dispatcher `FUN_60016C08` (repaint bit `0x10`) | `bl FUN_60015EFA` | `bl solo_rows` | panel [code] |
| `0x600104A8`, RTOS pool start | `0x60280988` | `0x602A0988` (the add-on region) | boot |

- **Space.** `patches/solo/` in the last 512 bytes of the add-on region, `0x602A0788`-`0x602A0987`
  (`SOLO_IMAGE`): 496 bytes of code, then 8 bytes of data from `0x602A0978` (`solo_mode`,
  `solo_mask` and the taken-press bitmap, zeros in the image). 8 bytes are left: the region
  below is `fxfocus` on `beta/fxfocus` (issue #10).

## Tasks

- Panel task: `solo_press`, `solo_release`, `solo_exit`, `solo_led`, `solo_rows`. They are the only
  writers of `solo_mask`, `solo_mode` and the taken-press bitmap.
- Sequencer task [hyp]: `solo_gain`. It only reads `solo_mask` (one halfword load); the panel
  writes it with one halfword store, so the sequencer sees the old or the new mask, never a mix.
- No flash access.

## Stored data

None. The solos and the SOLO mode are in RAM: lost at power off. A stock reflash, another patch
or a firmware update loses nothing, because nothing is kept.

## Tests

`tests/emu_solo.py` (job `solo`, and `addon-solo-full` on the fullest build with every add-on):
the hook sites in the image; the stock press and release for a bare pad, step 16 alone, an
instrument button and LAST STEP; the SOLO mode on and off; solos by pad and by button; pads
12-15 and CLEAR + pad in SOLO mode reach the stock; CLEAR + step 16; the release of each taken
press is taken; leaving the screen ends the mode and a later release goes to the stock; INST REC
on its own handlers; the gain mask with no solo, with solos, with a muted soloed instrument, and
the mutes back after the clear; the pad colours (white and green in SOLO mode); the row button
LEDs (stock, then only the soloed buttons lit in SOLO mode); the repaint bits. `tests/check_addon.py`: the region and every
add-on together. `tests/scene_check.mjs`: the animated tutorial.

## Hardware test

**Build 47** (2026-12-21, `poly-chain-cond-kitlink-kitlock-midimon` + `efx-fxcc` + `motion2` +
`solo`, from commit `1bf77d2`) on the owner's TR-8: every point below passed [unit].
1. INST PLAY, pattern playing: TAP + step 16 lights step 16 green; pads 1 and 8: only BD and CH
   are heard, nothing of the others.
2. Step 16: the SOLO mode ends, the solos stay, step 16 stays green.
3. Mute SD with the stock MUTE mode, solo SD and BD: SD stays silent. CLEAR + step 16: BD plays,
   SD is still muted.
4. In SOLO mode, the HC button solos HC and the RS button RS.
5. Change pattern, change mode and come back: the solos stay, the SOLO mode is off.
6. TAP + step 16 twice within 3 s: the tempo does not change.
7. With other builds: chain, cond, kitlock, motion v2 gestures as before.

Owner's remarks on the LEDs (build 47): the stock MUTE mode lights step 16, pads 1-11 and the
instrument buttons mauve, and shows a muted instrument's pad white. In SOLO mode, pads 1-11 were
off and the instrument buttons stayed as before (all lit), whatever the solos. Asked: white pads
without a solo, green when soloed, and only the soloed instruments' buttons lit.

**Build 48** (the LED change), same patches: passed on the owner's TR-8 [unit, 2026-12-21].
8. TAP + step 16: pads 1-11 white, step 16 green, instrument buttons off.
9. Pad 1, then the CH button: pads 1 and 8 green, only the BD and CH buttons lit.
10. Step 16: the pads and buttons are as stock again (step 16 green while a solo is on).
11. Another mode button while in SOLO mode, then INST PLAY: pads and buttons as stock.

## Limitations

- The sound is cut by the gain of the mute, not by removing the steps: the MIDI notes that the
  sequencer sends (MIDI OUT, USB) are not changed [hyp until the unit test]. The stock mute also
  gives the player an empty step mask for the muted instrument (`FUN_60052664`) [code], so it
  probably stops its MIDI notes [hyp].
- Pad hits and MIDI notes received for an instrument that is not soloed are silent too (gain
  0.0), unlike a stock mute, which also stops their trigger.
- Not shown on the instrument button LEDs.
