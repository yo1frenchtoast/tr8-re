# Motion v2: step locks and motion per pattern

Record knob and fader moves per step, as [motion recording](MOTION.md) does, and also set a value
on one step without playing: in TR-REC, hold a step pad and turn a control. Each pattern has its
own motion, and it is kept in flash. The owner's idea (2026-12-11), as a step automation with
more detail than the live recording.

Status: **experimental**, in `main` and in the web flasher since 2026-12-16 (the owner's choice).
Builds 43 and 44 ran on the owner's unit (2026-12-12) and found a lock played one step late; the
fix (build 45) passes in emulation and is **not yet checked on a TR-8**. If a lock plays on the
wrong step, or anything else goes wrong, please [open an issue](https://github.com/yo1frenchtoast/tr8-re/issues) with the gesture, the
step and what you heard. It is a separate patch, `motion2`, that does not combine with `motion`
(v1); it replaces motion v1 once it has passed its tests on a unit.

## Use

| Gesture | Result |
|---|---|
| TR-REC mode, press and release a step pad quickly | The stock step toggle (at the release) |
| TR-REC mode, hold a step pad and move a control | The value is stored on that step (the variation shown, A or B); the step is not toggled. Several pads held: on each of them. Stopped or playing |
| TR-REC mode, hold a step pad for 300 ms or more | The step is not toggled at the release (a lock without a move does nothing else) |
| Hold **TR-REC** while the pattern plays and move a control | The value is stored at the current step (live recording, as motion v1) |
| Hold **CLEAR** and move a control | The motion of that control in this pattern is erased (A and B) |
| Pattern playing, a step without a value | The control has its own value back: a value changes its step only |
| Release the pads, release TR-REC, or stop | The controls they changed have their own value back |
| Move a control with no button held | Its own value changes; its motion stays |
| Change pattern | The motion of the new pattern plays |
| Power off | The motion is kept: each pattern is written 2 s after its last change |

- A step pad with a modifier held (TR-REC, LAST STEP, CLEAR, a mode or an instrument button)
  acts at once, as stock (weak step, flam, length).
- A short press now toggles the step at the release, not at the press: the delay is the time the
  pad is held. The owner's choice (2026-12-11): a short press stays the stock gesture, a long press
  or a move is the wish to set a value.
- All 49 controls, 16 steps x 2 variations, as motion v1.
- Unlike motion v1, a recorded value does not stay after its step. The first unit test (build 43,
  test 5) showed that a lock changed the control for the whole pattern; build 44 puts the
  control's own value back on the next step without a value.
- The physical knob stays where the hand left it. The next move of the knob sets the value from
  its position, as after a pattern change.

## How it works

| Site | Original | New | Task |
|---|---|---|---|
| `0x600138C8` in the control-event handler `0x60013892` | `bl FUN_60013242` | `bl m2_knob` | panel [code] |
| `0x60009862`, `0x60009808` (per step) | `bl FUN_6000978E` | `bl m2_step` | sequencer [unit for motion v1] |
| `0x6007B718`, TR-REC screen vtable word +0x18 (press) | `FUN_6004C2D0` | `m2_press` | panel [code] |
| `0x6007B71C`, TR-REC screen vtable word +0x1C (release) | `FUN_6004C21C` | `m2_release` | panel [code] |
| `0x60019F64` in the screen tick `FUN_60019F2A` | `bl FUN_60008C98` | `bl m2_tick` | panel, every 50 ms [code] |
| `0x600104A8`, RTOS pool start | `0x60280988` | `0x602A0988` (the add-on region) | boot |

FINDINGS.md: "The TR-REC screen: a step pad toggles on press", section 12 (add-on region).

- **Space.** `patches/motion2/` in 36 KB of the add-on region after efx and fxcc,
  `0x60290A88`-`0x60299A87` (`MOTION2_IMAGE`; free space for new add-ons follows): 2754 bytes of code at `0x60290A88`,
  then 31185 bytes of data from `0x6029154C` (the tables `m_val[16][49][32]`, `m_mask[16][49]`,
  the 2 KB flash buffer).
- **Press.** `m2_press` takes a bare step pad press in TR-REC mode (Setup[0] = 0) and keeps the
  toggle back; any other press goes to `FUN_6004C2D0` at once.
- **Release.** `m2_release` calls `FUN_6004C2D0` for the kept-back pad (the stock toggle) when it
  was held less than 6 ticks and no control moved, then the stock release in every case.
- **Lock.** `m2_knob`, with kept-back pads in TR-REC, stores the value on each held pad's step
  (side `FUN_60018D7A`), marks them as locks, then gives the event to the screen as before.
- **Replay.** `m2_step` runs before the stock per-step function, so before the step plays its
  notes. For each control with a value at this step it writes the sound parameter (area 1,
  slot 0: BD TUNE = id `0x45`, ...; FINDINGS section 10) with the firmware's parameter write
  `FUN_6000F9E0` / `FUN_6000FA2C` / `FUN_6000FA20`, as the stock CC path does after a knob move
  (`0x60006F3E`, FINDINGS section 6) and as `fxcc` does in the MIDI receive task. Its write
  context (0x148 bytes) is a static variable, not on the sequencer's 1 KB stack. VOLUME,
  SHUFFLE and FINE have no such parameter: their values are posted as control events (panel
  task, 40-90 ms late).
- **Own value.** `m_base[id]` follows the panel's value of the control (`TR8_CTRL_VALUE`,
  `0x6014894C`) in each tick, which a direct write does not change; not while the hand sets a
  lock or records, and not while a posted value has not come back. A move with no button held
  sets it. `m2_step` writes it on the first step without a value after a step with one; the
  tick posts it when the pads or TR-REC are released and when the sequencer stops.
- **Live recording, erase, replay:** motion v1's rules (MOTION.md), on the tables of the pattern
  in use: Setup[2] in the panel task, the same word read directly (`0x60143DC4`) in the sequencer
  task, as the conditional trigs do.
- **Tick.** Counts the held time of the kept-back pads, drops them when the mode is no longer
  TR-REC, then runs the store, then calls `FUN_60008C98` and returns its value.

## Tasks

- Panel task: `m2_knob`, `m2_press`, `m2_release`, `m2_tick` (and every flash access).
- Sequencer task: `m2_step`. It reads the tables and `m_base`, writes `m_last`, `m_on`,
  `m_hold`, its write context and `s_cnt`/`s_val` (posted values), and writes sound parameters
  through the firmware's parameter write (also used by the MIDI receive task: `fxcc` and the
  stock CC receive).
- `m_on` is written by the sequencer task while it runs and by the panel task while it is
  stopped. At the start or the stop a lost update puts the own value back one step late or twice.
- Two tasks write `m_hold`, `m_pend` and `m_pendval` (bytes), as in motion v1: a lost update delays
  or repeats one replay. The tables are written by the panel task only.
- No flash access from the sequencer task, and none while the firmware's own store is writing
  (busy byte `0x6027F558`).

## Storage

`patches/motion2/store.c`: the log of the pattern memory (KITLINK.md "Storage") with its own place,
keys and record size. DEVELOPING.md section 7:

- **Place.** Flash `0x3AE000`-`0x3B9FFF`: twelve 4 KB blocks of two 2 KB slots, below the pattern
  memory's log. Roland's file holds `0xFF` padding there. Every file that `tr8patch.py` or the
  web flasher builds now ends its update range at block `0x3AD` (`KEEP_FROM = 0x3AE`).
- **Record.** Magic `MTN2`, sequence number, key (pattern 0..15), FNV-1a checksum, the 49 slot
  masks, the 49 x 32 values: 1780 bytes. A slot starts on a page, so the firmware's program
  writes whole pages. The newest valid record of a key wins.
- **Ring.** One block is always erased; when the head fills, the block with the fewest current
  records is reclaimed (its records copied first, then it is erased). A cut during a reclaim is
  finished at the next save.
- **When.** A changed pattern is written after 40 ticks (2 s) without a control event, one record
  per tick. Not while the Pattern Lock (System `0x27`) is on: the motion stays in RAM and is
  written when the lock is off.
- **Checks.** A record is used only with its magic, a key in 0..15 and its checksum. The pattern
  in use is used only in 0..15. Sequence numbers are compared as a signed difference (wrap).
- **Failed write.** Read back after each program and erase. A failed one changes no index, the
  pattern stays marked, `FAIL` is shown, and it is tried again at the next change. RAM is not
  changed by a write.

| Event | Motion |
|---|---|
| Power off | Kept, as 2 s after its last change |
| Power cut while writing | The record being written keeps its old value; every other record is kept |
| Pattern Lock on, then power off | The changes made meanwhile are lost |
| A write the chip drops | Kept in RAM, `FAIL` shown, tried again at the next change |
| Flash another build of this version or later | Kept; a build without motion2 ignores it |
| Flash a build of v1.6 or earlier, or Roland's file | Lost (their update range covers `0x3AE000`-`0x3B9FFF`) |
| Copy or clear a pattern on the panel | Not copied or cleared: the motion stays with the pattern number |
| USB backup | Not in it |

## Tests

`tests/emu_motion2.py` (in `run_all.sh`, alone and on `poly-chain-cond-kitlink-kitlock` +
`efx-fxcc` + `motion2`): the unit's bug 43/5 (a lock changes its step only), short and long presses, a lock while held, two pads in B, modifiers
and other modes going to the stock handler, a pad dropped when the mode changes, live
recording, erase, one motion per pattern, the write after 2 s, reload after a power cycle, the
Pattern Lock, a power cut at each of the flash operations of 30 saves across reclaims, a write
that the chip drops. `tests/check_addon.py`: motion2 with efx-fxcc on the fullest build, and
refused with motion v1.

## Hardware test

Build 43 (2026-12-12): flashed; the motion2 code read back by the monitor is the same as the
payload. Test 5 failed: a lock set while playing changed the control for the whole pattern.
Fixed in build 44 (own value back after the step, emulation test "bug 43/5").

Build 44 (2026-12-12): test 5 failed again. The monitor showed the right values on the right
steps (BD TUNE 0 at step 9, 246 back at step 10), but the posted value went through the panel
task and the internal MIDI queue and reached the parameter 40-90 ms after the step: the note
of step 9 played with the old value and the note of step 10 with the lock (the owner heard it
on step 10). Fixed in build 45: a direct parameter write before the notes (emulation test "bug
44/5"). Then: to do. Build `poly-chain-cond-kitlink-kitlock` + `efx-fxcc` + `motion2` (with the monitor for
the reads).

## Limitations

- The bar chain's bars share the motion of their pattern (one set of 16 x 2 steps per pattern).
- No light shows which steps have a lock yet.
- The motion of a pattern is not in its USB backup.
