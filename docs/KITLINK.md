# Pattern memory: kit and controls per pattern ("kitlink")

A pattern with memory keeps its kit and the values of its knobs and faders. When you change to
it, its kit is loaded and every control goes back to the value it had when you left the pattern.
A knob or fader whose physical position differs does nothing until you turn it past the recalled
value ("catch"). Idea and request by [Guntheriscariot](https://github.com/Guntheriscariot) in
[issue #5](https://github.com/yo1frenchtoast/tr8-re/issues/5).

The pattern memory is built on the core of **lock and recall** ("kitlock",
[KITLOCK.md](KITLOCK.md), released in v1.3): CLEAR + KIT freezes the pattern's kit and controls,
TAP + KIT brings them back. KITLOCK.md also describes the shared core; this document describes it
from the pattern memory's side. The two features work together ([below](#with-lock-and-recall)).

Status: **released in v1.5, works on a real TR-8** (the owner's; the requester has not answered yet).
- The first step, kit linked to the pattern, passed the hardware test below on the repository
  owner's TR-8 (2026-11-30), with the `motion-poly-chain-cond-kitlink` build.
- The controls (snapshot, recall, catch, flash log) passed hardware tests 9-15 on the owner's
  TR-8 (2026-11-30). Test 16 (an older build, then this one again) passed on 2026-12-11.
- The double press and the pad colour passed hardware tests 17-20 on the owner's TR-8
  (2026-11-30).
- On 2026-12-02 the code was rebuilt on the shared core of lock and recall, with no behaviour
  change (the 94 checks of `emu_kitlink.py` pass unchanged). On 2026-12-11 it was rebased on v1.4
  (the motion fix) and build 40 (`motion-poly-chain-cond-kitlink-kitlock`) passed the hardware
  tests again on the owner's TR-8, with test 16. Released in v1.5.
- Every build is checked in emulation (`tests/run_all.sh`).

## Use

With the web flasher, tick "Pattern memory" and any other mod. Or:

```sh
python3 -I tools/tr8patch.py TR8_UPD.BIN TR8_UPD_kitlink.BIN --patch kitlink
```

Every other build has a `-kitlink` variant (`motion-poly-chain-cond-kitlink`, ...).

| Gesture | Result |
|---|---|
| Hold PTN SELECT, press KIT | Memory on for the pattern in use. It is linked to the kit in use, and the display shows that kit (`L  2` = kit 2, `L 16`). The values of the controls in use become its snapshot. Nothing is loaded. On a pattern with memory: memory off (` OFF`), and the kit and the controls stay. With no valid kit in use: `----`, nothing changes. |
| Leave a pattern with memory (stopped or playing) | Its snapshot takes the values of the controls in use. The kit in use is saved into its own memory if it was edited (with the effect types when the setup option "effects with the kit" is on). |
| Leave the controls still for 2 s on a pattern with memory | Its snapshot is taken too, so a power cut keeps the last values. |
| Change to a pattern with memory | Its kit is loaded. Then each control takes its value from the snapshot, through the firmware's own control path: the sound, the effects, the shuffle and the tempo fine follow. |
| Turn a knob or fader that is not caught | Nothing happens until its position reaches the recalled value, or passes it. From then on it acts as usual. Each control is caught on its own. |
| Double press on a pattern pad in PTN SELECT (the same pad twice within 0.3 s) | The change is stock, even if the pattern has memory: no kit load, no recall. The pattern's snapshot is kept: it takes the values in use only if a control is moved by hand on that pattern (then as usual: on leaving it, or after 2 s). |
| PTN SELECT | The pads of the patterns with memory are green. The pad of the pattern in use, a pending pattern and the patterns of a chain keep their stock colours. |
| Change to a pattern without memory | Nothing changes, as on a stock TR-8. The controls keep the values in use, and a control that is not caught yet stays not caught. |
| KIT + pad | Unchanged: choose any kit by hand. The next change to a pattern with memory loads that pattern's kit again. |

The snapshot holds the 48 controls (ids 1-48, FINDINGS section 8): the instruments' tune, decay,
the other knobs and the level faders, accent, reverb, delay, shuffle, tempo fine and the external
input. **The master volume (id 0) is never recalled.**

The gesture text stays on the display while PTN SELECT is held.

Several patterns can share a kit. For example, to give patterns 1, 6 and 9 kit 2:
1. KIT + pad 2.
2. On each pattern: PTN SELECT + pad, then PTN SELECT held + KIT.

Each of these patterns keeps its own snapshot of the controls. Edits to the kit itself (the sound
of an instrument, pan, accent, sends) are shared: a change made on pattern 1 is there on 6 and 9.

**What a kit holds** (FINDINGS section 6):
- per instrument: the sound (`_NUM`), pan, accent, and the reverb and delay sends;
- the three effect types, when System `0x16` = 1.

The knob and fader values are not part of the kit. The snapshot keeps them.

MIDI Program Change still selects a kit, as in the stock firmware. A MIDI CC that moves a
parameter does not change the controls' value table [hyp], so it is not part of the snapshot.

## How it works

`patches/kitlink/`: `core.c` (the hooks, the pattern change, the snapshot, the recall, the catch
and the kit load), `link.c` (the pattern memory's gestures and its automatic snapshots) and
`store.c` (the flash log). `build.sh` compiles them with link-time optimization (`-flto`), so the
split costs no code size. Five hooks, all in the panel task (DEVELOPING.md
section 3):

| Hook | Site | Task | Tag |
|---|---|---|---|
| `kitlink_kit` | `0x600196FE`, `bl FUN_600186FA` in the KIT case of the global button handler `FUN_6001961E`, replaced by `b.w` | panel | [code] |
| `kitlink_tick` | `0x60019F56`, `bl FUN_6001B12E` (Setup index `0x15`) in the screen tick `FUN_60019F2A`, every 50 ms | panel | [code] |
| `kitlink_ctl` | `0x600138A0`, `bl FUN_6001A27C` (the modal check) at the top of the control handler `0x60013892` | panel | [code] |
| `kitlink_pad` | `0x6004CE08`, `bl FUN_600186FA` (Setup[3] = pad) for a bare pad in the PTN SELECT screen's press handler `FUN_6004CCEC` | panel | [code] |
| `kitlink_led` | `0x60016554`, `bl FUN_6001774E` in the PTN SELECT pad loop (mode 1) of the step LED painter `FUN_60016386` | panel | [code] |

No other patch uses these sites, so kitlink combines with every build: the sites are the union and
the payload is a merge (`patches/kitlink/build.sh`, `tools/merge_payloads.py`). The lock alone
uses the first three sites only.

**Builds.** `build.sh` compiles the core with one or both features (`KL_LINK`, `KL_LOCK`):
`payload.json` (pattern memory, patch `kitlink`), `payload_lock.json` (`kitlock`) and
`payload_both.json` (`kitlink-kitlock`), each also merged with the 15 other builds
(`payload[_lock|_both]_<base>.json`, patches `<base>-kitlink`, `<base>-kitlock`,
`<base>-kitlink-kitlock`).

The code and its state are at `0x6028F750`-`0x60290987` (4664 bytes), the top of the 64 KB that
the RTOS pool move frees. Both features together use 4540 bytes. The conditional trigs are below:
their region ends at `0x6028F750`, and their RAM ends at `0x6028F74C` (their payloads did not
move when the boundary went down from `0x6028F800`).

**The gesture.** The PTN SELECT screen's press handler `FUN_6004CCEC` returns 0 for button `0x15`
(KIT), so the press reaches `FUN_6001961E` [code]. In its KIT case the hook calls `kitlink_kit_c`.
- With PTN SELECT (`0x12`) held, it toggles the memory. Then it leaves `FUN_6001961E` the way its
  other cases do (`movs r0, #1; pop {r3-r7, pc}`, as at `0x60019A2A`): the mode and the screen do
  not change.
- Otherwise it calls the setter with the original arguments and returns to `0x60019702` (stock KIT).
- Until the snapshots are read from flash (the first ticks), the press is always the stock KIT.

**Double press.** In the PTN SELECT screen, a pad pressed alone (no LAST STEP, CLEAR or PTN
SELECT held, and only one pad held) sets Setup[3], the pattern chosen, at `0x6004CE08`. When
Setup[3] is already that pad, the handler first writes -1 and then the pad again: a second press of
the same pad chooses the same pattern again and does nothing else [code]. Two pads held at once
make a stock pattern chain (`FUN_60018CE8`), which does not reach that call. `kitlink_pad` notes
the pad and resets a tick counter, then calls the setter. The same pad again within 6 ticks
(0.3 s) marks a double press for that pattern.
- Each pattern change is handled only 6 ticks after the last pad press, so the second press can
  come first. While playing, the change comes at the end of the pass, so this adds no delay in
  practice; when stopped, the recall comes 0.3 s after the press.
- A change to the double-pressed pattern is stock: no kit load and no recall. The pattern is then
  marked "bare": its snapshot is not taken (on leaving, nor after 2 s) until a control is moved by
  hand (an event within 16 of the physical position, that goes through). Motion playback does not
  count as a hand move.
- A double press on the pattern in use is forgotten after 0.3 s. A single press of another pad
  clears the mark.

**Pad colour.** In PTN SELECT (Setup[0] = 1) the painter `FUN_60016386` gives each pattern pad a
palette colour (table `0x6006061C`) [code]: `0x00` the play position, `0x0C`/`0x0D` the pattern in
use, `0x0F` the pending pattern (`0x10` when stopped), `0x10` a pattern of the chain, `0x0E` the others, `0x11` in
another state (`0x6001677C` = 2 or 3). `kitlink_led` replaces `0x0E` by `0x2A` (green [unit], also in
PTN SELECT: hardware test 17) for a pattern with memory, then calls `FUN_6001774E`, so the chain's LED hook
inside it still runs.

**The pattern change.** At each tick `kitlink_tick` compares Setup[2] (the pattern in use) with the
pattern it saw last. This catches both kinds of change:
- the change made while stopped (`FUN_60018A10`, at once);
- the pending change that the clock tick applies at the end of the pass (`FUN_6000E4A6`,
  sequencer task).

The kit and the controls are never touched from the sequencer. On a change from pattern *o* to
pattern *n*:

1. If *o* has memory, its snapshot = the controls' value table (`0x6014894C + id * 8`, s16; the
   control handler stores each event's value there [code]). If a value changed, the pattern is
   marked for the flash log.
2. If *n* has memory, linked to kit *m*, the hook does the steps of the stock kit select (KIT
   screen, `0x6004CABC`-`0x6004CB2A`):
   1. Current kit *k* = Setup[1]. If area 3 slot 0 differs from slot *k*+1 (55 words),
      `FUN_6001AA3C(Patch, k)` saves it. When System `0x16` = 1 and area 2 slot 0 differs from
      slot *k*+1, `FUN_6001BDD0(Efx, k)` saves the effect types.
      - The stock KIT screen uses a dirty flag (screen object +0x28) for the same purpose.
      - Comparing the values also catches edits made outside that screen, and does not depend on
        that flag.
   2. If *k* = *m*, the kit part stops here.
   3. Setup[1] = *m* and System `0xE` = *m* (`FUN_600186FA`). `FUN_6001AA9C(Patch, m)` loads the
      kit, and `FUN_6001BE22(Efx, m)` the effect types when System `0x16` = 1. Then the repaint
      bits `0x04 | 0x40` are set.
3. If *n* has a snapshot, each control whose value in the table differs from the snapshot gets the
   event `{0x0B, id, value}` through the ADC change callback `0x60000CC0`. This is the same event
   as a real move [unit, motion]. The panel task applies it with the normal code.

**Catch.** The control handler `0x60013892` calls the modal check `FUN_6001A27C` first. When the
check returns non-zero, the handler returns before it stores the value. `kitlink_ctl` takes the
event's id (r6) and value (r4) and decides:
- **Physical position.** It reads the last value that the ADC driver sent for the control [code]:
  - Control table `0x600544D0`: 8 bytes per id, byte 0 = type, word 1 = index.
  - Type 0, knobs: values at `0x60126588` (handler `0x60000F72`).
  - Type 1, faders: values at `0x601269D6` (handler `0x60001076`).
  - Type 2, knobs with a centre detent: values at `0x6007DC1C` (`FUN_60001242`).
- **At a recall**, a control whose position is more than 2 from the recalled value waits. It
  waits for the position to go up to the value, or down to it.
- **Each event of a waiting control:**
  - Our own recall event (marked when posted) goes through.
  - If the position has reached or passed the value, the control is caught, and the event goes
    through.
  - An event more than 16 from the position does not come from the control itself (motion
    playback, for example). It goes through.
  - Otherwise the event is dropped: the hook returns 1, as the modal check does.
- **Edges.** The master volume and the events before the first tick always go through. Otherwise
  the original check runs, with its argument and the handler's return address.

**Latency.** The tick runs every 50 ms [code], so during playback the new pattern can play up to
one tick with the previous kit and controls. On the unit, no wrong kit was heard at the pattern
change [unit, kit only], and no glitch at the recall of the controls while playing (hardware
test 12) [unit].

**Notification.** `FUN_6001AA9C` copies the slot with `FUN_6000F3EC`, which notifies the
observers synchronously (FINDINGS section 6). The chain froze the unit when it sent that
notification from the press dispatch (CHAIN.md). The stock KIT screen calls the same load from
the press dispatch, and this patch calls it from the screen tick. The unit does not freeze when the
kit changes, stopped or playing [unit]. The recall only posts control events. They take the path
that motion playback takes, which works on the unit [unit, motion].

## Storage

**Kit link.** The link is the kit number + 1 (1..16; 0 = no memory) of each pattern.
- It is in the unnamed Ptn2 id `0x127` (index 0). No firmware code reads it, and it is 0 in every
  factory pattern (FINDINGS section 6). The poly patch uses indices 4..14 and the chain index 17.
- The toggle writes it with the firmware's Ptn2 setter `FUN_6001D432`, which marks the pattern
  changed. The firmware's own pattern save then stores it with the pattern (area 6).
- A RAM mirror (16 bytes) is filled from area 6 slots 1..16 at the first tick and updated by each
  toggle. A value outside 1..16 is not a link.

**Snapshots.** `patches/kitlink/store.c`, the log of the conditional trigs (COND.md "Storage") with
its own place and keys. It follows the rules of DEVELOPING.md section 7.
- **Place.** Flash `0x3BA000`-`0x3C1FFF`: eight 4 KB blocks of sixteen 256-byte slots, below the
  conditional trigs' log.
  - Roland's file only holds `0xFF` padding there.
  - Every file that `tr8patch.py` or the web flasher builds now ends its update range at block
    `0x3B9`. `keep_log` refuses to build when that range is not padding.
  - [hyp: nothing in the firmware uses that range. It is above the last application module, which
    ends at `0x2F4000`.]
- **Record.** One slot holds the magic `KLM1`, a 32-bit sequence number, the key word (pattern
  0..15 in bits 0-7, bit 8 = locked), a checksum (FNV-1a), then the 48 control values (64 bytes,
  inside one flash page). The newest valid record of a key wins. A reclaim copies a record with
  its key word as it is.
- **Ring.** One block is always kept erased.
  - When the head block is full, the head moves to the erased block. Then the block with the
    fewest current records is reclaimed: its records are copied to the head, and only then the
    block is erased.
  - A cut during a reclaim is finished at the next save.
- **Load.** At the first ticks, once the firmware's own store is idle, every slot is read and
  checked.
- **Write.** One record per tick, read back after programming.
  - A failed write changes no index and keeps the pattern marked. The display shows `FAIL` for
    one second. The write is tried again at the next change.
  - With the Pattern Lock on (System `0x27`), nothing is written. The snapshots stay in RAM and are
    written once the lock is off.
- **The firmware's own store.** Nothing touches the flash while its busy byte `0x6027F558` is set;
  the write waits for the next tick [code].

No other flash access. The kit and effect saves are the firmware's commits: they copy the slot in
RAM and ask the storage manager, which writes in the system task (FINDINGS section 6).

DEVELOPING.md section 7:

- **Slots checked before use:** the pattern (Setup[2]) and the kit (Setup[1]) are used only in
  0..15. A stored link is used only in 1..16, and a stored record only with a valid magic, key
  and checksum.
- **Sequence-number wrap:** compared as a signed difference, as in the conditional trigs' log.
- **What is lost, and when:**

| Event | Links | Snapshots |
|---|---|---|
| Power off | Kept, if the pattern was saved (the stock save) | Kept, as at the last pattern change or the last 2 s without a control move |
| Power cut while saving | The firmware's journaled store | The record being written keeps its old value; every other record is kept |
| Pattern Lock on, then power off | The toggles made meanwhile are lost | The snapshots taken meanwhile are lost |
| A write the chip drops | (firmware) | Kept in RAM, `FAIL` shown, tried again at the next change |
| Flash another build of this version of the patcher or later | Kept | Kept; a build without kitlink ignores them |
| Flash a build from before this change, or Roland's file | Kept in the patterns, ignored by the stock firmware | Lost |
| Flash a pattern memory build made before the lock (2026-12-02) after locking | Kept | A locked pattern's newest record is not valid there (bit 8): it falls back to the pattern's older record, or none |
| Flash a build without the lock after locking | Kept | Kept; the lock is ignored, and the next write of that pattern clears it |
| USB backup (`TR8_PTN`) | Not in it (only named ids) | Not in it |

## With lock and recall

Builds `kitlink-kitlock` and `<base>-kitlink-kitlock` have both features ([KITLOCK.md](KITLOCK.md)
for the lock's gestures).

| Action | Result |
|---|---|
| CLEAR + KIT on a pattern with memory | Locked: its snapshot is the controls in use; the automatic snapshots of that pattern stop. |
| Leave a locked pattern | No snapshot. The kit memory of a locked pattern is never written. |
| Double press on a locked pattern's pad | Stock change, as for any pattern with memory. |
| CLEAR + KIT on a locked pattern | Unlocked; the automatic snapshots start again, the memory stays on. |
| PTN SELECT + KIT on a locked pattern | Memory off and unlocked. |

## Limitations

- Patterns that share a kit share its edits (sound, pan, accent, sends). The controls are per
  pattern.
- A control that is not caught does nothing until it reaches the recalled value. This is the
  intended behaviour, as on an Electribe.
- The kit and the controls change up to one screen tick (50 ms) after the pattern [code]. No delay
  was heard on the unit for the kit [unit].
- A MIDI CC is not part of the snapshot [hyp].

## Tests

`tests/emu_kitlink.py` (94 checks) runs on `kitlink` and on each of the 15 `-kitlink`
combinations. `tests/run_all.sh` also runs the tests of the combined features on each combined
image.

What the test runs on the firmware's own code:
- the KIT press, through `FUN_6001961E`;
- the kit loads, through `FUN_6001AA9C`/`FUN_6001BE22`;
- every control event, through the control handler `0x60013892`;
- the flash, through the firmware's own drivers on the flash model of `tests/periph.py`.

Covered:

- the hook sites and the pool move;
- before the first tick, PTN SELECT + KIT is the stock KIT;
- first tick: links read from flash (a value outside 1..16 is not a link), nothing loaded;
- change to a pattern without memory: nothing. To a pattern with memory: its kit is loaded, and
  nothing is saved when the kit is unchanged. An edited kit is saved into its own memory.
- PTN SELECT + KIT:
  - taken, with no mode or screen change;
  - the kit in use is stored (`L  2`, `L 16`), and nothing is loaded;
  - three patterns share one kit: no load between them, then a load from another kit and back;
  - the text is released with PTN SELECT;
  - KIT alone stays stock;
  - memory off;
  - no valid kit in use (`----`).
- effects with the kit (System `0x16` = 1): edited effect types are saved, and the new kit's are
  loaded;
- Setup[2] or Setup[1] out of range;
- the controls:
  - the snapshot on leave;
  - the recall posts only the differing controls, never the master volume;
  - the firmware stores the recalled values;
- catch:
  - a knob below the value, then reaching it;
  - a fader that jumps past the value;
  - the shuffle knob (centre detent);
  - an event far from the position (motion playback) goes through;
  - a pattern without memory leaves the waiting controls waiting;
- double press and pad colour:
  - a single press: nothing in the 0.3 s after it, then the recall;
  - a double press: no kit load, no recall; the snapshot is kept when nothing is moved, and takes
    the values in use after a hand move;
  - a double press on the pattern in use is forgotten;
  - the colour of a pattern with memory, and the stock colours of the others;
- storage:
  - the records;
  - a power cycle;
  - the Pattern Lock;
  - the firmware's busy byte, also at boot;
  - a dropped write (`FAIL`, no retry on its own, written at the next change);
  - the 2 s snapshot, taken once;
  - 60 changes across reclaims;
  - a power cut at each flash operation of a run that crosses a reclaim;
  - writes inside the log only.

Not covered by emulation: the timing against the playing pattern, the sound engine and the
observers (stubs), the screens that may take a control event, the storage manager's write.

Lock and recall: `tests/emu_kitlock.py` (KITLOCK.md "Tests") also runs on `kitlink-kitlock` and its
15 combinations, with `emu_kitlink.py`: no snapshot on leaving a locked pattern, the double press,
PTN SELECT + KIT unlocks.

## Hardware test

Kit link, passed on the owner's TR-8 (`motion-poly-chain-cond-kitlink`, 2026-11-30):

| # | Do | Expect |
|---|---|---|
| 1 | Back up (USB). Flash, switch on, play a factory pattern, change patterns and kits | Normal, no freeze |
| 2 | KIT + pad 2, then PTN SELECT held + KIT on patterns 1 and 6 | `L  2`; the mode stays PTN SELECT |
| 3 | KIT + pad 3, PTN SELECT held + KIT on pattern 2. Stopped, switch between 1, 2 and 6 | Kits 2, 3, 2 |
| 4 | The same while playing | The kit follows at the pattern change; note any wrong sound at the first step |
| 5 | On pattern 1, change an instrument's sound, go to pattern 2, then 6 | Pattern 6 (same kit 2) has the change |
| 6 | Power off and on, switch patterns | The links and the kit change survive |
| 7 | PTN SELECT held + KIT on pattern 2 | ` OFF`; switching to 2 no longer changes the kit |
| 8 | KIT alone, KIT + pad, MIDI Program Change | Stock behaviour |

Controls, tests 9-15 and 17-20 passed on the owner's TR-8 (2026-11-30). On 2026-12-11, build 40
(`motion-poly-chain-cond-kitlink-kitlock`, on the shared core and the v1.4 motion) passed tests
1-3, 9, 10, 13-15, 16 and 17-19, and the lock, on the owner's TR-8:

| # | Do | Expect |
|---|---|---|
| 9 | Memory on patterns 1 and 2. On 1, BD tune fully left. On 2, BD tune fully right. Back to 1 | BD tune sounds fully left |
| 10 | Turn BD tune slowly from the right | No change until the knob reaches the left; then it follows |
| 11 | The same with a level fader, shuffle and tempo fine | The same |
| 12 | Pattern changes while playing, with the knobs set differently | The sound follows at the change; note any glitch |
| 13 | Motion recording on a control of pattern 1, then back to 1 from 2 | The motion plays |
| 14 | Change a knob on 1, wait 3 s, power off and on, go to 2 then 1 | The value comes back |
| 15 | The master volume | Never changes at a pattern change |
| 16 | Flash an older build, then this one again | The links come back; the snapshots are empty |
| 17 | PTN SELECT with memory on patterns 1 and 2, not on 3 | Pads 1 and 2 green (the pad in use keeps its colour), 3 stock |
| 18 | Stopped, on pattern 1: single press on pad 2 | Pattern 2 with its kit and knobs, about 0.3 s after the press |
| 19 | Stopped and playing: double press on pad 1 from pattern 2 | Pattern 1 plays with pattern 2's kit and knobs. Back to 2 then 1 with single presses: pattern 1's own state comes back |
| 20 | Double press on pad 1, move BD tune, single press on pad 2, then pad 1 | Pattern 1 now has the values that were in use, with the move |

Lock and recall: hardware tests 21-26 in [KITLOCK.md](KITLOCK.md).

## History

- 2026-11-30: first build, beta (branch `beta/kitlink`), emulation only. Pattern N was linked to
  kit N. The same day, before any test, the link was changed to store a kit number, so several
  patterns can share one kit (the owner's request). The hardware tests 1-8 passed on the owner's
  TR-8 (`motion-poly-chain-cond-kitlink`).
- 2026-11-30: Guntheriscariot's reply: the request is the full state per pattern, as on an
  Electribe. This added the control snapshot, the recall, the catch, the flash log at `0x3BA000`,
  and the end of the update range at block `0x3B9` for every build. The hardware tests 9-15 passed
  on the owner's TR-8 the same day; no glitch heard at the recall while playing.
- 2026-11-30: Guntheriscariot asked to choose at each change whether the state comes back. Added
  the double press (a stock change) and the green pads of the patterns with memory in PTN SELECT.
  The hardware tests 17-20 passed on the owner's TR-8 the same day.
- 2026-12-02: branch `beta/kitlock`. The code is split into a core (`core.c`) and the pattern
  memory (`link.c`), with no behaviour change (the 94 checks of `emu_kitlink.py` pass unchanged).
  Lock and recall (`lock.c`) on the same core, alone or with the pattern memory. The region starts
  at `0x6028F750` (was `0x6028F800`). The hardware tests 21-26 passed on the owner's TR-8.
- 2026-12-02: lock and recall merged to `main` with the core, without the pattern memory, and
  released in v1.3. At the owner's request, `beta/kitlink` was rebuilt on top of `main` (one commit
  on the core), so that its beta page offers the lock too.
- 2026-12-11: no answer from the requester yet; the owner decided to merge. Rebased on v1.4, the
  motion-based payloads rebuilt, build 40 passed on the owner's TR-8 (with test 16), merged to
  `main` and released in v1.5.
