# Feature feasibility

Assessments of features that could be added. The facts behind them are in
[FINDINGS.md](FINDINGS.md); how to build a patch is in [DEVELOPING.md](DEVELOPING.md).

## Safety and constraints

- **No protection.** No encryption or signature. The boot loader checks nothing; the updater
  checks the trailer, the module names and, after writing, the module byte-sums. `tr8fw.py pack`
  and `tr8patch.py` rebuild sizes and sums (round trip verified).
- **Recovery.** An update only rewrites flash `0x30000`-`0x3DFFFF`. The boot loader and the
  updater are never written, and step [1] at power-on starts the updater before the application
  ([UPDATE.md](UPDATE.md)). Remaining risks: a power cut while flashing, and a patch that damages
  the user area (back up patterns and kits).
- **`appB`** (second processor firmware) can be modified, with care. andrdobr666 does it in
  [tr8-samples](https://github.com/andrdobr666/tr8-samples): code hooks, a larger image and a moved
  RTOS pool start, which ran on their TR-8 [unit, andrdobr666]. `appB` plays LT, MT, HT, RS, CH,
  OH, CC and RC (FINDINGS section 10), so a change to their sounds must be made there. No patch of
  this repository changes it. The risk: a bad handshake stops the boot before the application. It
  is recoverable through the updater. Do not write at run time into the fast-code copy: that froze
  their unit.
- **RAM** is not a constraint: the RTOS pool has about 29.5 MB (29.4 MB with `motion-poly`).
- **Code space**: with `motion-poly`, about 1.5 KB of code space is left in the developer dump
  regions, and data goes to patch RAM (64 KB taken from the RTOS pool, [COMBO.md](COMBO.md),
  works on the unit). A larger feature can use the "grow the image" method (FINDINGS section 12):
  the bar chain now does, and passes in emulation; its boot path is waiting for the first unit
  run ([CHAIN.md](CHAIN.md)). Another dead-code region is the alternative.

## A. Motion recording: done

Works on a real unit: hold TR-REC to record, hold CLEAR to erase. See [MOTION.md](MOTION.md).

**Per-pattern, saved motion** is the next step:

- Storage: a pattern is a set of parameters (FINDINGS section 6). Only 16 unused 16-bit
  parameters exist per pattern (Ptn2), and the poly patch uses 11 of them. Motion needs its own
  area. Options: a new region in the 128 KB user area (`storage\sf_bios.cpp` stores declared RAM
  ranges; find the free space), or a file on the USB storage at backup time.
- Size: 49 controls x 32 slots = 1568 bytes per pattern with the current layout. A sparse format
  (only controls with motion, for example 8 lanes per pattern) brings it to about 270 bytes.
- Code: pattern change and save/load hooks, so it needs more code space (grow the image).

## B. Longer patterns (more than two bars): bar chain done

A true 32- or 64-step pattern is hard: 16-bit step masks are used everywhere: parameters
(`STEP_<row>1/2`), change handlers, the pattern struct, the stored pattern parameters, and the UI
has 16 step buttons. The step engine limit comes from `LAST_A`/`LAST_B` and the pattern struct
(`FUN_600525F8`). A 32-step view would also need a page selector the panel does not have.

The useful part of the feature is a longer **arrangement**, and that is implemented as the bar
chain ([CHAIN.md](CHAIN.md)): each pattern plays up to eight bars, each with its own A and B step
set, painted with VARIATION A/B + pad 1..8 and saved with the pattern. Bars are independent
content, not replays of the pattern's two passes: the selected bar is loaded into the working copy
so TR-REC records it, and the pattern save is redirected to an append-only log in unused flash
(`0x3DA000`-`0x3DFFFF`), which leaves the pattern's own steps intact as the default for unrecorded
bars. Each side of a pattern has its own length: A plays bars 1..Na with its A steps, B plays
1..Nb with its B steps, and A+B plays the A sequence then the B sequence. Each pattern keeps its
own eight bars and its own two lengths, so switching pattern switches the phrases. Its code and
its 128-byte bar index do not fit the two developer-dump regions, so the chain uses the "grow the
image" method: the patcher extends the decompressed image to cover 0x60282FA0 and puts the code
and state at 0x60281200, above the firmware bss that the startup code zeroes, and moves the RTOS
pool start by 64 KB (0x60280988 -> 0x60290988) so the pool cannot reach it. The cave stays free
for motion/poly, so the chain combines with them and the web flasher offers every combination. It
is emulation-tested (249 chain checks plus the three combinations, including a simulated power
cycle, log compaction and the chip's write protection); the step engine is untouched and no
pattern slot is spent on a bar. The larger image still ends far below `appB`, and the flash log
lives outside the application's compressed range. While
VARIATION A or B is held, the pads show that side's bars: green, with the playing bar blinking
yellow, and the remaining pads dark, so only the bars that side has are lit; releasing the button
returns the pads to whatever the screen was showing, on any screen, and the row keeps working
after a pattern change. During playback the step view follows the bar that is playing, so TR-REC
edits what you hear, and a bar nobody edited is not rewritten (steady playback writes no flash).
A side's length grows with A + pad n and is set exactly (shrunk) with A + CLEAR + pad n.

## C. Per-instrument length (polyrhythm): done

Each instrument loops over its own number of steps (1-16). Medium difficulty, no 16-bit limit
involved: the step trigger tests one bit per mask, so a hook swaps in the bit of each
instrument's own head. **Works on a real unit**: playback, panel gesture, step LED view, and
lengths saved with each pattern in unused pattern parameters; see [POLY.md](POLY.md). Combined
with motion in `motion-poly` ([COMBO.md](COMBO.md)), works on the unit.

## D. Other ideas

| Idea | Difficulty | Notes |
|---|---|---|
| Per-step parameter locks (one value per step for one control) | Medium | Same mechanism as motion (`TR8_POST_CTRL` per step); only the input gesture changes |
| Probability / conditional trigs | Medium | Works on the unit: [COND.md](COND.md). It filters the step bit at the step trigger; its own flash log saves the conditions |
| Random / LFO on a control | Easy-medium | Per-step hook + `TR8_POST_CTRL`; no storage needed |
| Extra MIDI CC mappings | Unknown | Receive path not traced (FINDINGS open question 8) |
| Show values or names on the display | Easy-medium | `TR8_DISPLAY_TEXT` exists; the screen redraws over it |

## E. Per-track live effects (issue #10): done

Idea and request by **yesfuckingplease**
([issue #10](https://github.com/yo1frenchtoast/tr8-re/issues/10)): while the pattern plays, hold
an instrument button (BD, SD, ...) and turn REVERB or DELAY. Only that track goes into the effect,
on every step. The other tracks keep their programmed effect steps. It stops when the button is
released. Use: transitions
and drops (BD fader down, hold SD, delay up until it gets chaotic, release SD, delay down, BD up).

Report of 2026-12-21, from the disassembly only. Nothing is checked on a unit.

**Implemented** the same day and released in v1.9: [FXFOCUS.md](FXFOCUS.md). The open points below
were settled there: the release is read in the sequencer's clock tick (`bl` at `0x600090D0`, the
sequencer task only), the sends change in the call that sends the step number to the engine
(`0x60026374`, before the hits), and the knob is seen at the global control table call
(`0x600138D8`); all three sites were free. No wrapper on the send set functions was needed: the
sends are written at each step while a focus lasts.

### Why the stock firmware and the step lock cannot do it

Two things decide what goes into an effect:

- **Which instruments**: the reverb and delay send of each instrument, kit ids `_GR`
  (`0xAD`-`0xB7`) and `_SE` (`0xB8`-`0xC2`), 0 or 1 [unit]. They are kit data, set only in the KIT
  menu (and by CC with `fxcc`).
- **On which steps**: the RV and EC step rows, one row for all instruments [unit].

The REVERB and DELAY knobs are global. Motion v2 locks the 49 panel controls per step, so it can
lock the reverb level of a step, but for all instruments: neither the sends nor the effect rows
are controls that it records.

### What the firmware gives

- **Sends without a kit write** [code]. Each send has a set function in the sound-driver table
  (`0x6007ED88`) that sends the engine parameter `0x17`-`0x21` (reverb) or `0x22`-`0x2C` (delay)
  as 1.0 or 0.0 (FINDINGS section 6, "Sends per instrument"). A patch can call them directly: the
  engine changes, the kit does not, so nothing is marked for the store and nothing touches the
  flash. That the engine follows at once and without a click is [hyp].
- **Rows on every step** [unit]. MIDI notes 14 and 16 already force the RV and EC row to every
  step while held, with `FUN_60026B6E` (RV) and `FUN_60026B90` (EC) (FINDINGS section 10,
  "Notes"). The same functions are called by the pattern change handlers (`0x6000A660`,
  `0x6000A690`, `0x6000ABCE`, `0x6000ABFE`; the task of the parameter write), by
  `FUN_6000E152` at Start and **at every pattern wrap** (`0x6000E174`, `0x6000E186`; sequencer
  task), and by the MIDI notes (`0x600512D0`, `0x6005130C`, `0x60051EA4`, `0x60051EF0`; MIDI
  task). Each would put the pattern's row back during a hold, so each needs a detour.
- **Held buttons**: `FUN_60013168(id)` [unit]; instrument buttons `0x21`-`0x2B` (RS and HC
  swapped compared with the player order).
- The effects with the sequencer stopped are not reliable [unit, FINDINGS section 6]: the feature
  is for a playing pattern.

### Proposed design ("FX focus")

The requester's answers (issue #10, 2026-12-21): the knob decides the effect; several buttons
held = several tracks; **the other tracks keep their programmed effect steps**, no change for them.

1. **Focus**: for each effect (reverb, delay), a mask of the instruments in focus. An instrument
   joins the mask of an effect when that effect's knob moves while its button is held; it leaves
   both masks when its button is released.
2. **Per step, not per row.** The RV and EC rows are one row for all instruments, so "the held
   track on every step, the others on their programmed steps" cannot be a row. While an effect
   has a focus, its row is sent as every step, and at each step its sends are set to:
   instrument in focus: 1; other instrument: the kit's send if the pattern's row has this step,
   else 0. Without a focus, the kit's sends and the pattern's row are sent back. The sends go to
   the engine through their set functions: no kit write.
3. **Gesture**: pattern playing, instrument button(s) held, REVERB or DELAY knob moved. The
   knob move is the trigger, so a bare press stays stock (row select in TR-REC, mute in the
   MUTE mode, solo in the SOLO mode). One hand holds the buttons and the other turns one knob at
   a time: hold SD, turn DELAY, then REVERB, and SD goes into both (the owner's rule). After the
   release the effect is no longer fed by that track and its tail goes on [hyp until heard].
4. **Knob move detection**: wrappers on the set entries of the effect knobs in the sound-driver
   table (REVERB LEVEL `0x82` at `0x6007F1FC`, DELAY LEVEL `0x85` at `0x6007F220`, and TIME,
   GATE, FEEDBACK) see every change of the knob, whatever its source. They must take only a move
   made with an instrument button held, from the panel: a motion replay (sequencer task) or a CC
   (MIDI task) must not start a focus.
5. **Not possible: the ASSIGNABLE OUTs.** The requester asked for the effect on them too. The
   manual says an instrument routed to ASSIGNABLE OUT A or B leaves the MIX OUT and gets no
   reverb or delay: the effects come back only into the mix. Changing it would change the sound
   engine's routing, which is not known.

### Open points

- **The release and the steps.** The focus must end at the button release, and the sends change
  at each step before its hits. Every site that sees a release or a regular tick is taken:
  `0x600137D2` (chain, cond), the TR-REC screen vtable (motion2), the INST PLAY and INST REC
  vtables (solo), the free tick call `0x60019F64` (motion2); motion2 also has the per-step call
  `FUN_6000978E`. A per-step site in the sequencer, free, before the hits, can do both (it reads
  the held buttons). Finding it is the first piece of work.
- **Tasks** (review criterion 1). Each variable has one writer: the knob wrapper (panel) only
  arms a request; the per-step code (sequencer) owns the focus masks and the per-step sends. The
  rows are sent by three tasks in the stock firmware already (panel/parameter write, sequencer at
  each wrap, MIDI notes); the detours read the focus, they do not write it. Whether two engine
  writes from two tasks can interleave badly is not known.
- **Gesture conflicts**: instrument button + step pad is the stock weak/flam step in TR-REC; solo
  uses the instrument buttons in its SOLO mode; `fxcc` can write a send during a focus (the
  wrapper keeps it as the kit value).
- **Space**: the add-on region is full (motion2 and solo). The RTOS pool start moves again, as for
  the add-on region and the MIDI monitor (FINDINGS section 12).

Estimate: medium. One add-on of under 1 KB, no stored data (nothing lost on a power cut
or a reflash: the focus lives only while the button is held). A later step could lock the focus
per step in motion v2; that needs a change of its flash record and is out of scope.

## F. An FM engine (issue #7): open, on the DSP or on the ARM

Idea and request by **yesfuckingplease**
([issue #7](https://github.com/yo1frenchtoast/tr8-re/issues/7), 2026-12-26), after the request for
more drum engines by **wtkdwc**, who opened the issue: an FM engine for all the instruments, shaped
with the knobs, that can be saved as new machines next to the 808 and the 909. The way in was found
by **andrdobr666**: the wave servers that [tr8-samples](https://github.com/andrdobr666/tr8-samples)
uses.

Report of 2026-12-26, from the code and in emulation. **Result (2026-12-28): the first way below works.** Eight FM sounds on seven instruments run as DSP programs on the owner's TR-8 [unit]
([FMDRUMS.md](FMDRUMS.md)). They are fixed voices with the stock knobs. An FM engine with its own controls and saved "machines" is still not made: "What it needs" below stays true for it.

### Answer

- **FM as a DSP program of its own: possible in principle** (corrected on 2026-12-26). This page said no,
  because the format of the DSP programs was not known. **cold-inferno** showed that it is
  ([comment](https://github.com/yo1frenchtoast/tr8-re/issues/7#issuecomment-8103032140)):
  it is the instruction set that **enorrmann** documented for the SYSTEM-8 and the SYSTEM-1, and
  cold-inferno runs their own Game Boy style engine on a TR-8. The format is confirmed in our image
  (FINDINGS section 10, "The DSP programs") [code]. This is the first way to
  study: the sound stays where Roland makes it, and the trigger and the knobs can keep their routines.
  What a BD tone reads and writes is known (FINDINGS section 10, "The interface of a tone"): the trigger
  `A100`, four parameters set by the stock knobs, the output `A107`. enorrmann's repository has
  two-operator FM oscillators at 33 to 62 instructions per voice (tested in their emulator, not on a unit);
  the BD tones have 90 to 170.
  **A fixed FM voice runs on the owner's TR-8** [unit, 2026-12-27]: `patches/fmbd/fmbd.s`, 76
  instructions, 496 bytes with the end words, against 103 instructions and 954 bytes for BD model 2. It has the same
  trigger, knobs and output: TUNE and DECAY follow the stock tone, ATTACK sets the FM depth. The unit
  gives the emulator's figures. That build had it in the place of BD tone 3; the patch `fmbd` now puts it on pad 8 and keeps the stock tones
  ([FMBD.md](FMBD.md)). Build 56 passes the ten-minute test, without the click of build 55 [unit].
- **FM computed by the ARM, in place of an instrument's sample tone: not excluded.** The path
  exists and is known (FINDINGS section 10, "The audio interrupt"). The CPU time left is not known.
- **FM sounds as samples: possible today**, with tr8-samples: render the sound on a computer and load it
  as a tone. It is experimental, and the FM itself cannot be changed on the TR-8.

### Why it is not excluded

- The servers send **one word per voice and per call**, and only when the DSP asks. A patch
  would compute this word instead of reading it from the table.
- A minimal voice (two sine operators, amplitude and FM depth envelopes, a pitch sweep, 32-bit
  fixed point, no FPU needed) compiles to **32 instructions** for Cortex-M3.
- Worst case, every voice at every call: 3 voices in `appA` = 96 instructions, 8 in `appB` = 256.
  Roland's own handler in `appA` already goes from 143 to 365 instructions when USB audio runs.
  This compares instruction counts only: multiplications and SDRAM reads take longer.
- Tune, decay and level could stay with the DSP, if it treats these words as it treats the stock
  samples [hyp].

### What it needs

1. **Two chips.** BD, SD and HC are in `appA`; the eight others are in `appB`. tr8-samples changes `appB`, and since
   2026-12-27 `fmrs`, `fmhh` and `fmcy`, then `fmtom`, do it too, with andrdobr666's method.
2. **Controls.** Most instruments have only TUNE and DECAY. An FM voice needs at least a ratio, an FM
   depth and a depth envelope, so a second function for the knobs, or an edit screen. The knob values
   of the eight `appB` instruments already reach that chip (FINDINGS section 10, "Knobs to
   sound-engine calls").
3. **Storage.** A kit keeps the tone numbers, not the knob positions. A saved "machine" needs its
   own record in flash, with the rules of DEVELOPING.md section 7, and a copy sent to `appB`: the
   link carries parameter writes, so new ids or a new message are needed.
4. **Tone numbers.** New tones go above the stock count, where the stock firmware can read a null
   pointer after a reflash (FINDINGS, "Tone numbers: range and tables").

### Next step: one measurement

A small test build, `cpuprobe-midimon` ([CPUPROBE.md](CPUPROBE.md)), turns on SysTick and measures the
time between two audio interrupts, the time spent inside and the idle time in `appA`. It gives the
clock and the free CPU time. It passes in emulation and waits for its run on a unit. For
`appB` the result must also come back to the main processor, which no patch does yet. If there is room, the second build is one fixed FM voice on BD's sample tone: it shows
whether the sound is clean and whether TUNE and DECAY act on it.

Estimate: the measurement is small. The complete feature (11 voices, edit controls, saved
machines) is large, larger than motion v2.
