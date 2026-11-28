# Conditional trigs (A:B and probability)

Give a step a condition, as on Elektron machines: it plays only on some passes of the pattern
(A:B) or with a probability. Requested in
[issue #4](https://github.com/yo1frenchtoast/tr8-re/issues/4).

Status: **works on a real TR-8**: the gesture, the playback and the pad display (2026-11-28, see
"History"). The checklist below has not been gone through one check at a time. Standalone:
it does not combine with motion, poly or the bar chain yet, and it is not in the web flasher.

## Use

```sh
python3 -I tools/tr8patch.py TR8_UPD.BIN TR8_UPD_cond.BIN --patch cond
```

Flash as described in [UPDATE.md](UPDATE.md) (back up first).

In TR-REC, with an instrument selected:

| Gesture | Result |
|---|---|
| Hold **TAP**, turn the **SCATTER** dial | Choose the condition; the display shows it. The scatter type and depth do not change |
| Hold **TAP**, press pad **n** (a step that is on) | Step n gets the condition. The step is not toggled |
| The same with the same condition again, or with `OFF` | The condition is removed |
| Hold **TAP**, press a pad that is off | Nothing; the display shows `----` |
| Release TAP | The display and the pads go back to the screen |

Pressing TAP shows the dial's value on the display. While TAP is held, the pads show the
conditions of the selected instrument (the steps that are on turn from red to green):

| Pad | Step |
|---|---|
| Off | Step off |
| Green | Step on, no condition |
| Red | Step with a condition |
| Blinking red | Its condition is the one on the dial: TAP + that pad removes it |

The dial's list has `OFF` in the centre:

| Direction | Display | Meaning |
|---|---|---|
| Left | `P 90`, `P 75`, `P 50`, `P 33`, `P 25`, `P 10` | The step plays with this probability (%), drawn again at every pass |
| Right | `1-2`, `2-2`, `1-3`, ... `8-8` | `A-B`: the step plays on pass A of every B passes (every A:B with B from 2 to 8) |

The dial keeps its value, so several steps can get the same condition one after the other.

## Behaviour

- A condition belongs to one step of one instrument, in one variation (A or B) of one pattern.
- A pass is one loop of the pattern. A:B counts the passes of the variation that plays, from
  Start: in A+B, `1-2` on an A step means the 1st, 3rd, ... time A plays.
- Stop, Start and TAP + START/STOP restart the count at pass 1.
- Flam and weak note follow the decision of their step.
- A step that a button press turns off (its pad, or CLEAR + instrument) loses its condition.
- The step loop (TR-REC + INST PLAY, hold pads) plays the steps as written.
- **Conditions are kept in RAM only: they are lost at power off.** Patterns and kits are not
  changed, so nothing else is lost on a power cut, a reflash or another patch.

## How it works

The step trigger `FUN_600262F2(P, step, flam)` tests one bit, `1 << step`, in every instrument
mask of the player object ([FINDINGS.md](FINDINGS.md) section 7, "Step trigger"). `cond_trig`
predicts the step, clears that bit in the step mask of each instrument whose condition is false,
calls the firmware, then puts the masks back (only where nobody changed them meanwhile).

| Site | Original | New | Task |
|---|---|---|---|
| `0x60009800`, `0x6000985A`, `0x60009884` | `bl FUN_600262F2` (advance) | `bl cond_trig` | sequencer; panel through TAP + START/STOP |
| `0x60009A50` | `bl FUN_600262F2` (flam hit) | `bl cond_trig` | not traced [hyp: sequencer] |
| `0x6000966E`, `0x600096AE` | `bl FUN_60026894` (start, stop) | `bl cond_run` | sequencer; panel through TAP + START/STOP; `0x600096AE` also from the incoming-note handler [hyp: MIDI task] |
| `0x60013842` | `bl FUN_60013B34` (button press) | `bl cond_press` | panel |
| `0x600137D2` | `bl FUN_60013B56` (button release) | `bl cond_release` | panel |
| `0x6001363A` | `bl FUN_60013FB0` (rotary encoder) | `bl cond_dial` | panel |
| `0x60017748`, `0x6001776C`, `0x60017E18`, `0x60017E3A` | `bl FUN_6004BB4C` (the four pad LED setters) | `bl cond_led4` | panel |
| `0x600104A8` | literal `0x60280988` (RTOS pool start) | `0x60290988` | boot |

**Shared state** (DEVELOPING.md section 3). The panel writes the condition table one byte per
step; the sequencer only reads it. `cond_state` (last step and the pass counts of A and B) and the
random counter are single words changed atomically, because the restart on the fly runs the tick
in the panel task. `cond_mute`, the decision a flam hit reuses, is one word stored at each
advance. The current pattern is read from RAM (Setup[2]). No flash access.

**A new pass** is an advance to step 1 from another step. The pass counts are kept from 1 to 840,
the smallest number that every B from 2 to 8 divides.

**Instrument order.** The table follows the pattern step rows (`Setup[7] - 4`). Rows 5 and 6
drive the player masks 6 and 5 [code: checked in emulation with `FUN_6000E152`].

**Code space.** The payload is in the application image after the bar chain's region:
`.text` at `0x60283200` (about 1.4 KB), `.bss` with the 5632-byte table after it, inside
`0x60283200`-`0x60286200`. The patcher grows the image and moves the RTOS pool start, the method
the bar chain uses on the unit ([FINDINGS.md](FINDINGS.md) section 12).

## Limitations

- RAM only.
- The pads do not show which condition a step has: turn the dial until it blinks. `TAP + pad`
  with the dial on `OFF` removes any condition.
- While TAP is held the pads do not show the play cursor.
- Not combined with motion, poly or the bar chain; not in the web flasher.
- No FILL, PRE, NEI, 1ST or "not A:B" conditions.
- A pattern of one step does not count passes: A:B stays at pass 1.
- Conditions do not follow a pattern copy, and a pattern CLEAR outside TR-REC does not remove them
  [hyp]. Steps erased during playback with CLEAR keep their condition: it applies again if the
  step comes back.
- The probabilities come from a generator that starts the same way at every power-on.

## Pad display

`cond_led4` replaces the call to the raw LED function in the four pad setters, as the bar row of
the chain does ([CHAIN.md](CHAIN.md)). While TAP is held in TR-REC with an instrument row, it
replaces the levels of pads 1-16: off `(0, 0, 2)`, green `(1, 9, 2)`, red `(1, 9, 4)`, and `b = 0`
(blink) for the dial's value. TAP press also shows the dial's value; TAP press and release, TAP + pad and TAP + dial set the repaint bit
`0x04`, so the change shows while the sequencer is stopped.

## Tests

`tests/emu_cond.py` runs the firmware's own step trigger through the hook, the pad gestures
through the firmware's press dispatch and TR-REC pad handler, CLEAR + instrument through its
button handler, and the dial from its encoder event handler. It does not show that the encoder
event or the TAP button behave on the unit as assumed.

## Hardware test 1 (in progress)

Use a pattern you can change. BD on steps 1, 5, 9, 13; CH on every step.

| # | Action | Expected | If not |
|---|---|---|---|
| 1 | Switch on, play a factory pattern, change patterns and kits | Normal, no freeze | Recover with step [1] at power-on |
| 2 | TR-REC, select BD. Hold TAP alone for a few seconds while playing | Tempo unchanged | TAP is not a usable modifier: note what happens |
| 3 | Hold TAP, turn SCATTER | The display shows the list; scatter type and depth unchanged | The dial takes another path: note what moves |
| 4 | Dial on `1-2`, TAP + pad 5 | Display `1-2`, the step stays on | Note whether the step was toggled |
| 5 | Play from Stop | Step 5 on the 1st, 3rd, 5th pass only | Note the passes |
| 6 | `2-4` on step 9 | Step 9 on the 2nd, 6th, 10th pass | Same |
| 7 | `P 50` on CH steps 3 and 7 | Each plays about half the time, independently | - |
| 8 | Stop, Start; then TAP + START/STOP while playing | The count restarts at pass 1 | Note which one does not |
| 9 | With `1-2` on an A step only, play A+B | It plays the 1st, 3rd time A plays | - |
| 10 | Turn the step off and on again | It plays on every pass | - |
| 11 | Each other SCALE, then shuffle at both ends | Same passes as in check 5 | Note the scale or shuffle where the count is wrong |
| 12 | Tap tempo (TAP several times) and the scatter, without the gesture | As stock | - |
| 13 | MIDI out to a monitor | Note whether refused steps still send notes | - |

## History

- Test build, emulation tests pass.
- First run on the unit (2026-11-28): TAP held + SCATTER shows the list on the display, and the
  conditions set with TAP + pad are heard (the user's report; the checks of test 1 were not gone
  through one by one). A visual cue while TAP is held was asked for.
- Pads show the conditions while TAP is held (`cond_led4`), and pressing TAP shows the dial's
  value. Emulation tests pass.
- Second run on the unit (2026-11-28): reported as working perfectly.
