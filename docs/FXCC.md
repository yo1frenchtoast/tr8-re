# Effect types and sends by MIDI CC (`fxcc`)

Set the effect types and the per-instrument effect sends from a sequencer or a script, by MIDI
CC. The stock TR-8 receives the effect knobs by CC (DELAY 16-18, REVERB 89-91, ...), but the
effect types and the sends can only be set on the panel.

Status: **released in v1.6**. Every CC writes the right parameter on the unit (monitor trace), and
the sends and types are heard in the USB capture (builds 37-39 and the release build 41, which has
no monitor). Builds: `fxcc` alone and `efx-fxcc` with the hidden delay types ([EFX.md](EFX.md)).

## Use

On the TR-8's MIDI channel (USB or DIN), like the stock CCs:

| CC | Sets | Value |
|---|---|---|
| 102 | reverb type | 0-7 = pad 1-8; with `efx`, 8-14 = pad 9-15 |
| 103 | delay type | 0-7 = pad 1-8; with `efx`, 8-15 = pad 9-16 |
| 104 | side chain type | 0-7 = pad 1-8 |
| 105-115 | delay send of BD, SD, LT, MT, HT, RS, HC, CH, OH, CC, RC | 0-63 = off, 64-127 = on |
| 116-119 | reverb send of BD, SD, LT, MT | 0-63 = off, 64-127 = on |
| 72-78 | reverb send of HT, RS, HC, CH, OH, CC, RC | 0-63 = off, 64-127 = on |

A type value out of range (8 and up; with `efx`, 15 and up for the reverb and 16 and up for the delay) does nothing. A
value that is already set does nothing either, so a sequencer that sends the same CC again does
not reload the effect. The TR-8 does not send these CCs when the panel changes a type or a send.

The stock firmware does nothing with these CC numbers [code: they reach the default case of the
CC receive `FUN_60004966`, which returns].

## How it works [code]

The MIDI receive dispatcher calls the CC receive `FUN_60004966(msg)` once per Control Change,
after it has checked the channel (`bl` at `0x600050CA`; `msg[2]` = CC number, `msg[3]` =
value). That call goes to `fxcc_receive` (`patches/fxcc/fxcc.c`, 168 bytes in the add-on
region at `0x60290988`, [FINDINGS.md](FINDINGS.md) section 12; in the developer-dump cave until
v1.6). It handles the CCs above and passes every other message to
`FUN_60004966` unchanged.

A value is written the way the stock CC receive writes a knob: `FUN_6000F9E0(ctx, area, 0)`,
`FUN_6000FA2C(ctx, id, value)` (range check `FUN_6000F694`; out of range: nothing written),
`FUN_6000FA20(ctx)` (commit). `FUN_6000F920` notifies the change (`FUN_60010166(dispatcher,
id)`), which calls the parameter-change callbacks (the effect type callback loads the DSP
program) and marks the kit for the stock store. Before it, the hook reads the current value
(getter context `FUN_6000F80E`) and writes nothing when it is the same, as the panel setter
`FUN_600186FA` does.

- Types: Efx area 2, ids `0x89` (reverb), `0x8A` (delay), `0x8B` (side chain).
- Sends: kit area 3, `<inst>_SE` `0xB8`-`0xC2` and `<inst>_GR` `0xAD`-`0xB7`, range 0..1.
  That `_SE` is the delay send and `_GR` the reverb send comes from their names and the manual
  [hyp] ([FINDINGS.md](FINDINGS.md), "Sends per instrument"); the hardware test checks it.

## Tasks

The MIDI receive task, the same as the stock CC receive and Program Change. The parameter
write and its callbacks run there, as for a knob CC. No flash access. The hook has no variable
of its own; it writes only parameters, through the firmware's own functions.

## Stored data

Nothing new. The types and the sends are the stock values of the kit, saved by the stock store
like a panel change. A power cut, a stock reflash, another patch or a firmware update treat
them as stock values (with `efx`, a delay type 8..15 or a reverb type 8..14 after a stock reflash: [EFX.md](EFX.md)).

## Tests

`tests/emu_fxcc.py` calls the hook with CC messages; the firmware's own getter, write context
and write (with its range check) run, and the values are read back from the parameter areas.
Stubs record the notification, the commit and the stock CC receive. Checks: the `bl` at
`0x600050CA`; CC 102-104 write ids `0x89`-`0x8B` only, with one notification and one commit;
the same value again writes nothing; a type out of range is refused (delay 15: refused on the
stock range, taken with `efx`); each send CC turns off (63) and on (64) only its own
instrument's send; every other CC (103 of them) goes to `FUN_60004966` with the message
unchanged. Run on `fxcc` and `efx-fxcc`.

## Hardware test

Done on 2026-12-06 with `efx-fxcc` (build 37), by an agent, with MIDI in on USB and the USB
audio capture:

- [unit] The unit runs the build; the instruments play from MIDI notes.
- [unit] Stock CCs still pass through the hook: CC 57 (RS level) and CC 56 (RS decay) change the
  captured RS.
- [unit] The USB capture shows no reverb or delay at all: with reverb level 127 or delay level 100,
  and the sends set on by CC, the RS and BD tails end in digital silence after 0.5-1.2 s. So the
  capture cannot check the effect CCs. Whether the USB mix is taken before the effects, or the
  effects did not run, is not known [hyp].
- Raw capture: with the card profile off, `arecord -D hw:4,0 -c 14` gives the mix on channels 1-2
  and BD on channel 3 [unit]; the stream drops hits for some seconds after it opens.

Then with `efx-fxcc-midimon` (build 38) and `midimon.py trace prm`, the CCs sent on "TR-8 MIDI 1":

- [unit] CC 103 = 3, 9, 12, 15, 0 write area 2 id `0x8A` with that value; CC 102 writes `0x89`,
  CC 104 writes `0x8B`. All writes come from the payload (`from 0x600111e8`).
- [unit] Each send CC writes only its own id, 0 for value 0 and 1 for 127: CC 105 `0xB8`, 110
  `0xBD`, 115 `0xC2`, 116 `0xAD`, 119 `0xB0`, 72 `0xB1`, 73 `0xB2`, 78 `0xB7`.
- [unit] The same value twice writes once.
- [unit] Out of range is refused: after CC 103 = 127 or 16, CC 103 = 0 wrote nothing (the stored
  value was still 0); the same for CC 102 = 127. The trace shows the refused call, because it is
  taken before the range check. CC 103 = 15 is taken (with `efx`).
- [unit] A stock CC (16, delay level) is still written by the stock code (`from 0x6000482e`).

Then from the USB capture (FINDINGS section 6, "Effects in the USB capture"; note 14 or 16 held,
because MIDI notes get the effects only on the effect step rows):

- [unit] CC 73 (RS reverb send) and CC 116 (BD reverb send) 0 remove the reverb, 127 brings it
  back; CC 110 (RS delay send) the same for the delay. So `_GR` = reverb send, `_SE` = delay send.
- [unit] CC 103 = 0-15 gives 16 different sounds; types 0-5 give the echo times of their names;
  CC 102 = 1-7 give 7 different reverb tails.

Release build 41 (`efx-fxcc` of v1.6, no monitor), 2026-12-11, owner at the panel and agent on
USB (MIDI channel 10, notes with a 20 ms gate, SD hit 0.5 s after Start, `fxmeasure.py` rig):

- [unit] The unit plays patterns and changes pattern and kit; DELAY pads 1-8 give the stock
  types, pads 9-16 eight other sounds with their LED, pad 16 the high-pass filter (TIME = cutoff,
  FEEDBACK = resonance); pad 16 stays selected after a kit save and a power cycle; REVERB pads
  9-16 are ignored (owner).
- [unit] CC 106 (SD delay send): 127 gives echoes at 370, 740, 1100, 1470 ms (type 0, TIME 64),
  0 gives none, the same as delay LEVEL 0. CC 103 = 15 (pad 16) with the send on changes the
  direct sound (peak 0.42 -> 0.12, low bands -13 dB, a band at 2-4 kHz up).
- [unit] CC 117 (SD reverb send): 127 gives a tail (-20 dB at 1.5 s, type 0, TIME 64), 0 gives
  none. CC 102 = 5 shortens it to -20 dB at 0.6 s (type 5 is the only finite tail, FINDINGS
  section 6).

Build 42 (2026-12-11), every mod + `efx-fxcc-midimon`, with fxcc in the add-on region:

- [unit] The owner's checks pass (pattern, kit, motion, the hidden delay types and the other
  features). `midimon.py trace prm`: CC 103 = 3 then the old value write area 2 id `0x8A` from
  `0x60290A20`, the payload at its new address.

Not checked on a unit: the side chain type (CC 104) by ear (its write is in the build 38 trace),
the pad LED after a type set by CC, and a kit with a hidden type after a stock reflash.

## Measuring the effects (`tools/fxmeasure.py`)

Plans: `reverb`, `hidden-reverb` (types 8-14, needs `efx`), `delay`, `hidden`, `all`.

`tools/fxmeasure.py` measures the reverb and delay types from the TR-8's USB audio capture. It
needs a build with `fxcc` (it sets the types with CC 102 and 103), numpy, PipeWire's `pw-record`
and alsa-lib. It:

- plays the sequencer by MIDI clock (120 BPM by default): with the sequencer stopped, MIDI notes
  get the effects only in some states (FINDINGS section 6, "Effects in the USB capture");
- sets every instrument level to 0 except the probe instrument (`--probe`, SD by default) and
  hits the probe 0.5 s after Start; a take with sound before the hit is taken again after 6 s
  (a reverb tail), then given up (the pattern plays the probe: pick another one);
- flushes the reverb (TIME 0 for 3 s) before each reverb take: TIME 127 keeps its tail;
- sends the hit with a gate of 20 ms (`GATE`): a Note Off in the same message as the Note On, or
  1 ms later, often gives no sound (FINDINGS section 10, "A MIDI note needs a gate"); the runs of
  2026-12-06 and 2026-12-11 lost takes this way;
- uses MIDI channel 10, the TR-8's default (`--channel`);
- writes one WAV per take and one JSON line per take (`metrics.jsonl`: peak, decay to -20, -40,
  -60 dB, echoes with time, level and side, L/R correlation, band levels of the direct sound and
  of the tail);
- with `--monitor` (a monitor build), reads the knob values and types before the run and sends
  them back at the end.

```sh
python3 -I tools/fxmeasure.py --midi hw:4,0,0 --monitor hw:4,0,1 --out fx all
```

The capture node is `alsa_input.usb-Roland_TR-8-01.analog-stereo` (`--source`); do not record
another audio interface at the same time (the TR-8 stream then gave only zeros). The tool opens
the MIDI output only.

Status: `tests/check_fxmeasure.py` (synthetic takes, plans, settings read through a fake
monitor) passes. On the unit (2026-12-06, build 38) the first run gave 5 good takes of 17, then
the TR-8's USB audio went silent (all 14 raw channels zero with `arecord`, while MIDI and the
monitor still answered; the SD trigger value in the `dsp` trace was 0). The results in EFX.md and
FINDINGS come from the scratch scripts this tool was made from. Run it again after a power cycle.

Do not play audio to the TR-8 over USB during a measurement [unit, 2026-12-11, build 39]. A
30 ms noise burst sent to `alsa_output.usb-Roland_TR-8-01.analog-stereo` with `pw-play`, while
the sequencer ran and the capture recorded: the capture gave zeros from the moment the burst
arrived (1.93 s into the take) and stayed silent after, until a power cycle. The burst itself
was not heard in the capture before it stopped. So the USB audio input cannot carry test
signals (sweeps, noise) to the effects; where that input goes on the unit (the owner thinks:
the side chain only [hyp]) is not known.
