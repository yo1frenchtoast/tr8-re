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
"TR-8 MIDI 2"; use port 2 for both `--in` and `--out` (it does not echo, see below). The DIN
jacks work too, through a MIDI interface (its OUT to the TR-8's MIDI IN, its IN to the TR-8's
MIDI OUT). `amidi -l` lists the ports. `tools/midimon.py` needs `amidi` (alsa-utils):

```sh
M="python3 -I tools/midimon.py --in hw:4,0,1 --out hw:4,0,1"   # USB, "TR-8 MIDI 2"
# DIN: --in = the interface port from the TR-8's MIDI OUT, --out = the port to its MIDI IN
$M ping                               # midimon version 1
$M identity                           # the stock Identity Reply (works without the monitor)
$M read 0x6007E100 52                 # hex dump of the sequencer state
$M dump 0x60011488 1568 motion.bin    # save a block to a file
```

From Python, `tools/midimon.py` is also a module: `Link(port_in, port_out)` and
`read(link, address, n)` (n <= 32). On the owner's unit a loop reads about 170 blocks of 32 bytes
per second over USB (about 5.4 KB/s; the tool's `amidi` call per request is the limit), and
11-29 blocks per second over DIN.

Where requests and replies go (owner's unit, 2026-12-05) [unit]:

| Request on | Reply on | The TR-8 echoes the request to |
|---|---|---|
| DIN MIDI IN | DIN MIDI OUT only | DIN MIDI OUT and USB port 1 |
| USB port 1 ("TR-8 MIDI 1") | USB port 1 only | DIN MIDI OUT |
| USB port 2 ("TR-8 MIDI 2") | USB port 2 only | nowhere |

Messages that the TR-8 makes itself (a knob's CC) go out on all three.

## Protocol

Every message starts with `F0 7D 54 38`: `7D` is the MIDI id for non-commercial use, `54 38` is
"T8". The TR-8 echoes every message it receives to its MIDI OUT (stock behaviour), so the host
sees its own request before the reply; the reply has bit 6 set in the command byte.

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

## Limitations

- Read only. A write command would make the monitor a debugger that can break a unit; it is
  left out on purpose.
- 32 bytes per request: about 5.4 KB/s on USB, under 1 KB/s on DIN MIDI.
- The monitor uses the same SysEx path as the stock handlers. A message the monitor answers is
  not seen by them; every other message is.

## History

- 2026-12-04: idea of the owner (talk to the unit directly). The stock SysEx handler was found
  while looking for a hook; the Identity Request proved the path on the unit before any patch.
  First build in the developer-dump cave (build 17); moved to its own 4 KB so that it combines
  with `motion` and every other build (builds 18, 19).

## Rebuild the payload

`patches/midimon/build.sh` (clang and ld.lld) compiles `midimon.c` with `midimon.ld` and writes
`payload.json`.
