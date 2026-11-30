# Kit linked to the pattern ("kitlink")

Link a pattern to a kit: changing to a linked pattern loads its kit, and the kit in use is saved
first if it was edited. Several patterns can share a kit. Idea and request by
[Guntheriscariot](https://github.com/Guntheriscariot) in
[issue #5](https://github.com/yo1frenchtoast/tr8-re/issues/5).

Status: **beta.** The hardware test below passed on the repository owner's TR-8 (2026-11-30), with the
`motion-poly-chain-cond-kitlink` build;
it waits for Guntheriscariot's test before the merge. Every build is checked in emulation
(`tests/run_all.sh`).
The beta web flasher is at <https://yo1frenchtoast.github.io/tr8-re/beta/kitlink/>
(DEVELOPING.md, "Beta builds").

## Use

With the beta web flasher, tick "Kit linked to the pattern" and any other mod. Or:

```sh
python3 -I tools/tr8patch.py TR8_UPD.BIN TR8_UPD_kitlink.BIN --patch kitlink
```

Every other build has a `-kitlink` variant (`motion-poly-chain-cond-kitlink`, ...).

| Gesture | Result |
|---|---|
| Hold PTN SELECT, press KIT | The pattern in use is linked to the kit in use: the display shows it (`L  2` = kit 2, `L 16`). Nothing is loaded, the kit is already in use. On a linked pattern: unlinked (` OFF`); the kit in use stays. With no valid kit in use: `----`, nothing linked. |
| Change to a linked pattern (stopped or playing) | If the kit in use was edited, it is saved into its own memory (the effect types too when the setup option "effects with the kit" is on). Then the pattern's kit is loaded. |
| Change to a pattern that is not linked | Nothing: the kit stays, as on a stock TR-8. |
| KIT + pad | Unchanged: choose any kit by hand. The next change to a linked pattern loads that pattern's kit again. |

The text stays on the display while PTN SELECT is held. To link patterns 1, 6 and 9 to kit 2:
KIT + pad 2, then on each pattern PTN SELECT + pad, and PTN SELECT held + KIT. Patterns that share
a kit share its edits: a change made on pattern 1 is there on 6 and 9.

**What a kit holds** (FINDINGS section 6): per instrument the sound (`_NUM`), pan, accent and the
reverb and delay sends, plus the three effect types when System `0x16` = 1. **The knobs and faders
(tune, decay, levels, effect levels) are physical controls that the TR-8 does not store**: no
patch can recall them. MIDI Program Change still selects a kit, as in the stock firmware.

## How it works

`patches/kitlink/kitlink.c`. Two hooks, both in the panel task (DEVELOPING.md section 3):

| Hook | Site | Task | Tag |
|---|---|---|---|
| `kitlink_kit` | `0x600196FE`, `bl FUN_600186FA` in the KIT case of the global button handler `FUN_6001961E`, replaced by `b.w` | panel | [code] |
| `kitlink_tick` | `0x60019F56`, `bl FUN_6001B12E` (Setup index `0x15`) in the screen tick `FUN_60019F2A`, every 50 ms | panel | [code] |

No other patch uses these sites, so kitlink combines with every build: the sites are the union and
the payload a merge (`patches/kitlink/build.sh`, `tools/merge_payloads.py`). The code is at
`0x60290000`-`0x60290987`, the top of the 64 KB that the RTOS pool move frees, above the
conditional trigs (whose region now ends at `0x60290000`).

**The gesture.** The PTN SELECT screen's press handler `FUN_6004CCEC` returns 0 for button `0x15`
(KIT), so the press reaches `FUN_6001961E` [code]. In its KIT case the hook calls `kitlink_kit_c`.
With PTN SELECT (`0x12`) held, it toggles the link and leaves `FUN_6001961E` the way its other cases
do (`movs r0, #1; pop {r3-r7, pc}`, as at `0x60019A2A`): the mode and the screen do not change.
Otherwise it calls the setter with the original arguments and returns to `0x60019702` (stock KIT).
Before the first screen tick, the press is always the stock KIT.

**The kit change.** At each tick `kitlink_tick` compares Setup[2] (the pattern in use) with the
pattern it saw last. This catches both the change made while stopped (`FUN_60018A10`, at once) and
the pending change that the clock tick applies at the end of the pass (`FUN_6000E4A6`, sequencer
task). The kit is never touched from the sequencer. On a change to a pattern linked to
kit *n*, it does the steps of the stock kit select (KIT screen, `0x6004CABC`-`0x6004CB2A`):

1. current kit *k* = Setup[1]. If area 3 slot 0 differs from slot *k*+1 (55 words),
   `FUN_6001AA3C(Patch, k)` saves it. When System `0x16` = 1 and area 2 slot 0 differs from slot
   *k*+1, `FUN_6001BDD0(Efx, k)` saves the effect types. The stock KIT screen uses a dirty flag
   (screen object +0x28) for the same purpose. Comparing the values also catches edits made
   outside that screen and does not depend on that flag.
2. if *k* = *n*, stop here;
3. Setup[1] = *n*, System `0xE` = *n* (`FUN_600186FA`), `FUN_6001AA9C(Patch, n)` loads the kit,
   `FUN_6001BE22(Efx, n)` the effect types when System `0x16` = 1, repaint bits `0x04 | 0x40`.

**Latency.** The tick runs every 50 ms [code], so during playback the new pattern can play up to
one tick with the previous kit. On the unit, no wrong kit was heard at the pattern change
[unit].

**Notification.** `FUN_6001AA9C` copies the slot with `FUN_6000F3EC`, which notifies the
observers synchronously (FINDINGS section 6). The chain froze the unit when it sent that
notification from the press dispatch (CHAIN.md). The stock KIT screen calls the same load from
the press dispatch, and this patch calls it from the screen tick. The unit does not freeze when the
kit changes, stopped or playing [unit].

## Storage

The link is the kit number + 1 (1..16; 0 = not linked) of each pattern, in the unnamed Ptn2 id
`0x127` (index 0). No firmware code reads
it, and it is 0 in every factory pattern (FINDINGS section 6). The poly patch uses indices
4..14 and the chain index 17. The toggle writes it with the firmware's Ptn2 setter `FUN_6001D432`,
which marks the pattern changed. The firmware's own pattern save then stores it with the pattern
(area 6). A RAM mirror (16 bytes) is filled from area 6 slots 1..16 at the first screen tick and
updated by each toggle. A value outside 1..16 is not a link.

No flash access of our own. The kit and effect saves are the firmware's commits: they copy
the slot in RAM and ask the storage manager, which writes in the system task (FINDINGS section 6).
DEVELOPING.md section 7:

- **Power cut:** the firmware's own journaled store; nothing of ours is half written.
- **Failed write:** the firmware handles it; the RAM state is the firmware's.
- **Slots checked before use:** the pattern (Setup[2]) and the kit (Setup[1]) are used only in
  0..15; a stored link is used only in 1..16.
- **Sequence-number wrap:** none (no log).
- **What is lost:** with the pattern lock on (System `0x27`), the pattern save stores nothing, so
  a toggle made then is lost at power off. A stock reflash keeps the flag in the patterns (the user
  area is not rewritten), but the stock firmware ignores it. Another build of this project reads it
  again. The USB backup (`TR8_PTN`) only has named ids, so the flag is not in it. A Roland update
  keeps the user area.

## Limitations

- Patterns that share a kit share its edits.
- Knobs and faders are not recalled (no storage for them on the TR-8).
- The kit change follows the pattern change by up to one screen tick (50 ms) [code]; not heard on
  the unit [unit].

## Tests

`tests/emu_kitlink.py` (64 checks) runs on `kitlink` and on each of the 15 `-kitlink`
combinations. `tests/run_all.sh` also runs the tests of the combined features on each combined
image. The KIT press goes through the firmware's own `FUN_6001961E`, and the loads are the
firmware's own `FUN_6001AA9C`/`FUN_6001BE22`. Covered:

- the hook sites and the pool move;
- before the first tick, PTN SELECT + KIT is the stock KIT;
- first tick: links read from flash (a value outside 1..16 is not a link), nothing loaded;
- change to a pattern that is not linked: nothing; to a linked one: its kit loaded, nothing saved
  when the kit is unchanged; an edited kit is saved into its own memory;
- PTN SELECT + KIT: taken (no mode or screen change), the kit in use stored (`L  2`, `L 16`),
  nothing loaded; three patterns sharing one kit (no load between them, a load from and back to
  another kit); text released with PTN SELECT; KIT alone stays stock; unlinking; no valid kit in
  use (`----`);
- effects with the kit (System `0x16` = 1): edited effect types saved, the new kit's loaded;
- Setup[2] or Setup[1] out of range.

Not covered by emulation: the timing against the playing pattern, the sound engine and the
observers (stubs), the storage manager's write.

## Hardware test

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

## History

- 2026-11-30: first build, beta (branch `beta/kitlink`), emulation only. Pattern N was linked to
  kit N. The same day, before any test: the link stores a kit number, so several patterns can
  share one kit (the owner's request). Hardware test 1-8 passed on the owner's TR-8
  (`motion-poly-chain-cond-kitlink`).
