# MIDI monitor

A research tool, not a feature for players: it reads the TR-8's memory over MIDI while the unit
runs, so that a firmware fact or a patch's state can be checked on a real TR-8 without guessing
from the sound. Requests are SysEx messages; a small payload in the firmware answers them.

Status: **works on a real TR-8** (hardware tests below). Read only: it never writes memory or
flash and stores nothing.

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
$M ping                               # midimon version 1
$M identity                           # the stock Identity Reply (works without the monitor)
$M read 0x6007E100 52                 # hex dump of the sequencer state
$M dump 0x60011488 1568 motion.bin    # save a block to a file
```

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

From Python, `tools/midimon.py` is also a module: `Link(port_in, port_out)`, `read(link,
address, n)` (n <= 32), `read_block(link, address, size)`, `snapshot(link, ranges)`,
`changed(a, b)`.

Speed: the tool sends up to 8 read requests before the first reply comes back (`--window`), and
sends a request again when its reply does not come in 0.3 s. On the owner's unit over USB:
about 25 KB/s with 4 requests or more in flight (10 KB/s with one), so `iram tcm` in 1.8 s and
the main bss (1.4 MB) in 56 s. Over DIN: about 0.3 KB/s.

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
| `F0 7D 54 38 01 F7` | `F0 7D 54 38 41 vv F7` | ping, `vv` = version (1) |
| `F0 7D 54 38 02 a4 a3 a2 a1 a0 nn F7` | `F0 7D 54 38 42 a4..a0 nn d.. F7` | read `nn` bytes (1..32) |
| any other monitor request | `F0 7D 54 38 7F cc ee F7` | error `ee` for command `cc` |

- Address: 32 bits in five 7-bit groups, `a4` first (`a4` = bits 31..28, so 0..15).
- Data: two bytes per byte read, high nibble first. The longest reply is 76 bytes.
- Errors: 1 = bad message (length, `nn`, `a4`), 2 = address not allowed, 3 = unknown command.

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
| `0x600104A8` (literal, RTOS pool start) | `0x60280988` (or `0x60290988` in builds that move it) | `0x60291988` |

- `midimon_sysex(ring)` reads the first bytes with the firmware's reader `FUN_60007E1A`. A
  message that does not start with `F0 7D 54 38` goes to `FUN_60007F62` and the rest of the stock
  dispatcher unchanged: the Identity Reply still works (checked on the unit).
- The reply goes out through `FUN_60006C5A` with the dispatcher's own arguments (stored at
  `0x6007E05C` and `0x6007E068`), as the stock Identity Reply does: to the port of the request.
  `FUN_60006C5A` asserts (hangs) above 0x56 USB-MIDI packets; the longest reply is 26.
- **Task:** the MIDI assign task (the dispatcher's caller at `0x60005048`), not the sequencer
  task. No flash access. The monitor writes no firmware memory and has no variables.
- **Space:** 468 bytes of code at `0x60290988`, in its own 4 KB (`0x60290988`-`0x60291987`)
  above the 64 KB that the other patches share ([FINDINGS.md](FINDINGS.md) section 12). The
  patcher grows the image to cover it, and the RTOS pool start moves to `0x60291988` (the
  `motion-poly` move plus 4 KB). No literal in the image points into the new 4 KB [code]. The code
  has no data or bss (the linker script checks it), so nothing needs zeroing at boot.
- `tools/tr8patch.py` makes `<build>-midimon` for every build: the build's sites, minus its own
  pool move if it has one, plus the two sites above; the payloads are merged at patch time.

## Stored data

None. A power cut, a stock reflash, another patch or a firmware update loses nothing, because
the monitor stores nothing. Flashing a monitor build keeps the patches' flash logs like any
build (the update range ends at block `0x3B9`).

## Tests

`tests/emu_midimon.py` runs the firmware's own SysEx dispatcher `FUN_60007FE6` on a message put
in the receive ring, with the payload in place; the send function is a stub that records the
reply. 35 checks: the hook site and the pool literal; the Identity Request still answered on the
same port; other SysEx (another maker's id, `7D` without "T8") passed on with no reply; ping;
reads in the three ranges, at their ends; refused addresses (flash window, a MIDI register, the
ROM table, the system control space, ranges that cross an end); bad lengths and commands; a
message without F7; and the longest reply turned into packets by the firmware's
`FUN_60006D14` (26, the limit is 0x56). `tests/run_all.sh` runs it on `midimon` and on
`motion-midimon` (with the motion tests).

`tests/check_midimon_tool.py` checks `tools/midimon.py` without a unit: a fake TR-8 answers from
a memory map, loses replies, answers out of order and echoes requests. It checks the parsing of
the MIDI stream (clocks inside a SysEx), reads in flight, the retry limit, error replies, the
snapshot file, `diff` with noise and ignored ranges, and `watch` (a counter and an ignored
buffer are hidden, a changed value is shown). `tests/run_all.sh` runs it.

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

## Limitations

- Read only. A write command would make the monitor a debugger that can break a unit; it is
  left out on purpose.
- 32 bytes per request: about 25 KB/s on USB, 0.3 KB/s on DIN MIDI.
- A pass of `watch` reads the ranges one after the other: a value that changes and changes back
  between two reads of its address is not seen.
- The monitor uses the same SysEx path as the stock handlers. A message the monitor answers is
  not seen by them; every other message is.

## History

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
