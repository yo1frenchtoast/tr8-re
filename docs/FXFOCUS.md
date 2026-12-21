# FX focus: per-track live effects (`fxfocus`)

Put one track alone into the reverb or the delay, live, for as long as you hold its button. The
stock TR-8 gives the effects per step (the RV and EC rows, one row for all instruments) and per
instrument only in the kit (the sends, KIT menu); it cannot put one track into an effect on the
fly.

Idea and request by [yesfuckingplease](https://github.com/yesfuckingplease) in
[issue #10](https://github.com/yo1frenchtoast/tr8-re/issues/10): hold an instrument button and
turn the delay or reverb up, for transitions and drops ("turn down the bass drum fader, hold SD,
turn up the delay until it gets chaotic, release SD, turn the delay down, bring the bass drum
back"). They also gave the rules: the knob decides the effect, several buttons for several tracks,
and the other tracks keep their programmed effect steps.

Status: **works on a real TR-8** (build 50, the owner's unit, 2026-12-21), not released yet
(`beta/fxfocus`). An add-on: it combines with every build and with the other add-ons (`--patch <build>
--patch fxfocus`, or ticked with the other mods in the web flasher). The feasibility report is
[FEASIBILITY.md](FEASIBILITY.md), section E.

## Use

While the pattern plays:

| Gesture | Result |
|---|---|
| Instrument button held + a DELAY knob (LEVEL, TIME, FEEDBACK) moved | That track goes into the delay on every step |
| Instrument button held + a REVERB knob (LEVEL, TIME, GATE) moved | That track goes into the reverb on every step |
| Keep the button held and move the other effect's knob | The track goes into both |
| Several instrument buttons held + a knob moved | Each held track goes in |
| Release an instrument button | That track leaves both effects: it is back to its effect steps |

- The other tracks keep their programmed effect steps: on a step of the pattern's RV (EC) row they
  have the kit's send, as stock; on the other steps they get no reverb (delay).
- The knob still does its stock job: it changes the effect for everybody.
- A bare press of an instrument button does what it does in stock (select the row in TR-REC,
  mute in the MUTE mode...): only a knob moved while it is held starts a focus.
- After the release the track no longer feeds the effect; what is already in the reverb or the
  delay rings out [hyp until heard].
- Only while the pattern plays: a knob moved with the sequencer stopped starts nothing. At a stop,
  the kit's sends and the pattern's rows come back.
- The kit is not written and nothing is stored.
- Not on the ASSIGNABLE OUTs: the manual says an instrument routed to ASSIGNABLE OUT A or B leaves
  the MIX OUT and gets no reverb or delay; the effects come back into the mix only.

Example (the issue's drop): pattern playing, BD fader down, hold SD, turn DELAY LEVEL up until
it gets chaotic, release SD, turn the delay down, BD fader up.

## How it works

FINDINGS.md: section 6 "Sends per instrument", section 7 "Step trigger", section 8 "Control
path", section 10 "Notes".

- **Sends.** Each instrument's reverb and delay send has a set function in the sound-driver table
  (`0x600232BE` + 10 i for `_GR`, `0x60023336` + 10 i for `_SE`), which sends 1.0 or 0.0 to the
  engine. The payload calls them directly: the engine changes, the kit does not.
- **Rows.** `FUN_6005263E(0x6012FA64, row)` gives the RV (1) or EC (2) row of the variation that
  plays; `FUN_60026B6E` / `FUN_60026B90(0x6014A164, 0, mask)` send it to the engine, as the
  pattern restart does at every wrap and MIDI notes 14 / 16 do while held.
- **Knob.** After the screen declines a control move, the control event handler tail-calls the
  global control table `FUN_60013F6A(id, value)` (`b.w` at `0x600138D8`). That call goes to
  `fxf_ctl`: for controls 2-4 (reverb) and 5-7 (delay), while the sequencer plays, it adds 1 to
  `fxf_arm[effect][i]` of each instrument whose button is held; then it calls the table.
- **Focus.** The sequencer task's message loop calls the clock tick `FUN_6000989C` for each MIDI
  clock byte (`bl` at `0x600090D0`). That call goes to `fxf_tick`, before the tick: an instrument
  whose button is held and whose `fxf_arm` changed joins `fxf_live[effect]`; an instrument whose
  button is not held leaves both. When an effect loses its last instrument, the kit's sends and the
  pattern's row are sent back.
- **Steps.** `FUN_600262F2` plays a step: it sends the step number to the engine
  (`bl 0x6004BCBE` at `0x60026374`, r7 = the step), then the hits. That call goes to
  `fxf_step_entry`, which calls `fxf_step(r7)` and then the thunk with r0-r3 as they were. For each
  effect with a focus, `fxf_step` sends the row as every step (`0xFFFF`) and the eleven sends: 1
  for an instrument in focus, the kit's send if the pattern's row has this step, else 0.
- **Stop.** `FUN_60026894(player, 0, run)` sends the run flag to the engine (`bl 0x6004BCBE` at
  `0x600268C4`, r5 = run). That call goes to `fxf_run_entry`: at a stop (run 0) with a focus, the
  kit's sends and the pattern's rows are sent back.

| Site | Stock | Patched | Task |
|---|---|---|---|
| `0x600138D8`, end of the control event handler `0x60013892` | `b.w FUN_60013F6A` | `b.w fxf_ctl` | panel [code] |
| `0x600090D0`, the sequencer's message loop | `bl FUN_6000989C` | `bl fxf_tick` | sequencer [code] |
| `0x60026374` in `FUN_600262F2` | `bl 0x6004BCBE` (step number) | `bl fxf_step_entry` | sequencer; panel for a TAP restart [code] |
| `0x600268C4` in `FUN_60026894` | `bl 0x6004BCBE` (run flag) | `bl fxf_run_entry` | sequencer, panel or MIDI (start and stop) [code] |
| `0x600104A8`, RTOS pool start | `0x60280988` | `0x602A0988` (the add-on region) | boot |

- **Space.** `patches/fxfocus/` in 1 KB of the add-on region, `0x602A0388`-`0x602A0787`
  (`FXFOCUS_IMAGE`), after solo; the 512 bytes above it are free: 664 bytes of
  code, then 48 bytes of data from `0x602A0620` (zeros in the image).

## Tasks

- `fxf_ctl` runs in the panel task. It is the only writer of `fxf_arm` (one byte store each).
- `fxf_tick` runs in the sequencer task only: the other caller of `FUN_6000989C`
  (`FUN_600099B6`, TAP + START/STOP restart, panel task) is not hooked. It is the only writer of
  `fxf_live` (one halfword store per effect) and `fxf_ack`; it reads `fxf_arm` and the held
  buttons (`FUN_60013168`).
- `fxf_step` and `fxf_run` only read `fxf_live`; they write the engine, through the firmware's
  own functions, as the stock code does from the same tasks (the pattern restart at each wrap,
  MIDI notes 14 / 16 from the MIDI task).
- A knob moved between two ticks is taken at the next tick (one MIDI clock: about 20 ms at 120
  BPM); the sends change at the next step.
- No flash access.

## Stored data

None. The focus lives only while a button is held; the kit is not written. A power cut, a stock
reflash, another patch or a firmware update loses nothing, because nothing is kept.

## Tests

`tests/emu_fxfocus.py` (job `fxfocus`, and `addon-fxfocus-full` on the fullest build with
efx-fxcc, motion v2 and solo). Each hook runs through the firmware's own code around its site: the
control event handler from `0x60013892` (screen and modal check stubbed), the message loop's
call at `0x600090CE`, the step number call at `0x60026374` with r7 = the step, the run flag call
at `0x600268C4` with r5 = run. Checks: the hook sites in the image; a knob with the sequencer
stopped or without a button arms nothing and reaches the stock table with its id and value;
controls 2-4 arm the reverb, 5-7 the delay, others nothing; the HC button arms HC (kit index 6);
a held button without a knob move gives no focus; the delay then the reverb; two buttons; a
release takes one track out, the last release sends back the kit's sends and the pattern's rows
before the tick; a new press without a knob move gives no focus; on a step of the EC row the other
tracks have their kit send (BD's 0 in the kit stays 0), on another step only the held track; the
row as every step; the thunk gets the stock r0-r3 last; a step out of range and no focus write
nothing; a stop with a focus sends back the kit's sends and the row and does not write the focus
state; a start and a stop without a focus write nothing. `tests/check_addon.py`: the region and
every add-on together. `tests/scene_check.mjs`: the animated tutorial.

## Hardware test

**Build 50** (2026-12-21, `poly-chain-cond-kitlink-kitlock-midimon`
+ `efx-fxcc` + `motion2` + `solo` + `fxfocus`, from commit `93d55a7`) passed on the
owner's TR-8 [unit, 2026-12-21]. The owner reported the whole list as passed, with no separate
note for the two open questions (the tail in point 3, the click in point 9). The list, with point
1 also to be tried in TR-REC, INST PLAY and INST REC:

1. A pattern with SD and CH, the EC row on steps 5 and 13 only, the kit's delay sends on. Hold SD,
   turn DELAY LEVEL: is SD in the delay on every step, CH only on steps 5 and 13?
2. Keep SD held, turn REVERB LEVEL: SD in both?
3. Release SD: SD back to steps 5 and 13; does the delay tail ring out, or is it cut?
4. Hold SD and MT, turn DELAY: both in?
5. Press SD without a knob: nothing changes (TR-REC: the row select as stock).
6. Stop while holding: the delay and reverb as stock after the stop (pads while stopped).
7. A kit change while holding: the focus still works at the next step.
8. With other builds: motion v2 (a lock on the delay knob while a button is held), solo, chain,
   cond, kitlock gestures as before.
9. A click when a send switches at a step?

## Limitations

- A knob move that reaches the global control table counts, wherever it comes from: a value
  that motion v1 plays back (posted as a control event) while an instrument button is held starts
  a focus too.
- A screen that takes the knob events itself (not the global table) does not start a focus
  [code]. TR-REC, INST PLAY and INST REC do not take them [unit, build 50].
- A release during a stop is not seen until the next start: if the button is held again at the
  start, the focus goes on without a new knob move.
- MIDI notes 14 / 16 (effect row on every step) and a focus write the same row; the focus wins at
  each step while it lasts.
- Not shown on the LEDs.
