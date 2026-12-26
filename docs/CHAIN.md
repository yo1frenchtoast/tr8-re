# Bar chain: up to eight bars per pattern, a sequence per variation side

Designed and written by Andrei Dabrakou ([andrdobr666](https://github.com/andrdobr666)),
[pull request #1](https://github.com/yo1frenchtoast/tr8-re/pull/1).
The copy between A and B, both ways, was requested by [Marizu](https://github.com/Marizu)
([issue #6](https://github.com/yo1frenchtoast/tr8-re/issues/6)).

Play a pattern as **up to eight bars**, each with its **own A and B step set**. Hold VARIATION A
and press pad 1..8 to pick a bar and its A side, hold VARIATION B and press pad 1..8 for the same
bar on its B side. A bar that has not been recorded is the pattern itself (its A steps on the A side,
its B steps on the B side), so a pattern sounds exactly as before until a bar is edited.

Each side plays its bars in order: **A plays bars 1..Na with the A steps, B plays bars 1..Nb with
the B steps, and A+B plays the A sequence and then the B sequence.** A side's length is the
highest bar selected on that side (1..8), so A can be a two-bar phrase while B is eight bars. A
side that was never selected stays stock.

Every pattern has its own eight bars and its own two lengths. Switching pattern switches the
phrases; nothing is carried from one pattern to another and nothing is overwritten.

Status: the tenth build (standalone) — eight bars per side, the shrink gesture, the step view
following the bar that is playing — **passed on a real TR-8** (hardware test below). The current
build moves the code and the bar index out of the developer-dump region and into the application
image, so the chain **combines with `motion` and `poly`** and appears in the web flasher next to
them; it also carries the review fixes described in the test history (twelfth build). The image
build **works on a real TR-8** too: `motion-poly-chain` booted and the chain worked with motion
and poly on the unit (see "Hardware check for the image build"). The expand and copy A to B
gestures (fourteenth build) **work on a real TR-8** too (2026-11-15). The copy B to A and the gesture
that starts with LAST STEP (twentieth build) **work on a real TR-8** too (2026-12-26). Like the other
patches it is built from your own copy of Roland's v1.61 file.

## Use

```sh
python3 -I tools/tr8patch.py TR8_UPD.BIN TR8_UPD_chain.BIN --patch chain
```

Flash as described in [UPDATE.md](UPDATE.md) (back up first). The chain is a module like the
others: it no longer uses the developer-dump region, so it can be built together with motion and
poly, and the web flasher offers every combination. The `--patch` names are the same as in
`tools/tr8patch.py --list`:

| Command | Firmware |
|---|---|
| `--patch chain` | bar chain |
| `--patch motion-chain` | bar chain + motion recording |
| `--patch poly-chain` | bar chain + per-instrument length |
| `--patch motion-poly-chain` | all three |
| `--patch motion`, `poly`, `motion-poly` | the other patches, unchanged |

| Gesture | Result |
|---|---|
| Hold **VARIATION A**, press pad 1..8 | Bar *n* becomes the bar being edited, on its **A** steps, and the A side becomes at least *n* bars long. The display shows `  A1`..`  A8` |
| Hold **VARIATION B**, press pad 1..8 | The same bar on its **B** steps; the B side becomes at least *n* bars long. The display shows `  B1`..`  B8` |
| Hold **A + CLEAR**, press pad 1..8 | The A side becomes **exactly** *n* bars long, so it can shrink; the B side is untouched. The display shows `  A1`..`  A8` |
| Hold **B + CLEAR**, press pad 1..8 | The same for the B side. The display shows `  B1`..`  B8` |
| Hold **A + B**, press pad 1..8 | Both sides are *n* bars long (extend or shrink). The display shows `AB 1`..`AB 8` |
| Hold **A + B + CLEAR**, press a pad | Both sides back to stock (no bar sequence). The display shows `AB--` |
| Press **A** (no pad) | Play the A sequence: bars 1..Na, A steps |
| Press **B** (no pad) | Play the B sequence: bars 1..Nb, B steps |
| Press **A + B** (no pad) | Play the A sequence and then the B sequence, wrapping |
| Hold **A**, tap **LAST STEP** | **Expand** side A: a one-bar side shorter than 16 steps doubles its steps (display `A  8`, `A 16`); otherwise the bars double (`A b2`, `A b4`, `A b8`). See "Expand and copy A to B" |
| Hold **B**, tap **LAST STEP** | The same for side B (`B 16`, `B b4`, ...) |
| Hold **A + B**, tap **LAST STEP** | **Copy A to B**: in each of A's bars the B steps and LAST_B become a copy of the A ones, and B gets A's length. The display shows `AB 1`..`AB 8` |
| Hold **LAST STEP**, hold **B**, tap **A**, release LAST STEP | **Copy B to A**: the same the other way, the side you hold goes to the side you tap. The display shows `BA 1`..`BA 8` |
| Hold **LAST STEP**, hold **A**, tap **B**, release LAST STEP | **Copy A to B**, as A + B + tap LAST STEP |

A side's length is the highest bar selected on it, so `A + pad 3` gives A three bars and `B + pad 2`
gives B two. Selecting a lower bar again does not shrink that side; use `A + CLEAR + pad n` (or
`B + CLEAR + pad n`) to set one side to exactly *n* bars — that is how a phrase is shortened — or
`A+B + pad n` to set both sides to *n*, and `A+B+CLEAR + pad` to reset them. A bar that is cut off
this way is not erased: the log still has it, so growing the side again brings it back. A side that
has never been selected stays stock:
on the panel, A with no A bars loops the working copy's A side exactly as before. Bars that were
never selected are the pattern's own steps.

Selecting a bar does not depend on the transport: with the machine **stopped**, `A + pad 2`
loads bar 2 into the working copy and redraws the step view at once, so the step pads and TR-REC
edit bar 2; `A + pad 1` stores bar 2 and switches to bar 1, and `A + pad 2` brings it back. The
selection is also a **jump**: the playhead moves to that bar, so while playing the next bar
boundary plays the selected bar (instead of the next one in the order) and the sequence carries
on from it, and while stopped the next start begins at that bar. A bar the side does not have
clamps to its first bar, and switching pattern puts the playhead back on bar 1. The
load sets the screen's "repaint the step view" bit (`0x04` in the halfword at `0x60149B8C`), which
the panel dispatcher serves on its next pass; see the note on the hardware freeze below. That is
the panel's screen object, not the Setup database `0x60149F38` — see
[FINDINGS.md](FINDINGS.md) section 11.

While the machine **plays**, the step view follows the bar that is playing: the step pads and
TR-REC show that bar, so a step recorded during playback lands in the bar you hear, and the view
moves on by itself at every bar boundary. Stopped, the view stays on the bar you selected. The
follow itself writes no flash: a bar nobody edited is never rewritten, so leaving it at a bar
boundary costs nothing (see Storage).

The pads only ever choose a bar 1..8; pads 9..16 stay ordinary step pads and LAST STEP + pad
still sets the pattern length (the poly gesture), because LAST STEP wins over A/B in the patch.

### Expand and copy a side

**Expand** is "copy and append": the side's content is copied after its end, so the side doubles.

- A side of **one bar** (or no sequence) whose LAST is below 16 **doubles its steps** in bar 1:
  with *L* steps, steps 1..*c* are copied to *L*+1..*L*+*c*, *c* = min(*L*, 16 - *L*), and LAST
  becomes *L* + *c*. So 4 -> 8 -> 16, and 12 -> 16 copies steps 1-4 to 13-16. Every row doubles,
  accents and flams included (they are step rows). The other side and the weak accent (a Ptn2
  parameter) are not touched. The display shows the new number of steps (`A  8`, `A 16`).
- Otherwise the **bars double**: with *n* bars, bars 1..*c* are copied to *n*+1..*n*+*c*, *c* =
  min(*n*, 8 - *n*), and the side becomes *n* + *c* bars long. So 1 -> 2 -> 4 -> 8, 3 -> 6, and 5
  -> 8 copies bars 1-3. Only the side's half of each bar is copied (its steps and its LAST); the
  other side's half and the scale of the destination bar are kept. The display shows `A b4`.
- A side of 8 bars is full: the display shows `FULL` and nothing is written.
- The copy takes the bar as it plays now, unsaved edits of the bar in the working copy included.
  Hidden bars past the old length (from an earlier shrink) are overwritten, as on other machines.

**Copy A to B** (A + B + tap LAST STEP): with no sequence on either side, the pattern's B steps and
LAST_B become a copy of the A ones (`AB 1`). With a sequence, each bar 1..Na gets B = A (a pattern
with no A sequence counts as one bar), and B gets A's length (`AB n`). B bars past Na stay in the
log, hidden, as after a shrink.

**Copy B to A** is the same with the sides exchanged. Its gesture starts with LAST STEP: hold LAST
STEP, hold the side to copy, tap the other side; the copy runs when LAST STEP is released (`BA n`,
or `AB n` with A held and B tapped). The copied side's own length does not change.

- The first variation button must still be down at the tap. A then B, one after the other, only
  changes the side, as in stock, so looking at the two lengths with LAST STEP held copies nothing.
- Any press after the tap cancels it: **LAST STEP + A + B + pad still sets the last step**, also
  when A and B are released before the pad. With A+B selected the stock setter `FUN_6001B8D6` writes
  one side only: the side being edited, or the one that plays [code]. That is why the copy waits for LAST STEP and does not
  run when the tapped button is released.
- The two variation presses reach the firmware, so A+B is selected after the copy.

**The gesture of the expand and of A + B + LAST STEP.** LAST STEP pressed while A and/or B is held
arms it; it runs when LAST STEP is released. Any other press in between cancels it, so **A/B + LAST STEP + pad keeps its meaning**
(the pattern's last step, or with an instrument held the poly length). The press of LAST STEP
still reaches the firmware, so the LAST STEP view shows as usual. Holding A, B or A+B also selects
that variation, as it does for every A/B gesture.

**Saving.** A step doubling and a copy with no sequence go through the firmware's own setter
(`FUN_600186FA` on the Ptn database `0x6007ED24`, [FINDINGS.md](FINDINGS.md) section 6), so the
pattern is marked changed and saved by the normal path: the stock commit with no sequence, the log
(as bar 1) with one. Bar 1 is loaded into the working copy first if another bar was selected. A
bar doubling and a copy with a sequence write each changed bar to the log first and change the
length only when every write was read back. A bar whose new content is the pattern's own (no
entry, nothing to change) is not written. If the chip refuses a write the display shows `FAIL`
and the length stays as it was. After an expand, the bars already written are hidden past the
length; after a copy, the destination bars already written have the copy. The retry finishes both.

With [conditional trigs](COND.md) in the same build, each bar has its own conditions: expand and
the copy of a side carry them with the steps ([COND.md](COND.md) "With the bar chain").

## A typical session

1. On pattern 1, hold **A** and press pads **1, 2, 3, 4** in turn: the panel selects bar 1, 2, 3,
   4, each on its A side, and the A side becomes four bars long. The display confirms each bar.
   Pads **5..8** work the same way if the phrase needs more than four.
2. With TR-REC, record different steps into bar 1 and bar 2. Selecting a bar loads its content, so
   each bar keeps its own steps.
3. Hold **B** and press pad **1, 2**: the B side becomes two bars long. Record its steps.
4. Press **A**: the A bars play in order and wrap. Press **B**: the two B bars play. Press
   **A + B**: the A sequence plays, then the B sequence. Hold A or B to see that side's bar row.
5. Select pattern 2: it has its own bars and its own two lengths. Pattern 1's bars are
   unchanged; select pattern 1 again to hear them.

## Behaviour

- **Up to eight bars per pattern.** Bars are numbered 1..8 by the pad; pads 9..16 do not select
  bars. Four bars were the first limit, because the length first lived in a 4-bit Ptn2 nibble;
  the eight-bar row still fits the nibble (and the entry's bar field), so the limit is now the
  pads: 8 bars x 2 sides is a 16-bar phrase of 256 steps.
- **A and B are independent step sets of the same bar**, not the pattern's stock pair: a recorded
  bar has its own 26 step rows for A and for B, plus its own LAST_A/LAST_B. Both sides are
  recordable.
- **Unrecorded bars are the pattern.** A bar with no saved content plays area 4 slot *pattern+1*
  (the pattern's own steps) on the selected side. With no bar recorded, the pattern is stock.
- **Each side has its own length and plays its own bars.** Na and Nb live in the pattern's own
  Ptn2 parameter (below). A plays bars 1..Na with the A steps, B plays 1..Nb with the B steps, and
  A+B plays the A sequence then the B sequence. A side whose length is 0 is never selected: with
  the panel on that side the stock variation runs, and A+B plays only the other side. `A + pad n`
  only grows a side; `A + CLEAR + pad n` sets it to exactly *n*, so a phrase can be shortened. A
  bar above a shortened side's length is hidden, not erased: its content stays in the log and
  returns if the side grows again.
- **A plain pattern change never rewrites a sequence.** Each pattern's bars and lengths are its
  own.
- **Every sequence starts at bar 1** on a sequencer start and advances one bar per pattern wrap;
  the A+B sequence wraps from the last B bar back to the first A bar.
- **TR-REC edits the bar the step view shows: the selected one, or while playing the one you
  hear.** Selecting a bar loads its steps into the working copy (area 4 slot 0) and applies them
  to the sound; the stock step pads, TR-REC, LAST STEP and CLEAR then work on that bar. During
  playback the step view follows the playing bar instead (`chain_view`, below), so the bar on the
  pads is always the bar being heard. The load marks the panel's step view for a
  repaint (`0x04` in the screen object's bit word), so the screen redraws the newly selected bar
  on its next pass instead of waiting for some other change; selecting another bar stores the one
  you leave, and leaving a bar nobody edited writes nothing. The repaint is deliberately deferred:
  an earlier build called the firmware's synchronous "slot 0 changed" notification
  (`FUN_60010148(dispatcher, {0, 4})`) from inside the button dispatch, which froze the unit (see
  the hardware note below).
- **A bar carries its steps, its LAST_A/LAST_B and its scale.** The scale is in the log entry, so
  a scale change is kept with the bar (the redirected save never writes the pattern slot).
  Weak accents and flams are area-6 parameters and stay with the pattern, shared by its bars.
- **A pattern change selects bar 1** of the new pattern and, on the next pad press or restart,
  loads its content.
- **Power off and on keeps the bars and the lengths**; the log is flash and is rescanned on the
  first use, and the lengths are ordinary pattern parameters. **Flashing a patched build keeps
  the bars** (the patcher ends the update's block range below the log, see "Storage"); Roland's
  own update file erases the log (but not the lengths), and the bars then fall back to the
  pattern's own steps.
- **A bar select is a jump.** `A/B + pad n` moves that side's playhead to bar *n*: while the
  machine plays, the next bar boundary plays bar *n* and the sequence continues from it; while it
  is stopped, the next start begins at bar *n*. Selecting the bar that is already playing repeats
  it once at the next boundary. A fresh patch state and a pattern change start at bar 1, and a
  bar the side does not have clamps to its first bar.
- The display confirms each gesture. While VARIATION A or B is **held**, the pads become that
  side's bar row: the bars the side has are green, the bar at that side's head is yellow (it
  is the bar being played, or, stopped, the bar last selected on that side), and the remaining
  pads are off, so only that side's bars are lit. A side with no sequence shows pad 1 steady
  green (the pattern itself) and nothing else, so it does not look like a one-bar sequence,
  whose pad 1 is the yellow head: on the unit both used to show pad 1 steady yellow, stopped and
  playing (issue #2). This works in
  every screen (sequencer, PTN SELECT, TR-REC, ...) and after a pattern change. Releasing the
  button gives the pads back to whatever the screen was showing (A+B keeps the length gesture and
  leaves the pads stock). A save the flash chip refused shows **`FAIL`** instead of the bar
  number (see Storage).
- **While a pattern with a sequence plays, the display shows the bar that plays and the length of
  its side** (`A1-4` = bar 1 of the four A bars, `B2-2`), once per pass. When the firmware shows something else (the tempo while it is changed,
  a knob value), the next pass brings the bar back. It is not written while A or B is held (the
  gestures show their own text), and a `FAIL` stays until the next button press. A pattern with
  no sequence keeps the stock display. When the bar no longer applies (a change to a pattern with
  no sequence, or a stop), `chain_view` sets the screen's text bit `0x40` once, so the display
  returns to its normal value instead of keeping the last bar (issue #2: `B1-2` stayed after a
  change from a chained pattern to an empty one; fixed, [unit]).
- The bar number (`  A1`) is only the confirmation of the pad press. Releasing VARIATION A or B
  calls the firmware's own repaint helper `FUN_60051E20` (`0x44` on the panel object
  `0x60149B8C`), so the panel redraws its pads and its own numeric text on the next pass and the
  display returns to its normal view instead of staying on the bar
  ([FINDINGS.md](FINDINGS.md) section 11).

## How it works

| Site | Original | New |
|---|---|---|
| `0x60009614` in `FUN_600095F0` | `bl FUN_6000E404` (apply `VARI`) | `bl chain_var` |
| `0x600098CA` in `FUN_6000989C` | `bl FUN_600095F0` (pattern wrap) | `bl chain_wrap` |
| `0x60016C44` in `FUN_60016C08` | `bl FUN_60016386` (paint the step pads) | `bl chain_view` |
| `0x60013842` in `FUN_600137DE` | `bl FUN_60013B34` (press dispatch) | `bl chain_press` |
| `0x600137D2` in `FUN_6001377C` | `bl FUN_60013B56` (release dispatch) | `bl chain_release` |
| `0x60017748` in `FUN_6001773A` | `bl FUN_6004BB4C` (raw LED setter) | `bl chain_led4` |
| `0x6001776C` in `FUN_6001774E` | `bl FUN_6004BB4C` (palette LED setter) | `bl chain_led4` |
| `0x60017E18` in `FUN_60017E08` | `bl FUN_6004BB4C` (raw setter copy) | `bl chain_led4` |
| `0x60017E3A` in `FUN_60017E1E` | `bl FUN_6004BB4C` (palette setter copy) | `bl chain_led4` |
| `0x6001B7F4` in `FUN_6001B7D8` | `bl FUN_6000FC78` (pattern save) | `bl chain_commit` |
| `0x60011E00`, `0x60011E04` | developer dump calls | `nop.w` (frees the regions) |

The probe build also replaces `0x600199F6` in `FUN_6001961E` (`bl FUN_60013168`, the LAST STEP
test of the step-pad branch) with `bl chain_pad`; the real build does not, to make room in the
second region (see Code space).

**Task of every hook** ([DEVELOPING.md](DEVELOPING.md) section 3). The clock code and the panel
dispatcher are different tasks, and two of the hooks are on the clock side, so the payload keeps
their state apart:

| Hook | Site | Task | Tag |
|---|---|---|---|
| `chain_var` | `0x60009614`, inside `FUN_600095F0` (start and every wrap) | sequencer; panel during TAP + START/STOP (open point 1) | [code] |
| `chain_wrap` | `0x600098CA`, inside `FUN_6000989C` (pattern wrap) | sequencer; panel during TAP + START/STOP (open point 1) | [code] |
| `chain_view` | `0x60016C44`, inside the HMI dispatcher `FUN_60016C08` (bit `0x04`) | panel | [code] |
| `chain_press` | `0x60013842`, inside `FUN_600137DE` (press dispatch) | panel | [code] |
| `chain_release` | `0x600137D2`, inside `FUN_6001377C` (release dispatch) | panel | [code] |
| `chain_led4` | `0x60017748`, `0x6001776C`, `0x60017E18`, `0x60017E3A` (pad setters) | panel | [code] |
| `chain_commit` | `0x6001B7F4`, inside `FUN_6001B7D8` (pattern save) | panel | [code] |
| `chain_pad` (probe only) | `0x600199F6`, inside `FUN_6001961E` (global button handler) | panel | [code] |

The sequencer task writes `chain_pos`, `chain_side`, `chain_row`, `chain_wrapping` and
`chain_pass` only (`chain_pass` last, after the row; the panel reads it first and shows the bar on
the display from `chain_view`, so the display is written by the panel task only). The
panel task writes `cur_pat`, `cur_bar`, `cur_side`, `wc_bar`, `chain_sel`, `chain_swallow`, `chain_jump`,
`expand_armed`, `shown_pass`, `text_hold`, the log index and the playback cache. The expand and the copy run in
`chain_release` (panel task): their log writes, their Ptn setter calls and the side length all
happen there, like the bar save of `chain_edit`. Each hand-off between them is one byte written last, after
the data it describes: `chain_jump` (the bar the panel just selected) and the per-bar
`cache_idx` (flipped after the bar copy) and `wc_bar` (written after the working copy is
loaded). No buffer is written by both tasks.

`FUN_600095F0` restarts the pattern at start and at every wrap
([FINDINGS.md](FINDINGS.md) section 7, "Pattern restart and variation"). It first fills the
player struct `0x6012FA64` from area 4 slot 0 (the working copy) and reads the last step after
applying the variation. `chain_var` replaces the variation call inside it: it reads the two side
lengths, picks the bar and the side of this pass, writes that bar's content into the player
struct and calls `FUN_6000E152` to put its A or B masks into the sound. With no length set, or
with the panel on a side that has no bars, it calls the original `FUN_6000E404`. This runs in
the sequencer task, so it never reads the flash: the panel task keeps a RAM copy of the current
pattern's eight bars (`bar_ram`) and the sequencer copies from that. Until the panel task has seen
this pattern (the first start after power-on, or a start from MIDI), it plays one stock pass and
asks the panel to catch up; the next bar boundary uses the chain.

`chain_wrap` replaces the wrap call and sets a flag around `FUN_600095F0`, so `chain_var` knows
whether this restart is a wrap (advance) or a start (bar 1). The tick never changes the pattern,
the panel selection or the working copy: it only fills the player struct.

**The step view follows the playing bar.** The panel paints the step pads from `FUN_60016C08`, the
dispatcher that serves the screen object's repaint bits. Bit `0x04` is the step view: the
dispatcher calls `FUN_60016386` (`bl` at `0x60016C44`) with the panel object in `r0`. `chain_view`
replaces that call. When the sequencer runs and the bar and side it last played differ from the
working copy's (`cur_bar`, `cur_side`), it stores the bar being left and loads the playing one into
area 4 slot 0 with the same `slot_load` the gesture uses (keeping word 0, the panel's `VARI`: the
firmware copies it to the player at every restart, so writing the side there would turn A+B into
one side), then tail-calls the original paint
(`0x60016387`) with the object unchanged. So the step pads, TR-REC and the sound agree on the bar,
and the load happens in the panel's own pass rather than in the tick or the button dispatch. It
calls `sync()` first, like the gesture does, so a pattern switched while the view was stale is
noticed before anything is stored. Stopped, it does nothing: the working copy stays on the bar the
user selected.

**The gesture lives on the press, not in the button handler.** Every button event is offered to
the active screen first: the type 5 (press) handler `FUN_600137DE` sets the held bit and then
calls `FUN_60013B34(id)` (`bl` at `0x60013842`), which gives the screen the press; only when the
screen declines it does the global button handler `FUN_6001961E` run (`0x60013F74`). That is why
LAST STEP + pad reaches `FUN_6001961E` (the screen declines LAST STEP) but a bare pad press never
does: the screen takes it as a step edit or a sound audition. `chain_press` replaces the dispatch
call itself, before the screen: with VARIATION A and/or B held, no LAST STEP and a pad 1..8 it
selects the bar and returns 1, so the screen never sees the pad; otherwise it forwards the id to
`FUN_60013B34` unchanged. `chain_release` replaces the matching `bl FUN_60013B56` at `0x600137D2`
and swallows the release of a pad whose press was taken, so the screen never gets a release
without a press.

**The bar row.** Every screen paints the 16 pads through one of four tiny setters, so the hook is
inside them rather than on a view:

| Setter | Signature | Hook |
|---|---|---|
| `FUN_6001773A` | raw `(led, a, b, c)` | `0x60017748` |
| `FUN_6001774E` | palette `(led, colour)` | `0x6001776C` |
| `FUN_60017E08` | raw copy `(led, a, b)` | `0x60017E18` |
| `FUN_60017E1E` | palette copy `(led, colour)` | `0x60017E3A` |

All four end in `bl FUN_6004BB4C`, a veneer to the fast-code LED function `0x01000537` called as
`(object 0x601488D0, led, a, b, c)`. `chain_led4` replaces those four calls and gets the resolved
triple, so it does not care whether the caller used raw levels or a palette colour:

- pads 1..N of the side whose button is held (`led` `0x1D` onward): `(1, 9, 2)` = palette
  `0x2A`, the pattern-length green; the bar at that side's head gets `(1, 0, 6)`, which is the
  play colour's blink flag (`b` = 0) on the yellow colour (`c` = 6). On the unit the head is
  steady yellow, stopped and playing, with one bar or three [unit, 2026-11-18]: the flag does
  not make this pad blink. Stopped, the selected bar of that side is the head,
- every other pad in the same state, including pads N+1..16: `(0, 0, 2)` = palette `0x2D`, off,
  so only the bars that side has are lit,
- a side with no sequence (`clen` = 0): pad 1 `(1, 9, 2)`, steady green, every other pad off.
  The yellow head is for a side that has bars [unit, 2026-11-18].
- everything else (any other LED, or neither/both buttons held) is forwarded unchanged.

Because the hook is in the setters, the row appears in every screen (sequencer, PTN SELECT,
TR-REC, LAST STEP, ...) and keeps working after a pattern change, which is when the screen
switches to another renderer. Each side has its own head, so holding A while the B side plays
shows the A row's own head (yellow). A+B is excluded on purpose: it is the both-sides gesture,
not bar selection.

### Editing a bar

TR-REC, the step pads and LAST STEP write area 4 slot 0, so a bar is edited by making it the
working copy:

1. the bar being left is appended to the log (`store_save`), so its steps are never lost,
2. the new bar's content is written into slot 0 (rows, LAST_A, LAST_B, scale, VARI = the selected
   side); a bar with no log entry copies the whole pattern slot,
3. the player struct and the sound masks are filled from slot 0, so the bar plays while it is
   edited,
4. the screen's step-view repaint bit (`0x04` in the halfword at `0x60149B8C`) is set, so the
   panel redraws the step pads and the view on its next pass and they show the bar that was
   loaded. Without this the step view kept the previous bar until something else refreshed it —
   the machine being stopped made that obvious. The earlier build sent the firmware's synchronous
   slot-0 notification here instead; that walk of the screen observers from inside the press
   dispatch froze the unit, so the deferred bit is used now,
5. the side's length in Ptn2 is raised to at least the bar number (A+B sets both lengths, and
   CLEAR makes that side's length exactly the bar number, so it can shrink), with the firmware's
   own Ptn2 setter (which marks the pattern changed and leads to the normal save).

Nothing here depends on the transport: `A + pad` while stopped loads the bar for editing exactly
as it does while playing, and `A + pad` again switches to another bar.

No pattern switch happens: `Setup[2]`, the panel's pattern number and the kit are untouched, and
there is no area-6 reload. That is the difference from the earlier "bar = pattern" build.

### Storage

**Working copy.** Area 4 slot 0 is the pattern being edited, as stock. The bar is a copy of that
slot's step rows, so the stock handlers do the editing.

**Bar log.** Extra bar content lives in the unused flash between the application image and the
user area, `0x3DA000`-`0x3DFFFF`:

| Range | Use |
|---|---|
| `0x3DB000`..`0x3DFFFF` | five log blocks of 32 entries; entry *i* is at `0x3DB000 + i * 128` |
| `0x3DA000` | scratch block for compaction |

The eighth build kept four blocks at `0x3DC000`..`0x3DFFFF`, entry *i* at
`0x3DF000 - (i / 32) * 0x1000 + (i % 32) * 128`; those are now entries 32..159 — the same bytes at
the same addresses — so an upgrade keeps the bars already stored and the scan finds them by their
sequence numbers (the block order is irrelevant). The log was not moved; it grew downwards by one
block, and the scratch block moved with it.

An entry is 128 bytes (32 words):

| Word | Content |
|---|---|
| 0 | magic `0x31524256` (`"VBR1"` little-endian) |
| 1 | sequence number, pattern `<< 16`, bar `<< 20` |
| 2 | `LAST_A | LAST_B << 8` |
| 3 | FNV-1a checksum of the other 31 words |
| 4..29 | 26 step rows, `A mask | B mask << 16` |
| 30 | scale (0..3, the map 8/4/6/3) |
| 31 | 0 (part of the checksum) |

**Write session.** The three raw primitives only move data; they do not touch the flash chip's
block protection. While the status register protects the array (the state the firmware leaves it
in), a program or erase is silently dropped by the chip. The stock store therefore brackets its
own erase/program sequence with `FUN_600108AA` (write status register `0x00`, indirect mode) and
`FUN_600108BA` (memory-mapped mode, write status `0x3C`, protected again); one session covers many
operations. The payload does the same: `fl_erase`, `fl_write` and `fl_put` each open the session,
do one operation and close it, and `fl_put` reads the entry's magic back. A save that did not land
shows **`FAIL`** on the numeric display instead of the bar number. (The first hardware build
called the primitives without the session, so every program was dropped: edits vanished and a
revisited bar played the pattern's own steps. Emulation could not see that, because the simulated
flash accepted every write; `tests/emu_chain.py` now models the protect latch. Since then the
test runs the firmware's own flash drivers on the register model of `tests/periph.py`, so the
session, the polling and the mode switches are the firmware's code, not stubs.)

**A bar is only written when it changed.** `store_save` hashes the working copy before appending:
FNV-1a over words 1..55 of area 4 slot 0 (word 0 is the VARI and is left out, so a side does not
count as an edit), compared with the hash taken when the bar was loaded. If the two match it
returns without touching the flash. This is what makes the follow free: during steady playback the
panel pass loads each new bar and the bar being left is hashed, found unchanged and skipped, so
playback issues no program or erase at all — no wear and no power-cut window. An edit made while
playing changes the hash and is appended once, when the sequence moves on. The read-back decides:
on a failed program the bar's index and clean hash are left alone, so the next save tries it again
and the panel shows `FAIL`; only the write pointer moves on, because a torn program cannot be
reused without an erase.

The log is append-only: one save is one 128-byte program, no erase, so a torn write can only lose
the newest entry and never a pattern. When the write pointer reaches a block that is still in use,
the block with the fewest live entries is compacted: its live entries (the newest per
pattern/bar) are copied to the scratch block, the block is erased and they are written back. That
block always keeps a free slot, because there are at most 128 live entries (16 patterns x 8
bars) in 160 slots. The newest entry per `(pattern, bar)` wins by sequence number, so the scan is
correct after the ring wraps or a block is compacted.

**The boot scan finishes an interrupted compaction.** `store_gc` copies the live entries to the
scratch block, erases their block and writes them back. Each copy is read back: if one did not
land, the compaction stops, the scratch block keeps the only copy of the entries that were not
written back, and `flash_bad` refuses every further save until the next boot (a copy that fails
before the erase leaves the source block whole). If the power fails between the erase and the end
of the copy-back, the only copy of those bars is likewise in the scratch block. `store_init`
therefore reads the scratch block after the log: an entry the live log no longer has is appended
again with its old sequence number, so nothing stored before the cut is lost; a duplicate the log
still has is skipped, because the sequence-number scan already chose the newest copy. A cut or a
dropped program before the erase leaves both copies and takes the same path.

**The log is scanned by the panel task, once per boot.** `chain_press` and `chain_view` call
`sync()`, which scans on its first pass (or when the pattern changed) and then fills the playback
cache; the sequencer never calls it. The index is 128 bytes (16 patterns x 8 bars), which
no longer fits the developer-dump region, so it lives with the code **in the application image**
above the firmware bss (`0x602824B4` onward, `.bss`); the image grows to cover it and the RTOS
pool start moves by 64 KB (see "Code space"). The image is decompressed from flash at every boot,
so the index is in place and zeroed before `store_init` runs — there is no patch RAM and no boot
hook for the chain.

**The sequencer reads RAM, not flash.** The eight bars of the current pattern are kept twice in
the image (`bar_ram[2][8][32]`). The panel task reads a bar's log entry, copies it into the buffer
the sequencer is not using, and then flips that bar's `cache_idx` byte. `struct_bar` reads the
buffer the index names, so a bar boundary never issues a flash read and never sees a half-written
entry; a buffer whose first word is not the magic means the bar has no entry, and the pattern slot
is played. The panel fills the cache on a pattern change (before `cur_pat` is written) and after
every save.

**The bar in the working copy plays from the working copy.** The cache only changes when a bar is
stored, which happens when the playhead or the user leaves it. TR-REC, the step pads and LAST STEP
edit slot 0, so `struct_bar` plays the bar that is in slot 0 (`wc_bar`, written by the panel task
after each load, `0xFF` during it) from slot 0, and every other bar from the cache. A step entered
while a bar plays is heard at that bar's next pass. Before this, a one-bar sequence, which never
leaves its bar, played the cached steps until the next stop (reported on the unit: steps entered
in TR-REC were silent until stop/start). Slot 0 has the layout of a pattern slot, so the same code
reads both.

**Pattern save is redirected only while the pattern has a chain.** The firmware's pattern save
(`FUN_6001B7D8` -> `FUN_6000FC78`) normally copies area 4 slot 0 over slot *n+1*. While the
current pattern has a side sequence (`clen(0) != 0 || clen(1) != 0`), `chain_commit` replaces that
call for area 4: instead of the copy it appends the working copy as the current `(pattern, bar)`
entry. So area 4 slot *n+1* keeps the pattern's **own** steps, which is exactly what an unrecorded
bar plays, and the pattern is never overwritten with one of its bars. A pattern with no side
sequence keeps the stock commit, so its edits stay in area 4 and survive a reflash or an update.
Bars recorded while the pattern had a sequence stay in the log after `A+B+CLEAR`, but they are not
loaded while the pattern has none: `sync` and the playhead follow check the lengths first, so an old
bar can never reach the working copy and be written over the pattern by the stock commit. They come
back when a side is selected again. Edits that a build before this rule saved in the log for a
pattern with no sequence are ignored the same way: that pattern plays its last stock save.
If the save names a pattern the patch has not loaded (the firmware also saves a pattern the panel
only just selected), the working copy is that pattern and not a bar, so the stock commit runs
instead. `A+B+CLEAR+pad` loads the pattern's own steps into slot 0 before clearing the lengths, so
the save that the Ptn2 setter triggers stores the pattern, not the bar that happened to be loaded.
The area-6 half of the save (weak accents, flams, the two side lengths) goes through the stock
commit unchanged.

**Side lengths.** Index 17 (global id `0x138`) holds the two lengths in one parameter: the low
nibble is Na, the high nibble Nb, each 0..8 (0 = that side was never selected). It is written with
the firmware's Ptn2 setter and saved with the pattern by the stock area-6 commit, so each pattern
keeps its own two sequences. The poly patch uses indices 4..14 (`0x12B`..`0x135`), so it does not
collide; a future combined build can use both. The earlier build's indices 15/16 (`0x136`,
`0x137`) are no longer read or written. The updater erases and writes only the blocks named in
the file's trailer, one 4 KB sector each (FINDINGS section 3). Roland's file names
`0x30000`-`0x3DFFFF`, which erases the log, so the bars fall back to the pattern after a stock
update. Every file the patcher (or the web flasher) writes ends that range below
`0x3DA000` (at block `0x3B9`, below the logs of the lock and recall and the conditional trigs; `0x3C1` before the lock and recall, `0x3D9` up to v1.1): the log and its scratch block,
`0x3DA000`-`0x3DFFFF`, which Roland's file only fills with `0xFF` padding, are not touched, so flashing another build keeps the bars. The side lengths
survive either way, because they are ordinary pattern parameters in the
user area (stock firmware ignores them). Another patch must not claim `0x3DA000`-`0x3DFFFF` while
this one is installed (see "What is lost, and when").

**Backup caveats.** The USB backup stores named parameters only, so neither the Ptn2 side lengths
nor the bar log is in it: after a restore, the patterns are back to their own steps and every bar
falls back to the pattern. Also, the backup reads area 4 slot 0, which is the selected bar while a
bar is selected, so take a backup with no side sequence set (or after a fresh start) to capture
the pattern's own steps.

**What is lost, and when** ([DEVELOPING.md](DEVELOPING.md) section 7, rule 6):

| Event | Bars in the log (`0x3DB000`-`0x3DFFFF`; the scratch block at `0x3DA000` holds their copies during a compaction) | Pattern slots (user area) | Side lengths (Ptn2 `0x138`) |
|---|---|---|---|
| Power cut while saving a bar | The newest save only, and only if its program was torn. Every older bar survives; a cut during compaction is finished from the scratch block on the next boot. | Unchanged | Unchanged |
| Power cut or dropped write during an expand or a copy of a side | The bars written before it stay in the log, hidden past the old length; the next expand overwrites them. A copy with a sequence rewrites the destination side bar by bar: the bars done before the cut have the copy, the others keep their steps, the side that is copied is intact, and the same gesture again finishes it | Unchanged | Unchanged: the length is set only after every bar was written |
| A program the chip drops | The bar being saved is retried by the next save. If it fails during a compaction, the compaction stops before anything is lost, the scratch block keeps the rest, saves are refused until the next boot, and that boot recovers them from it. | Unchanged | Unchanged |
| Flash another build made by this patcher or the web flasher | **Kept**: its update ends below `0x3DA000` and never touches `0x3DA000`-`0x3DFFFF` [code; unit: hardware test below, passed]. A build that has no chain ignores the log and keeps it for the next chain build. | Unchanged | Unchanged |
| Flash stock firmware | **Lost**: Roland's file rewrites flash `0x30000`-`0x3DFFFF`. | Pattern edits made while that pattern had a chain lived only in the log, so they revert to the last stock save; patterns with no chain were saved normally. Kits are untouched. | Kept in flash but ignored by stock firmware; they become usable again if this build is flashed back with the same data intact |
| Flash a file from another tool | Same as stock firmware if its trailer still ends at block `0x3DF`; any patch that claims `0x3DA000`-`0x3DFFFF` collides with the log. | As above | As above |
| Firmware update (Roland) | **Lost**, same rewrite. | Patterns and kits survive (they are above the rewritten blocks); bar edits revert as above | Kept in the user area, ignored by stock firmware |

While a side sequence is set the chain never writes area 4 slot *n+1*: its bar edits go only to
the log. The two side lengths are ordinary pattern parameters, saved by the stock area-6 commit.
That is why a stock reflash loses bars — and with them the edits made while a chain was set — but
never the patterns' stock step content. Builds made before this change (trailer up to `0x3DF`)
erase the log once more when they are flashed; from the first build with the short range on, the
bars are kept.

**The firmware's own store** writes the flash from the system task, which the panel task
preempts, and the flash primitives have no lock (FINDINGS section 6). Before every read, erase and
program, the chain sleeps (`dly_tsk`) while the store's busy byte `0x6027F558` is set, 500 sleeps
at most. In the panel task that lets the store finish. Builds up to v1.1 did not wait; no fault
from it was reported. Emulated, not yet checked on a unit.

### Code space

The chain used to share the two developer-dump regions with `motion` and `poly`. They are too
small for it now (the code, its 128-byte index and the 2 KB playback cache), so this build uses
the **grow the image** method ([FINDINGS.md](FINDINGS.md) section 12, [DEVELOPING.md](DEVELOPING.md) "Code
space"):

| What | Where | Size |
|---|---|---|
| Code, `.data` | `0x60281200`-`0x602824B3` in the application image | 4786 + 2 bytes |
| Bar index, playback cache, expand buffers and other state | `0x602824B4`-`0x60282F9F` (`.bss`, in the image) | 2796 bytes |

The cache alone is 2048 bytes (`bar_ram[2][8][32]`), so the patcher reserves 8 KB for the payload
region (`0x60281200`-`0x60283200`); the code, data and bss end at `0x60282FA0`.

The firmware's bss ends at `0x60280987` (the startup code zeroes it) and the RTOS pool starts at
`0x60280988`. The zero-fill bounds are their own startup literals (`0x601264EC` at `0x6000015C`,
size `0x15A49C` at `0x60000160`), so the pool move does not extend the zeroing over the chain. The
patcher writes the payload at `0x60281200` and **extends the decompressed image
to `0x60282FA0`** with zeros; the boot loader decompresses that size to `0x60000000` without a
fixed cap (it is bounded only by `destination + decompressed size`, verified in `FUN_01000B3C` /
`0x01000C76`). The startup zero-fill still stops at `0x60280987`, so the code and its state
survive. The patcher then moves the RTOS pool start literal (`0x600104A8`) from `0x60280988` to
`0x60290988`, the same 64 KB reservation `motion-poly` makes, so the pool never overwrites the
chain and the 64 KB below it stays free for `motion-poly`'s patch RAM
(`0x60280A00`-`0x60281183`). `0x60281200` is chosen above that RAM.

Nothing is taken from the developer-dump region, so `motion`, `poly` and `motion-poly` keep their
code and hook sites exactly as before, and a combined build is their payload plus this one and
their sites plus these sites ([`tools/merge_payloads.py`](../tools/merge_payloads.py)). The probe
build is the exception: it is still the old cave build (`probe.c`, `probe.ld`, 568 + 14 bytes,
stock pool start), because it only exists to show the gesture on a unit.

The image growth costs about 165 KB of compressed application (0xA5CF7 -> 0xCF305 bytes, from
0x1309E0 to 0x282EE4 decompressed): the zeros between the old image end and the new code compress
well, and the module still ends at file offset 0xFF345, far below `appB` at 0x280000. The update
file keeps its fixed 4 MB size. The patched application is recompressed by `tr8fw.pack` / the web
flasher's compressor, and both produce the same bytes.

## Why not a real 32- or 64-step pattern

The step masks, the last-step values, the fills and the panel are all 16-step; a 32-step view
needs a page selector that the 16 pads do not provide, and wider masks in every parameter and
handler. Eight bars per pattern give a 128-step phrase from bars that each already have 16 steps,
with no change to the step engine, and A+B chains the two sides into 256 steps. Each bar still
has both A and B sides, so the usable material is 8 bars x 2 sides per pattern, independent for
all 16 patterns.

## If the gesture does nothing

A diagnostic build: add `#define CHAIN_DEBUG 1` at the top of `chain.c` and run `build.sh`. At
every pass the display then shows what `chain_var` chose: `2A12` = `VARI` as the sequencer read
it, side, bar, `VARI` in the working copy; `S020` = stock pass (`VARI`, Na, Nb); `I---` = the
panel has not seen the pattern yet. Remove the line and rebuild before committing the payloads.
In A+B the A/B LEDs are not a sign of the playing side in TR-REC: there they show the side being
edited ([FINDINGS.md](FINDINGS.md) section 9).

1. **Variation buttons first, pad second.** Hold A (or B, or A+B) and *then* press the pad; the
   press of the pad is what the patch sees. Pressing the pad first and adding A afterwards does
   nothing.
2. **Pads 1..8 only.** Pads 9..16 keep their stock step function.
3. **LAST STEP wins.** LAST STEP + pad is the pattern length (and the poly gesture); do not hold
   it when selecting a bar.
4. **Every side plays its own sequence.** With no side length set the pattern is stock. A side
   plays its bars only when the panel is on that side; A+B plays the A bars and then the B bars.
   A selected side whose length is 0 is the editing-only stock side.
5. **The pads show a side's bar row only while A or B is held.** Release the button and the pads
   show what the screen was showing; with A+B they stay stock. In the row, pads after that side's
   last bar are deliberately dark (their step display is hidden while you pick a bar).
6. **The build must be this one.** The first hardware build hooked the pad branch of
   `FUN_6001961E`, which a bare pad never reaches; A + pad showed nothing there (see "How it
   works"). Build the file again from the current tree and check the sha256.

The **probe build** shows what the firmware actually sees:

```sh
python3 -I tools/tr8patch.py TR8_UPD.BIN TR8_UPD_probe.BIN --patch chain-probe
```

It uses the same hooks (plus the LAST STEP branch of `FUN_6001961E`) and only displays, so it never
writes a side length, a bar or the pattern:

| Display | Meaning |
|---|---|
| `St00` / `St11` / `St20` on start | payload runs; `St20` = panel VARI 2 (A+B), effective variation of the pass 0 |
| ` 1A-` (A + pad 1) | hook runs and the firmware reports VARIATION A held: the press never reached the screen |
| `12B-` (B + pad 12) | same for B, two-digit pad (pads 9..16 are not bars) |
| ` 3C-` (A+B + pad 3) | both variation buttons held |
| ` 3--` (plain pad 3) | hook runs on every press and sees no modifier; the text is written after the firmware handled the pad |
| ` 8-L` (LAST STEP + pad 8) | LAST STEP is held, so the press goes to the firmware first (pattern length) and the text is written after it |
| ` 3CL` (A+B + LAST STEP + pad 3) | the same with both variation buttons held: LAST STEP wins, no bar selection |
| pads 5-16 dark while A is held | the bar row: the probe has no side lengths and still lights its four-bar row (all four yellow); the real build shows pads 1..8 of that side only, the bars green with the head yellow, the rest off |
| nothing at all | the payload is not running: the build is not the patched one |

## Hardware test: bars kept across a reflash (passed 2026-11-15)

1. Flash a build made after this change. Set a 3-bar A sequence on pattern 16, record a different
   step in bars 2 and 3, play it and check the three bars.
2. Flash the same file again (or any other build from this patcher), switch on.
3. Pattern 16, play: the three bars must still be there, with their steps.
4. Optional: flash the `poly` build (no chain), then a chain build again: the bars must still be
   there.

## Hardware test: expand and copy A to B (passed 2026-11-15)

1. Pattern 16, no sequence, A side, LAST STEP 4: record a beat in steps 1-4 (with an accent). Hold
   A and tap LAST STEP: `A  8`, steps 5-8 repeat 1-4. Again: `A 16`. Again: `A b2`, then `A b4`,
   `A b8`, `FULL`. Play A: eight bars of the same beat.
2. Hold A, select bar 2 and change a step. Hold A + CLEAR + pad 2 (A two bars). Hold A, tap LAST
   STEP: `A b4`, bars 3 and 4 are bars 1 and 2 (bar 4 has the change).
3. Hold B, tap LAST STEP on the same pattern: only B changes; A plays as before.
4. Hold A + B, tap LAST STEP: `AB 4`; B plays the same four bars as A.
5. Hold A, press LAST STEP, press pad 8, release: the pattern's last step is 8, as in stock (no
   expand). With poly: LAST STEP + instrument + pad still sets the instrument length.
6. While playing: hold A, tap LAST STEP; the new bars play from the next pass.
7. Power off and on: the lengths and the bars are kept.

## Hardware test: copy both ways (passed 2026-12-26)

Build 52 (every mod but motion v1, with the monitor) on the owner's unit: reported working as a
whole, no result per check. The checklist:

1. Pattern with no sequence, different steps on A and B, A 16 steps, B 12 steps. Hold LAST STEP,
   hold B, tap A, release A and B, then LAST STEP: the display shows `BA 1` at the release of LAST
   STEP. A has the steps of B and 12 steps. A+B is selected.
2. Change A. Hold LAST STEP, hold A, tap B, release all: `AB 1`, B has the steps of A.
3. Hold LAST STEP, press and release A, then press and release B, release LAST STEP: no text, no
   copy, only the side changes.
4. Hold LAST STEP, hold A, tap B, release both, press pad 8, release LAST STEP: no copy, and the
   last step of one side is 8, as in stock (the side being edited or playing).
5. Make A two bars and B three bars, all different. Copy B to A: `BA 3`, A plays the three bars of B.
6. The same while the pattern plays: nothing stops, the copy plays from the next pass.
7. With conditional trigs: a condition on a B step is on the A step after the copy.
8. A + B + tap LAST STEP: still `AB n`. A + tap LAST STEP: still the expand.
9. Power off and on: the copies are kept.

## Open points (to do)

None of these has been seen as a fault on the unit. Each one is a review rule 1 or rule 2 question
([CLAUDE.md](../CLAUDE.md)) that still needs an answer, a fix or a test.

1. **The restart on the fly runs `chain_var` in the panel task.** TAP + START/STOP while playing
   calls `FUN_600099B6` from the panel task: stop, start and one tick, with no lock against the
   sequencer (FINDINGS section 5, [POLY.md](POLY.md) "Tasks"). The restart `FUN_600095F0`, and
   with it `chain_var` and `chain_wrap`, then run in the panel task, so `chain_pos`, `chain_side`,
   `chain_row`, `chain_wrapping` and `jump_seen` can be written by two tasks, and the sequencer can
   preempt the panel between two of them. To do: decide whether a preemption can leave a
   wrong pair (for example a side from one pass and a row from another, or `chain_wrapping` set
   during the other task's start) and, if so, make the state one word written once (as poly did
   with `poly_n`). A quick check of TAP + START/STOP on a three-bar sequence showed nothing wrong.
2. **`chain_edit` writes the sequencer's state from the panel task.** A/B + pad loads the bar
   and then calls `struct_bar`, writes `TR8_SEQ_VARI` and `TR8_SEQ_VARIATION` and calls
   `TR8_FN_APPLY` on the player struct `0x6012FA64`, all from the panel task, while the sequencer
   reads (and at a wrap rewrites) the same struct. A wrap that preempts in the middle can play one
   pass with a mix of the old and the new bar. To do: decide whether to keep the immediate change
   (the stock firmware writes the struct from the panel too) or only publish `chain_jump` and let
   the next pass load the bar.
3. **Flash reads during a write session.** The log code opens a write session (`FUN_600108AA`,
   indirect mode) around each program or erase, in the panel task. Whether a read through the
   flash mapping by another task (the sequencer, which can preempt in the middle of a session) is
   safe in that mode is not known ([DEVELOPING.md](DEVELOPING.md) section 3). The chain's sequencer
   code reads only RAM (`bar_ram`), so the patch does not do such a read itself; the question is
   whether any stock code that the sequencer or another task runs reads the mapped flash. To do:
   find the readers of the mapped flash range in the disassembly (`tools/callgraph.py refs`), or
   test on the unit with saves during playback.

## Test history

- Emulation (`tests/emu_chain.py`, 325 checks): all hook sites of the real build branch into the
  payload (the probe also has `chain_pad`); the gesture through the press dispatch (`A/B + pad
  1..8` sets the bar and that side's length, `A+B + pad n` sets both, `A+B+CLEAR + pad` resets
  both, `A/B + CLEAR + pad n` sets one side to exactly *n* in both directions without touching the
  other side, pads 9..16 forwarded, LAST STEP wins, display strings, release swallowed, `A + pad
  8`/`B + pad 5` for the eight-bar row); bar selection
  and the working copy (bar 1 = pattern, bar 2 loaded after a save, last steps and B side; the
  same round trip while stopped: `A + pad 3`, edit a step, `A + pad 1`, back to `A + pad 3` with
  the edit, and the step-view repaint bit `0x04` set after every load but not after the A+B
  length gesture, and no slot-0 notification at all); the bar jump (a select moves the playhead
  while stopped and while playing, selecting the playing bar repeats it, the side's first bar
  clamps a bar it does not have); the display hand-back (releasing VARIATION
  A or B calls the firmware's repaint helper — the payload must go through `FUN_60051E20` and
  never write the object by hand — a swallowed pad release leaves it alone, another button does
  not touch it); two build-level checks that the payload never references the Setup database
  object `0x60149F38` and does reference the panel object `0x60149B8C`; the
  pattern-save redirect (no pattern slot written, one log entry with the 26 rows and LAST_A/B,
  area 4 slot *n+1* unchanged); playback of an A sequence, a B sequence and the A+B A-then-B
  sequence, with the recorded bar's content (masks, last steps, scale); a side that was never
  selected stays stock on the panel and contributes no A+B pass; stock A+B toggle with no lengths
  at all; a second pattern with its own bars and lengths (and its own Ptn2 slot); a power cycle
  rescanning the log; compaction after more than a block of saves; the ring wrapped and every
  block compacted (256 saves over all 128 bars, the worst case of 128 live entries in 160 slots,
  each bar read back through the payload's index);
  the sequence number wrapping from 0xFFFF to 0 (an entry written after the wrap still wins); the
  stock commit for a pattern the patch has not loaded; `chain_wrap` marks the restart. The
  payload's flash calls run the firmware's drivers on the flash model of `tests/periph.py`, which
  has the chip's block protection: program/erase outside a write session are dropped, as on the
  unit, and the run checks that every operation happened inside a session and every session was
  closed. A power cut is tested after each of the 19 operations of a save with compaction and
  also halfway through each of them (a half-erased sector, a half-programmed entry): every stored
  bar survives. The step view follows the playing bar: the first paint of the bar
  already in the working copy does not reload it, a bar change does and writes nothing when the
  bar was not edited, an edit made while playing is stored exactly once at the next boundary, the
  same bar on the other side is reloaded, a pattern change is noticed before the follow (so the
  new pattern's steps are never stored as a bar of the old one), and a stopped machine never
  follows. An *upgrade* also
  keeps the previous build's bars: entries written at its addresses (old entry 0 is new entry 96,
  old 32 is new 64) are read back and played. The bar row: all four pad setters (both raw, both
  palette) resolve that side's bars to green, the head bar to the blinking yellow triple and every
  other pad to off while exactly one of A/B is held, and forward the original triple when neither
  or both are held and for every other LED; with eight bars pads 1-8 are lit, pad 9 off; after a
  bar press the A row stays one bar and the B row shows the new bar. Also build-level: the RTOS
  pool start literal is `0x60290988` and the bar index is 128 bytes at `0x60280a00`; eight-bar
  playback wraps on the ninth bar. The probe build (`--probe`, `payload_probe.json`, 47 checks):
  display strings on the press path and on the global LAST STEP branch, a pass-through save
  redirect, no Ptn2 writes, `St` line on start.
- Hardware, first build (pad branch of `FUN_6001961E`): LAST STEP + pad set the pattern length,
  stock A/B alternation worked, A + pad showed nothing. Diagnosis: the screen takes a bare pad
  press, so the global button handler never runs for it; the press dispatch is the first code
  that can see the gesture.
- Hardware, second build (bar = pattern, press dispatch): A + pad 2 showed ` 2A` and selected
  pattern 2, A+B played the bars. Superseded (four bars per pattern, its own A and B step set
  each); the old build remains recoverable from git (`bd94eef`).
- Hardware, third build (four bars per pattern): selecting pads 1, 2, 3 and returning to 1 lost the
  edit and bar 1 played the unrecorded pattern again. Diagnosis: the log's programs were issued
  while the chip's block protection was on, so the chip dropped them (the emulated flash accepted
  them). Fixed by opening a write session around every program/erase and reading each entry back.
  Superseded build: git `9beb1ed`.
- Hardware, fourth build (bar row on all four pad setters): the four bars played and recorded and
  the row was correct on every screen. Confirmed on the unit; the old chain build is recoverable
  from git (`bd94eef`, write-session fix `bfdc63d`).
- Hardware, fifth build (`8941d9e`, the display hand-back) and sixth build (`bd5fcdc`, the
  deferred repaint instead of the slot-0 notification): the unit froze. Every report has the same
  shape — hold VARIATION A on its own, or `A + pad 5` stopped, or `A + pad n` while playing, or
  `A+B + pad n` — and the unit dies within a second or two, taking sound, buttons and display
  with it. Diagnosis: both builds asked for the repaint by writing the bit into `0x60149F38`,
  which is the **Setup parameter database** (the `db` handle of `FUN_6001B12E(db, idx, def)`),
  not a panel object. The panel's screen object is `0x60149B8C`, `0x3AC` higher
  ([docs/FINDINGS.md](FINDINGS.md) section 11). ORing `0x04`/`0x40` into the database's first
  byte corrupted it, the panel then read through the bad pointer, and the unit hung. That the two
  objects are different is also why emulation never saw it: the panel and the database are both
  stubbed there, so a write to the wrong one has no visible effect. The notification was not the
  cause (`A+B + pad n` touches no flash and never notified, and still froze).
- Seventh build: the repaint requests now go to the panel object only. `chain_edit` ORs `0x04`
  into `0x60149B8C` (the panel's own pass redraws the step pads, leaving the bar number on the
  display), and `chain_release` calls the firmware's own `FUN_60051E20` (thumb `0x60051E21`, which
  sets `0x44`), so the patch no longer writes a firmware object by hand. This build also carries
  the sequential per-side playback, the two side lengths, the green/blink row and the stopped bar
  editing. Confirmed on the hardware: the freeze was gone, the four bars played and recorded, the
  row was right on every screen, and a bar selected while stopped loaded for editing and could be
  switched again. The previous confirmed build is `bd47883`, kept as `work/TR8_UPD_chain_b4.BIN`
  as an immediate fallback.
- Eighth build: `A/B + pad n` is also a **bar jump**. The selection writes the playhead
  (`chain_pos` = *n* - 1 in `chain_edit`, so the next boundary lands on *n*) and a fresh start
  begins at the bar last selected (`cur_bar`, which `sync` resets on a pattern change, so a new
  pattern still starts at bar 1). Cost 4 bytes in the second region, which was full: the display
  buffer `txt` moved to the first region (`.data.far`), next to the other small state. Confirmed on
  the hardware: the jump works stopped and playing, and the four bars still record. Emulation
  passes (163 checks at that point).
- Ninth build: the step view **follows the bar that is playing**. `chain_view` replaces
  the step-view paint call in the panel dispatcher (`0x60016C44`), so during playback the working
  copy and the step pads move to each bar as it starts and TR-REC edits the bar you hear; stopped,
  nothing follows. Leaving a bar is free when nobody edited it: `store_save` hashes the working
  copy and skips the flash write when the hash matches the one taken at load, so steady playback
  writes nothing. The log addressing became a plain `FL_BASE + i * 128` (same bytes, so the bars of
  the eighth build stay readable), and `store_init`, `store_gc` and the display helpers were
  rewritten to keep the payload inside the two regions: 778/788 bytes in the first region (10
  free) and 1836/1838 in the second (2 free). The same build adds `A/B + CLEAR + pad n`, which sets
  one side to exactly *n* bars: plain `A + pad n` only grows a side, so a phrase could not be
  shortened without `A+B + pad n` (which also touched the other side) or a reset. Emulation passes
  (198 checks); confirmed on the unit before the tenth build.
- Tenth build (this one): **up to eight bars per side**. The bar index doubles to 128 bytes (16
  patterns x 8 bars), which the two regions cannot hold, so it lives in patch RAM at
  `0x60280A00`: the image moves the RTOS pool start from `0x60280988` to `0x60290988` (the
  motion-poly move, [COMBO.md](COMBO.md)), and `store_init` clears the index, so it needs no
  zeroing at boot. The log gained a fifth block: the ninth build's four blocks stay at
  `0x3DC000`-`0x3DFFFF` (now entries 32..159, so its bars are kept) and the log grew downwards to
  `0x3DB000`, with the scratch block at `0x3DA000`. 128 live entries in 160 slots keep
  compaction's free-slot invariant. Pads 1..8 select a bar; 9..16 keep their stock function, and
  LAST STEP still wins. Emulation passes (220 checks). **Confirmed on the unit** (hardware test
  below); kept as `work/TR8_UPD_chain_b4.BIN`.
- Eleventh build: **the chain becomes a module**. The code and the 128-byte index move
  out of the cave and into the application image at `0x60281200`; the patcher grows the
  decompressed image to `0x60281C9C` and moves the RTOS pool start by 64 KB
  (`0x60280988` -> `0x60290988`). The cave is left to `motion`, `poly` and `motion-poly`, so the
  chain no longer competes for it; the patcher gains `motion-chain`, `poly-chain` and
  `motion-poly-chain` (merged payloads, union of the hook sites) and the web flasher offers all of
  them. Fixed while combining: the JS patcher now grows its application array when a payload lies
  beyond the image, like the Python one. The tenth build's flash log, log blocks and Ptn2 lengths
  are unchanged. Emulation: 224 chain checks and the combinations; the probe is still the cave
  build. Hardware: not tested yet — the boot path is the new part.
- Twelfth build: **review fixes and the storage contract**. The sequencer no longer
  reads the flash or shares a buffer with the panel: the panel task fills a two-buffer RAM copy of
  each bar (`bar_ram`, 2 KB) and the sequencer copies from it. `store_init` finishes an interrupted
  compaction from the scratch block. The pattern-save redirect applies only while the pattern has
  a side sequence, so ordinary patterns keep the stock commit and survive a reflash; `A+B+CLEAR`
  reloads the pattern first. `seqn` starts from the first valid entry, so 0x8000..0xFFFF is
  handled; `store_gc` checks a slot before using its key; a failed program leaves the index and
  the clean hash alone and shows `FAIL` on the next save; the same holds for both copies of a
  compaction, which also keeps the scratch block and refuses further saves until the next boot.
  The image region grows from 4 KB to 8 KB for the cache. Emulation passes 249 chain checks,
  including the section 7 fault tests: a dropped program (at the save and at every program of a
  compaction), a power cut after each of the 19 flash operations of a compaction, torn slots
  inside the compacted block, `seqn` across 0x8000, a pattern change with VARI = 2, an A+B start
  after selecting a B bar while stopped, and checks that the sequencer issues no flash read or
  write. Hardware: passed (`motion-poly-chain`, see below).
- Thirteenth build: **steps entered while playing are heard**. On the unit, steps
  entered in TR-REC during playback of a chained pattern stayed silent until stop/start: each
  pass refilled the player struct from the bar cache, which is refreshed only when the bar is
  stored. The bar in the working copy now plays from the working copy (`wc_bar`, see "Storage").
  Emulation: 262 chain checks, including a one-bar sequence edited while it plays (fails on
  the twelfth build). Hardware: passed (2026-11-13, `motion-poly-chain`): a step entered in
  TR-REC while a one-bar or two-bar sequence plays is heard at the bar's next pass.
- Fourteenth build: **expand and copy A to B** (A/B + tap LAST STEP, A + B + tap
  LAST STEP; a request on Reddit, after "copy and append" on other drum machines). The bar save
  becomes `bar_put`, shared by the save and the expand. Emulation: 310 chain checks, including
  steps 4 -> 8 -> 16 -> two bars, 12 -> 16, bars 1 -> 2 -> 4 -> 8 -> `FULL`, 3 -> 6, 5 -> 8, B
  only, copy A to B with and without a sequence, the tap cancelled by a pad, a dropped write
  (`FAIL`, length kept), a power cut after the first write, and playback of the new bar.
  Hardware: passed (2026-11-15, `motion-poly-chain`, with the reflash test): every step of
  "Hardware test: expand and copy A to B" behaved as described.
- Fifteenth build: **A+B plays both sequences again**. On the unit, A+B with two bars
  on each side played the A bars, then the B bars, and then stayed on B (the A/B lights showed B
  only). `chain_view` loaded each playing bar with `slot_load`, which writes the side into word 0
  of the working copy; that word is the panel's `VARI`, and the firmware copies it to the player
  at every restart, so A+B became B at the first B bar. `chain_view` now keeps word 0. Emulation:
  313 chain checks, including A+B through A1 A2 B1 B2 A1 A2 with the panel following, and A+B
  chosen while A plays (fails on
  the fourteenth build). Hardware: passed (2026-11-15, `motion-poly-chain`): A1 A2 B1 B2 loops in
  A+B, with distinct A and B content. A diagnostic build (`#define CHAIN_DEBUG`, see "If the
  gesture does nothing") showed `2A12 2A22 2B12 2B22`. In TR-REC the A/B LEDs stay on the side
  being edited, as in stock; in INST PLAY they follow the side that plays.
- Sixteenth build: **the bar that plays is on the display** (`  A1`, `  B2`), once per
  pass, written by the panel task (`chain_view`) from a pass counter that `chain_var` publishes.
  The idea came from the diagnostic build, which wrote it from the sequencer. Emulation: 325
  chain checks (once per pass, a one-bar side shown again at every pass, not while A is held, a
  `FAIL` kept until a press, nothing when stopped or with no sequence). Hardware: passed
  (2026-11-15, `motion-poly-chain`): the display follows the bars and comes back after the tempo.
- Seventeenth build: the display also shows the side's length: `A1-4` instead of
  `  A1` (a request after the unit test). The gesture confirmations keep `  A1`. Emulation: 325
  chain checks. Hardware: passed (2026-11-15, `motion-poly-chain`): `A1-2 A2-2 B1-2 B2-2` in A+B.
- Eighteenth build (2026-11-18): holding A or B on a side with no sequence shows pad 1 steady
  green instead of the yellow head, which a one-bar sequence also shows (the unit showed both
  the same, issue #2). Emulation: unset side stopped and running, one-bar side. Hardware:
  passed (2026-11-18, `motion-poly-chain`): green pad 1 with no sequence, yellow head with one
  and three bars, back to green after `A+B+CLEAR`. The head does not blink while playing; the
  documents said it did and now say yellow.
- Nineteenth build (2026-11-18): the playing bar's text is given back to the screen (bit `0x40`)
  after a change to a pattern with no sequence or a stop; before, `B1-2` stayed on the display
  (issue #2). Emulation: stop, pattern change to a pattern with no sequence, one request only.
  Hardware: passed (2026-11-18, `motion-poly-chain`): the normal display comes back after a change
  to a pattern with no sequence and after a stop; the bar is shown again on the chained pattern.
- Twentieth build (2026-12-26, released in v1.10): **copy B to A** and the gesture that starts with LAST
  STEP (issue #6). `chain_copy_ab` becomes `chain_copy(side)`; `arm` decides what a press arms.
  188 bytes more. Emulation: 357 chain checks (376 with the conditions): both ways, with and without
  a sequence, the order of the releases, the cases that must not copy (no overlap, a pad after the
  tap, back to one side), a dropped write, a power cut, the conditions. Hardware: passed as a whole
  (2026-12-26, build 52: every mod but motion v1, with the monitor).

## Hardware test (2026-11-13): the tenth build passed

The tenth build (standalone, cave + patch RAM) was flashed to the unit and the checklist below
behaved as described. The unit
boots normally with its patterns and kits present (the RTOS pool start moved, as in
`motion-poly`); the eight-bar row lights pads 1-8 with the head blinking, a side of eight bars
plays eight bars and wraps on the ninth, `A + CLEAR + pad 5` shrinks to five bars and
`A + CLEAR + pad 8` brings bars 6-8 back with their steps, the step view follows the bar that is
playing, and nothing froze. The build is kept as `work/TR8_UPD_chain.BIN`.

- Hardware checklist for this build:
  0. **Boot and freeze check (do this first):** after the update the unit must start normally
     with its patterns and kits present, save a pattern and take a USB backup (the memory pool is
     64 KB smaller). Then hold VARIATION A alone for a few seconds and release it
     (the smallest failing case of the previous build); then `A + pad 5` while stopped; then,
     while playing, `A + pad n` and `B + pad n`, releasing A/B each time; then `A+B + pad n`.
     Nothing may freeze, the normal text must come back after each release, and audio must keep
     running. Repeat once while stopped. If it freezes, power cycle, flash
     `work/TR8_UPD_chain_b4.BIN` (the confirmed fourth build) and report which case did it.
  1. Plain pattern, no side selected: A, B and A+B behave exactly as stock; while A or B is held
     the row shows just bar 1 (the pattern itself) blinking yellow and pads 2-16 dark.
  2. Give A four bars (`A + pad 1`, then 2, 3, 4): the display shows `  A1`..`  A4`, and each
     disappears again when A is released (the panel draws its normal text); while A is
     held, all four bars are green and the playing bar blinks yellow, pads 5-16 dark. Press A: the
     four A bars play in order and wrap. Press B: B has no bars yet, so it is stock. Press A+B:
     the A sequence only. **`FAIL` in place of the bar number means the flash chip refused the
     save of the bar being left** (stop here and report it).
  3. Give B two bars (`B + pad 1`, `B + pad 2`): while B is held only pads 1-2 are green, and the
     playing B bar blinks yellow. Press B: two bars in order. Press A+B: four A bars, then two B bars
     (watch the bar row change side), then back to A bar 1.
  4. Set A to two bars with `A+B + pad 2` (`AB 2`): the A sequence shortens. `A+B+CLEAR + pad`
     (`AB--`) returns both sides to stock.
  4b. **Bar jump:** with four A bars, press A and let it play; while bar 1 plays, `A + pad 3`:
     the next bar boundary must play bar 3 (not bar 2) and carry on to bar 4, then bar 1. Stop,
     then `A + pad 2` and press A: playback must start at bar 2. `B + pad 2` then B: B starts at
     its bar 2. Switch to another pattern and press A: it starts at its bar 1.
  4c. **The step view follows the playing bar.** With four A bars holding different steps, press A
     and watch the 16 pad LEDs in the sequencer screen: they must change at every bar boundary to
     the bar being heard (compare with the blinking bar in the A row) and must not lag a bar.
     While it plays, press REC and toggle a step: it must land in the bar that is playing, and
     after the sequence wraps the step must come back with that bar. Stop: the pads stay on the
     bar they show, and `A + pad n` still selects for editing as before. Play for a while with no
     edits: the display must not show `FAIL` and the unit must not slow down (a bar boundary
     writes nothing when the bar was not edited).
  4d. **Shrinking a side.** With four A bars, `A + CLEAR + pad 2`: the row now shows only two A
     bars (pads 3-4 dark while A is held) and A plays two bars; B is unchanged. `A + CLEAR + pad 4`
     brings bars 3-4 back with their steps (they were hidden, not erased). Repeat with
     `B + CLEAR + pad n`. Plain `A + pad 2` must still only select bar 2 and leave the length
     alone.
  4e. **Eight bars.** Give A eight bars (`A + pad 1`..`8`): while A is held all eight pads are
     green and the playing bar blinks yellow, pads 9-16 dark. A plays eight bars and wraps on the
     ninth. `A + CLEAR + pad 5` shrinks A to five bars (pads 6-8 dark) and `A + CLEAR + pad 8`
     brings bars 6-8 back with their steps. Repeat with B. Pad 5..8 must be a bar while A/B is
     held even though they are ordinary step pads otherwise, and LAST STEP + pad 8 must still set
     the pattern length.
  5. Record different steps into A bar 1, A bar 2 and B bar 1; play A, B and A+B: each bar's own
     steps come back. Select a bar again: the display follows the pad and the steps are restored.
  6. **Stopped bar editing:** with the sequencer stopped, `A + pad 2`, record a step, `A + pad 1`,
     then `A + pad 2` again. The screen shows bar 2's steps as soon as the pad is pressed (no play
     needed) and the step recorded while stopped is still there.
  7. Select patterns 2..5 and press A: each still sounds like its own stock pattern (no side
     selected); pattern 1's bars and lengths are unchanged when you return.
  8. Give pattern 2 its own bars and lengths; switch 1 <-> 2: each pattern plays its own phrase.
  9. Power cycle: bars, steps and side lengths are still there; a recorded bar still plays its
     own steps.
  10. LAST STEP + pad still changes the pattern length, and the poly LAST STEP + instrument + pad
     gesture still works.
  11. Change the pattern: playback starts at bar 1 of the new pattern, and the previous pattern's
      bars are not overwritten.

## Hardware check for the image build (passed)

**Result (2026-11-13): passed on the unit.** The `motion-poly-chain` image build (the review
version, with the suggested fixes) booted normally and the bar chain worked on a real TR-8 with
motion and poly in the same firmware. The only issues seen were minor ones when motion recording
and per-instrument lengths are used at the same time (the motion/poly combination, not the
chain). The later fixes (single flash owner, power-safe compaction, the stale-bar fix) change the
chain's storage and task split but not the boot path.

This build changes only where the code lives and how the image boots, so the gestures, the log,
the side lengths and the display are the tenth build's (already confirmed above). The new risks
are the larger decompressed image and the moved pool:

0. **Boot first.** Flash it and switch on: the unit must start normally with its patterns and
   kits, play a pattern, save a pattern and take a USB backup (the pool is 64 KB smaller). Hold
   VARIATION A alone, `A + pad 5` stopped, `A + pad n` and `B + pad n` while playing, then
   `A+B + pad n`: nothing may freeze and the normal text must return after each release.
   If the unit does not start, recover with step [1] at power-on and the official file, then
   flash `work/TR8_UPD_chain_b4.BIN` (the confirmed tenth build). If it boots but the chain does
   nothing, the payload address or the pool move is the suspect; report the display.
1. Repeat checks 1-11 of the tenth-build checklist below on this image.
2. Build `motion-chain`, `poly-chain` and `motion-poly-chain` and, for each: boot, boot again,
   then run the motion checks ([MOTION.md](MOTION.md)), the poly checks ([POLY.md](POLY.md)) and
   the chain checks 1-11. The three features must work at the same time and no gesture may
   collide: TR-REC and CLEAR keep their motion meaning, LAST STEP keeps its poly meaning, and
   A/B + pad 1..8 keeps its chain meaning. The `motion-poly` check list in
   [COMBO.md](COMBO.md) applies to `motion-poly-chain` as well.
3. Power cycle after using all three: bars and side lengths must survive (flash log and Ptn2),
   motion must be gone (RAM only), and the unit must still boot normally.
