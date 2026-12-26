# Conditional trigs (A:B and probability)

Give a step a condition, as on Elektron machines: it plays only on some passes of the pattern
(A:B) or with a probability. Idea and request by
[jkanizzle](https://github.com/jkanizzle) in
[issue #4](https://github.com/yo1frenchtoast/tr8-re/issues/4).

Status: **works on a real TR-8**, alone (`cond`) and with all the other mods
(`motion-poly-chain-cond`): reported on 2026-11-29 for the current version, conditions per bar and
storage included. It is one report for the whole of it: the hardware checklists below have no
result per check. The six other combinations have not been flashed; they are checked in emulation.

## Use

With the [web flasher](https://yo1frenchtoast.github.io/tr8-re/) (from version 1.2), tick
"Conditional trigs" and any other mod. Or:

```sh
python3 -I tools/tr8patch.py TR8_UPD.BIN TR8_UPD_cond.BIN --patch cond
```

| Mods wanted with the conditions | `--patch` |
|---|---|
| none | `cond` |
| motion | `motion-cond` |
| per-instrument length | `poly-cond` |
| motion + per-instrument length | `motion-poly-cond` |
| bar chain | `chain-cond` |
| bar chain + motion | `motion-chain-cond` |
| bar chain + per-instrument length | `poly-chain-cond` |
| all of them | `motion-poly-chain-cond` |

Flash as described in [UPDATE.md](UPDATE.md) (back up first).

In TR-REC, with an instrument selected. **TR-REC and the instrument button do not have to be held**:
press them as usual to choose the mode and the instrument, then release them. TAP is the only
button to hold.

| Gesture | Result |
|---|---|
| Hold **TAP**, turn the **SCATTER** dial | Choose the condition; the display shows it. The scatter type and depth do not change |
| Hold **TAP**, press pad **n** (a step that is on) | Step n gets the condition. The step is not toggled |
| The same with the same condition again, or with `OFF` | The condition is removed |
| Hold **TAP**, press a pad that is off | Nothing; the display shows `----` |
| Release TAP | The display and the pads go back to the screen; the changes are saved |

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
- Conditions are saved in flash and come back at power on ("Storage"). Patterns and kits are not
  changed.
- They are saved when TAP is released, and when a press turns off a step that had one. With the
  Pattern Lock on (PTN SELECT + TEMPO), nothing is written: the conditions play from RAM and are
  saved at the first TAP release after the lock is off. A power off before that loses the changes.
- `FAIL` on the display: the flash did not take a write. The conditions stay in RAM; the next
  TAP release tries again.

## With the bar chain

- **Each bar has its own conditions.** TAP + pad gives the condition to the bar you edit (the one
  whose steps the pads show).
- **A:B counts the passes of that bar.** Each time the bar comes back is one pass, so with a phrase
  of four bars, `1-2` on a step of bar 2 plays every other time the phrase reaches bar 2. A bar on
  side A and the same bar on side B count separately.
- A side or pattern with no bar sequence uses the conditions of bar 1.
- **A new bar has no condition**, even when it plays the pattern's own steps. The bar chain's
  expand (side + tap LAST STEP: steps or bars) and the copy of a side to the other (both ways) carry the conditions with the
  steps.
- Shortening a side keeps the conditions of the hidden bars, as it keeps their steps.
- While TAP is held, the display shows the condition instead of the bar number.

## With the per-instrument length

- An instrument with its own length takes the condition of **the step it really plays**, not of
  the pattern position.
- Its A:B counts **its own loops**: with a length of 12, `2-2` plays on its 2nd, 4th, ... loop,
  whatever the pattern does.
- Instruments without a length follow the pattern's passes.
- With the bar chain as well, the conditions are those of the bar that plays. An instrument with
  a length counts its loops from Start, through the bar changes.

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
| `0x60019F38` | `bl FUN_60016D00` (screen tick, every 50 ms) | `bl cond_tick` | panel |
| `0x600104A8` | literal `0x60280988` (RTOS pool start) | `0x60290988` | boot |

**Shared hooks in the combined builds.** The other mod keeps its sites and calls `cond` where it
called the firmware (built with `-DWITH_COND`): `poly_trig` -> `cond_trig`, `poly_run` ->
`cond_run`, `chain_press` -> `cond_press`, `chain_release` -> `cond_release`, `chain_led4` ->
`cond_led4`. The dial, the screen tick and the pool literal stay `cond`'s own. `cond` reads the
bar from `chain_play_bar` / `chain_edit_bar` (`-DWITH_CHAIN`) and the length and advance count
from `poly.c` (`-DWITH_POLY`). `chain_play_bar` is the bar the chain last put in the player, or
the bar selected since then.

**Shared state** (DEVELOPING.md section 3). The panel writes the condition table one byte per
step; the sequencer only reads it, and only once it is loaded. `cond_last` (last step played),
`cond_pass` (one pass count per variation and bar) and the
random counter are words changed atomically, because the restart on the fly runs the tick
in the panel task. `cond_mute`, the decision a flam hit reuses, is one word stored at each
advance. The current pattern is read from RAM (Setup[2]). The flash is read and written by
`cond_tick` (panel) only: no flash access from the sequencer.

**A new pass** is an advance to step 1 from another step. The pass counts are kept from 1 to 840,
the smallest number that every B from 2 to 8 divides.

**Instrument order.** The table follows the pattern step rows (`Setup[7] - 4`). Rows 5 and 6
drive the player masks 6 and 5 [code: checked in emulation with `FUN_6000E152`].

**Memory.** Code and small variables are in the application image from `0x60283200` (about
3.5 KB). The table, 16 patterns x 8 bars x 2 variations x 11 instruments x 16 steps = 45056 bytes,
is patch RAM right after them (section `.ram_cond`, not part of the image, filled from flash). Both
are below the moved RTOS pool start `0x60290988` (the method of the bar chain,
[FINDINGS.md](FINDINGS.md) section 12). Patch RAM holds garbage at power on: no condition applies
and no gesture writes until the table is loaded.

## Storage

`patches/cond/store.c`, rules of [DEVELOPING.md](DEVELOPING.md) section 7.

**Place.** Flash `0x3C2000`-`0x3D9FFF`, twenty-four 4 KB blocks of sixteen 256-byte slots, below
the bar chain's log. Roland's file only holds `0xFF` padding there, and every file that
`tr8patch.py` or the web flasher builds now ends its update range at block `0x3B9` (below the
log of the lock and recall, KITLOCK.md; `0x3C1` before it). [hyp: nothing
in the firmware uses that range; it is above the last application module, which ends at
`0x2F4000`, and below the user area at `0x3E0000`.]

**Record.** One slot: magic `CND2`, 32-bit sequence number, key ((pattern x 8 + bar) x 2 +
variation, 256 keys), checksum (FNV-1a), then the 176 condition bytes of that pattern, bar and
variation (192 bytes, inside one flash page). The newest valid record of a key wins. Removing the
last condition writes a record of zeros. A build without the bar chain uses bar 1 only, with the
same keys, so changing build keeps the conditions.

**Ring.** One block is kept erased. When the head block is full, the head moves to the erased
block, then the block with the fewest current records is reclaimed: they are copied to the head,
and only then the block is erased. 256 keys in 23 blocks (368 slots) always leave room. A cut
during a reclaim is finished at the next save. If many cuts in a row filled the head with torn
slots, the head (which then holds only copies) is erased and the reclaim starts again.

**Load.** At the first screen tick, every slot is read and checked. A byte outside the list of
conditions is dropped. Until then the gestures do nothing.

**Write.** One record per screen tick, read back after programming. A failed write changes no
index, keeps the key dirty and shows `FAIL`.

**The firmware's own store.** The firmware writes its patterns and settings from the system task
(priority 20), which the panel task preempts, and the flash primitives have no lock
([FINDINGS.md](FINDINGS.md) section 6). `store_tick` does not touch the flash while the store's
busy byte `0x6027F558` is set; it tries again at the next tick. [code]

**What is lost, and when** (rule 6). Patterns and kits are not touched by this patch.

| Event | Conditions |
|---|---|
| Power off after TAP is released | Kept |
| Power off with TAP still held, or with the Pattern Lock on | The changes not yet written are lost; older ones are kept |
| Power off right after a bar expand or copy | The copies of conditions not yet written are lost (one record per 50 ms: under a second in the usual case) |
| Power cut while saving | The record being written keeps its old value; every other record is kept |
| A write the chip drops | Kept in RAM, `FAIL` shown, tried again at the next TAP release |
| Flash a build made by this version of the patcher or later, with conditions | Kept, whatever the other mods |
| Flash such a build without conditions | Kept in flash, not used. Edits made to the bars meanwhile do not move them |
| Flash a build made by v1.1 or earlier, or by another tool whose range reaches `0x3C2` | Lost |
| Flash stock firmware, or a Roland firmware update | Lost |
| USB backup and restore | Not in the backup: a restore does not bring them back |

The test builds made before 2026-11-28 (four blocks at `0x3D6000`, magic `CND1`) used another
place: conditions saved with them are not read.

## Limitations

- The pads do not show which condition a step has: turn the dial until it blinks. `TAP + pad`
  with the dial on `OFF` removes any condition.
- While TAP is held the pads do not show the play cursor.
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

`tests/emu_cond.py` runs on `cond` and on every combined build (`--payload`). It runs the
firmware's own step trigger through the hook, the pad gestures
through the firmware's press dispatch and TR-REC pad handler, CLEAR + instrument through its
button handler, and the dial from its encoder event handler. It does not show that the encoder
event or the TAP button behave on the unit as assumed. On a build with the per-instrument length
it goes through `poly_trig` and checks the step and the loop count of an instrument with a length.

`tests/emu_chain.py`, on the four builds with the bar chain, checks the conditions per bar: each
bar's own conditions and pass count during playback, the bar edited by TAP + pad, the pad display,
expand and copy, and the bars after a power cycle. The other mods' tests run on every combined
build too.

The storage tests run the firmware's own flash drivers on the flash model of `tests/periph.py`:
power cut during and after every program and erase of a run with reclaims, cuts in a row during
one reclaim, dropped programs, bad slots, sequence wrap, a full ring, the busy byte and the
Pattern Lock. They do not show the chip's behaviour or the timing on the unit.

## Hardware test 1 (no result per check)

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

## Hardware test 2: saving (no result per check)

| # | Action | Expected | If not |
|---|---|---|---|
| 1 | Flash, switch on | Normal start, no freeze | Recover with step [1] at power-on |
| 2 | Set `1-2` on a BD step, release TAP, wait 2 s, power off and on | The condition is there (TAP: red pad) and plays | Note whether `FAIL` appeared |
| 3 | The same with a B step and on another pattern | Both come back | - |
| 4 | Set and remove conditions while playing | No gap in the sound, no freeze of the panel | Note when it happens |
| 5 | About 60 changes, one TAP release each (crosses a block erase) | No gap, no `FAIL`; all there after a power cycle | Note the change at which it happens |
| 6 | Write a pattern change (PTN SELECT), and release TAP at the same moment | The pattern and the conditions are both saved | Note which is lost |
| 7 | Turn off a step that has a condition, power cycle, turn it on | No condition | - |
| 8 | Send Start by MIDI right after power on, without touching the panel | The conditions play | - |
| 9 | Pattern Lock on, set a condition, power cycle | Gone; the older ones are there | - |
| 10 | Flash the same file again | Conditions kept | - |

## Hardware test 3: combinations and bars (reported working, 2026-11-29)

Flash `motion-poly-chain-cond` (all mods). Use patterns you can change.

| # | Action | Expected | If not |
|---|---|---|---|
| 1 | Switch on, play patterns for a few minutes, change patterns and kits | Normal start and sound, no freeze | Recover with step [1] at power-on |
| 2 | Checks 2-8 of "Hardware test 1" on a pattern with no bars | As with `cond` alone | Note what differs |
| 3 | A + pads 1, 2 (two bars). `2-2` on a BD step of bar 1 only | That step on the 2nd, 4th time bar 1 plays; bar 2 has no condition | Note the bar and the passes |
| 4 | `1-2` on a step of bar 2, play | Every other time bar 2 comes back | Same |
| 5 | While TAP is held, check the display and the pads; then A + pad to change bar | The condition on the display (not `A1-2`); pads of the bar edited | Note what the display shows |
| 6 | A + tap LAST STEP (bars 2 -> 4), then look at bar 3 with TAP | Bar 3 has the conditions of bar 1 | - |
| 7 | A + B + tap LAST STEP, then look at side B | Same conditions as side A | - |
| 8 | CH: length 12 (LAST STEP + CH + pad 12), `2-2` on CH step 1, pattern of 16 | CH step 1 every 24 steps, from the 13th | Note the steps that sound |
| 9 | Record a knob motion while conditions play | Both at once | - |
| 10 | Wait 2 s, power off and on | Bars, lengths and conditions are back | Note which is lost, and any `FAIL` |
| 11 | Edit chained bars while the TR-8 saves (edit a pattern, then A + pad at once) | No `FAIL`, nothing lost | - |
| 12 | Flash another combination with conditions (for example `cond`) | Conditions of bar 1 kept | - |

## History

- Test build, emulation tests pass.
- First run on the unit (2026-11-28): TAP held + SCATTER shows the list on the display, and the
  conditions set with TAP + pad are heard (the user's report; the checks of test 1 were not gone
  through one by one). A visual cue while TAP is held was asked for.
- Pads show the conditions while TAP is held (`cond_led4`), and pressing TAP shows the dial's
  value. Emulation tests pass.
- Second run on the unit (2026-11-28): reported as working perfectly.
- Conditions saved in flash (`store.c`). Emulation tests pass.
- Third run on the unit (2026-11-28), with saving: reported as working (no check-by-check report
  of test 2).
- 2026-11-28: conditions per bar with the bar chain, per-instrument loops with poly, the seven
  combined builds, the web flasher entry. The log moved to twenty-four blocks at `0x3C2000` (256
  keys) and the table to patch RAM. Emulation tests pass.
- Run on the unit (2026-11-29) with the test files `motion-poly-chain-cond` and `cond`: the user
  reported that everything works.
