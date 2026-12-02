# Lock and recall: freeze a pattern's kit and controls ("kitlock")

Hold CLEAR and press KIT: the pattern in use is locked with the kit in use and the values of its
knobs and faders. Change anything (a drop, a build-up). Then hold TAP and press KIT: the locked
kit and controls come back. A knob or fader whose physical position differs does nothing until
you turn it past the recalled value ("catch").

The code is a core shared with the pattern memory ("kitlink", each pattern follows its kit and
controls automatically), an idea of [Guntheriscariot](https://github.com/Guntheriscariot) in
[issue #5](https://github.com/yo1frenchtoast/tr8-re/issues/5). The pattern memory is in beta on
branch `beta/kitlink` (an earlier version without the shared core), with its own document there.

Status:
- Hardware tests 21-26 below passed on the repository owner's TR-8 (2026-12-02), with the
  `kitlock` build, the build with the pattern memory and the build with every mod.
- The core (kit load, recall, catch, flash log) passed the pattern memory's hardware tests on the
  same TR-8 (2026-11-30); the facts tagged [unit] below come from them or from tests 21-26.
- Every build is checked in emulation (`tests/run_all.sh`).
- Validated by the owner on 2026-12-02: the web flasher shows it as tested on a TR-8.

## Use

With the web flasher, tick "Lock and recall" and any other mod. Or:

```sh
python3 -I tools/tr8patch.py TR8_UPD.BIN TR8_UPD_kitlock.BIN --patch kitlock
```

Every other build has a `-kitlock` variant (`motion-poly-chain-cond-kitlock`, ...).

| Gesture | Result |
|---|---|
| Hold CLEAR, press KIT, pattern not locked | The kit in use is linked to the pattern and saved into its own memory if it was edited (the effect types too when the setup option "effects with the kit" is on). The values of the 48 controls are the pattern's snapshot. The pattern is locked: `LOCK`. With no valid kit in use: `----`, nothing changes. |
| Hold CLEAR, press KIT, locked | Unlocked, and the link is removed: `UNLK`. The pattern is stock again. |
| Hold TAP, press KIT, locked | Recall: the pattern's kit is loaded again from its memory (also when it is the kit in use), then each control takes its locked value, with the catch. ` RCL`. |
| Hold TAP, press KIT, not locked | `----`, nothing else. |
| Play with a locked pattern | Change knobs, faders and the kit freely. Nothing is saved: no snapshot, and the kit memory of a locked pattern is never written. |
| Change to a locked pattern | Its kit is loaded again from memory when the kit in use differs from it, then its controls are recalled. |
| Turn a knob or fader that is not caught | Nothing happens until its position reaches the recalled value, or passes it. From then on it acts as usual. Each control is caught on its own. |
| Change to a pattern that is not locked | Nothing changes, as on a stock TR-8. A control that is not caught yet stays not caught. |
| KIT alone, KIT + pad | Unchanged: choose any kit by hand. |

The gesture text stays on the display while CLEAR or TAP is held. TAP + KIT never changes the
tempo, even when repeated.

The snapshot holds the 48 controls (ids 1-48, FINDINGS section 8): the instruments' tune, decay,
the other knobs and the level faders, accent, reverb, delay, shuffle, tempo fine and the external
input. **The master volume (id 0) is never recalled.**

**What a kit holds** (FINDINGS section 6):
- per instrument: the sound (`_NUM`), pan, accent, and the reverb and delay sends;
- the three effect types, when System `0x16` = 1.

The knob and fader values are not part of the kit. The snapshot keeps them.

**The kit.** A locked pattern's kit is the firmware's kit memory itself (area 3 slot *k*+1, and
area 2 for the effect types): the lock saves it, and the core then never saves that kit again
while a locked pattern uses it (`save_kit`, `kit_locked`). Patterns that share a kit share its
locked sound: locking one of them saves the kit for all. Another kit chosen by hand on a locked
pattern is saved as usual when the pattern changes. The stock firmware can still save a kit by
itself: the KIT screen when its dirty flag is set, and a MIDI Program Change (FINDINGS section 6)
[code]; that overwrites the locked sound.

MIDI Program Change still selects a kit, as in the stock firmware. A MIDI CC that moves a
parameter does not change the controls' value table [hyp], so it is not part of the snapshot.

## How it works

`patches/kitlink/`: `core.c` (the hooks, the pattern change, the snapshot, the recall, the catch
and the kit load), `lock.c` (the gestures) and `store.c` (the flash log). The core is built with
`KL_LOCK` (and `KL_LINK` for the pattern memory's `link.c`, not merged yet:
[HANDOVER.md](HANDOVER.md) section 3). `build.sh`
compiles them with link-time optimization (`-flto`). Three hooks, all in the panel task
(DEVELOPING.md section 3):

| Hook | Site | Task | Tag |
|---|---|---|---|
| `kitlink_kit` | `0x600196FE`, `bl FUN_600186FA` in the KIT case of the global button handler `FUN_6001961E`, replaced by `b.w` | panel | [code] |
| `kitlink_tick` | `0x60019F56`, `bl FUN_6001B12E` (Setup index `0x15`) in the screen tick `FUN_60019F2A`, every 50 ms | panel | [code] |
| `kitlink_ctl` | `0x600138A0`, `bl FUN_6001A27C` (the modal check) at the top of the control handler `0x60013892` | panel | [code] |

No other patch uses these sites, so the lock combines with every build: the sites are the union
and the payload is a merge (`patches/kitlink/build.sh`, `tools/merge_payloads.py`):
`payload_lock.json` (patch `kitlock`) and `payload_lock_<base>.json` (patches `<base>-kitlock`).

The code and its state are at `0x6028F750`-`0x60290987` (4664 bytes), the top of the 64 KB that
the RTOS pool move frees. The lock uses 4064 bytes; with the pattern memory the core uses 4540.
The conditional trigs are below: their region ends at `0x6028F750`, and their RAM ends at
`0x6028F74C`.

**The gestures.** The KIT press reaches `FUN_6001961E` when the screen declines it [code]. In its
KIT case the hook calls `kitlink_kit_c`:
- With CLEAR (`0x1C`) held, it locks or unlocks; with TAP (`0x2E`) held, it recalls. Then it
  leaves `FUN_6001961E` the way its other cases do (`movs r0, #1; pop {r3-r7, pc}`, as at
  `0x60019A2A`): the mode and the screen do not change.
- Otherwise it calls the setter with the original arguments and returns to `0x60019702` (stock KIT).
- Until the snapshots are read from flash (the first ticks), the press is always the stock KIT.

The press of CLEAR alone does nothing in `FUN_6001961E` [code]. The press of TAP runs the tap
tempo `FUN_6001A340(0x60149F28)` first: the first tap only arms it (state 1, 3 s window), the
second records an interval, the tempo changes from the third [code]. TAP + KIT writes 0 to that
state, so repeated recalls never set a tempo [unit: hardware test 23]. The KIT press with CLEAR or
TAP held reaches `FUN_6001961E` in TR-REC, INST PLAY and PTN SELECT [unit: hardware test 22]; the
PTN SELECT screen declines KIT [code].

**The pattern change.** At each tick `kitlink_tick` compares Setup[2] (the pattern in use) with the
pattern it saw last. This catches both kinds of change:
- the change made while stopped (`FUN_60018A10`, at once);
- the pending change that the clock tick applies at the end of the pass (`FUN_6000E4A6`,
  sequencer task).

The kit and the controls are never touched from the sequencer. On a change to a locked pattern
*n*, linked to kit *m*, the hook does the steps of the stock kit select (KIT screen,
`0x6004CABC`-`0x6004CB2A`):

1. Current kit *k* = Setup[1]. If *k* is not used by a locked pattern and area 3 slot 0 differs
   from slot *k*+1 (55 words), `FUN_6001AA3C(Patch, k)` saves it. When System `0x16` = 1 and area
   2 slot 0 differs from slot *k*+1, `FUN_6001BDD0(Efx, k)` saves the effect types.
   - The stock KIT screen uses a dirty flag (screen object +0x28) for the same purpose.
   - Comparing the values also catches edits made outside that screen, and does not depend on
     that flag.
2. If *k* = *m* and slot 0 (and area 2 slot 0 with the option) equals the stored kit, the kit
   part stops here.
3. Setup[1] = *m* and System `0xE` = *m* (`FUN_600186FA`). `FUN_6001AA9C(Patch, m)` loads the
   kit, and `FUN_6001BE22(Efx, m)` the effect types when System `0x16` = 1. Then the repaint bits
   `0x04 | 0x40` are set.
4. Each control whose value in the controls' value table (`0x6014894C + id * 8`, s16; the control
   handler stores each event's value there [code]) differs from the snapshot gets the event
   `{0x0B, id, value}` through the ADC change callback `0x60000CC0`. This is the same event as a
   real move [unit, motion]. The panel task applies it with the normal code.

The recall (TAP + KIT) does steps 1 to 4 on the pattern in use. For a locked pattern, step 2
stops only when slot 0 equals the stored kit: an edit of the kit in use is undone (`use_kit` with
`force`).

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
change and no glitch at the recall of the controls while playing [unit].

**Notification.** `FUN_6001AA9C` copies the slot with `FUN_6000F3EC`, which notifies the
observers synchronously (FINDINGS section 6). The chain froze the unit when it sent that
notification from the press dispatch (CHAIN.md). The stock KIT screen calls the same load from
the press dispatch, and this patch calls it from the screen tick or from the KIT press. The unit
does not freeze when the kit changes, stopped or playing, nor at a recall [unit]. The recall only
posts control events. They take the path that motion playback takes, which works on the unit
[unit, motion].

## Storage

**Kit link.** The link is the kit number + 1 (1..16; 0 = none) of each pattern.
- It is in the unnamed Ptn2 id `0x127` (index 0). No firmware code reads it, and it is 0 in every
  factory pattern (FINDINGS section 6). The poly patch uses indices 4..14 and the chain index 17.
- The lock writes it with the firmware's Ptn2 setter `FUN_6001D432`, which marks the pattern
  changed. The firmware's own pattern save then stores it with the pattern (area 6).
- A RAM mirror (16 bytes) is filled from area 6 slots 1..16 at the first tick. A value outside
  1..16 is not a link. Only the links of locked patterns are kept: a link left by a pattern memory
  build (`beta/kitlink`) on a pattern that is not locked is ignored, so that pattern stays stock.

**Snapshots and locks.** `patches/kitlink/store.c`, the log of the conditional trigs (COND.md
"Storage") with its own place and keys. It follows the rules of DEVELOPING.md section 7.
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
  - With the Pattern Lock on (System `0x27`), nothing is written. The records stay in RAM and are
    written once the Pattern Lock is off.
- **The firmware's own store.** Nothing touches the flash while its busy byte `0x6027F558` is set;
  the write waits for the next tick [code].

No other flash access. The kit and effect saves are the firmware's commits: they copy the slot in
RAM and ask the storage manager, which writes in the system task (FINDINGS section 6).

DEVELOPING.md section 7:

- **Slots checked before use:** the pattern (Setup[2]) and the kit (Setup[1]) are used only in
  0..15. A stored link is used only in 1..16, and a stored record only with a valid magic, key,
  lock field and checksum.
- **Sequence-number wrap:** compared as a signed difference, as in the conditional trigs' log.
- **What is lost, and when:**

| Event | Links | Locks and snapshots |
|---|---|---|
| Power off | Kept, if the pattern was saved (the stock save) | Kept |
| Power cut while saving | The firmware's journaled store | The record being written keeps its old value; every other record is kept |
| Pattern Lock on, then power off | The locks made meanwhile are lost | The locks made meanwhile are lost |
| A write the chip drops | (firmware) | Kept in RAM, `FAIL` shown, tried again at the next change |
| Flash another build of this version of the patcher or later | Kept | Kept; a build without the lock ignores them |
| Flash a build from before this change, or Roland's file | Kept in the patterns, ignored by the stock firmware | Lost |
| Flash a pattern memory build made before the lock (before 2026-12-02) after locking | Kept | A locked pattern's newest record is not valid there (bit 8): it falls back to the pattern's older record, or none |
| USB backup (`TR8_PTN`) | Not in it (only named ids) | Not in it |

## Limitations

- Patterns that share a kit share its locked sound (sound, pan, accent, sends). The controls are
  per pattern.
- The KIT screen and MIDI Program Change can still save over a locked kit [code].
- A control that is not caught does nothing until it reaches the recalled value. This is the
  intended behaviour.
- The kit and the controls change up to one screen tick (50 ms) after the pattern [code]. No delay
  was heard on the unit [unit].
- A MIDI CC is not part of the snapshot [hyp].

## Tests

`tests/emu_kitlock.py` runs on `kitlock` and on each of the 15 `-kitlock` combinations.
`tests/run_all.sh` also runs the tests of the combined features on each combined image. The
harness is `tests/kitemu.py`.

What the test runs on the firmware's own code:
- the KIT press, through `FUN_6001961E`;
- the kit loads, through `FUN_6001AA9C`/`FUN_6001BE22`;
- every control event, through the control handler `0x60013892`;
- the flash, through the firmware's own drivers on the flash model of `tests/periph.py`.

Covered: the hook sites (the pattern memory's two PTN SELECT sites stay stock), CLEAR + KIT before
the first tick is stock, lock (link, snapshot and lock bit in the record), no snapshot while
locked, recall (forced kit reload, controls, catch, the tap state cleared), leaving and coming back
to a locked pattern, the kit of a locked pattern never saved (edited on the pattern or carried to
another one), another kit saved as usual, effect types, unlock (link removed), `----` (not locked,
no valid kit), 70 records across reclaims with the lock kept, one block kept erased, power cycle,
a pattern memory link on a pattern that is not locked is ignored, flash writes inside the log only.

The same test also runs on the build with the pattern memory (branch
`archive/kitlock-on-kitlink`, [HANDOVER.md](HANDOVER.md) section 3).

Not covered by emulation: the timing against the playing pattern, the sound engine and the
observers (stubs), the screens that may take a control event, the storage manager's write.

## Hardware test

Passed on the owner's TR-8 (2026-12-02), with `kitlock`, `kitlink-kitlock` and
`motion-poly-chain-cond-kitlink-kitlock`:

| # | Do | Expect |
|---|---|---|
| 21 | Pattern 1: set the knobs, CLEAR + KIT | `LOCK` |
| 22 | Turn knobs, change an instrument's sound, then TAP + KIT, stopped and playing; also in TR-REC, INST PLAY and PTN SELECT | ` RCL`: the sound and the knobs come back (the knobs with the catch); no glitch |
| 23 | TAP + KIT three times within 3 s | The tempo does not change |
| 24 | Change knobs and sound on 1, go to 2, back to 1 | Pattern 1 comes back locked (kit and knobs) |
| 25 | Power off and on, TAP + KIT on 1 | Still locked, recall works |
| 26 | CLEAR + KIT on 1 | `UNLK`; TAP + KIT shows `----` |

(Tests 1-20 are the pattern memory's, on `beta/kitlink`.)

## History

- 2026-12-02: first build, on the core of the pattern memory (branch `beta/kitlock`, split from
  `beta/kitlink` with no behaviour change). The region of the core starts at `0x6028F750` (was
  `0x6028F800`). The hardware tests 21-26 passed on the owner's TR-8. Merged into `main` alone;
  the pattern memory stays in beta until its requester's feedback.
