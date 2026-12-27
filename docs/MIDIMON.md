# MIDI monitor

A research tool, not a feature for players: it reads the TR-8's memory over MIDI while the unit
runs, so that a firmware fact or a patch's state can be checked on a real TR-8 without guessing
from the sound. It also records what the firmware does (the trace): its debug text, the
parameter writes and the writes to the sound engine. Requests are SysEx messages; a small
payload in the firmware answers them.

Status: reads **work on a real TR-8** (version 1, hardware tests below). Version 2 (fast read
and trace) **works on a real TR-8** too (hardware tests 7-11). The monitor never writes firmware
memory or flash itself: it writes only its own trace. Version 3 can also press the panel's buttons ("Panel buttons" below), and a press can store a kit or a pattern.

The web flasher does not offer it, on purpose: it is useless without a MIDI interface and a
computer, and it is not a feature for players. Build it with `tools/tr8patch.py` only
(`tools/build_site.py` leaves it out, like the probe and diagnostic builds).

## Use

Build a monitor into any build: `midimon` alone (stock + monitor) or `<build>-midimon` for each
build that `tools/tr8patch.py --list` shows (`motion-midimon`,
`motion-poly-chain-cond-kitlock-midimon`, ...). Flash it as described in [UPDATE.md](UPDATE.md).

```sh
python3 -I tools/tr8patch.py TR8_UPD.BIN TR8_UPD_mon.BIN --patch motion-midimon
```

Wiring: **a USB cable is enough.** The TR-8's USB port shows two MIDI ports, "TR-8 MIDI 1" and
"TR-8 MIDI 2"; give port 2 with `--port` (it does not echo, see below). The DIN jacks work too,
through a MIDI interface (its OUT to the TR-8's MIDI IN, its IN to the TR-8's MIDI OUT): give
`--in` and `--out`. `amidi -l` lists the ports. `tools/midimon.py` needs alsa-lib (libasound),
which `amidi` also uses:

```sh
M="python3 -I tools/midimon.py --port hw:4,0,1"     # USB, "TR-8 MIDI 2"
# DIN: --in = the interface port from the TR-8's MIDI OUT, --out = the port to its MIDI IN
$M ping                               # midimon version 3
$M identity                           # the stock Identity Reply (works without the monitor)
$M read 0x6007E100 52                 # hex dump of the sequencer state
$M dump 0x60011488 1568 motion.bin    # save a block to a file
$M trace txt,prm                      # print the debug text and the parameter writes, live
```

### Panel buttons

Version 3, 2026-12-27, asked for by the owner to run the hardware tests from the computer. **Runs on the owner's TR-8** (build 56) [unit]: mode buttons, instrument buttons and pads do what a press by hand does, also while a pattern plays (50 tone changes), and the held bit of each button goes on and off.

```bash
$M tap inst bd pad3                   # DRUM SELECT INST, BASS DRUM, pad 3: BD tone 3
$M tap clear+bd                       # hold CLEAR, press BASS DRUM, release both
$M press tap                          # hold TAP until "release tap"
```

**A press has every effect of a press by hand.** It can store a kit or change a pattern: note the state first, and put it back.
The names are in `BUTTONS` in `tools/midimon.py`. The command calls the switch driver's own callback `FUN_60001360(id, 1 or 0)`, which posts
`{2 or 1, id}` to the panel FIFO; the panel task then does what a press by hand does (FINDINGS section 8). The push has a critical section, so the MIDI
assign task can post. When the FIFO is full, this task waits, as the stock posters do. The firmware ignores a second press of a held button and a
second release, so a repeat after a lost reply does nothing. `tap` releases every button that it pressed, also after an error.

### Trace: what the firmware does

`trace KINDS` turns trace kinds on and prints the records as the unit makes them, until Ctrl-C;
then it sets the trace back to `txt` only, as at boot. The kinds:

| Kind | Hook | A record shows |
|---|---|---|
| `txt` | Roland's printf `FUN_60049F84` (asserts, "... error" messages of the sound engine) | the text, formatted with its first three arguments |
| `prm` | the parameter write `FUN_6000F920` (knobs, MIDI CC, Setup, kit, effects) | area, id, value, and the caller |
| `dsp` | the thunk to the sound engine's routine `0x01007752` (77 callers, see FINDINGS section 10, "Notes") | its arguments r1, r2, r3 (r3 also as a float) and the caller |
| `eng` | eight other thunks into the sound engine's fast code (table below) | the routine, r1, r2, r3 (also as a float), the first stack word and the caller; only when r3 changed |
| `stk` | the parameter write, with `prm` | the call chain of each parameter write: up to 6 return addresses found on the stack, nearest first |

`trace prm,stk` shows, after each parameter write, the functions that led to it, for example
the panel code that handles a pad. A stack word is taken when it is odd, points into the image
code (`0x60000004`-`0x6005FFFF`) or the fast code (`0x01000304`-`0x0100A673`), and follows a
call (`bl`, `blx`); the search covers 128 words from the frame of `FUN_6000F920` and stops at
the end of the allowed range. An old value left on the stack can pass this test, so the chain
is a list of candidates: read the code at each address.

`eng` sees the thunks that the sound engine's driver (`0x6001F000`-`0x6002DFFF`) calls most:

| Thunk | Routine | Callers in the image |
|---|---|---|
| `0x6004BB88` | `0x01006F70` | 431 |
| `0x6004BBB0` | `0x0100746E` | 325 |
| `0x6004B962` | `0x010081DA` | 59 |
| `0x6004BB9C` | `0x01008188` | 38 |
| `0x6004BB92` | `0x01006FC2` | 35 |
| `0x6004BCDC` | `0x01008106` | 25 |
| `0x6004BCD2` | `0x01007F30` | 22 |
| `0x6004BCC8` | `0x0100771A` | 9 |

The firmware calls `0x01006F70` about 5500 times a second at rest with the same values, so `eng`
records a call only when its r3 is not the last r3 seen for the same routine, r1 and r2. The
table of last values has 64 slots; a key is looked for in 4 of them, and when the 4 hold other
keys one is taken over: that key's next call is recorded again (a call is never hidden by the
table). `trace eng,all` records every call (mask bit 8). A new mask empties the table.

The output looks like this (the values are an example, not a measurement):

```text
    412 prm  area 1  id 0x03e  value 100  from 0x6000fa56
    413 dsp  r1 0x00000002  r2 0x00000020  r3 0x3f800000 (1)  from 0x60026b5a
```

The record also has the SysTick value and the exception number (`[irq n]` when not 0, so
the call came from an interrupt). The ring keeps the last 160 records; the tool reads it every
0.05 s (`--interval`) and prints how many records it lost, if any. `dsp` is the busiest kind:
use it with a short test.

### Find a variable: snap, diff, watch

To find where the firmware keeps a value, change it on the unit and see which bytes change.

```sh
$M watch iram tcm                     # learns the noise for 10 s, then prints each change
$M snap rest1.snap iram tcm bss       # or: snapshots to compare later
$M snap rest2.snap iram tcm bss       # a second one at rest: what changes by itself
$M snap after.snap iram tcm bss       # after you change the value on the unit
python3 -I tools/midimon.py diff rest1.snap after.snap --noise rest2.snap
```

- A range is `START-END`, `START+LENGTH` or a region of [FINDINGS.md](FINDINGS.md) section 4:
  `iram` (internal RAM data and bss, 21 KB), `tcm` (tightly coupled RAM, 25 KB), `stacks`
  (32 KB of internal RAM zeroed at start), `bss` (main bss, 1.4 MB). `snap` takes `iram tcm` when no
  range is given.
- `watch` first reads the ranges again and again for `--settle` seconds (10) with the unit left
  alone, and hides the bytes that change in that time (counters, stacks). Then it prints a change
  when the new value is the same in two passes in a row, so a value that moves all the time is
  not printed. A pass of `iram tcm` (46 KB) takes 1.8 s; give a smaller range for a faster
  pass.
- `diff` hides the bytes that differ between the first snapshot and any `--noise` snapshot.
- Both hide two buffers of USB-MIDI packets that change with every message (`KNOWN_NOISE` in the
  tool; FINDINGS section 10): `--all` shows them, `--ignore RANGE` hides more.
- A snapshot file is `TR8SNAP1`, a line of JSON (ranges, time, `--note`), then the bytes.

`tools/unitcheck.py` uses the monitor to check facts of [FINDINGS.md](FINDINGS.md) on the unit:
it sends MIDI (every CC, Program Change, Start and clock) and compares the RAM with the document
(`--list` shows the checks). 65 results passed on the owner's unit on 2026-12-05.

From Python, `tools/midimon.py` is also a module: `Link(port_in, port_out)`, `ping(link)`,
`read(link, address, n)` (n <= 32), `read_block(link, address, size)`, `snapshot(link, ranges)`,
`changed(a, b)`, `Trace(link)` (`poll()`, `describe(record)`), `trace_mask(link, mask)`.

Speed: the tool sends up to 8 read requests before the first reply comes back (`--window`), and
sends a request again when its reply does not come in 0.3 s. With version 1 (32 bytes a
request), on the owner's unit over USB: about 25 KB/s with 4 requests or more in flight
(10 KB/s with one), so `iram tcm` in 1.8 s and the main bss (1.4 MB) in 56 s. Over DIN: about
0.3 KB/s. Version 2 sends 203 bytes a request in 245 bytes (the 02 read sends 32 in 76): the
speed on the owner's unit over USB is 79 KB/s (3.2 times the 02 read). The tool uses the fast read when `ping` gives 2 or more
(`--slow`: never).

Where requests and replies go (owner's unit, 2026-12-05) [unit]:

| Request on | Reply on | The TR-8 echoes the request to |
|---|---|---|
| DIN MIDI IN | DIN MIDI OUT only | DIN MIDI OUT and USB port 1 |
| USB port 1 ("TR-8 MIDI 1") | USB port 1 only | DIN MIDI OUT |
| USB port 2 ("TR-8 MIDI 2") | USB port 2 only | nowhere |

Messages that the TR-8 makes itself (a knob's CC) go out on all three.

## Protocol

Every message starts with `F0 7D 54 38`: `7D` is the MIDI id for non-commercial use, `54 38` is
"T8". The TR-8 echoes a message it receives on DIN or on USB port 1 (stock behaviour, table
above), so the host can see its own request before the reply; the reply has bit 6 set in the
command byte.

| Request | Reply | |
|---|---|---|
| `F0 7D 54 38 01 F7` | `F0 7D 54 38 41 vv F7` | ping, `vv` = version (2) |
| `F0 7D 54 38 02 a4 a3 a2 a1 a0 nn F7` | `F0 7D 54 38 42 a4..a0 nn d.. F7` | read `nn` bytes (1..32) |
| `F0 7D 54 38 03 a4..a0 n1 n0 F7` | `F0 7D 54 38 43 a4..a0 n1 n0 p.. F7` | fast read, `n` = 1..203 (version 2) |
| `F0 7D 54 38 04 F7` | `F0 7D 54 38 44 a4..a0 F7` | address of the trace (version 2) |
| `F0 7D 54 38 05 m4..m0 F7` | `F0 7D 54 38 45 m4..m0 F7` | set the trace mask, reply = the mask kept (version 2) |
| `F0 7D 54 38 06 id st F7` | `F0 7D 54 38 46 id st F7` | panel button `id` = 0..`2E`: `st` 1 = press, 0 = release (version 3) |
| any other monitor request | `F0 7D 54 38 7F cc ee F7` | error `ee` for command `cc` |

- Address and mask: 32 bits in five 7-bit groups, `a4` first (`a4` = bits 31..28, so 0..15).
- Read (02): two bytes per byte read, high nibble first. The longest reply is 76 bytes.
- Fast read (03): `n = n1 << 7 | n0`. The bytes go in groups of 7: first a byte with their bit 7
  (bit k = byte k of the group), then the 7 bytes with bit 7 cleared; the last group can be
  shorter. The longest reply is 245 bytes, 82 USB-MIDI packets (the limit is 0x56 = 86).
- Mask (05): bit k turns trace kind k on (1 = `dsp`, 2 = `prm`, 3 = `txt`, 4 = `eng`, 5 = `stk`); bit 8
  turns the `eng` filter off; other bits are cleared. At boot the mask is `0x08` (`txt` only).
- Errors: 1 = bad message (length, `nn`, `a4`), 2 = address not allowed, 3 = unknown command.
  A version 1 monitor answers 03, 04 and 05 with error 3.

The trace (at the address that 04 gives, in the monitor's own memory):

| Offset | Word |
|---|---|
| 0 | magic `0x45435254` ("TRCE") |
| 4, 8, 12 | layout version (1), words per record (8), records (160) |
| 16 | `seq`: records written since boot |
| 20 | mask |
| 32 + 32 i | record i: `seq + 1` (0 = empty), kind, w0, w1, w2, w3, SysTick value, exception number |

The record of `seq` s is record `s % 160` (the tool reads the count from the header). A hook writes it with interrupts off and writes its
first word last, so a reader that sees `seq + 1` there has the whole record; a different value
means that the record was written again while it was read. The words per kind:

| Kind | w0 | w1 | w2 | w3 |
|---|---|---|---|---|
| 1 `dsp` | r1 | r2 | r3 | lr: the caller of the thunk |
| 2 `prm` | the word at ctx + 4 (byte 0 = area) | id | value | the caller of `FUN_6000F920` |
| 3 `txt` | the format string (an address in the image) | argument 1 | argument 2 | argument 3 |
| 4 `eng` | r1 | r2 | r3 | the first stack word |
| 5 `stk` | address 1 | address 2 | address 3 | address 4 |

For kind 4 the SysTick word holds the caller, and the exception word holds the low 16 bits of
the routine (`0x0100xxxx`) in its high half. For kind 5 they hold addresses 5 and 6 (0 = none);
a kind-5 record follows the kind-2 record of the same write.

Only these ranges can be read; a read elsewhere is refused with error 2, because it can fault
(MPU, unmapped addresses) or change a peripheral (reading a FIFO register removes a byte):

| Range | What |
|---|---|
| `0x01000000`-`0x01027FFF` | internal RAM: fast code, data, stacks |
| `0x20000000`-`0x2000624F` | tightly coupled RAM, data + bss |
| `0x60000000`-`0x61FFFFFF` | SDRAM: image, bss, patches, RTOS pool |

The serial flash window `0x03000000` is not allowed: it is readable only while the flash
controller is in memory-mapped mode, and another task can put it in command mode at any time.
Read flash data from its RAM copies instead.

A block of more than one byte is read byte by byte while the firmware runs: a value that changes
during the read can be torn. Read a 32-bit counter twice if it matters.

## How it works

The stock firmware has a SysEx handler that the MIDI implementation chart does not mention
([FINDINGS.md](FINDINGS.md) section 10, "SysEx"). The MIDI assign task collects a message in a
ring of 4-byte USB-MIDI packets and calls the dispatcher `FUN_60007FE6`, whose first call goes to
`FUN_60007F62`. The monitor takes that call:

| Site | Original | New |
|---|---|---|
| `0x60007FF8` in `FUN_60007FE6` | `bl FUN_60007F62` | `bl midimon_sysex` |
| `0x6004BCBE`, `0x6004BCC2` (thunk to `0x01007752`) | `movw r12, #0x7753`; `movt r12, #0x0100` | the address of `mm_tr_dsp` |
| `0x6000F930` in `FUN_6000F920` | `bl FUN_6000F694` | `bl mm_tr_prm` |
| `0x60049F8E` in `FUN_60049F84` | `bl FUN_6004AC2C` | `bl mm_tr_txt` |
| the `movw`/`movt r12` of the eight `eng` thunks | the routine's address | the address of `mm_tr_e0`-`mm_tr_e7` |
| `0x600104A8` (literal, RTOS pool start) | `0x60280988` (or `0x60290988`, `0x602A0988` in builds that move it) | `0x602A2988` |

- `midimon_sysex(ring)` reads the first bytes with the firmware's reader `FUN_60007E1A`. A
  message that does not start with `F0 7D 54 38` goes to `FUN_60007F62` and the rest of the stock
  dispatcher unchanged: the Identity Reply still works (checked on the unit).
- The reply goes out through `FUN_60006C5A` with the dispatcher's own arguments (stored at
  `0x6007E05C` and `0x6007E068`), as the stock Identity Reply does: to the port of the request.
  `FUN_60006C5A` asserts (hangs) above 0x56 USB-MIDI packets; the longest reply is 82.
- **Trace hooks.** Each hook writes a record (`mm_log`, interrupts off) when its kind is on, then
  goes on to the original code with the registers and stack it got:
  - `mm_tr_dsp` (naked): the thunk's `movw`/`movt` load its address in r12 instead of
    `0x01007753`, and the thunk's `bx r12` goes there. It saves r0-r4 and lr, logs r1, r2, r3, lr,
    restores them and jumps to `0x01007753`. So the 77 calls through the thunk are seen, not the
    other calls into the fast code.
  - `mm_tr_prm` (naked) takes the `bl FUN_6000F694` of `FUN_6000F920(ctx, id, value)`, which has
    r4 = ctx, r5 = value, r6 = id, and its caller's lr in the word at sp + 28. It logs, then
    jumps to `FUN_6000F694` with r0-r3 as it got them and the return address of the original
    `bl`. `FUN_6000F694(ctx, id, value)` is the range check of the parameter: it reads r1 and r2
    too. The first version restored only r0, and the unit did not boot (History).
  - `mm_tr_txt(fmt, sink, va)` takes the `bl FUN_6004AC2C` of Roland's printf, logs fmt and
    `va[0..2]`, and calls `FUN_6004AC2C(fmt, sink, va)`.
  - `mm_tr_e0`-`mm_tr_e7` (naked): each saves r0-r4 and lr, puts its routine in r4 and goes to
    `mm_tr_eng`, which gives r1, r2, r3, the first stack word (above the push), lr and the
    routine to `mm_eng` (the filter, then `mm_log`), restores r0-r3 and lr and jumps to the
    routine with the stack as the thunk got it. The routines take two words on the stack.
  The hooks use more stack than the code they hook: 40 bytes in `mm_tr_dsp` and `mm_tr_prm`, 32 in
  `mm_tr_txt` when their kind is off, 20 more when it is on (`mm_tr_prm` with `stk` on: about 50 more, the frame of `mm_stk`); 48 in `mm_tr_e*` when `eng` is off,
  about 70 when it is on. A stack that was nearly full can
  overflow; this is a reason for the hardware test below.
- **Tasks:** the requests run in the MIDI assign task (the dispatcher's caller at
  `0x60005048`), not the sequencer task. The hooks run in the task or interrupt of the code they
  hook; a record is written with interrupts off, so writers in two tasks do not mix. No flash
  access. The monitor writes only its own memory: the trace (written by the hooks and by
  request 05, the mask) and the reply buffer (written by the MIDI assign task only).
- **Space:** 1720 bytes of code and 6421 bytes of data (the trace, 5152 bytes, the `eng`
  filter table, 1024 bytes, and the reply buffer) at `0x602A0988`, in its own 8 KB
  (`0x602A0988`-`0x602A2987`; 51 bytes are left) above the 64 KB that the other patches share
  and the 64 KB add-on region ([FINDINGS.md](FINDINGS.md) section 12). The patcher grows the
  image to cover it, and the RTOS pool start moves to `0x602A2988`. Until v1.6 the monitor was
  at `0x60290988`-`0x60292987` (builds 20-39 on the unit); it moved up to leave that place to
  the add-on region. No literal in the image points into these regions [code: of the
  aligned words of the image with a value in `0x60290000`-`0x602A2FFF`, none is read by a
  PC-relative load; FINDINGS section 12]. The data is part of the image, so the
  boot loads it: every boot starts with an empty trace and the mask `0x08`.
- `tools/tr8patch.py` makes `<build>-midimon` for every build: the build's sites, minus its own
  pool move if it has one, plus the sites above; the payloads are merged at patch time. No other
  patch uses the trace sites.

## Stored data

None. A power cut, a stock reflash, another patch or a firmware update loses nothing, because
the monitor stores nothing. The trace is in RAM: a power cut empties it. Flashing a monitor build keeps the patches' flash logs like any
build (the update range ends at block `0x3B9`).

## Tests

`tests/emu_midimon.py` runs the firmware's own SysEx dispatcher `FUN_60007FE6` on a message put
in the receive ring, with the payload in place; the send function is a stub that records the
reply. It runs on an emulated Cortex-M3 (the hooks use `mrs primask`, `cpsid` and `ipsr`).
111 checks: the sites and the pool literal; the trace header in the image; the Identity
Request still answered on the same port; other SysEx (another maker's id, `7D` without "T8")
passed on with no reply; ping; reads in the three ranges, at their ends; refused addresses
(flash window, a MIDI register, the ROM table, the system control space, ranges that cross an
end); bad lengths and commands; a message without F7; fast reads of 1, 7, 8, 100 and 203 bytes,
every byte value, refused and bad fast reads; the trace address and mask. The hooks are called
through the firmware's own code: the thunk at `0x6004BCBE` (kind off: no record; on: the same
registers and stack reach `0x01007752`), the accent setter `FUN_60026B48` (one record from
inside it), `FUN_6000F920` (it still calls `FUN_6000F694` with ctx, id and value and the stock
stack: this check fails on the first version), its call chain (kind 5: only return addresses
that follow a call, nearest first, at most 6, nothing when bit 5 is off, and no read past the
end of internal RAM when sp is near it) and Roland's printf (it
still prints with the same arguments); each `eng` thunk (kind off: no record; on: one record
with r1, r2, r3, the stack word, the caller and the routine, and the routine gets the same
registers and stack); the filter (the same value again is not recorded, a new value or another
r1 is; 300 keys; the 12 keys of the 500 Hz loop called again record nothing: this check fails
with one slot per key, the build 29 version; bit 8 records every call; a new mask empties the
table); mask 0 writes nothing; the ring wraps at 160. The two
longest replies are turned into packets by the firmware's `FUN_60006D14` (26 and 82, the limit
is 0x56). `tests/run_all.sh` runs it on `midimon` and on `motion-midimon` (with the motion
tests).

`tests/check_midimon_tool.py` checks `tools/midimon.py` without a unit: a fake TR-8 answers from
a memory map, loses replies, answers out of order and echoes requests. It checks the parsing of
the MIDI stream (clocks inside a SysEx), reads in flight, the retry limit, error replies, the
snapshot file, `diff` with noise and ignored ranges, and `watch` (a counter and an ignored
buffer are hidden, a changed value is shown). For version 2: the 7-bit unpacking, fast reads in
flight, the old read for a version 1 unit, and the trace reader (records, the ring that wraps
with lost records counted, the printf format, the `eng` record, the mask). `tests/run_all.sh` runs it.

## Hardware test

On the owner's TR-8, 2026-12-04, DIN MIDI through an ESI MIDIMATE eX, MIDI channel 12.

1. Stock v1.61 (`0_stock`): the Identity Request is answered
   (`F0 7E 10 06 02 41 7D 02 00 00 00 03 01 00 F7`, 2 ms) and echoed. No MIDI byte during a
   firmware update.
2. Build 17, `midimon` (an earlier layout: the code in the developer-dump cave, no pool move):
   ping, identity, reads. **Works.** The first ping after start was lost once (the tool now
   repeats a request with no reply).
3. Build 18, `motion-midimon` (the layout above): the unit boots and runs with the pool start
   at `0x60291988` (read back at `0x600104A8`); the code read back at `0x60290988` is the
   payload, byte for byte. About 2700 reads in 90 s with no error while a pattern played; the
   sequencer measurements and the motion table are in FINDINGS section 7 and MOTION.md
   (History 7). **Works.**
4. Build 19, `motion-midimon` with the motion fix: 585 reads of 32 bytes in 20 s, no error.
5. Build 19 again, 2026-12-05, with the TR-8's USB port also connected: ping and reads work on
   USB port 1 and port 2 (about 1350 reads of 32 bytes in 8 s on each); routing table above.
6. Same day, the tool on alsa-lib with reads in flight: `iram` (21 KB) in 0.8 s with 4, 8 or 16
   in flight (2.0 s with one); `iram tcm` in 1.8 s; the main bss in 55.7 s; no error. `watch iram
   tcm` with the unit left alone for 30 s after 15 s of learning printed 6 changes of 3 bytes
   (a byte that moves slowly is not learned in 15 s).

Monitor version 2, 2026-12-05, owner's unit, stock firmware + monitor, over USB port 2:

7. Build 20 (all hooks): the unit stays dark (no LED, no display); recovered with step [1] and
   the stock update. Diagnostic builds with the same payload and part of the sites:
   21 (no hook) starts; 22 (`txt` only) starts; 23 (`prm` only) stays dark. Cause: the `prm`
   hook did not hand on r1 and r2 to the range check (History).
8. Build 21: `ping` gives 2; the code read back is the payload; the trace header is there and
   the mask can be set and set back. Fast read: 20 KB of internal RAM in 0.3 s (79 KB/s; the
   02 read: 0.8 s, 24 KB/s); 20 reads of 20 KB in 5 s, no error.
9. Build 22: `txt` recorded four lines at boot: `a00088e80`, `b80008d80`, `c00088e80`,
   `d80008d80` (one letter and 8 hex digits; meaning unknown).
10. Build 24 (`dsp` only): starts. No `dsp` record in 8 s with the unit idle. Notes 12 and 14 on
   USB port 1, channel 12: note 12 writes 3.99994 (0xFFFF x 2^-14) to `0x600617BC` from
   `FUN_60026B48`, then 0 at Note Off; note 14 writes 3.99994 to `0x60061774` (from
   `0x60051EF4`) and 1.0 to `0x600617A4` (from `0x6000E018`), then 0 to both.
11. Build 26 (`midimon`, all hooks, with the `prm` fix): starts. `trace txt,prm,dsp`:
   the four boot lines; CC 91 = 20, 64, 100, 0 gives `prm` id `0x82` = 40, 128, 200, 0 from
   `0x6000482E` (in the CC receive `FUN_60004804`); note 19 writes 0 to `0x600617BC`. With
   nobody touching the unit, `prm` id `0x86` (ACCENT knob) changes between 190 and 194 from
   `0x60006F4E` (knob scan): the knob reading moves by a few steps and each change is written.
   The tool put the mask back to `0x08` on Ctrl-C, but not when `timeout` stopped it with
   SIGTERM; it now does on SIGTERM too.

12. Build 27 (`eng` without filter, 192 records): starts. At rest `0x01006F70` is called about
   5500 times a second (r2 `0x3B`-`0x45`, r3 1.0, from `0x600273D4`-`0x600275AC`): the ring
   overflows and the CC changes are lost in it.
13. Build 28 (filter on routine and r2): starts. CC 24, 91 and 20 each give one `eng` record per
   change (FINDINGS section 10, "Knobs to sound-engine calls").
14. Build 29 (r1 and routine recorded, one slot per key): starts. Two keys of the 500 Hz loop
   shared a slot and threw each other out: about 1000 records a second. The filter now looks in
   4 slots, and a test has the case.
15. Build 30: starts. At rest, no record. Each instrument's tune, decay, level (and BD and SD
   attack and comp) and eight effect CCs moved by 2 steps and back: the table in FINDINGS. 45
   moves, no record lost.
16. Build 33 (`efx-probe-midimon`, kind `stk`), 2026-12-06: starts. `trace prm,stk`: each
   parameter write is followed by its chain (6 addresses); pads 3 and 1 in the delay type
   selection gave the panel handler `FUN_6004DDF0` (EFX.md).

To do: a `motion-midimon` build (version 2 with the motion payload) on the unit.

## Limitations

- No memory write command. It would make the monitor a debugger that can break a unit; it is left out on
  purpose. Request 05 changes only the monitor's own mask, and request 06 only presses a button.
- The encoders and the power-on button combinations cannot be sent. The knobs and faders have their MIDI CC.
- Up to 203 bytes per request (32 with version 1): with version 1, about 25 KB/s on USB,
  0.3 KB/s on DIN MIDI.
- The trace keeps 160 records and the host reads it over MIDI: a burst of more than 160
  records between two polls loses the oldest (the tool counts them). Each kind sees only the
  calls through its hook: `dsp` and `eng` miss calls into the fast code that do not use their
  thunks. `eng` without `all` hides a call that repeats the last value of its key.
- A pass of `watch` reads the ranges one after the other: a value that changes and changes back
  between two reads of its address is not seen.
- The owner noticed that pattern playback is not smooth while the unit is connected over USB
  (2026-12-06, builds 30-31, with or without a trace running: not noted) [unit]. The cause is
  not known: the USB connection itself, the monitor's hooks, or the host polling. To check:
  the same pattern with the stock firmware on USB, and a monitor build with no host program
  open.
- The monitor uses the same SysEx path as the stock handlers. A message the monitor answers is
  not seen by them; every other message is.

## History

- 2026-12-05: kind `eng` (builds 27-30), to see how the knobs reach the sound engine. Without a
  filter it overflowed at once (5500 calls a second at rest). The first filter (one slot per
  key) let two keys of that loop throw each other out; it now looks in 4 slots.

- 2026-12-05: build 20 (version 2, all hooks) did not boot. Builds with part of the sites found
  the `prm` hook: it called `FUN_6000F694` with the right r0 but with r1 and r2 changed by
  `mm_log`, and that function is the range check `(ctx, id, value)`, not `(ctx)`. The
  emulation test had replaced the function with a stub that checked r0 only. The hook now
  hands on r0-r3, and the test checks r0-r2 and the stack at the function.
- 2026-12-05: version 2, the owner's request to get more out of the USB link: the fast read
  (6 times more data per request) and the trace (debug text, parameter writes, sound-engine
  writes). The region grew to 8 KB. Works on the unit (builds 21-26).
- 2026-12-05: `Link` stopped forever when it opened USB port 1 or DIN: it dropped what was
  already received until the port was quiet, and the TR-8 sends its clock there all the time. It
  now stops after 0.3 s (`tests/check_midimon_tool.py` has the case).
- 2026-12-05: the monitor over USB MIDI; the tool on alsa-lib with reads in flight (5 times
  faster), and `snap`, `diff`, `watch` to find variables.
- 2026-12-04: idea of the owner (talk to the unit directly). The stock SysEx handler was found
  while looking for a hook; the Identity Request proved the path on the unit before any patch.
  First build in the developer-dump cave (build 17); moved to its own 4 KB so that it combines
  with `motion` and every other build (builds 18, 19).

## Rebuild the payload

`patches/midimon/build.sh` (clang and ld.lld) compiles `midimon.c` with `midimon.ld` and writes
`payload.json`.
