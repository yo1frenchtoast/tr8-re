# Effects: hidden delay and reverb types, and a high-pass filter (issue #8)

Add new effects to the effects section, for example a high-pass filter on the REVERB or DELAY
knob for cuts, drops and transitions. Idea and request by
[h7g8yf7n6t-alt](https://github.com/h7g8yf7n6t-alt) in
[issue #8](https://github.com/yo1frenchtoast/tr8-re/issues/8), who also asked for hidden types on the
REVERB side.

Status: **released in v1.6**, with every other mod since **v1.7** (2026-12-16); works on a real
TR-8 (the owner's, 2026-12-06, 2026-12-11 and 2026-12-13). The requester could not test it and
agreed to the release (issue #8, 2026-12-16). The feature `efx` (section "The feature") puts eight hidden
delay types on the step pads 9-16 of the DELAY type selection. Type 16 (pad 16) is a resonant
high-pass filter on the whole mix (TIME = cutoff, FEEDBACK = resonance, LEVEL = dry/wet), heard
with the hardware probe `efx-probe` on 2026-12-06 [unit, by ear].

**Hidden reverb types (released in v1.7): measured on the owner's TR-8 (2026-12-13, build 46).** Pads 9-15 of the REVERB
type selection give seven reverb presets that the stock pads do not reach (section "Hidden reverb
types").

## What the stock TR-8 already has

From Roland's EFX Type List ([FINDINGS.md](FINDINGS.md), "Effects"):

- REVERB pad 8, "High Pass": a reverb with a high-pass filter.
- REVERB pads 4 and 5, "Plate and Filter": GATE sets the cutoff (manual) or the sweep time (auto).
- DELAY pad 8, "Bit Crusher": FEEDBACK sets a filter cutoff.

All three filter the effect sound only. None filters the whole mix (the dry sound), which is what
a DJ-style high-pass sweep does. (The hidden delay type 16 does: see "Hardware test".)

## Why a new effect is not simple

The sound is made by the DSP. The ARM code that a patch can change only selects a DSP program and
sends parameters to it. The format of the DSP programs is known since 2026-12-26, thanks to
cold-inferno and enorrmann ([FINDINGS.md](FINDINGS.md), "The DSP programs"), so a new effect is
possible in principle. No patch of this repository writes one yet: this one uses only the programs and
the parameters that the firmware already has.

## What the code shows [code]

**Delay: 17 types, the pads reach 8.** The delay type callback `FUN_600216E2(mode, type)`
accepts the types 0..16 (a type above 16 becomes 0). The parameter-change table calls it through
the word at `0x6007F260` when the delay type (Efx id `0x8A`) changes. For each type it:

1. loads a DSP program: a pair of pointers from `0x6008FBE4` and `0x6008FC28` (index = type),
   given to `FUN_600226A0`;
2. runs the setup of the type: `FUN_60021208`, two jump tables of 17 entries. The first gives a
   variant 0 or 1; the second jumps to the setup code of the algorithm, which writes the preset
   values of the variant to the DSP object of the algorithm;
3. re-sends the knob values. The knob handler `FUN_600217BC` has one case per type.

| Type | Pad | DSP program | Setup (variant) | Stock name |
|---|---|---|---|---|
| 0 | 1 | `0x600830E4` | `0x600212A8` (0) | One Head Tape |
| 1 | 2 | `0x600830E4` | `0x600212A8` (1) | Three Head Tape |
| 2 | 3 | `0x600833CC` | `0x60021246` (0) | Digital Single Delay |
| 3 | 4 | `0x600833CC` | `0x60021246` (1) | Digital Pan Delay |
| 4 | 5 | `0x600838B8` | `0x600213FE` (0) | Reverse Single Delay |
| 5 | 6 | `0x600838B8` | `0x600213FE` (1) | Reverse Pan Delay |
| 6 | 7 | `0x60083C70` | `0x6002135A` (1) | Stereo Flanger |
| 7 | 8 | `0x60085330` | `0x60021526` (0) | Bit Crusher |
| 8 | - | `0x60086AE8` | `0x60021660` (0) | not known |
| 9 | - | `0x60083C70` | `0x6002135A` (0) | not known: the other variant of the flanger |
| 10 | - | `0x600840BC` | `0x60021568` (0) | not known |
| 11 | - | `0x60084838` | `0x600213BC` (0) | not known |
| 12 | - | `0x60084BD0` | `0x600214EE` (0) | not known |
| 13 | - | `0x6008586C` | `0x600215E6` (0) | not known |
| 14 | - | `0x6008640C` | `0x60021650` (0) | not known |
| 15 | - | `0x60085ED8` | `0x60021628` (0) | not known |
| 16 | - | `0x60085ED8` | `0x60021628` (1) | not known: the other variant of 15 |

The pad gives the type directly: the Efx value (0..7) is the argument of the callback. That pad
*n* is type *n* - 1 agrees with the variant pairs (0/1 tape, 2/3 digital, 4/5 reverse) and with
the order of the EFX Type List [hyp: not heard on the unit].

So the firmware has 7 more delay algorithms (types 8, 10-15) and 2 more variants (9, 16) that no
pad selects. Their sound is not known. One of them can be a filter; it can also be an effect of
another Roland product that shares this code (the main board is also the System-1 board).

**Reverb: one engine, 15 presets, the pads reach 8.** The reverb callback (`0x600210C8`) calls `0x60021040`,
which reads a record of 8 words per type in the table `0x60068BC0` and sends 7 of them to the DSP
object (`0x6002C1AC`, `0x6002C554`, `0x6002C57C`, `0x6002C608`, `0x6002C6D6`, `0x6002C72E`,
`0x6002C794`). The record of "High Pass" (pad 8) differs from "Room" (pad 2) in word 2 (`0x11`
against `5`) and word 4 [code]. Word 2 is the low cut: a first-order high-pass filter of the
reverb, 800 Hz for pad 8 and 50 Hz for pad 2; word 3 is a high cut ([FINDINGS.md](FINDINGS.md),
section 10, "Reverb types are presets of one algorithm") [unit, 2026-12-06]. By ear, pad 8 is
still a reverb (TIME and GATE work) with a high-passed response [unit]. The filter is in the
reverb engine object, so it does not filter the dry mix [hyp]. A new reverb type could be a new
record, without a new DSP program [hyp].

## The feature (`efx`)

**Use.** Select the DELAY type as on a stock TR-8 (the DELAY type button, then a step pad).
Pads 1-8 give the stock types. Pads 9-16 give the hidden types, and the pad of the current type
lights like a stock one:

| Pad | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 |
|---|---|---|---|---|---|---|---|---|
| Type | 8 | 9 | 10 | 11 | 13 | 14 | 15 | 16 |
| Sound [unit, by ear] | high-pass delay | flanger | phaser | phaser, more resonance | distortion | LFO filter | distortion or bit crusher | resonant high-pass on the whole mix |

**Measured** [unit, 2026-12-06, build 38 `efx-fxcc-midimon`, type set by CC 103, note 16 held, one
RS hit, USB capture; level change of the first 250 ms against type 0, by band]. None of these
types leaves an echo after 250 ms. The numbers agree with the ear:

| Type | 8 | 9 | 10 | 11 | 13 | 14 | 15 | 16 |
|---|---|---|---|---|---|---|---|---|
| Measured | -9 to -23 dB from 200 Hz to 8 kHz, short | almost no change | +15 dB, wide | +4 to +15 dB, low boost | +21 dB at 2-8 kHz | +10 to +14 dB at 0.5-4 kHz | +6 to +8 dB, wide | -13 dB below 1 kHz, +14 dB at 2-4 kHz |

**Measured during play** [unit, 2026-12-06, build 38; sequencer running at 120 BPM, the
pattern's instruments at level 0, one SD hit, note 16 held, delay LEVEL 100; type set by CC 103,
so CC value 12-15 = type 13-16]. Direct sound: level change of the first 50 ms against types 0-5
(which leave it as it is), bands < 200 Hz, 200-500, 0.5-1k, 1-2k, 2-4k, 4-8k, 8-16k, > 16 kHz.

| Type | TIME 64, FEEDBACK 64 | TIME 0 / 127 | FEEDBACK 0 / 127 |
|---|---|---|---|
| 0 | one echo every 370 ms, -9 dB each | | |
| 1 | taps at 210 L, 370 R, 550 L ms, then centre | | |
| 2 | one echo every 375 ms, -5 dB each | | |
| 3 | every 190 ms, left and right in turn | | |
| 4 | reverse, every 325 ms | | |
| 5 | reverse, every 160-170 ms, left and right in turn | | |
| 6 | no echo; direct +3 to +16 dB, most above 1 kHz | | |
| 7 | no echo; direct +11 to +22 dB above 1 kHz | | |
| 8 | no echo; direct -10 to -28 dB, mostly above 500 Hz | TIME 127: the cut moves up (+6 dB at 0.5-4 kHz, -22 dB at 8-16 kHz) | FEEDBACK 127: less cut above 2 kHz (resonance?) |
| 9 | (take lost); with other knobs about +6 dB on all bands | little change | FEEDBACK 127: +3 to +17 dB more, wider (L/R corr. 0.83) |
| 10 | +6 to +18 dB, most at 0.5-2 kHz | little change | FEEDBACK 127: up to +23 dB |
| 11 | +2 to +15 dB, most at 0.5-2 kHz | little change | FEEDBACK 127: up to +14 dB |
| 13 | -14 dB below 500 Hz, +11 dB at 2-8 kHz | TIME 0: highs down again | FEEDBACK 0: brighter |
| 14 | -3 dB low, +14 to +17 dB at 0.5-4 kHz | small | small |
| 15 | -7 dB low, +6 to +8 dB above 1 kHz | small | FEEDBACK 0: louder |
| 16 | -13 dB below 1 kHz, +12 dB at 2-4 kHz | TIME 127: dip at 1-4 kHz instead | (take lost) |

Echo times are for 120 BPM (types 0-5 follow the tempo; 375 ms = a dotted eighth). This agrees
with the ear table above: 8 = a filter that cuts (TIME = cutoff [hyp]), 9 = flanger, 10 and 11 =
phasers, 13 = distortion, 14 = band filter, 16 = resonant high-pass.

The analysis script is not in the repository yet (FINDINGS section 6, "Effects in the USB
capture", gives the method).

**Measured with the knobs** [unit, 2026-12-11, build 39 after a factory reset; empty pattern,
sequencer at 120 BPM, delay LEVEL 100, note 16 held, MIDI channel 10; probes CC and BD, decay
127, hit with a 20 ms gate; one take per setting; 1/3-octave levels of the first 300 ms against
the same probe with delay LEVEL 0]. TIME and FEEDBACK at 64 unless named. Above the effect's
band, several types sit at -13 dB: the dry sound is about 13 dB lower with these types at LEVEL
100 [hyp]. BD takes of types 10 and 11 clipped; CC takes did not.

| Type | TIME 64, FEEDBACK 64 | TIME (0 / 127) | FEEDBACK (0 / 127) | Reading |
|---|---|---|---|---|
| 8 | -11 dB low, -25 dB at 0.8-6 kHz, about 0 above 12 kHz (BD) | 0: too quiet to detect; 127: +6 dB at 0.5-3 kHz, -27 dB above 8 kHz | 0: too quiet; 127: -25 dB at 1 kHz, +4 dB above 5 kHz | band-reject filter whose band moves up with TIME [hyp] |
| 9 | +2 to +5 dB, flat | 0: little; 127: +14 to +27 dB below 400 Hz, wider stereo (corr. 0.97) | 0: flat +2 dB; 127: +14 dB at 0.8-1.6 kHz | mild comb or flanger, FEEDBACK = resonance [hyp] |
| 10 | +10 to +15 dB, flat | 0: notches near 1 kHz and 4-5 kHz (comb); 127: echoes at 270, 450, 640 ms | 0: flat +10 dB; 127: +22 dB at 250-400 Hz, more echoes | a delay whose TIME goes from a comb (very short) to about 190 ms echoes [hyp] |
| 11 | +12 dB low, fixed notches near 1 kHz, 2-3 kHz and 6 kHz | no change | 0: same; 127: deeper notches, +26 dB at 20 kHz | phaser-like notches; the knobs do almost nothing [hyp] |
| 13 | -16 dB at 50 Hz, +7 to +14 dB at 80-250 Hz, -12 dB above 6 kHz | 0: -3 to -15 dB everywhere; 127: as 64 | 0: +15 to +22 dB at 80-300 Hz; 127: +15 dB at 1-3 kHz | band-pass whose band moves up with FEEDBACK; BD: +20 dB at 2-4 kHz [hyp: drive] |
| 14 | peaks near 315 Hz and 1 kHz (+11, +15 dB), dip at 1.6 kHz | 0: peak at 400-800 Hz; 127: peak at 1 kHz | 0: peak at 1 kHz; 127: notch at 1 kHz, peaks at 300 Hz and 3-4 kHz | peak filter, TIME = frequency; FEEDBACK 127 turns it into a notch [hyp] |
| 15 | +15 to +22 dB below 1.5 kHz, -13 dB above 4 kHz | 0: cutoff near 800 Hz; 127: cutoff near 3 kHz, gentler | 0: 0 dB below 1.6 kHz, cut above 2 kHz; 127: +12 to +20 dB below 1.6 kHz | low-pass, TIME = cutoff, FEEDBACK = gain of the pass band [hyp] |
| 16 | -13 dB below 1 kHz, peak +12 dB at 2-2.5 kHz | 0: peak at 630 Hz; 127: peak at 8 kHz | 0: no peak; 127: +26 dB at 2 kHz | **resonant high-pass: TIME = cutoff, FEEDBACK = resonance** (CC and BD agree) |

The 2026-12-06 table above used SD hits and a 50 ms window; where the two disagree (15: a boost
above 1 kHz there, a low-pass here), this one has knob sweeps and a dry take from the same run.
The type 16 result is solid. The others are one take per setting and read [hyp]. The LFO rates
could not be measured: the method locked onto the pattern's step rate.

Type 14 is not settled: by ear it is an LFO filter with TIME = rate, and this table reads TIME as
the frequency of a peak filter. The web flasher shows what was heard. To settle it: hold a long
sound and turn TIME; a movement that gets faster is the rate of an LFO.

Type 12 is left out: the owner heard nothing of use in it.

**How** (`patches/efx/efx.c`, `tools/tr8patch.py` `PATCHES["efx"]`). Two changes:

1. The max of the range record of Efx id `0x8A` (the word at `0x6005DC90`) goes from 7 to 15.
   The pad handler `FUN_6004DDF0` then takes pads 9-16 and stores the values 8..15, the setter
   `FUN_600186FA` does not clamp them, and the range check `FUN_6000F694` lets them through.
   The LED code (`FUN_60016386`, delay case `0x60016866`) lights the pad whose index is the
   value, dims the pads up to the max and turns the others off, so pads 9-16 light as available
   [code]. The record of `0x8B` (side chain) does not change.
2. The parameter-change table word at `0x6007F260` points to `efx_delay_type` (32 bytes in the
   add-on region, FINDINGS section 12: the code and the 8-byte table `efx_pick`), which gives the stock
   callback `FUN_600216E2` the type of each value: the values 8..15 (pads 9-16) become
   `efx_pick[0..7]`, by default 8, 9, 10, 11, 13, 14, 15, 16; every other value goes on
   unchanged.

### Hidden reverb types

The preset table `0x60068BC0` has 15 records (0..14), the GATE handler `0x600211A8` has 15 cases, and
the callback `0x600210C8` uses the value as the index without a clamp [code]. Only the range
record stops pads 9-16. So the patch sets the max of the record of Efx id `0x89` (the word at
`0x6005DC80`) to 14, and adds no code: pads 9-15 give the types 8..14, pad 16 does nothing. The LED
code of the reverb (`0x60016826`) reads the same max [code]. After record 14 comes other data, so the
max must not go higher.

| Pad | Type | Word 0 (algorithm) | Other words | Read from the record [code] |
|---|---|---|---|---|
| 9 | 8 | 1, as Room | low cut 0, high cut 0, word 4 = 0 | no low cut, high cut near 290 Hz: a dark room [hyp] |
| 10 | 9 | **9**, on no stock pad | word 1 = 8, high cut 12 | another algorithm, short word 1, highs cut near 4.4 kHz |
| 11 | 10 | **2**, on no stock pad | as Room | another algorithm |
| 12 | 11 | 0, as pad 7 | word 1 = 0, high cut 12, word 4 = 8 | algorithm of "Non Attack and Metal", highs cut |
| 13 | 12 | 1, as Room | as Room, word 4 = 0 | Room with the lowest word 4 |
| 14 | 13 | **4**, on no stock pad | as Room | another algorithm |
| 15 | 14 | 7, as Plate and Filter | high cut 12 | the plate, word 6 = 0: without its filter [hyp] |

TIME, GATE and LEVEL have the code of the plain reverbs (pads 1-3) for all seven [code]. The
meaning of words 1, 4 and the algorithms is in FINDINGS section 10.

**Measured** [unit, 2026-12-13, build 46 = every mod + `efx-fxcc-midimon`, `tools/fxmeasure.py
hidden-reverb`: sequencer running at 120 BPM, one SD hit, reverb LEVEL and GATE 127, delay LEVEL 0,
one take per setting]. Decay = last time above -20 / -40 dB of the peak, takes of 4 s at most:

| Pad | Type | TIME 64 | TIME 127 | Tail, and the nearest stock type |
|---|---|---|---|---|
| 9 | 8 | 1.6 s / 3.3 s | 3.1 s / past the take | long and dark: as type 0 below 500 Hz, -13 dB at 1-2 kHz, -23 dB at 2-4 kHz |
| 10 | 9 | 0.5 s / 1.1 s | 1.0 s / 2.0 s | short, dark, quiet; the shortest at TIME 127 |
| 11 | 10 | 1.1 s / 2.6 s | 1.9 s / past the take | medium, first echo at 130 ms, very wide (L/R corr. -0.06) |
| 12 | 11 | 1.8 s / 3.5 s | 3.4 s / past the take | the loudest (+7 dB on type 0), starts with the hit (direct sound +4 to +14 dB), as type 6 |
| 13 | 12 | 1.5 s / 3.2 s | 2.9 s / past the take | within 1 dB of type 0 in every band |
| 14 | 13 | 1.1 s / 2.6 s | holds past the take | as type 10 at TIME 0 and 64 but brighter (+8 dB at 4-8 kHz); holds at TIME 127 |
| 15 | 14 | 0.6 s / 1.1 s | holds past the take | as type 3 (plate) within 2 dB |

All seven give a working reverb, and none changes the direct sound but type 11. CC 102 = 14 is
taken, 15 is refused [unit]. GATE could not be measured: it does not act on MIDI notes while the
sequencer runs (FINDINGS section 6).

**With the high-pass filter** [unit, same run, type 16 at TIME 64, FEEDBACK 64, LEVEL 100, with reverb
type 9 at TIME 100]: both effects work together. The filter cuts the dry sound (-13 dB below 1 kHz), but
**not the reverb**: the tail has the same low end with and without it (57 against 55 dB below 200 Hz).
So "whole mix" is the dry mix of all the instruments, and the reverb goes around the filter. For a
clean cut of the lows, turn the REVERB LEVEL down.

**A delay effect on the reverb side (for example the distortion with the high-pass filter): not
possible today.** The distortion (type 13) and the high-pass filter (type 16) are two programs of the
same delay block, and the callback loads one program into it (`FUN_600226A0`, slot 0) [code]. The
reverb callback loads no program: it only sets the parameters of a fixed engine [code]. No way is
known to run a delay program there [hyp]. The high-pass filter and a reverb do run together
(see above).

### The rest of the feature

**Choosing the type of each pad (`efx-pick`).** The table `efx_pick` is in the image, so the
type of each pad 9-16 is chosen when the firmware is built, not on the unit. The owner's idea
(2026-12-06): let each user pick the types they want, with the descriptions of the effect sheets.

- Web flasher: when the build has the hidden delay types, a block under the list of mods shows one
  list per pad 9-16 with the delay types 0-16 (Roland's names for 0-7; for 8-16, what was heard and measured: "Measured with the knobs").
  The choice is kept in the browser. "Back to the default choice" gives the table above.
- Patcher: `tools/tr8patch.py IN OUT --patch efx --efx-pick 16,13,14,8,9,10,11,12` (eight types,
  pads 9 to 16). The same option works with `efx-fxcc` and the `-midimon` builds.
- Both check each value (0..16, any delay type, the same type on several pads is allowed) and
  that the 8 bytes are inside the payload, then write them over the default. The table is
  `tables` in the patch spec and in `site/patches.json` (symbol, size, min, max), so a later patch
  can offer a table the same way.
- Type 12 can be chosen: it is a valid type of the stock callback (its own DSP program, heard on
  the unit, of no interest to the owner) [unit, by ear].

**Tasks.** The callback runs where the stock one runs (the panel task for a pad, the MIDI task
for a Program Change that loads a kit). It calls only the stock callback; no flash access, no
shared buffer.

**Stored data.** Nothing new is stored. The value is the stock Efx word of the kit (area 2, a
32-bit word per kit), written by the stock store:

- Power cut: the same as for a stock type change (the stock store's journal).
- Failed write: the stock code; the patch does not change RAM state of its own.
- Reverb type: the stock callback has no clamp, so the range check (-1..14) is what keeps the index
  inside the 15 records. A value -1 is possible on a stock TR-8 too.
- Values used as an index: the stock delay callback takes 0..16 (above 16: 0); the table gives at
  most 16 (the patcher and the flasher refuse more), and the range check keeps stored values in
  -1..15, so `efx_pick` is read at index 0..7 only.
- A kit stores the pad (the value 8..15), not the type. A kit saved with pad 12 plays the type
  that the flashed firmware puts on pad 12: a firmware built with another choice changes the
  sound of that kit.
- Stock reflash: the stock getter (`FUN_6000F844` -> `FUN_6000F7DE`) checks every read against
  the range, -1..7 there, and gives the default 0 for a value above 7 [code]. So a kit with a
  hidden delay or reverb type plays type 0 (pad 1); the value stays in the kit and comes back with this patch.
- Another patch: no other patch uses the record or the table word. The code is in the add-on
  region (`0x60290988`, FINDINGS section 12), which no other patch uses, so `efx` combines with
  every build: `--patch <build> --patch efx`, or tick it with the other mods in the web flasher.
  Until v1.6 it was in the developer-dump cave and did not combine with `motion` and `poly`.
- Firmware update: only v1.61 is supported, as for every patch.
- USB backup: the value is written as it is; a stock firmware that restores it gives the default.

**Tests.** `tests/emu_efx_pads.py` runs the firmware's own pad handler on the patched image for
the 16 pads in the three type selections (delay: 16 pads, reverb: 15, side chain: 8), the range
check of the store, and the callback map read from the table in the image. It runs the stock reverb
callback for the types 0..14 (the words sent, each inside its setter's table) and the GATE handler.
On the stock image, pads 9-16 do nothing in the delay and reverb selections (the check that fails
without the patch). With `--pick`
it checks an image built with `--efx-pick` (run_all: `16,13,14,8,9,10,11,12`).
`tests/site_check.mjs` checks that the web flasher builds the same file as the patcher for that
choice, and that it refuses a table out of range or of the wrong size.

**Hardware test** (2026-12-06, owner's unit, builds 34 `efx` / 35 `efx-midimon`): the owner
reports that it works on this list: pads 9-16 select the types in the table, the pad
LED follows, a kit saved with a hidden type keeps it after a power cycle, pads 1-8 are as stock,
and the reverb selection still ignores pads 9-16 (as intended until v1.6) [unit]. Not checked yet: a stock reflash with a
kit that holds a hidden type (the code says it plays type 0, [code]), and the side chain
selection.

**Hardware test of a chosen table** (2026-12-11, owner's unit, build 39 = `efx-fxcc-midimon
--efx-pick 16,9,10,11,13,14,15,8`, pads 9 and 16 swapped):

- The monitor reads `10 09 0a 0b 0d 0e 0f 08` at `efx_pick` (`0x60011210` in this build, which had `efx` in the cave): the
  flashed image holds the chosen table [unit].
- The owner pressed pads 9, 16 and 10 in the delay type selection; `midimon.py trace prm` shows
  area 2 id `0x8A` = 8, 15, 9: the pad value is stored, not the type, as the code says [unit].
- `tools/fxmeasure.py delay` (CC 103 = 0..15, the same parameter write and the same callback as
  a pad) measured the direct sound against type 0. Value 8 (pad 9): -13 dB below 1 kHz, +12 dB
  at 2-4 kHz, the sound of type 16. Value 15 (pad 16): -10 to -27 dB, mostly above 500 Hz, the
  sound of type 8. Value 7 (stock pad 8): +11 to +21 dB above 1 kHz, as in build 38 [unit].
  So the table swaps pads 9 and 16 on the unit. The other values agree with the table less
  clearly (no clean take for 9, 11, 14: the pattern plays SD), and are not needed for the swap.

## The probe (`efx-probe`)

The probe makes the hidden delay types audible. It changes the table word at `0x6007F260` so
that the firmware calls the probe (`patches/efx/probe.c`) instead of the delay type callback. The
probe moves each DELAY pad to a hidden type, then calls the stock callback, and shows the type on
the display:

| Pad | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| Type | 8 | 9 | 10 | 11 | 12 | 13 | 16 | 15 |
| Display | `d08` | `d09` | `d10` | `d11` | `d12` | `d13` | `d16` | `d15` |

Type 15 is the same program and setup as 16, in the other variant. Type 14 has no pad in this map
(second version, 2026-12-06); the first version had pad 7 = 14 and pad 8 = 16, and type 15 on no
pad. The hardware test below used the first version.

```sh
python3 -I tools/tr8patch.py TR8_UPD.BIN TR8_UPD_efx_probe.BIN --patch efx-probe
```

`efx-probe-midimon` is the same probe with the MIDI monitor ([MIDIMON.md](MIDIMON.md)): with it,
`tools/midimon.py trace eng,prm` shows what each hidden type writes to the sound engine while it
plays. Tests: `tests/emu_efx.py` and `tests/emu_midimon.py` run on both builds (`run_all.sh`).

The probe is not in the web flasher. Flash it as described in [UPDATE.md](UPDATE.md). To go back,
flash the stock file or any other build.

**Tasks.** The probe runs where the stock callback runs: in the panel task for a pad press, and
in the MIDI task for a Program Change when the effects follow the kit (System id `0x16` = 1)
[hyp: through the observers of the Efx area, not traced]. It
does no flash access and writes no shared variable (only its own display text buffer).

**Stored data.** Nothing new. The stored Efx value stays the pad number (0..7): the pad LEDs,
the kits and the factory data see stock values. A power cut loses nothing. After a stock reflash
or another patch, the DELAY pads give the stock types again.

**Risks.** The hidden programs were never heard. Before the test, set the master volume and the
DELAY LEVEL low: a program can be loud or noisy. If the TR-8 stops responding, switch it off and
flash the stock file in update mode ([UPDATE.md](UPDATE.md)).

### Hardware test (2026-12-06, build 31 = `efx-probe-midimon`)

The owner flashed the probe and listened to each pad with a pattern playing [unit, by ear]:

| Pad | Type | What the owner heard | DELAY LEVEL, TIME, FEEDBACK |
|---|---|---|---|
| 1 | 8 | A delay with a high-pass filter | LEVEL acts as a wet/dry mix: 0 = only the delay, max = the delay and the source, with a low-pass filter |
| 2 | 9 | A flanger (the other variant of the stock flanger, type 6) | As a standard flanger |
| 3 | 10 | A phaser | As a standard phaser |
| 4 | 11 | A phaser too, with a stronger resonance than type 10 | As type 10 |
| 5 | 12 | Not clear: something like a tremolo and/or a low-pass filter | Not clear |
| 6 | 13 | A distortion with a low output level | TIME = gain, FEEDBACK = a high-pass filter |
| 7 | 14 | A filter moved by an LFO | TIME = LFO rate, FEEDBACK = cutoff |
| 8 | 16 | **A high-pass filter with resonance** | TIME = cutoff, FEEDBACK = resonance |

The unit kept working through all eight. Type 15 (the other variant of 16), heard with the second
probe (build 32, pad 8): a distortion or a bit crusher, not clear; the owner finds it of little
interest [unit, by ear]. It is not the low-pass version of 16.

**Type 16 filters the whole mix**: with the delay send off for all instruments but one, all
instruments were still filtered [unit, by ear, 2026-12-06]. So the delay block of type 16 is on
the main output, not only on the send: this is the DJ-style filter of issue #8. Still to check:
whether type 13 (distortion) also takes the whole mix. With type 16, DELAY LEVEL is a dry/wet
mix [unit, by ear].

**Owner's choices (2026-12-06).** Type 12 is of no interest. The feature should unlock the step
pads 9-16 in the DELAY type selection for the new effects (pads 1-8 stay the stock types). Eight
pads fit the eight other hidden types: 8, 9, 10, 11, 13, 14, 15 and 16 [plan; type 15, heard
later, is of little interest].

For that feature [code]: the range record of Efx ids `0x89`-`0x8B` (reverb, delay and the third
effect type) is {-1, 7} (table `0x6005D3EC`, 16 bytes per id, read by `FUN_6000F694`): a stored
delay type 8..16 would fail the range check. The panel reaches the Efx setter (`0x6001BD66`)
through a virtual table (`0x6007B370`). On the unit, step pads 9-16 in the delay type selection write no parameter, no
engine value and no debug text (stock handling, build 32, `prm,txt,eng` trace, 2026-12-06)
[unit]: the firmware ignores them there. The owner chose to put all eight remaining types on
them, type 15 included: pad 9 = 8, 10 = 9, 11 = 10, 12 = 11, 13 = 13, 14 = 14, 15 = 15,
16 = 16 [plan].

**The step pad handler** (found with the monitor kind `stk`, build 33, 2026-12-06). With the
delay type selection open, pad 3 and then pad 1 gave the chain `0x6001BD8C` < `0x60018742` <
`0x6004DED8` < `0x6001424C` < `0x60014A26` < `0x6001326A` [unit]. Read in the code [code]:

- `FUN_6004DDF0(this, key)` handles a key of the panel in the effect mode: `key < 0x2C`, keys
  0-15 are the step pads 1-16 and go to one case (`0x6004DE44`).
- That case returns at once when `FUN_60013168(0x1A)` returns 1, then reads the edit mode with
  `FUN_6001B12E(0x60149F38, 7, 0)`. Modes 1, 2 and 3 are the type selections of index 0, 1 and
  2 of the Efx object `0x6007ED28`; mode 4 and up go to another object (`0x6007ED14`).
- `FUN_6001BD0A` maps index 0, 1, 2 to Efx id `0x89`, `0x8A`, `0x8B`. The delay type is
  id `0x8A` (pad 3 wrote `area 2 id 0x08a value 2`), so the delay type selection is mode 2.
- For modes 1-3 the case gets the range of the id (`FUN_6001BDA4`, the record above), and does
  nothing when `key > max` (`0x6004DEAE`, `bgt`): this is why pads 9-16 do nothing. Else it
  calls `FUN_600186FA(obj, index, key, 0)`.
- `FUN_600186FA` clamps the value to the same range, and writes it only when it differs from
  the current value; the write then goes through `FUN_6001BD66` and `FUN_6000F920`, whose range
  check `FUN_6000F694` reads the same record.

So one range record gates the pad (the handler), the setter (the clamp) and the store (the
range check). The type the pad gives is the key itself: pad n selects type n - 1.

### Hardware checklist of the hidden reverb types

Build 46, 2026-12-13. Types, levels and CC 102 (item 6) and both effects together (item 4) are measured,
see "Hidden reverb types". The owner's checks passed the same day: GATE and LEDs on pads 9-15, pad 16 ignored, motion and the
per-instrument length with both effects on [unit]. Item 3 passed too: after a power
cycle the monitor reads reverb type 10 and delay value 15, live and in kit 1 [unit]. Start with the master volume and the REVERB LEVEL low.

1. REVERB type selection: pads 9-15 each give a reverb; write down its sound, and what TIME and GATE do.
2. The LED of the selected pad lights; pad 16 does nothing.
3. Save a kit with a hidden reverb, switch off and on: the type is kept.
4. DELAY pad 16 (high-pass on the whole mix) with a hidden reverb: both are heard.
5. Motion recording and per-instrument length still work with both effects on.
6. CC 102 = 8 to 14 selects the same types; 15 does nothing.

## Next steps

1. Combine with `motion` and `poly`: done after v1.6 (the add-on region); build 42 with every
   mod passed on the owner's unit (2026-12-11).
2. If a reverb filter is wanted later: a reverb record cannot go above 800 Hz with the stock table (index 17 is the
   last high-pass entry, FINDINGS section 10); a higher cutoff needs new coefficients, and it
   still filters only the reverb sound [hyp].
3. A filter on the whole mix needs a DSP block on the dry path. None is known; the side chain
   (External In) and the scatter are the next places to read.
