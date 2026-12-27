# CPU probe: how much CPU time is left?

A research build for [issue #7](https://github.com/yo1frenchtoast/tr8-re/issues/7): can the main
processor compute an FM voice in real time? The idea of an FM engine is from **yesfuckingplease**, on
the request for more drum engines by **wtkdwc**; the way from the ARM to the sound was found by
**andrdobr666**. The question and what depends on it: [FEASIBILITY.md](FEASIBILITY.md), section F.

It is not a feature: it adds no function and makes no sound of its own. It is not in the web flasher.

**Status: passes in emulation, not run on a unit yet.**

## What it measures

In the main processor (`appA`: BD, SD, HC, effects, USB audio), for each window of 96,000 audio
interrupts:

| Figure | How |
|---|---|
| CPU clock, rate of the audio interrupt | SysTick cycles and calls against the computer's clock |
| Time in the stock audio handler | SysTick before and after it |
| Idle time | the kernel's idle routine is replaced by a loop that reads the clock |
| Cost of one FM voice | a two-operator voice is run twice at the end of each window; its result is thrown away |

**It does not measure the second processor** (`appB`: the eight other instruments).

## Use

1. Build and flash (`docs/UPDATE.md`): `python3 -I tools/tr8patch.py TR8_UPD.BIN OUT.BIN --patch cpuprobe-midimon`
2. Connect the TR-8 by USB, find "TR-8 MIDI 2" with `amidi -l`.
3. `python3 -I tools/cpuprobe.py --port hw:4,0,1 --note "stopped"` (20 seconds). The tool only reads.
4. Repeat in each state of the checklist.
5. Flash your usual build again when you have finished.

## How it works

| Site | Original | New |
|---|---|---|
| `0x60001CB8` (literal) | `0x01005265`, the audio interrupt handler | `cp_audio`, which calls it |
| `0x6012AF40` (literal, in the fast code's image) | `0x01004D65`, the idle routine (`wfi; bx lr`) | `cp_idle` |
| `0x60011E00`, `0x60011E04` | the two developer-dump calls | `nop.w` (frees the cave) |

- **Contexts.** `cp_audio` runs in the audio interrupt and is the only writer of the record and the
  window counters. `cp_idle` runs in the scheduler's idle loop and is the only writer of its two
  words. The monitor reads the record in the MIDI assign task: `seq` is written first and `seq_end`
  last, so the tool drops a record that is being written.
- **SysTick** counts on the core clock, without its interrupt. The firmware does not use it.
- **Idle.** The processor no longer sleeps when idle. An interrupted turn of the loop is not counted, so
  the idle time is a little too low, never too high.
- **Stored data:** none. No flash access. Nothing is lost by a power cut, a stock reflash or another
  build.
- **Space:** 1.8 KB in the developer-dump cave, so it does not combine with `motion` or `poly`.

## Tests

`tests/emu_cpuprobe.py` runs the firmware's audio handler and its scheduler idle loop with a model of
SysTick: registers and stack kept, stock handler run once per call, USB words still sent, the kernel
leaves its idle loop when a task is ready, the accounting, and the tool's arithmetic. The emulator
counts instructions, not time: its figures say nothing about the unit.

## Hardware checklist

| # | State | Result |
|---|---|---|
| 1 | The unit starts, plays a pattern, and sounds as usual | |
| 2 | Stopped, no USB audio | |
| 3 | A busy pattern with reverb, delay and scatter, no USB audio | |
| 4 | The same, with the computer recording the 14 USB channels | |
| 5 | The same, BD, SD and HC on their sample tone (BD 4, SD 3, HC 4): only on a unit with the 7X7 (FINDINGS section 10, "Tone numbers") | |

How to read it: an FM engine for BD, SD and HC needs three voices per interrupt, with a margin, in
the busiest state (4 or 5).
