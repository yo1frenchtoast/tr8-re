# Steady timing over USB

With USB connected to a computer where no program reads the TR-8's MIDI, the sequencer plays unevenly. This add-on removes the cause in the
firmware. [**amplogik**](https://github.com/amplogik) described the cause in [tr8-bridge](https://github.com/amplogik/tr8-bridge), a program for
Linux that solves it on the computer. The patch uses no code from it.

**Status: works on a TR-8** (owner's unit, build 58, 2026-12-27), by measurement on Linux. Checks 2, 5, 6 and 8 below are open.

## The bug

The TR-8 sends MIDI clock and notes to its two USB MIDI ports all the time. The packets wait in a ring of 32. When nobody reads them, the ring
is full after a short time, and each time the stock firmware waits up to 200 ms before it goes on. Measured on the owner's unit, the same pattern:

| USB MIDI port | Stock send (build 57) [unit] | With the patch (build 58) [unit] |
|---|---|---|
| read by a program | 479 to 481 ms | 479 to 481 ms |
| not read | **358 to 684 ms** | 479 to 481 ms |

The time between hits; 480 ms is expected.

## What changes

- When packets are in the ring and none left it for 50 ms (10 ms when half of the ring is used), the patch empties the ring and marks the link as
  closed. That is what the stock does too, but after its wait.
- When a program reads the MIDI, nothing changes. A long SysEx still waits for the computer, as in the stock.
- When a program starts to read, the clock is there at once.
- **Lost:** packets that nobody read. A computer that stops for more than 50 ms can lose the packets of that time; the stock loses them only after 200 ms.
- **Not solved:** a burst of more than 32 packets (a long SysEx) that nobody reads can still cause one wait of 200 ms.

## How it works

| Address | Original | New |
|---|---|---|
| `0x600087CA` | `bl 0x600087A4` (is USB ready?), send of one packet | `bl um_ready` |
| `0x600087E6` | the same, send of several packets | `bl um_ready` |
| `0x600104A8` | RTOS pool start | `0x602A0988`, as every add-on |
| `0x6029FE88`-`0x6029FF87` | - | the code (120 bytes) and two variables (8 bytes) |

- **Tasks:** every task that sends USB MIDI, one at a time: all callers hold the MIDI output's semaphore (`0x60280628`). So the two variables have one
  writer at a time. The USB interrupt also changes the ring; the patch holds it off (BASEPRI `0x80`) while it empties the ring.
- **Stored data:** none, and no flash access. A power cut or a stock reflash loses nothing.
- **Combines** with every other build (`--patch motion --patch usbmidi`).

## Build

`python3 -I tools/tr8patch.py TR8_UPD.BIN OUT.BIN --patch usbmidi` (or `usbmidi-midimon`). After a change of `usbmidi.c`: `patches/usbmidi/build.sh`.

## Tests

`tests/emu_usbmidi.py` (in `run_all.sh`) runs the stock send functions and the stock USB interrupt against a model of the USB FIFO and of a computer. In 20 s of clock that
nobody reads, the stock waits 7.4 s in all, the patch 0. It also checks a computer that reads, a long SysEx, a computer that starts to read or pauses, and USB
that comes back. The FIFO model is a guess from the code [hyp]: only a unit shows the real timing.

## Hardware checklist

Close every program that uses MIDI, except where a check says so. On Linux, `/proc/asound/cardN/midi0` shows the open ports.

1. USB connected, nothing reads the MIDI: a pattern plays evenly, for five minutes.
2. The same while you turn knobs fast.
3. Start a program that reads the MIDI while the pattern plays: notes and clock arrive, the pattern stays even.
4. Stop that program: the pattern stays even.
5. The TR-8 follows and gives MIDI clock with a DAW, as before.
6. Remove and connect the USB cable while a pattern plays: no hang, MIDI is back.
7. USB audio still records.
8. MIDI by DIN: as before.

## Results on the unit

Build 58 (`fmbd` + `fmsd` + `usbmidi` + monitor), 2026-12-27, Linux, internal clock, sound from the USB audio. All [unit].

| Check | Result |
|---|---|
| 1 | Pass. Four runs of 12 s, port read and not read in turn: 479 to 481 ms. 90 s not read: 187 beats, none missing, at most 1.1 ms from an even grid. 5 min not read: longest gap 482 ms |
| 3, 4 | Pass: the monitor answers at once after 5 min without a reader, while the pattern plays |
| 7 | Pass: all measurements use the USB audio |
| 2, 5, 6, 8 | Not done |

Then 5 min not read with reverb, delay, scatter and snare notes by MIDI: no hang.

**Pitfall:** a detector of hits can count the tail of a bass drum as a second hit (63 + 418 ms in place of 481 ms). Compare the hits with an even grid.
