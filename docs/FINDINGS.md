# TR-8 firmware v1.61: reverse engineering reference

This is the reference for everything known about the Roland TR-8 system program v1.61
(`TR8_UPD.BIN`, application built `18-0926_11:19:43`). To write your own feature, start with
[DEVELOPING.md](DEVELOPING.md); come back here for the details.

Conventions:

- Addresses are runtime addresses. The application runs at `0x60000000`; Ghidra names its
  functions `FUN_<address>`, and this document uses the same names.
- Confidence: **[unit]** confirmed on a real TR-8, **[code]** read from the code and consistent,
  **[hyp]** hypothesis. Untagged statements are [code].
- "Control" = knob or fader (ids 0-48). "Button" = panel button (ids 0x00-0x3F).

Contents: [1 Update file](#1-update-file-tr8_updbin) · [2 Boot loader](#2-boot-loader) ·
[3 Updater](#3-updater) · [4 Memory map](#4-application-memory-map) ·
[5 Structure](#5-application-structure) · [6 Parameters and storage](#6-parameters-and-storage) ·
[7 Sequencer](#7-sequencer) · [8 Controls](#8-controls-knobs-and-faders) ·
[9 Buttons and modes](#9-buttons-and-panel-mode) · [10 Sound parameters](#10-sound-parameters-internal-midi-cc) ·
[11 Display and LEDs](#11-display-and-leds) · [12 Code space](#12-code-space-for-patches) ·
[13 Open questions](#13-open-questions)

## 1. Update file (`TR8_UPD.BIN`)

4,194,320 bytes: a raw 4 MiB flash image (file offset = flash offset; flash is mapped at
`0x03000000`), followed by a 16-byte trailer. No encryption, no signature.

| Flash offset | Content |
|---|---|
| `0x0000` | Boot loader "ESC91.000" (0x33AC bytes), plaintext. Vector table at +0x30 (SP `0x01011718`, reset `0x01000BD9`), runs at `0x01000000`. Contains the LZSS decompressor (`0x01000C76`). |
| `0x4000` | Second "ESC91.000" image (0x103C bytes), plaintext. Not analysed. |
| `0x8000` | `TR-8:Updater 12-0801`, compressed, 180 KB decompressed |
| `0x30000` | `TR-8:Appli 18-0926_11:19:43`: the main application (compressed), 1,243,616 bytes decompressed |
| `0x280000` | Second `TR-8:Appli` module, 1,074,732 bytes: firmware of a **second processor** (section 2). Contains `BSSESC2` strings. |
| `0x2F8000`-end | 0xFF fill |
| trailer | `{0x30, 0x3DF, 0x1000, 0x400000}`: first block, last block, block size, image size |

Module header (0x40 bytes, little-endian):

| Offset | Field |
|---|---|
| +0x00 | name, 0x28 bytes ASCII |
| +0x28 | load address (`0x60000000`) |
| +0x2C | header size (0x40) |
| +0x30 | compressed size |
| +0x34 | **32-bit byte-sum of the compressed payload** |
| +0x38 | destination address |
| +0x3C | decompressed size (0 = stored, not compressed) |

Compression: Okumura LZSS. 4096-byte ring starting zeroed, initial position `0xFEE`, flag byte
LSB first, flag bit 1 = literal; a match is 2 bytes: 12-bit absolute ring position and 4-bit
length + 3. `tools/tr8fw.py` decompresses and recompresses it (round trip verified).

CPU: ARMv7-M class (Thumb-2 only, `msr basepri`). Section 4, "Processor and peripherals",
gives the details.

## 2. Boot loader

Runs from flash at `0x01000000`. Main flow at `0x01000B7A`:

1. `FUN_0100038E` selects the image from a table at `0x01010090` (initial data at boot.bin 0x3318):
   - entry 0: no condition, image `0x03030000` (application);
   - entry 1: GPIO conditions at `0x01010008`: input 12 reads 1 and inputs 0-11 and 13-15 read 0,
     image `0x03008000` (updater).
   Roland's update procedure holds step button [1] at power-on, so GPIO input 12 is step [1]. [unit]
2. For the application, it first sends the module at `0x03280000` to the second processor
   (`FUN_01002374`: 0x40-byte header, then 0x200-byte chunks, handshake byte 0x10; a bad handshake
   stops the boot loader).
3. It loads the selected module to `0x60000000` (`FUN_01000B3C`: LZSS if the decompressed size is
   not 0, else a plain copy) and jumps to it.

**The boot loader checks no checksum and no signature.**

## 3. Updater

`FUN_600053C0` (`writer\force_updater.cpp`) searches the USB storage for `TR8_ROM.BIN`, then
`BSSESC2.BIN`, then `TR8_UPD.BIN`. For `TR8_UPD.BIN`:

1. Trailer (`FUN_6000530A`): file size - 16 = image size, last block >= first block, block size
   not 0, file size >= (last + 1) x block size.
2. Names (`FUN_60005078`): the first 16 bytes at file offsets 0x8000, 0x30000 and 0x280000 must be
   `"TR-8:Updater    "`, `"TR-8:Appli      "`, `"TR-8:Appli      "`.
3. Write (`FUN_60005152`): blocks first..last (flash `0x30000`-`0x3DFFFF`), each block read back
   and compared. Each block is erased on its own with the SPI sector erase `0x20` (4 KB,
   `FUN_60003B5E`) and then programmed (`FUN_60004E56`); nothing outside first..last is touched,
   and the trailer check compares nothing with a fixed block number. [code] The patcher therefore
   writes `last = 0x3AD` in every file it builds: the blocks above are `0xFF` padding in Roland's
   file and hold the logs of motion v2 (`0x3AE000`-`0x3B9FFF`), of the lock and recall
   (`0x3BA000`-`0x3C1FFF`), of the conditional trigs (`0x3C2000`-`0x3D9FFF`) and of the bar chain
   (`0x3DA000`-`0x3DFFFF`), which a reflash then keeps. Builds of v1.1 and earlier wrote `0x3D9`;
   builds made before the lock and recall wrote `0x3C1`; builds of v1.2 to v1.6 wrote `0x3B9`. [hyp: the firmware does not use `0x3BA000`-`0x3D9FFF`]
4. Verify (`FUN_60004F3E`): re-reads the three modules from flash and compares each byte-sum with
   header +0x34. A mismatch is error 6. The display shows the sums.

Consequence: with the original trailer, an update **never rewrites the boot loader or the
updater**. If a modified application does not start, step [1] at power-on still reaches the
updater, which can flash the original file. [unit: the procedure works; a failed boot was never needed]

## 4. Application memory map

Scatter table at `0x60000000` (copied and zeroed by the startup code):

| Region | Content |
|---|---|
| `0x60000000`-`0x601264EB` | Code and constants, executed from SDRAM |
| `0x601264EC`-`0x6013085F` (load) -> `0x01000300`-`0x0100A673` (run) | "Fast" code copied to internal RAM: RTOS kernel and drivers. All `thunk_EXT_FUN_0100xxxx` calls go there. Address `0x0100xxxx` = image address `xxxx - 0x300 + 0x601264EC`. |
| `0x601309E0` | End of the loaded image (decompressed size `0x1309E0`) |
| `0x01010000`-`0x01015273` | Internal RAM data + bss |
| `0x01020000`-`0x01027FFF` | Internal RAM, zeroed (stacks [hyp]) |
| `0x20000000`-`0x2000624F` | Tightly coupled RAM data + bss |
| `0x601264EC`-`0x60280987` | Main bss (1.4 MB), zeroed after the fast-code copy |
| `0x60280988`-`0x61FFFFFF` | RTOS memory pool (`FUN_60010430`, about 29.5 MB). SDRAM is 32 MB. |

- MPU (`FUN_60010574`): SDRAM is read/write/execute, so patch code and data can live in the image
  or in the pool. Internal RAM `0x01000000`-`0x0101FFFF` is read-only except its data regions.
- `0x0100A674`-`0x0100FFFF` (about 22 KB) is not in the scatter table [hyp: free, but read-only].
- Ghidra: the ELF made by `tr8fw.py` maps only `0x60000000`. To follow `thunk_EXT_*` calls, add a
  memory block at `0x01000300` from image offset `0x1264EC` (length `0xA374`).
- Reference: the decompressed application has SHA-256
  `3685edab8bbeaef8752df9ef08a73a9fd2a2e69ba8210016132f6d141f6b452e`.

### Processor and peripherals

Method: list every constant that the code loads with `ldr rX, [pc, #n]` and that is in
`0x40000000`-`0x5FFFFFFF` or at `0xE0000000` and above. This was done for the boot loader, the
fast code (`0x01000300`-`0x0100A673`, disassembled as `thumbv7m`) and `appB`.

**Core.** ARMv7-M with the standard System Control Space. [code]

- The code uses the NVIC priorities `0xE000E400`, AIRCR `0xE000ED0C`, VTOR `0xE000ED08`, SHPR
  `0xE000ED18`, ICSR `0xE000ED04`, CFSR `0xE000ED28`, DEMCR `0xE000EDFC`, STIR `0xE000EF00` and
  the ITM `0xE0000E80`.
- It uses the bit-band alias (`0x42xxxxxx`), so the core is a Cortex-M3 or M4.
- No FPU: no CPACR access and no VFP instruction. Six M4-only instructions (`smlad`, `smmla`,
  `pkhtb`...) decode in the application, but they are in areas that look like data tables. So
  nothing shows an M4, and the code is consistent with a Cortex-M3. [code]
- **No SysTick access** in the boot loader, the application or `appB`. The only constant in
  that range, `0xE000E01B`, is the base of a byte write at `+0x400`, which is an NVIC priority
  (`0xE000E41B`, `0x60001DFA`). The RTOS tick comes from a vendor timer. [code]
- The application also uses the MPU (`0xE000ED98`, `FUN_60010574`). [code]

**Memory.** Code and internal RAM at `0x01000000`, serial flash mapped at `0x03000000` (section
1), tightly coupled RAM at `0x20000000`, SDRAM (32 MB) at `0x60000000`. [code]

**Vendor peripherals.** A constant counts as a register address only when the next instructions
use it as the base of a load or a store. Many constants in `0x40000000`-`0x401FFFFF` are the
high words of `double` values (`0x40100000` = 4.0, `0x40140000` = 5.0, `0x40160000` = 5.5). The same
numbers are also real addresses: the fast code writes the DSP memory at `0x4014xxxx`-`0x4017xxxx` (section 10,
"The interface of a tone"). An earlier version of this page said that they were only constants.

| Block | Role | Evidence | Tag |
|---|---|---|---|
| `0x40005000` | **Serial flash controller** (the 4 MB flash) | `FUN_60003D74`-`FUN_60003F8A` write the SPI opcode to +0x18: `0x01` (write status, data `0x3C`), `0x02` (page program), `0x20` (sector erase). +0x1C address, +0x10 length (`0x60000000` + byte count), +0x30 transmit FIFO, +0x08 FIFO level, +0x00 bits 29-30 mode (0 = memory-mapped read, 3 = command). | [code] |
| `0x40029800` | **MIDI UART** | `midi_drv.cpp` (`FUN_60006438`) sets channel 6 to 31250 baud through the ROM table. The receive interrupt (fast code, load address `0x6012F074`) reads the status at `0x40029804` (error bits `0x3800`; bit 11 is reported as error 3, the others as error 2; writing bit 15 clears them), the byte at `0x40029808` and the receive FIFO level at `0x40029818` bits 8-15. The transmit service (load address `0x6012F0CE`) passes `0x40029808` to `FUN_600069A0`, which writes up to 16 queued packets there, then clears bit 9 of `0x40029814` (transmit interrupt enable) when the queue is empty. | [code] |
| `0x40029C00` | Second serial channel, same layout as `0x40029800`: **the link to the second processor** | The boot loader initialises both with the same code (`0x01001AC6`, `0x01001B5C`). It is channel 0 of the controller `0x40028000` (channels 0x400 apart); the `cmni` task configures it and sends the parameter messages on it through the DMA `0x40003000`; `appB` uses it too (section 10, "Knobs to sound-engine calls"). | [code] |
| `0x4002C000` | **ADC** (knobs and faders) | `ad_drv2.c`: `FUN_60001C00` configures it. The interrupt (load address `0x6012B260`) reads 8 results at +0x10-+0x2C for one of 8 multiplexer ports (`ADDRV_CONFIG_NUMOF_MPX`). `FUN_6012B34C` returns the median of 4 samples. | [code] |
| `0x40025000` | **Timer**, channels 0x20 apart | `ad_drv2.c` (`FUN_60001AD4`): period `0x2616` at +0x00, control `0x46` at +0x08. The same values at +0x20/+0x28 (`FUN_60001DC0`). It paces the ADC scan [hyp]. | [code] |
| `0x40007000`, `0x40008000`, `0x40044000` | **USB host** and its DMA | `usbh_dma_drv.cpp` (`FUN_6000075E`, `FUN_600007E6`) writes `0x40008608` and `0x40008C00`. The boot loader sends `appB` to the second processor (`FUN_01002374`) through these three blocks. Which block is the controller, the DMA or the PHY is not known. | [code] |
| `0x40003000` | DMA controller, used as the link to the second processor [hyp] | `FUN_600002C0` waits for a free channel, writes +0x94 (length) and +0x9C (source), then sets bits 30-31 of +0xA0 (start). It sends the parameter messages (section 10, "Knobs to sound-engine calls"). A receive channel (+0x14, +0x1C, +0x20) is set up near `0x600003C4`. `appB` has 3 literals of this address. | [code]: the DMA of the link on `0x40029C00` |
| `0x4002D000` | Memory controller (SDRAM) [hyp] | The boot loader writes +0x00-+0x30 early (`0x010004E0`), before it decompresses to SDRAM. `FUN_6001029A` writes the same offsets. | [hyp] |
| `0x40100000`, `0x40101000` | DSP interface [hyp] | Only fast code uses them, from the `esc2_dsp_drv.cpp` paths (`FUN_6012C9EC` and others). `appB` uses them too. The scatter writes its step tables to `0x40101000` + 4 x word index, in two banks 0x400 apart (section 8, "Scatter") [code]. `0x40101000` is the DSP's memory bank 5, words `A000` and up; +0x400 = `A100` and up (section 10, "The interface of a tone"). `0x40100000`: common control [hyp]. | [code] for `0x40101000` |
| `0x4014C000`, `0x4016C000` | **Parameters of the DSP cores A and B** (bank 6, `C000` and up), 16 bytes each | `0x01006F70` (image `0x6012D15C`) writes +0 (mode and ramp) and +4 (value, `float`) at the block + 16 x parameter; section 10, "The interface of a tone" | [code] |
| `0x40010000` | System control (clocks, reset) [hyp] | About 30 small read-modify-write functions, from `task_sys.cpp`, `task_dsp.cpp` and the drivers. The USB-MIDI send also writes packets to `+0x190`/`+0x194` (section 10, "USB-MIDI send"). | [hyp] |
| `0x40001000`, `0x40002000`, `0x40012000`, `0x40017000`, `0x40023000`, `0x40030000`, `0x40040000` | Not known | Few accesses each. `0x40012000`: `esc2_dsp_drv.cpp` path. `0x40040000`: also used by `appB`. | |

**MIDI transmit queue** [code]. The MIDI context `0x200057E4` (tightly coupled RAM) holds at +4
a ring of 4-byte USB-MIDI packets (byte 0 = code index number, bytes 1-3 = the MIDI message):
`{vtable, start, end, read, write}`, vtable `{lock, unlock}`. `FUN_6000758A` adds a packet,
`FUN_600075C8` takes one. `FUN_60006964` sends a packet's bytes; the byte count comes from a
table indexed by the code index number (`FUN_60006944`), and `FUN_600068F6` leaves out a status
byte equal to the last one sent (running status, kept at context +0x160). Checked in emulation:
two Note On on the same channel go out as `90 24 7F 26 40` (`tests/emu_periph.py`).

**ROM function table** [code]. The firmware calls on-chip ROM routines through a table of
function pointers at `0x02003000`. The ROM is not in the update file. Entries used: the boot
loader calls +0x0C, +0x14, +0x18, +0x58; the application calls +0x08, +0x0C, +0x58, +0x70,
+0x7C, +0xC8, +0xCC, +0xE0, +0xF0, +0x134, +0x27C, +0x280, +0x284. The flash driver uses +0xCC
before each command (write enable [hyp]), +0xF0 until it returns 0 (controller busy [hyp]) and
+0xC8 until bit 0 is clear (read the chip status [hyp]). `midi_drv.cpp` configures the UART with
+0x280(6), +0x27C(6, 0x40) and +0x284(6, 31250, 0).

**Serial flash registers** [code], from `FUN_60003D74`-`FUN_60003F8A`: +0x00 mode in bits 29-30
(the driver writes `0x80001000` for command mode 0, `0xE0001000` for memory-mapped mode 3);
+0x08 transmit FIFO level in bits 0-4, `0x7F0000` written after each command; +0x10 data length,
`0x60000000` added when there is an address; +0x18 SPI opcode (the write starts the command);
+0x1C address; +0x30 transmit FIFO, one word per write. A program sends the first word before the
opcode and the rest after it. `FUN_60003EA2` (read) switches to mode 3 and reads the window at
`0x03000000`; the erase and program functions switch to mode 0. Each function puts the caller's
mode back. `FUN_60003E54` splits a program into 256-byte commands from the address it gets, so a
write that crosses a page end must start on a page boundary ([DEVELOPING.md](DEVELOPING.md),
"Pitfalls found in review").

The second processor runs a USB **device** driver (`cmni\cmni_usb_dev_drv.cpp` in `appB`). With the
USB host on the main processor, the link between the two ESC2 is probably USB [hyp]. Which chip
drives the USB port at the back of the TR-8 is not known.

**Identity.** The map matches no common microcontroller family that we compared it with (STM32,
NXP LPC17xx/18xx, Microchip SAM3/SAM4, Fujitsu FM3, Toshiba TMPM). For example, an STM32 has its
flash at `0x08000000` and its RCC at `0x40023800`. [hyp]

The board photos answer the question [unit]. The TR-8 has **two Roland ESC2 chips**, both
marked `Roland ESC2 / 5100015275 / JAPAN / 1404 Z68 / E1`. They are on the board
`PWB 5100038970`, with the MIDI jacks, the USB port and the power input. There is no other
processor on this board or on the main board.

| Board | Part | Function |
|---|---|---|
| `PWB 5100038970` | 2 x Roland ESC2 (`5100015275`) | the two processors |
| `PWB 5100038970` | ISSI `IS42S16160D-7TL` (IC5) | SDRAM, 256 Mbit (32 MB) |
| `PWB 5100038970` | ISSI `IS42S16400F-7TL` (IC10) | SDRAM, 64 Mbit (8 MB) |
| main board `5100035503` | ISSI `IS42S16800F-7TL` (IC8) | SDRAM, 128 Mbit (16 MB) |
| main board | AKM `AK5357VT` (IC16) | audio ADC (external input) [hyp] |
| main board | 2 x AKM `AK4385ET` (IC9, IC18) | audio DACs (outputs) [hyp] |
| main board | IC4, SO-8, marking not readable | the 4 MB serial flash [hyp] |

The main board also carries the crossed-out label `SYSTEM-1 MAIN BOARD ASSY`, so Roland made it
for the System-1 too.

The ESC2 contains the ARMv7-M core described above [code]. Only the 32 MB SDRAM agrees with the
application's memory pool (section 4, table), so IC5 is probably the main processor's SDRAM
[hyp]. Which SDRAM each ESC2 uses is not traced on the board.

The second processor (`appB`, section 1) is the same chip [unit: markings]. The code agrees
[code]:

- its startup code is the same ARMv7-M sequence (`msr basepri`);
- it also runs at `0x60000000`;
- it uses the same framework (`task_frame`, `esc2_dsp_drv`, its own USB device driver
  `cmni_usb_dev_drv`);
- it uses the same peripheral blocks (`0x40028000`, `0x4002D000`, `0x40040000`, `0x40100000`).

The names `ESC91.000` (boot loader) and `BSSESC2` (`appB`) agree with the markings. There is
no public datasheet for the ESC2.

Consequence for emulation: the core and the NVIC are standard, but no emulator has models for
these peripherals. Each model must come from its driver in the fast code
([DEVELOPING.md](DEVELOPING.md), section 4, "Limits of the emulation").

**Limits for new sound engines.** Issue #7 (idea from wtkdwc) asks for more drum engines, for
example ports of Mutable Instruments Plaits or Braids, or of the Sonic Potions / Erica LXR. The
facts above limit this. Since 2026-12-26 the DSP is no longer a closed door (second point):

- The sound is made on the DSP side, not by the code that patches change. The driver
  `esc2_dsp_drv` and the task `dsp_firm\task_dsp.cpp` (task 11, section 5) exist [code]; the
  DSP interface is probably `0x40100000`-`0x40101FFF` [hyp]. Where the DSP is (in the ESC2 or
  elsewhere) is not known.
- The DSP's programs are in the firmware and their format is known from other work (section 10, "The
  DSP programs", found by cold-inferno) [code]. cold-inferno reports an engine of their own running on
  their TR-8 [unit, cold-inferno]; no patch here has tried it.
- A second path from ARM code to the sound is known: the
  two wave servers write PCM words to DSP ports, and andrdobr666's WAV files are heard through it
  (section 10, "Sample tones and the wave servers"). It feeds the sample tones only. The servers
  run in an interrupt, one word per voice and per call (section 10, "The audio interrupt"), so ARM
  code could compute the word instead of reading it from a table. Whether there is enough CPU time
  is not known (section 13, question 11). The study is in
  [FEASIBILITY.md](FEASIBILITY.md), section F.
- There is no FPU [code]. Plaits uses `float` and runs on a Cortex-M4F at 168 MHz, so software
  floating point on this core would be too slow [hyp]. Braids uses fixed point and ran on a
  72 MHz Cortex-M3, but the ESC2 clock and the CPU time that the RTOS tasks leave free are not
  known.
- A closed engine (for example the Elektron Machinedrum) cannot be ported.

The practical way to add sounds is to use the sample engine that the TR-8 already has:
andrdobr666's experimental module <https://github.com/andrdobr666/tr8-samples> does this. It is
not part of this repository. How it works in the firmware: section 10, "Sample tones and the wave
servers".

## 5. Application structure

C++, task based (RTOS in the fast code). Source paths in assert strings:
`seq\task_seq.cpp`, `midi\{task_parse,task_asgn,task_midi_rx,midi_drv,midi_tx}.cpp`,
`prm_mgr\*`, `storage\sf_bios.cpp`, `hmi\task_panel*.cpp`, `hmi\manager\*`,
`hmi\parameter\hmi_prm_{patch,patch2,setup,system,ptn,ptn2,efx,testmode}.cpp`,
`control\task_ctrl*.cpp`, `dsp_firm\*`, `driver\{ad_drv2,led_drv,led_drv_mgr,esc2_dsp_drv}.*`,
`writer\force_updater.cpp`, `task_frame\*`.
Debug text: `FUN_60049F84(fmt, ...)` is a printf (15 direct callers, for example the sound
engine's "change_dramio_rw_adrs ... error" messages) that calls `FUN_6004AC2C(fmt, sink,
va_list)` at `0x60049F8E` with the sink in the literal at `0x60049F98` [code]. Where the text goes
goes to the Cortex-M ITM [code]: `FUN_6004AC2C` sends each character through the fast-code routine
`0x01004AF8` (image `0x6012ACE4`), which writes it to ITM stimulus port 0 (`0xE0000000`) when ITM
(`0xE0000E80` bit 0) and port 0 (`0xE0000E00` bit 0) are on, and drops it if not. So on a unit
without a debug probe the text is lost; the monitor's `txt` trace (MIDIMON.md) logs each call.
[unit, 2026-12-05]: four lines at each boot and none after. They come from
`cmni\usbh_dma_drv.cpp` (USB host DMA driver): `FUN_6000087A` sets up two DMA channels
(`FUN_6000075E`, `FUN_600007E6`, argument 1); each writes a command (`0x00088E80`, then
`0x80008D80`) and waits while the byte at `0x40008608` is not 0, printing the value at each turn
(`a%08x`, `b%08x`, `c%08x`, `d%08x`) and asserting after 100 turns. One line each, so each wait
took one turn. This is the main processor's USB host, the probable link to the second processor
(section 13, question 4) [hyp].

Tasks that matter for patches:

| Task | Role | Runs |
|---|---|---|
| `task_ctrl` | ADC scan of the controls, change events | on ADC completion |
| `task_panel` | Panel FIFO, HMI dispatcher, screens, parameter changes, display | on events |
| sequencer | Clock tick handler `FUN_6000989C`, per-step functions | per clock tick |

**Task table and priorities** [code]. The RTOS is uITRON-like: `task_frame\task_mgr.cpp`
(`FUN_600126B2`) creates the tasks from a table of 9 `T_CTSK`-shaped entries of 0x24 bytes at
`0x600600A4` (`{attribute 2 = start at once, exinf, entry, priority, stack size, stack, index, ...}`)
through the kernel call `0x0100123C`, after `FUN_6001266A` has created the initial task from
`0x600601E8`. As in uITRON, **a lower number is a higher priority**. Each task is named by the
source file whose code surrounds its entry (the entries are only reached through the table):

| Priority | Entry | Task (source file around the entry) | Stack |
|---|---|---|---|
| 6 | `0x60008318` | MIDI receive (`midi\task_midi_rx.cpp`) | 1 KB |
| 8 | `0x60008440` | MIDI parse (`midi\task_parse.cpp`) | 1 KB |
| 9 | `0x60000578` | initial task (`cmni\task_cmni_evt.cpp` area) | 1 KB |
| 10 | `0x60008F5C` | **sequencer** (`seq\task_seq.cpp`) | 1 KB |
| 11 | `0x6001F14C` | DSP (`dsp_firm\task_dsp.cpp`) | 2 KB |
| 12 | `0x600082A4` | MIDI assign (`midi\task_asgn.cpp`) | 1 KB |
| 13 | `0x6000ED8C` | parameters (`prm\task_prm.cpp`) | 1 KB |
| 14 | `0x6000151C` | controls (`control\task_ctrl.cpp`) | 1 KB |
| 15 | `0x60012928` | **panel** (`hmi\task_panel.cpp`) | 2 KB |
| 20 | `0x60011F68` | system (`sys\task_sys.cpp`) | 6 KB |

So **the sequencer task can preempt the panel task** at any point of a payload function that
runs in the panel task, and not the other way round (the panel runs only while the sequencer
waits). The sequencer's entry jumps into the `task_frame` event loop (`0x6001256E`); its event
handler `FUN_60008F6C` calls the clock tick `FUN_6000989C` at `0x600090D0`. [code]

**The clock tick also runs in the panel task.** The button handler `FUN_6001961E` (panel task)
calls `FUN_600099B6`, which calls `FUN_6000989C`, at `0x60019830` (START/STOP `0x1B` while
playing, with TAP (`0x2E`) held; section 9). `FUN_600099B6` is a restart on the fly: stop
(`FUN_6000969A`), MIDI Stop, start (`FUN_6000964E`), MIDI Start, then one tick. `FUN_6000D590` and
`FUN_6000D57C` around the start only post MIDI `0xFC`/`0xFA`: nothing in it stops the sequencer
task (priority 10) from preempting the panel (15). Everything the tick calls, the restart
`FUN_600095F0` included, can therefore run in either task. [code]

Rule for patches: change parameters from the panel task, or post an event (section 8) so the
panel task does it. The motion patch posts from the sequencer task. [unit]

The panel task starts in a **boot mode** chosen by the buttons held at power-on
(`control\task_ctrl_bootmode.cpp`, 13 modes). It is stored at `0x6007E574` (setter `0x60014026`)
and is 0 in normal use [hyp]. `FUN_600143D4` blocks knobs when it is above 3.

## 6. Parameters and storage

Parameter descriptors: 0x1C-byte records at `0x6005EF4E` (148 entries):
`[0] = 0, [1] = kind, [2:4] = id, [4:] = ASCII name`.

| Ids | Kind | Names |
|---|---|---|
| 0x8C-0xC2 | 3 | Per instrument (BD SD LT MT HT RS HC CH OH CC RC): `_NUM`, `_PAN`, `_ACC`, `_GR`, `_SE` (kit; `_GR`/`_SE` = reverb/delay send, section "Effects") |
| 0xC3-0xFA | 4 | `VARI`, `SCALE`, `LAST_A`, `LAST_B`, then `STEP_<row>1/2` for 26 rows (AC RV EC SC, 11 instruments, 11 `ACC_<inst>`); each is a 16-bit step mask, 1/2 = variation A/B |
| 0xFB-0x105 | 5 | `<inst>_LEV` (11) |
| 0x129-0x14E | 6 | `WEAK_ACC1/2`, `FLAM_<inst>1/2` |

A pattern stores 16-bit step masks only: **no per-step parameter data**.

USB backup: `TR8_PTN` = 16 patterns x 0x50 named parameters, `TR8_KIT` = 16 kits x 0x42 named
parameters, written as text (`name=value`) by `FUN_600110A4` from the descriptor table; unnamed
ids are not in it. The user flash is a 128 KB area (`TR8_USERAREA.BIN`; USB backup/restore at
`0x60011DBE` / `0x60011E2E`).

Parameter areas (`prm_mgr`; area table `0x6005EB0C`, 16 bytes each: first id, count, slots, ?):

| Area | Ids | Content | Bank 0 (RAM) | Bank 1 (factory, ROM) |
|---|---|---|---|---|
| 0 | 0x00-0x29 | | `0x60143C6C`, 2 slots | |
| 1 | 0x2A-0x88 | Setup / system | `0x60143DBC`, 1 slot | |
| 2 | 0x89-0x8B | Efx: effect types (section "Effects") | `0x60143F38`, 17 slots | `0x600556E4` |
| 3 | 0x8C-0xC2 | Kit | `0x60144004`, 17 slots | `0x60055864` |
| 4 | 0xC3-0xFA | Ptn | `0x60144EA0`, 17 slots | `0x600581A4` |
| 5 | 0xFB-0x126 | Levels, 0x106-0x110 output of each instrument ("Pad 16 in INST", section 10), 0x111-0x11B per-instrument values, 0x11C-0x126 unused (range -1) | `0x60145D80`, 17 slots | `0x60059DA4` |
| 6 | 0x127-0x14E | Ptn2: weak accent, flams, 16 unnamed ids | `0x60146930`, 17 slots | `0x6005BEA4` |

Bank table `0x6005D2A4` (bank x 0x40 + area x 8: base, slots). A value is a 32-bit word at
`base + 4 * (count * slot + id - first)`. [unit, 2026-12-05]: CC 91 (reverb level, id `0x82`)
sent over USB MIDI on channel 12 changes only the word at `0x60143F1C` = `0x60143DBC + 4 * (0x82
- 0x2A)` in iram, tcm and the main bss: CC 0, 20, 64, 100, 127 give 0, 40, 128, 200, 255
(`v * 255 / 127`, rounded down). Found with `tools/midimon.py` snapshots (MIDIMON.md); the
`prm` trace shows the same values written by `FUN_6000F920` from `0x6000482E` (CC receive).
[unit, `prm` trace]: the knob scan writes a knob's parameter at each change of its reading, from
`0x60006F4E` (`FUN_6000FA2C`): on the owner's unit the ACCENT knob (id `0x86`), untouched,
moves between 190 and 194, so its parameter is written several times a second. Slot 0 is the current pattern or kit; the handlers read
it with `FUN_6000F80E(ctx, area, 0)` + `FUN_6000F844(ctx, id, &v)`. Setters (`FUN_6000F9E0` init,
`FUN_6000FA2C` -> `FUN_6000F920` write, `FUN_6000FA20` commit; the monitor's `prm` trace logs
each `FUN_6000F920(ctx, id, value)` call; `FUN_6000F694(ctx, id, value)` is its range check)
check the range in the parameter
table `0x6005D3EC` (16 bytes per id: min, max, default, flags; flags byte 2 = change group), mark
the group and notify (`FUN_60010148`), which leads to the save. `prm_storage_sub.cpp`
(`FUN_6000FD28`, `FUN_6000FE80`) copies whole areas between slots and to flash
(`FUN_60010E92`; `storage\sf_bios.cpp` stores RAM ranges in 256-byte journaled pages).
Ptn2 unnamed ids `0x127`, `0x128`, `0x12B`-`0x138` are read by no code and are 0 in all factory
patterns; the poly patch uses `0x12B`-`0x135` (docs/POLY.md "Storage") and the chain patch index 17
(id `0x138`, docs/CHAIN.md "Storage"). `FUN_600113B2` dumps the factory patterns as C text
(`data_fact_ptn.inc`), a developer function.

Low-level access: `FUN_6000F80E(ctx, area, n)` then `FUN_6000F844(ctx, id, &out)` reads a value by
global id. Change handlers (`FUN_6000A15A`..`FUN_6000AFDC`) copy values into the pattern struct at
`0x6012FA64`.

### Slot copy, commit and pattern load

Two different 12-byte contexts exist; mixing them silently copies nothing:

- **Getter context** (reading): `FUN_6000F80E(ctx, area, slot)` fills
  `{+0 pointer to the first value word, +4 area, +5 0x25, +8 first id}`; `FUN_6000F844(ctx, id,
  &out)` then reads `ctx[0] + 4 * (id - ctx[8])`.
- **Storage descriptor** (copying): `FUN_6000F3C2(ctx, area, slot)` fills
  `{u8 area, pad, u32 slot, u8 0xFF, ...}` — an area/slot address, not a value pointer.

`FUN_6000F3EC(ctx, area, src, 0)` copies area slot `src` into the descriptor's destination slot
and notifies when the destination is slot 0. The pattern load `FUN_6001B842` is exactly
`FUN_6000F3C2(ctx, 4, 0)` + `FUN_6000F3EC(ctx, 4, n+1, 0)` (area 4 slot `n+1` -> working copy).

**The notification** (what a patch that writes slot 0 directly has to reproduce): after the copy,
`FUN_6000F3EC` calls `FUN_60050F70` (no arguments; returns the dispatcher object `0x601264C8`)
and then `FUN_60010148(dispatcher, event)`. `FUN_60010148` walks a circular list of observers
(`{vtable, ..., next}`, next at +8) and calls `vtable[0](observer, event)`. The event is two
bytes `{u8 slot, u8 area}`: `0` for the current slot of the area, `1` for another slot (the
copy sites `0x6000F294`, `0x6000F380`, `0x6000F45A` and the setters' `0x6000F31C`, `0x6000F3BA`
pass 0 and 1 respectively). `FUN_60050F70` may also flush an event queue first. This is how the
screens learn that the working copy changed, and it is what makes a bar selected while the
machine is stopped show up immediately. Do not send it from a payload hook: an early chain build
sent `{0, 4}` from the press dispatch and the synchronous observer walk froze the unit. The chain
patch sets the repaint bit `0x04` of `TR8_HMI_PANEL` instead.

`FUN_6000FC78(_, area, slot, _)` is the **commit**: it copies area slot 0 into slot `slot` and
writes the result to flash (disassembly `0x6000FC82`-`0x6000FCC2`: `FUN_6000F3C2`, `FUN_6000F3EC`,
then `FUN_60010E92` store). The firmware calls it on a pattern change, so it is also the safe way
for a patch to persist the pattern being left. Only this one touches flash; the copies above are
RAM only.

**Pattern lock.** The pattern save `FUN_6001B7D8` first reads System id `0x27`
(`FUN_6001B432(db, 0x27, 0)`) and saves nothing (no area 4, no area 6) when it is not 0 [code].
`FUN_6004CC9C` sets it through `FUN_6001BCC2`: with PTN SELECT (button `0x12`) held, a knob turn
writes 1 to the right and 0 to the left (`0 < delta`); its first event only shows the current value
[code]. The knob is TEMPO [unit], and the airainfo.org TR-8 cheatsheet lists it as "Pattern Lock:
hold PTN SELECT, turn TEMPO to `LcK`". The texts are `Lock` and ` OFF` (`0x60015DFC`), and the PTN SELECT screen picks `Lock`
when the value is 1 [code]. On the unit, every step edit was lost on a pattern change with every
build, poly alone included; holding PTN SELECT and turning TEMPO to the left made saving work
again [unit, 2026-11-18, issue #2]. The PTN SELECT screen did not show `Lock` then, so the
condition of that display is not understood [unit]. A lock is kept across power off and
reflashes (System area), so a lost edit is first a reason to check it.

The chain patch redirects the area-4 half of that save (`0x6001B7F4`, inside `FUN_6001B7D8`)
while the current pattern has a side sequence, and keeps the area-6 half stock: area 4 slot *n+1*
keeps the pattern's own steps and the edited bar is appended to a 128-byte-entry log in the
unused flash at `0x3DB000`-`0x3DFFFF` (five blocks of 32 entries, entry *i* at
`0x3DB000 + i * 128`, scratch block at `0x3DA000`, newest entry per pattern/bar wins;
[CHAIN.md](CHAIN.md) "Storage"). A pattern with no side sequence keeps the stock commit.
Roland's update file erases that range (its trailer names blocks `0x30`-`0x3DF`, section 3), so
the bars are lost on a stock update, while the two side lengths survive in the user area. Files
written by `tr8patch.py` and the web flasher end the range below it (now block `0x3B9`), so they keep it. The raw primitives used are `FUN_60003E54(off, len, src)` (program, chunks <=
0x100, 4-byte words), `FUN_60003EA2(off, len, dst)` (read through the mapping at `off + 0x03000000`)
and `FUN_60003EDA(off)` (erase 4 KB); each saves and restores the flash mapping itself.

**They have no lock either.** The firmware's own store writes the flash from one place,
`FUN_60010BB6`, called by the storage poll `FUN_60010F6C` that the system task
(`sys\task_sys.cpp`, priority 20) runs (registered as `FUN_60011F88`). The poll sets the byte at
`0x6027F558` before the write session and clears it at a later poll that finds nothing to write
[code]. The panel task (15) and the sequencer (10) preempt that task, so a payload that programs or
erases from the panel task can interrupt a stock write session, and its `FUN_600108BA` would then
protect the chip under the stock store [code; not seen on a unit]. The poll runs from a cyclic
handler of period 10 (`FUN_60011016`), so the byte clears soon after a write. The conditional
trigs skip their work while it is set ([COND.md](COND.md) "Storage"); the bar chain sleeps until it
clears ([CHAIN.md](CHAIN.md) "Storage").

**Sleeping.** The kernel call `0x0100129C` (wrapper `0x6004B854`) is uITRON `dly_tsk`: one
argument, `E_CTX` outside a task, a timeout queue [code]. The firmware polls with
`dly_tsk(1)` up to 500 times (`FUN_60012352`, `FUN_60012386`).

**The screen tick.** `FUN_60019F2A` calls `FUN_60016D00(screen, 50)` at `0x60019F38` from a
periodic HMI event (`FUN_60013566`), in the panel task [code]: it counts down the display timers
and serves the repaint bits.

**They do not touch block protection, and that is a trap.** While the chip's status register
protects the array, a program or an erase is silently dropped — no error, the data simply does not
change. The stock store (`FUN_60010BB6`) brackets its erase/program loop with
`FUN_600108AA` (`bl` at `0x60010BE0`) and `FUN_600108BA` (`bl` at `0x60010D14`):
`FUN_600108AA` writes status register `0x00` (nothing protected) and switches to indirect mode,
`FUN_600108BA` returns to memory-mapped mode and writes `0x3C` (protected again). One session
covers many operations (the factory flash test at `0x60001EEA` opens it once and runs 16 programs).
`FUN_60003E02` is the status write, `FUN_60003DB0` writes `0x3C`. A patch that programs flash
outside a session — as the first bar-chain build did — saves nothing at all, and an emulated
flash that accepts every write hides the failure.
[CHAIN.md](CHAIN.md) "Storage" has the entry layout.

Area 4 (Ptn) slot word order is the descriptor order: word 0 = `VARI` (id `0xC3`), 1 = `SCALE`
(`0xC4`), 2 = `LAST_A` (`0xC5`), 3 = `LAST_B` (`0xC6`), then the 26 A/B mask pairs. A plain
VARIATION A/B press changes `VARI` through the Ptn database object `0x6007ED24`:
`FUN_600186FA(0x6007ED24, 0, 0 or 1, 0)` (index 0 = `VARI`), so writing slot 0 word 0 has the same
effect as the button.
The same object takes every word of the working copy: Ptn index *n* is word *n* of area 4
slot 0, so index 2 + *v* is the LAST of variation *v* (`FUN_6001B8D6` sets it that way) and
index 4 + 2*i* + *v* is the step mask of row *i* (the row table at `0x6007EC54` holds 4, 6, 8, ...).
The button handler `FUN_600193E0` (CLEAR + instrument) calls `FUN_600186FA` on it several times in a
row from the panel task [code]. The bar chain's expand writes steps and LAST through this setter,
so the pattern is marked changed and saved by the normal path ([CHAIN.md](CHAIN.md), "Expand and
copy A to B"); that use from the button dispatch works on the unit [unit].

HMI parameter databases (names at `0x6007EC0C`): System, Setup, Efx, Patch, Ptn, Patch2, Ptn2,
Testmode, TMP. Each has a getter `get(db, index, default)` that maps a local index to a global id:

| Database | Getter | Notes |
|---|---|---|
| Setup | `FUN_6001B12E` | index n = global `0x2A + n` (`hmi_prm_setup.cpp`). Object `0x60149F38`. |
| System | `FUN_6001B432` | index n = global id n (area 0, `hmi_prm_system.cpp`). Object `0x6007ED20`. |
| Efx | `FUN_6001BD2E` | index 0, 1, 2 = global `0x89`, `0x8A`, `0x8B` (`FUN_6001BD0A`, `hmi_prm_efx.cpp`). Object `0x6007ED28`. Setter `FUN_6001BD66`. |
| Ptn | `FUN_6001B736` | index 0 = `VARI`, 1 = `SCALE`, index -> id `0xC3 + index` (`FUN_6001B606`) |
| Ptn2 | `FUN_6001D3FA` | weak accent, flams |
| Patch / Patch2 | `FUN_6001A99A` / `FUN_6001AD68` | kit |

Setters: `FUN_6001B166` (Setup) and the generic `FUN_600186FA(obj, index, value, sub)`, which
asks the range (vtable +0x1C), clamps, reads the current value (+0x08) and writes only on change
(+0x18).

Known Setup indexes: 0 = panel mode (section 9), 6 = master volume, 9-0xC = scatter (section 8,
"Scatter"), 0x19 = held-step mask (section 7, "Step trigger"), 0x13 = tempo fine (-10..+10),
0x14 = shuffle (0..100), 0x15 = playing, toggled by START/STOP [code: the toggle sends MIDI Start `0xFA` or Stop `0xFC`].

### Effects

**Effect types.** Area 2 (Efx) holds three values, global ids `0x89`, `0x8A`, `0x8B` (Efx index 0,
1, 2). The range is -1..7, the default is 0 (parameter table `0x6005D3EC`). Factory bank 1
(`0x600556E4`): slot 0 = (0, 0, 0), slot *n*+1 = (*n* mod 8) for all three values. The pad LED
code (`FUN_60016386`, case 5) reads Efx index 0, 1, 2 when
Setup[7] is 1, 2, 3, and lights the pad of the current type. [code]

- Index 0 (`0x89`) = reverb, 1 (`0x8A`) = delay, 2 (`0x8B`) = side chain (External In) [code].
  Each id has a callback in the parameter-change table (`0x6007F250`, `0x6007F25C`,
  `0x6007F268`: `0x600210C8`, `FUN_600216E2`, `0x60021CD8`). After the type change, each callback
  re-sends the knob values of its effect from a list at `0x600690DC` (count, then ids):
  reverb `0x80`, `0x81`, `0x82` (CC 89, 90, 91); delay `0x83`, `0x84`, `0x85` (CC 17, 18, 16)
  and `0x3C` (tempo); side chain `0x87` (CC 13) and `0x3C`. The CC -> id map is the MIDI receive
  switch `FUN_60004966`. Only delay and side chain read the tempo, as the EFX Type List says
  (no reverb type is synced). The LED code agrees: Setup[7] = 1, 2, 3 (row buttons `0x1E`-`0x20`,
  RV EC SC) selects Efx index 0, 1, 2.
- The meaning of -1 is not known.
- **The delay has 17 types, the pads reach 8** [code]. The callback `FUN_600216E2(mode, type)`
  (table word `0x6007F260`) accepts 0..16 (above 16: 0). Per type it loads a DSP program
  (pointer pairs at `0x6008FBE4` / `0x6008FC28`), runs the setup of the algorithm with a variant
  0/1 (`FUN_60021208`, two 17-entry jump tables) and re-sends the knobs (`FUN_600217BC`, one
  case per type). Types 8 and 10-15 are algorithms that no pad selects; 9 is the other variant of
  the flanger (6), 16 the other variant of 15. Their sound is not known. Table and probe:
  [EFX.md](EFX.md) (issue #8).
- **The reverb is one engine with 15 presets, the pads reach 8** [code]. `0x60021040` reads a record of 8 words
  per type at `0x60068BC0` and sends 7 of them to the DSP object (`0x6002C1AC`...`0x6002C794`).
  "High Pass" (record 7) differs from "Room" (record 1) in words 2 and 4; what each word sets is
  in section 10, "Reverb types". Records 8-14 are valid presets that no stock pad selects; the GATE
  handler `0x600211A8` also has 15 cases, and the callback `0x600210C8` does not clamp the type
  [code]. The `efx` patch gives them on pads 9-15 ([EFX.md](EFX.md)); they work on the unit [unit, 2026-12-13].
- Each value is the type 0..7, shown on pads 1..8 [hyp: consistent with the 8 types of each effect].

**Effects per kit.** System id `0x16` (range 0..1, default 0) selects where the types are kept
[code]:

- 0: area 2 slot 0 is global. A kit change does not touch it.
- 1: the types follow the kit. Every kit select commits area 2 slot 0 to slot *old*+1 when the
  kit is saved (`FUN_6001BDD0` -> `FUN_6000FC78`), and loads slot *new*+1 into slot 0
  (`FUN_6001BE22`). This happens in the KIT screen (`0x6004CABC`-`0x6004CB2A`) and in the MIDI
  Program Change `FUN_60005148` (section "Kits").
  `FUN_6001A068` (purpose not traced; it returns early when System id 7 is 0) also commits
  area 2 to slots 1, 2, 3, ... when System id `0x16` is 1.

An earlier version of this section called `FUN_60005148` a pattern select and the option
"effects per pattern". The code says kit: its caller is the MIDI receive switch (`0x600050D4`,
next to `FUN_60004966`), and it commits and loads area 3 (Kit), not area 4 [code].

Roland documents this option as the KIT button of the setup mode (hold PTN SELECT at power on,
light KIT, press START/STOP to save; Roland Australia, "The Ultimate Guide to the AIRA TR-8",
tip 10). That the KIT button writes System id `0x16` is [hyp].

**Sends per instrument.** Kit ids `<inst>_GR` (`0xAD`-`0xB7`) and `<inst>_SE` (`0xB8`-`0xC2`) have
the range 0..1, default 1 [code]. They are the reverb and delay send of each instrument [unit,
2026-12-06: written with the `fxcc` patch (beta), `_GR` = 0 removes the reverb of RS and BD,
`_SE` = 0 removes the delay of RS, in the USB capture; the manual: KIT + hold the STEP button of
REVERB or DELAY, then the 11 instrument buttons]. They are kit data, so they change with the kit,
not with the pattern. The `fxcc` patch sets them by MIDI CC through the stock parameter write
(docs/FXCC.md).

Each send has its own set function in the sound-driver table (`0x6007ED88`, section 10, "Knobs to
sound-engine calls") [code]: `_GR` `0xAD`-`0xB7` -> `0x600232BE`, `0x600232C8`, ... (stride 10)
-> `0x6001FE98`, `0x6001FEAE`, ... (stride `0x16`), which send engine parameter `0x17`-`0x21`
through the thunk `0x6004BB92` (`0x01006FC3`); `_SE` `0xB8`-`0xC2` -> `0x60023336`, ... ->
`0x6001FFA4`, ... (stride `0x20`), parameter `0x22`-`0x2C` through `0x6004BB88` (`0x01006F71`).
The value is the float 1.0 for 1 and 0.0 for anything else. The functions are on the main
processor only (`appA`), where the effects run. So a patch can switch one instrument's send in the
engine without a kit write (nothing for the store): the engine follows [unit, FX focus build 50,
2026-12-21].

**CC numbers the stock firmware ignores** [code]. The CC receive `FUN_60004966` (called once per
Control Change at `0x600050CA`, after the channel check) sends CC 0-8, 64-67, 72-79 and
92-119 to its default case, which returns (the jump tables were not decoded for the other
numbers below 58). A parameter write `FUN_6000F920` posts an 8-byte message (`FUN_6000066E`)
and, when the value of slot 0 changes, notifies `FUN_60010166(dispatcher, id)`.

**Effects in the USB capture** [unit, 2026-12-06, MIDI notes on USB port 1, sequencer stopped,
capture with PipeWire's stereo node of the TR-8]:

- The stereo capture (USB channels 1-2, the mix) has the reverb and the delay.
- A note played by MIDI gets no delay and no reverb, whatever the levels and sends. Hold note 16
  (delay row on every step, section 10, "Notes") and the delay is there; hold note 14 (reverb
  row) and the reverb can be there (with the conditions under GATE below). So the effects follow the effect step rows also for MIDI notes,
  and with the sequencer stopped the rows are empty [hyp: the rows of the current pattern].
- Notes 0-34 held one at a time, RS played: only note 16 changes the sound (reverb not ready
  in that run, see the gate below). Notes 12, 17, 19, 21, 23, 24 make no difference to one RS
  hit at velocity 127.
- Reverb knobs to the engine [code]: the parameter-change table entries before the effect types
  (`0x6007F1E4` + 12 per id) give id `0x80` (TIME, CC 89) -> `0x60021142` (value x 100 / 255 to
  `FUN_6002C0C2`), id `0x81` (GATE, CC 90) -> `0x600211A8`, id `0x82` (LEVEL, CC 91) ->
  `0x60021122`. The GATE callback switches on a byte at `0x600215A8` (15 cases, the reverb type
  [hyp]): most cases call `FUN_6002C75A(obj, ?, gate)`, which takes a float from the table at
  `0x6002C884` indexed by 255 - gate, scales it, and sends it as engine parameter `0x56`; 255 - gate
  = 0 sends 0. Case 2 sends `0x56` = 0 and gives the GATE (x 100 / 255) to `FUN_6002C7CA` instead;
  case 4 sends `0x56` and `FUN_6002C7CA` = 80. The LEVEL callback sends parameter `0x51` from a
  table at `0x6002C87C` (and calls `FUN_600232B4` with 255, or 0 when the level is 0). A reverb type
  change re-sends TIME, GATE, LEVEL, so `0x56` then `0x51`.
- GATE on the unit [unit, `eng` trace and capture]: CC 90 = 100 sends `0x56` = 1.58557e-05,
  127 sends 0. While the sequencer plays (MIDI Start and clock, note 14 held or not), the reverb is
  there at any GATE: after Stop its tail falls 18 dB in 1.5 s at GATE 127 and is gone in 0.4 s at
  GATE 64, so `0x56` is a gate (release) time. With the sequencer stopped, a MIDI note (note 14
  held) got the reverb only with GATE >= 120, and only in some states: CC 90 = 127 after
  another GATE value gave none until a reverb type change, and after the sequencer had run, a
  type change no longer brought it back. The state that decides it is not known [hyp: a gate
  envelope that `0x56` = 0 freezes, opened by the DSP program reload of a type change]. For
  measurements, play the effects with the sequencer running.
- After a power cycle [unit, 2026-12-06]: the capture at rest is digital zero on both channels
  (nothing from EXT IN), and one RS hit is the same every time. Knobs read at boot (area 1):
  reverb TIME 41, GATE 41, LEVEL 175. No reverb on a MIDI note (note 14 held) at boot, nor after
  CC 90 = 127; after a reverb type change (7 -> 6) the reverb is there (-31 dB at 0.15-0.45 s,
  -57 dB at 0.8-1.1 s, the same on each hit). One bar of the sequencer (Start, 96 clocks, Stop)
  removes it again. A diff of iram, tcm and the main bss between the two states (two snapshots of
  each as noise) shows only stacks and counters: the state is not in that RAM [hyp: in the sound
  processor].
- During play [unit, 2026-12-06]: with the pattern's instruments at level 0 by CC (the pattern
  stays silent) and SD (not in the pattern) played by MIDI 0.5 s after Start, the SD has the reverb
  (gone with reverb LEVEL 0), and its tail is the same at GATE 0, 32, 64, 100 and 127, with note 14
  or note 21 held, or none. So while the sequencer runs, neither the GATE nor the reverb row
  changes the reverb of a MIDI note. With the hidden delay type 12 stored and the delay LEVEL at
  187, the direct SD peak is 0.34 instead of 0.99 (delay LEVEL 0): that type acts on the dry
  sound.
- **Reverb types measured** [unit, 2026-12-06, 74 takes]: sequencer running at 120 BPM, the
  pattern's instruments at level 0 (checked: digital silence before each hit), one SD hit by
  MIDI, reverb LEVEL 127, GATE 127, delay LEVEL 0; the reverb is flushed (TIME 0 for 3 s) before
  each take. Decay = last time above -20 / -40 dB of the peak; the take is 3.5 s long.

  | Type | TIME 0 | TIME 64 | TIME 127 | Tail |
  |---|---|---|---|---|
  | 0 | as dry (-40 dB at 0.3 s) | -20 dB at 1.5 s, -40 dB at 3.1 s | holds past 3.5 s | dark (-26 dB at 1-2 kHz), wide (L/R corr. 0.1) |
  | 1 | the same as type 0, to 0.1 dB | (take lost) | the same as type 0 | |
  | 2 | as dry, L/R corr. -0.04 | -20 dB at 1.4 s | holds | as type 0 |
  | 3 | as dry | -20 dB at 0.6 s, -40 dB at 1.1 s | flat, holds (freeze) | as type 0 |
  | 4 | the same as type 3 | the same as type 3 | the same as type 3 | |
  | 5 | -20 dB at 0.24 s, bright to 1 kHz | -20 dB at 0.6 s, -60 dB at 1.8 s | -60 dB at 3.4 s (the only finite one) | darker above 2 kHz |
  | 6 | as dry | -20 dB at 1.7 s | holds | the loudest (+3 dB), narrower (corr. 0.36) |
  | 7 | as dry | quiet tail (-24 to -36 dB) | quiet, holds | the brightest (-9 dB at 0.5-1 kHz) |

  So TIME 0 is no reverb and TIME 127 a (near) endless reverb that keeps what it holds (a tail at
  TIME 127 is still there seconds later; turning TIME down clears it). Types 0 and 1, and 3 and 4,
  are the same at GATE 127; the GATE is what tells them apart [hyp: for 3 and 4 the EFX Type List
  says GATE = cutoff / sweep]. The type names are in section 6, "The 8 types of each effect" (type
  = pad - 1).
- The capture: of the USB audio sources, only `alsa_input.usb-Roland_TR-8-01.analog-stereo`
  (ALSA card 4, USB `0582:017c`, `front:4`) gets the notes sent to the TR-8 [unit]. With a second
  capture stream open at the same time (another USB card), the TR-8 stream gave only zeros.
- At Start the firmware sends three pattern rows to the engine before the steps:
  `0x60061774` and `0x6006175C` (3.99994 = `0xFFFF` x 2^-14 for the pattern used) and `0x600617D4`
  (0), from `0x6000E178`-`0x6000E19C`; then per step `0x60061714` (step) and `0x6006172C` (0, 1),
  and at Stop `0x60061744` = 0 and `0x60061714` = 15 [unit, `dsp` trace]. The descriptors at
  `0x60061714` + `0x18` x n hold {1 or 3, 0, global index `0x15` + n, n, 1, pointer}; the pointer is
  to 16 bytes {`0x000C0200`, 0, two small numbers}, maybe addresses in the sound program [hyp].
- Delay types 0-5, TIME 64, FEEDBACK 64, RS: echo every 370 ms (type 0), taps at 180/365/550 ms
  left/right/left (1), 375 ms (2), 190 ms alternating left/right (3), 325 ms (4), 325/490 ms
  alternating (5). This agrees with the type names (One Head Tape, Three Head Tape, Digital
  Single/Pan, Reverse Single/Pan). Types 6 and 7 leave no tail and change the direct sound
  (flanger, bit crusher).
- With the card profile off, `arecord -D hw:4,0 -c 14` reads the 14 channels: the mix on 1-2,
  BD on 3. PipeWire's `pro-audio` profile gave 14 silent channels.

**The 8 types of each effect** come from Roland's "TR-8 EFX Type List" (2014/3/11, Ver. 1.02).
The original URL (`roland.co.jp/.../63080412/TR-8_EfxParameter.pdf`) is gone; copies are in
L. Duffar's French guide (June 2018, chapter 4) and at `airainfo.org/files/tr-8_fx.pdf`. That
the pad number is the stored value + 1 is [hyp].

| Pad | Reverb (LEVEL / TIME / GATE) | Delay (LEVEL / TIME / FEEDBACK) | Side chain (LEVEL / DEPTH) |
|---|---|---|---|
| 1 | Non Attack | One Head Tape | Sin Curve: hold 16th, sin 8th |
| 2 | Room | Three Head Tape | Square Curve: hold 12th, sin 16th |
| 3 | 16 Note Pre Delay (16th at 128 BPM) | Digital Single Delay | Saw Squared Curve: hold 16th, saw² 8th |
| 4 | Plate and Filter (Manual): TIME = time + feedback, GATE = cutoff | Digital Pan Delay | Square Gate: hold 32nd, sin 32nd, gate |
| 5 | Plate and Filter (Auto): TIME = time + feedback, GATE = sweep time | Reverse Single Delay | Sin Very Short Curve: hold 128th, sin 64th |
| 6 | Spring | Reverse Pan Delay | Saw Squared Long Curve: hold 8th, saw² "6 note" |
| 7 | Non Attack and Metal | Stereo Flanger: LEVEL = dry/wet, TIME = rate, FEEDBACK = resonance | Square Short Gate: hold 64th, sin 64th, gate |
| 8 | High Pass | Bit Crusher: LEVEL = dry/wet, TIME = sample rate, FEEDBACK = filter cutoff | Up Down Curve: hold 16th, up-down 8th |

Tempo sync, from the same list: no reverb type; delay types 1-7 (TIME is a note value); all side
chain types. The list gives no value ranges and nothing on the scatter (section 8, "Scatter").

**Setup mode** (hold PTN SELECT at power on), from the manual and user guides, not traced in the
code [hyp]: TEMPO sets the MIDI channel (display `C10` by default); TAP + TEMPO to `OFF` stops the
demo; A or B + instrument buttons send an instrument to the ASSIGNABLE OUT A or B; KIT = effects
per kit (above); START/STOP saves.

### Kits

Area 3 (Patch database `0x6007ED14`, ids `0x8C`-`0xC2`, 55 values) is the kit: slot 0 is the kit
in use, slot *n*+1 is kit *n*. Setup[1] is the current kit; System `0xE` is written with it
[code]. A kit select does these steps [code]:

1. If the kit was edited, `FUN_6001AA3C(Patch, old)` copies area 3 slot 0 to slot *old*+1 and
   asks for the flash write (`FUN_6000FC78`), then calls the Patch object's vtable +0xA4. With
   System `0x16` = 1, it also calls `FUN_6001BDD0(Efx, old)` for the effect types.
2. Setup[1] = *new*, System `0xE` = *new* (`FUN_600186FA`).
3. `FUN_6001AA9C(Patch, new)` copies slot *new*+1 to slot 0 (`FUN_6000F3EC`, which notifies the
   observers) and updates the sound (`FUN_6001AE5C`). With System `0x16` = 1, it also calls
   `FUN_6001BE22(Efx, new)`.
4. Repaint bit `0x04` of `0x60149B8C`.

Callers: the KIT screen's pad handler (`0x6004CABC`-`0x6004CB2A`, panel task). It saves only when
its dirty flag (screen object +0x28) is 1 and loads only when *new* differs from *old*. MIDI
Program Change `FUN_60005148` (MIDI task) always saves. [unit, `tools/unitcheck.py`, 2026-12-05]: with kit 4 in use, PC 5 sets
Setup[1] and System `0xE` to 5, area 3 slot 0 becomes equal to slot 6 and slot 5 equal to the
former slot 0; PC 4 brings back kit 4. (The MIDI chart says the TR-8 receives Program Change; it
selects the kit, not the pattern.) The lock and recall does the same steps
from the panel's screen tick ([KITLOCK.md](KITLOCK.md)).

**Pattern select** [code]. `FUN_60018A10(_, n)` is the panel's pattern select. When stopped
(Setup `0x15` = 0), it sets Setup[2] = *n* and System `0xF` = *n*, then loads area 4 at once
(`FUN_6001B842`). When playing, it sets Setup[3] = *n* (pending), which `FUN_6000E4A6` applies at
the end of the pass (clock tick, section 7). The PTN SELECT screen's press handler `FUN_6004CCEC`
calls it for a pad pressed with PTN SELECT held, while stopped (then requests screen `0xE`). A bare
pad (no LAST STEP, CLEAR or PTN SELECT held) instead sets Setup[3] = pad (`0x6004CE08`); if
Setup[3] is already that pad it first writes -1 (`0x6004CDFC`), so a second press chooses it again.
Two pads held at once make a chain from the lowest to the highest (`FUN_60018CE8`). The pad colours
of that screen are in section 11. It handles the pads, CLEAR, the row buttons and
`0x2D`, and declines the other buttons (KIT `0x15` included), which then reach `FUN_6001961E`.

## 7. Sequencer

State struct at `0x6007E100`:

| Offset | Meaning |
|---|---|
| +0x02 | **running** (1 while playing) [unit] |
| +0x03 / +0x04 | started / pre-step flags |
| +0x14 | step callback, called as `cb(step, variation)` (installed at run time, not traced) |
| +0x18 | **step counter**: 0..+0x1C, one count per step, in all four SCALE settings [unit] |
| +0x1C | last step of the pattern (from the pattern struct): 15 for 16 steps [unit] |
| +0x20 | tick inside the step, 0..+0x30 - 1 [unit] |
| +0x24, +0x2C | tick period and timing values (from the tempo, float) |
| +0x28 | `0x32` in all four SCALE settings, with the internal clock and with an external MIDI clock: **not** the scale, not the clock source [unit]. Meaning not known |
| +0x30 | ticks per step, from SCALE: 6, 3, 8, 4 for the 1st..4th setting (1/16, 1/32, 1/8 triplet, 1/16 triplet at 24 ticks per quarter note) [unit] |

Measured on 2026-12-04 with the MIDI monitor ([MIDIMON.md](MIDIMON.md)) on a stock v1.61 + monitor
build: 16-step pattern, 136 BPM, internal clock, about 2700 reads of +0x18..+0x33 while the
owner changed SCALE. Step length 110.3, 55.5, 146.3 and 73.5 ms; the expected values at 24 ticks
per quarter note are 110.3, 55.1, 147.1 and 73.5 ms. Earlier versions of this table said that
+0x18 counts half steps [unit]; that came from the code below and from the motion patch
"working", and it was wrong (MOTION.md, History 7).

**External MIDI clock** [unit, `tools/unitcheck.py`, 2026-12-05]. With the unit stopped, a MIDI Start on USB port 1 or on DIN
sets +0x02 (running); then each MIDI clock is one tick: after *k* clocks the step is
(*k* - 1) / +0x30 and the tick (*k* - 1) mod +0x30, so the first clock after Start is step 0, tick
0. A Stop clears +0x02 and leaves the step where it is. Start and clock sent on USB port 2 are
ignored (the CCs on that port are not, section 10). Checked with SCALE 1 (6 ticks per step), the
clock at 120 BPM, 48 clocks.

- `FUN_6000989C`: clock tick handler. Increments +0x20; at +0x30 it advances +0x18, wraps after
  +0x1C (`FUN_600095F0` resets), then runs the step function. Its callers [code]: the sequencer
  task's message loop (`0x60009084`-`0x600090D6`), which reads one MIDI real-time byte per message
  and calls `FUN_6000989C` for `0xF8` (`bl` at `0x600090D0`), the start `FUN_6000964E` for `0xFA`
  and `0xFB`, the stop `FUN_6000969A` for `0xFC`; and `FUN_600099B6` (TAP + START/STOP restart,
  panel task). So the site `0x600090D0` runs in the sequencer task only (the FX focus tick,
  [FXFOCUS.md](FXFOCUS.md)).
- `FUN_6000981E` and `FUN_600097DA` both call `FUN_6000978E(p, step)` and the step callback.
  The code reads as "`FUN_6000981E` on even counter values, `FUN_600097DA` also on odd values
  when +0x28 is `0x32`" [code]; on the unit +0x28 is `0x32` and every counter value is a step. `FUN_6000981E` first calls `FUN_600097DA` when
  +0x04 is 0, so **the per-step code usually runs twice per step** [unit]. Call sites
  `0x60009862` and `0x60009808` are good per-step hooks.
- `FUN_60009746` builds the triggers of the step, then `FUN_6000DE34(ctx, mask, levels[11],
  accentMask)` fires the 11 voices (`FUN_60027120`..`FUN_60027384`).
- `FUN_60009AF8`: 32-slot x 0x14-byte delay queue for scheduled triggers (flam, shuffle).
- Pattern struct at `0x6012FA64`: +0x10 = current variation (0 = A, other = B) [unit], read at
  `0x6012FA74`; +0x14 / +0x18 = last step values (`FUN_600525F8`).
  Per-row records of 6 bytes `{u16 A, u16 B, u8 mute}`: +0x20 + 4n (AC RV EC SC, no mute byte),
  +0x30 + 6i (instrument i steps), +0x72 + 6i (accents), +0xBA + 6i (flams). Instrument order
  BD SD LT MT HT RS HC CH OH CC RC. Read with `FUN_600528CC` / `FUN_600525D0` / `FUN_6005260A(obj, i)`:
  the mask of the current variation, 0 if muted [code].

### Mute gain mask

The halfword +0x38 of the player context `0x6012FB60` (`DAT_60009918`, the same object as
`DAT_6000C1F8`) holds one bit per muted instrument, **bit i = panel order** BD SD LT MT HT RS HC
CH OH CC RC (as the step pads in INST PLAY): the mute change handlers (`FUN_6000C15A` and the
other cases of the group switch) set it through one setter per instrument (`FUN_6004C696` BD =
bit 0, `FUN_6004C738` RS = bit 5, `FUN_6004C6CC` HC = bit 6, `FUN_6004C6A8` CC = bit 9,
`FUN_6004C726` RC = bit 10, ...) [code]. `FUN_6000E71C` queues a pad or MIDI-note trigger only
when the instrument's bit is clear [code].
`FUN_6000DF2A(ctx, mask)` sends the gain 0.0 (bit set) or 1.0 for each instrument to the sound
engine (`FUN_600273BA`... and the last call inline, the parameters `0x3B + i` of the 500 Hz calls
in section 10) [code]. It is reached only by two tail calls `b.w` at `0x6004C658` and
`0x6004C684`, at the end of the two helpers that `FUN_60009746` branches to (`0x60009778`,
`0x6000978A`); `FUN_60009746` is reached from `FUN_600090F6`, whose only reference is the
pointer at `0x600094EC` in the sequencer code (`seq\task_seq.cpp` area): sequencer task [hyp:
the pointer is an event handler of that task]. It runs at rest too: the 500 Hz calls [unit,
section 10]. The solo add-on ([SOLO.md](SOLO.md)) adds bits to this mask.

### Pattern restart and variation

`FUN_600095F0` restarts the pattern: it resets the counters, loads the panel parameters into the
pattern struct `0x6012FA64`, applies the variation, reads the last step and runs the player. It is
called at sequencer start (`0x600091A2`, `0x600098E4`) and at **every pattern wrap**
(`0x600098CA`, from `FUN_6000989C` when the counter passes +0x1C).

Inside it, `FUN_6000E404` applies the variation: struct +0x0C is the panel setting `VARI`
(0 = A, 1 = B, 2 = A+B, written by buttons `0x17`/`0x18`), and if it is 2 the effective
variation (+0x10, read as `0x6012FA74`) is toggled, else `VARI` is stored. Then `FUN_6000E152`
writes the step, accent and flam masks of that variation into the player object. The last step is
read **after** this (`FUN_600525F8`), so the variation must be set before `FUN_600095F0` returns.

The struct is filled from area 4 **slot 0** (the working copy) just before that, by
`FUN_6000E0FE` (called at `0x6000960E`): `+0x0C` = id `0xC3` (`VARI`), `+0x14` = `0xC5`
(`LAST_A`), `+0x18` = `0xC6` (`LAST_B`), `+0x1C` = `0xC4` (`SCALE`, passed through
`FUN_6000E0E0`, which maps 0->8, 1->4, 2->6, **3->3**), then the 26 mask pairs. So a restart
always reloads the working copy; a patch that wants other content must write the struct after
`FUN_6000E0FE` and before the last-step read (this is what the chain patch does at `0x60009614`,
filling it from the bar and side of this pass and leaving `FUN_6000E404` as the stock fallback for
a side that has no sequence).

`FUN_6000E4A6` (pass end, called from `0x60009964`) is gated by `FUN_6000E472` and only loads a
*pending* pattern change, so it does not clobber content written by such a hook during playback.

Button handler `FUN_6001961E` dispatches button id 0x00-0x0F to `0x600199F4`, which first tests
LAST STEP (`0x1A`) and then sets the pattern length (`FUN_6001B8D6` at `0x60019A10`). The pad id
is still in `r6` there, so a hook on the `bl FUN_60013168` at `0x600199F6` can read it. Button
`0x17`/`0x18` with TR-REC held is already used by the firmware (`0x6001974C`, `0x60019798`, calls
`FUN_6001B736` and rewrites +0x10), so it is not free for patches.

### Step trigger

**Pattern rows and player masks** [code: emulation of `FUN_6000E152`, `tests/emu_cond.py`]. The
step rows of a pattern (and the records of the pattern struct) are not in the same order as the
player masks: row 5 (`STEP_RS`) is written to the mask of player instrument 6 and row 6
(`STEP_HC`) to that of instrument 5. The other nine rows match. `Setup[7] - 4` is the row whose
steps TR-REC edits. `FUN_60018D7A()` returns the variation (0 = A, 1 = B) that it shows and edits.

The masks that play are copies in the **player object `P = 0x6014A164`** (`uint32_t` words),
written by `FUN_6000E152` and the change handlers (setters `FUN_60026AAE`... ) [code]:

| Word | Meaning |
|---|---|
| P[1] | run: set by `FUN_60026894(P, 0, run)` (start `0x6000966E`, stop `0x600096AE`) |
| P[3] | last step index (`FUN_600268F4`) |
| P[0x20] | global accent mask [unit: MIDI notes 12 and 19 set it, section 10, "Notes"]; P[0x4D] weak accent |
| P[0x21 + i] | step mask of instrument i |
| P[0x42 + i] | accent mask of instrument i. The panel's weak note (TR-REC, instrument held + pad, purple step) is in this mask or in the flam mask: a weak note follows the poly head, which swaps both [unit, POLY.md]; which one is open |
| P[0x66] | **play position** (step 0..last). Stop sets it to last, so the next advance plays 0 |
| P[0x67 + i] | flam mask of instrument i |
| byte +0x1D8, s16 +0x1DA, bytes +0x1DC | held-step order: length, index (-1 = off), step list (see below) |

`FUN_600262F2(P, step, flam)` plays one step. With step -1 it advances P[0x66] (if P[1]: +1, 0
after P[3]), then applies the held-step order. Before the hits it sends the step that plays to
the engine (`bl 0x6004BCBE` at `0x60026374`, the step in r7, descriptor `0x60061714`) [code]; FX
focus sets the effect sends there ([FXFOCUS.md](FXFOCUS.md)). `FUN_60026894(P, 0, run)` sends the
run flag the same way (`bl 0x6004BCBE` at `0x600268C4`, run in r5, descriptor `0x60061744`); its
callers are the start and the stop, from the sequencer, panel and MIDI tasks [code]. It then tests the single bit `1 << step` in every
mask and sends the hits to the sound engine. flam != 0 (explicit step, from the delay queue at
`0x60009A50`) also needs the flam mask. Returns bit i = instrument i fired. **[unit]**: hooking
the calls below and swapping mask bits changes what plays (POLY.md hardware test 1).
**Held-step order.** The bytes P+0x1C8..+0x1D7 (one per step) and the list at +0x1D8..+0x1EB come
from Setup index 0x19 (global `0x43`, a 16-bit step mask): its change callback (`0x60023758`, table
entry at `0x6007EF98`) calls `FUN_6002765C(P, mask)`, which keeps the held steps in ascending order
(`FUN_600275B4` inserts or removes one step; mask 0 sets the index to -1). Only the pad press and
release handlers `FUN_6004F570` / `FUN_6004F4EC` of one screen (vtable `0x6007C778`, factory
`FUN_600157A8`) write that mask; a mode button (0x11-0x16) or LAST STEP (0x1A) clears it [code].
That screen is **screen 17**: entry 17 of the screen table at `0x6006022C` (16-byte entries, word 0
= pointer to the factory pointer) points to `FUN_600157A8`, and `FUN_6001961E` requests screen
`0x11` (`FUN_60013972`) when button 0x13 is pressed with TR-REC (0x11) held, which also sets
Setup[0] = 8 [code]. Button 0x13 is INST PLAY [code: section 9, "Panel mode"]. So
**TR-REC + INST PLAY** opens a step-loop mode: while the pattern plays, holding pads makes the
sequencer loop over the held steps, in step order [unit: TR-REC + INST PLAY, hold pads 1 and 5,
only steps 1 and 5 play; the latch rule below is code only]. Rules in
`FUN_6004F570` (press) and `FUN_6004F4EC` (release):
- one pad held alone: the mask is that step only;
- a pad pressed while other pads are held adds its step;
- a released pad removes its step, unless a row button (0x1D-0x2A: AC RV EC SC and the
  instruments, `FUN_6004F6B4`) was held at the press: then the steps stay (latch);
- a mode button (0x11-0x16) or LAST STEP sets the mask to 0 (index -1: normal play).
The scatter callbacks (section 8, "Scatter") do not write it,
so +0x1DA is not a scatter field (`TR8_PL_HELD_IDX` in `tr8_v161.h`; an earlier name was
`TR8_PL_SCATTER`). The poly patch only needs "-1 = the firmware does not pick the step from the
list" ([POLY.md](POLY.md)).
Callers with -1: `0x60009800`, `0x6000985A`, `0x60009884` (at counter 0, after setting P[3] to
0, which forces step 0), `0x60026910`. This is the hook used by [POLY.md](POLY.md).

## 8. Controls (knobs and faders)

### Control ids

49 controls. The id is what every layer above the ADC uses. Names come from the factory test
table at `0x6007E874` (16-byte records `{id, name, LED group, 0}`, short names at `0x6007D6A0`)
and the fader table at `0x6007E7EC` (12-byte records `{id, name, 0}`). Type: 0 = knob,
1 = fader, 2 = knob with a centre detent (bipolar). CC = the internal MIDI CC the global table
sends (section 10).

| Id | Name | Control | Type | CC |
|---|---|---|---|---|
| 0 | VOLM | Master volume | 0 | Setup[6] |
| 1 | ACLV | Accent level | 0 | 71 |
| 2 | GRGT | Reverb gate | 0 | 90 |
| 3 | GRLV | Reverb level | 0 | 91 |
| 4 | GRTM | Reverb time | 0 | 89 |
| 5 | SETM | Delay time | 0 | 17 |
| 6 | SEFB | Delay feedback | 0 | 18 |
| 7 | SELV | Delay level | 0 | 16 |
| 8 | BDTU | BD tune | 0 | 20 |
| 9 | BDAT | BD attack | 0 | 21 |
| 10 | BDCO | BD compression | 0 | 22 |
| 11 | BDDC | BD decay | 0 | 23 |
| 12 | BD | BD level | 1 | 24 |
| 13 | SDTU | SD tune | 0 | 25 |
| 14 | SDSN | SD snappy | 0 | 26 |
| 15 | SDCO | SD compression | 0 | 27 |
| 16 | SDDC | SD decay | 0 | 28 |
| 17 | SD | SD level | 1 | 29 |
| 18, 19, 20 | LTTU, LTDC, LT | LT tune, decay, level | 0, 0, 1 | 46, 47, 48 |
| 21, 22, 23 | MTTU, MTDC, MT | MT tune, decay, level | 0, 0, 1 | 49, 50, 51 |
| 24, 25, 26 | HTTU, HTDC, HT | HT tune, decay, level | 0, 0, 1 | 52, 53, 54 |
| 27, 28, 29 | RSTU, RSDC, RS | RS tune, decay, level | 0, 0, 1 | 55, 56, 57 |
| 30, 31, 32 | HCTU, HCDC, HC | HC tune, decay, level | 0, 0, 1 | 58, 59, 60 |
| 33, 34, 35 | CHTU, CHDC, CH | CH tune, decay, level | 0, 0, 1 | 61, 62, 63 |
| 36, 37, 38 | OHTU, OHDC, OH | OH tune, decay, level | 0, 0, 1 | 80, 81, 82 |
| 39, 40, 41 | CCTU, CCDC, CC | CC tune, decay, level | 0, 0, 1 | 83, 84, 85 |
| 42, 43, 44 | RCTU, RCDC, RC | RC tune, decay, level | 0, 0, 1 | 86, 87, 88 |
| 45 | SHFL | Shuffle | 2 | Setup[0x14] = v x 100 / 255, then CC 9 |
| 46 | FINE | Tempo fine | 2 | Setup[0x13] = v x 21 / 255 - 10, then tempo |
| 47 | EXLV | External input level | 0 | 12 |
| 48 | EXSC | External input side-chain | 0 | 13 |

The control meanings come from the names and the TR-8 panel; the CC column comes from the code.
All CC numbers in this table agree with the official Roland TR-8 MIDI Implementation Chart
(v1.11, Nov. 18, 2014). The chart also lists CC 68, 69, 70 (SCATTER TYPE, DEPTH, SW) as receive
only; the scatter controls are not in these 49 ids (see "Scatter" below).
BD tune (id 8) is [unit] (used in the motion tests).

### Control path (normal play)

1. **ADC scan.** `driver\ad_drv2.c` scans 8 mux x 8 channels. The completion callbacks
   (`0x6000152C`, `0x60001534`, registered by `FUN_60001556`) set event flags on `task_ctrl`.
2. **Control table.** `task_ctrl` runs `0x60000D2A`, which walks the 49 entries at `0x600544D0`
   (8 bytes: `type, index`) and calls `handler[type](index)` (table `0x60054658`):
   type 0 `0x60000F72` (knob table `0x60054688`: id, ADC channel, change threshold),
   type 1 `0x60001076` (fader table `0x60054718`), type 2 `FUN_60001242`. Values are 0-255.
   Each handler keeps the last value it sent per index (u16, 0xFFFF until the first send [hyp]):
   knobs at `0x60126540 + 0x48`, faders at `0x601269C0 + 0x16`, type 2 at `0x6007DC18 + 4`; the
   raw ADC readings are just before them. The control table entry is byte 0 = type, word 1 =
   index [code]. The lock and recall reads them as the physical positions ([KITLOCK.md](KITLOCK.md)).
3. **Change event.** When a value moves past its threshold, the handler calls the callback
   `0x60000CC0(id, value)` (registered by `FUN_60000D06`). It posts `{u8 0x0B, u8 id, u16 value}`
   with `FUN_60001A2E` to the listener list at `0x6007DC28`. **Calling `0x60000CC0` yourself is
   the same as moving the control.** [unit]
4. **Panel FIFO.** The `task_panel` listener (`FUN_60012D94`, 0x400-byte `pdw_fifo`) queues it.
   The push (`FUN_60001930` / `FUN_600017E4`) is inside a critical section (`0x6004B87C` /
   `0x6004B886`), so other tasks can post. The pop callback `0x60014114` -> `0x6001406C`
   dispatches on the first byte; 0x0B goes to `FUN_60013DE0(id, value)`, which pushes the HMI
   event `{s16 10, s16 id, s16 value}` into the HMI ring (`FUN_60013B94`, 256 x 12 bytes).
5. **HMI dispatcher** `FUN_60013C3E` (switch on the event type). Type 10 (control) goes to
   `0x60013892`:
   - returns if `FUN_6001A27C(DAT_60013950)` reports a modal state (**`bl` at `0x600138A0`**:
     the lock and recall hooks it to drop the moves of a control that is not caught);
   - stores the value in the per-control table `0x60148924 + 0x28 + id * 8`;
   - calls `FUN_60013242(screen, event)` (**`bl` at `0x600138C8`**) so the active screen can
     take the event;
   - if the screen returns 0, tail-calls **`FUN_60013F6A(id, value)`**, the global control table
     (`0x60019B36`, a switch: section 10). [unit: hooking `0x600138C8` sees every control move]
6. **Screen handlers.** Screen manager state at `0x6007E510` (+0x06, +0x2E = screen ids compared
   by `FUN_60013242`). Some screens use the base class handler `FUN_600141DE`, which calls
   `FUN_6001446A(ctx, id, value)` (another control -> HMI parameter map) unless the knob redirect
   byte `0x6007E580` is set. **`FUN_6001446A` is not on the normal path**: the first motion
   prototype hooked it and recorded nothing. [unit]

**Encoder events** [code]. The HMI event handler at `0x60013610` takes `{type, s16 encoder,
s16 delta}`: unless a modal state is set, it offers the event to the active screen
(`FUN_60013242`) and, if the screen declines it, calls `FUN_60013FB0(encoder, delta)`
(`bl` at `0x6001363A`). The conditional-trig patch hooks that call ([COND.md](COND.md)); in
TR-REC the SCATTER dial (encoder 0) reaches it with TAP held [unit].

### Scatter

The scatter state is in the Setup database (object `0x60149F38`) [code]:

| Setup index | Global id | Range | Meaning |
|---|---|---|---|
| 9 | `0x33` | 0..1 | ON |
| 10 | `0x34` | 0..1 | the dial edits the depth (1) or the type (0) [hyp: DEPTH mode] |
| 0xB | `0x35` | 0..9 | type (dial positions 1..10) |
| 0xC | `0x36` | 0..9 | depth |

System id `0x12` keeps a copy of the type: the dial handler writes it after each type change, and
`FUN_6004E31C` copies it back into Setup 0xB (power-on restore [hyp]).

**Inputs** [code]:

- **Dial**: rotary encoder 0. `FUN_60013FB0(0, delta)` adds the delta with `FUN_600185F0`
  (relative set, clamped to the range): to Setup 0xC when Setup 10 is 1, else to Setup 0xB (then
  System `0x12`). With LAST STEP (0x1A) held, the dial writes System `0x24` instead. The same
  function handles encoder 1 [hyp: TEMPO].
- **ON**: button `0x2D` (press, `FUN_6001961E`). With button `0x2C` held while playing, it sets
  the one-cycle flag (+0x18 of the handler object), as in the manual: DEPTH + ON stops the scatter
  at the end of the cycle [hyp: `0x2C` = DEPTH]. When System id `0x25` is 0 and the flag is clear,
  the press toggles Setup 9 (`FUN_6004D6F6` writes "value == 0"); otherwise it sets Setup 9 = 1
  [hyp: System `0x25` selects latch or momentary]. START/STOP that stops the sequencer clears the
  flag and Setup 9 when the flag is set.
- **MIDI** (`FUN_60004966`, receive): CC 68 -> Setup 0xB and System `0x12`, value
  `(v * 18 / 127 + 1) >> 1` (0..9); CC 69 -> Setup 0xC, same scaling; CC 70 -> Setup 9 = `v >= 64`
  [unit, `tools/unitcheck.py`, 2026-12-05]: CC 68 at 0, 127, 64, 20 gives 0, 9, 5, 1 in Setup 0xB, System `0x12` and S +0x2C; CC 69
  the same in Setup 0xC and S +0x30; CC 70 at 127, 0, 64, 63 gives 1, 0, 1, 0 in Setup 9 and
  S word 2.

**Effect.** The parameter-change callback table (12-byte entries `{global id, on change, second
callback}`, around `0x6007EE48`-`0x6007F730`) has, for the scatter ids, entries at `0x6007EF2C`
(`0x33`), `0x6007EF44` (`0x35`), `0x6007EF50` (`0x36`). They call, with the scatter object
**S = `0x6014A130`** [code]:

- `0x33` -> `FUN_6002A16E(S, ?, on, word +4 of the Setup object)`: S[2] = on, then it programs
  the engine (calls into the fast code through `thunk_EXT_FUN_0100746E`) for the current type.
- `0x35` -> `0x6002A1AA`: if value < 10, S[0xB] (+0x2C) = type, then `0x60029BFC`.
- `0x36` -> `0x6002A1B4`: if value < 10, S[0xC] (+0x30) = depth, then `0x60029BFC`.

**Type table**: 10 records of 0x124 bytes at `0x6006B548`, record *t* = dial position *t* + 1.
Word 0 is the algorithm, which selects one of 14 setup functions in `FUN_6002A16E` (0 =
`FUN_60028FD6`, 1 = `FUN_600297B4`, ..., 13 = `FUN_60029830`). Word 0 for the 10 types:
10, 10, 12, 13, 10, 10, 0, 0, 10, 11. Words 2 and 3 are a range that the depth (S[0xC]) scales
(500..5000 for most types, 500..3000 for type 3, 100..5000 for types 6-10) [code: the
interpolation follows the switch; what the range controls is not known]. The rest of each record
is not decoded.

**On the unit** [unit, 2026-12-05, `prm` and `eng` trace while the owner changed the scatter type
and back, the depth and back, then turned the scatter on and off twice with a pattern playing]:

- Type: `0x35` = 1 then 0 (dial position 2, back to 1), each followed by System `0x12` (area 0)
  with the same value, from the panel code `0x6001B18C` / `0x6001B490`. The first change
  reprograms the engine: `0x0100746F` writes `0x60062440` (1.0), `0x60062450`, `0x60062458`
  (0.0), and `0x01006F71` writes parameters `0x57`-`0x5D` (`0x60029C2E`-`0x6002A076`).
- Depth: `0x34` = 1 (DEPTH mode, so the `[hyp]` above holds), `0x36` = 1 then 0, `0x34` = 0. A
  depth change makes no engine call: the depth is used when the scatter runs (`0x60029BFC`).
- ON: `0x33` = 1 sets the engine coefficient `0x60062460` to 1.0 (and, the first time,
  `0x60062468` to 0.025, from `0x6002A196`); `0x33` = 0 sets `0x60062460` to 0.0. Turned on
  while playing, no other engine call than the usual step calls appears: what the scatter does
  to the sound per step is not in these eight routines.
- While a pattern plays, id `0x44` (area 1) is the step, 0..15, written at each step from
  `0x60026362`; at the end of each bar `0x2C` = 255 (`0x6000E6F8`) and `0x2D` = -1
  (`0x6000E704`). START writes `0x40` = 1 and `0x3F` = 1 (`0x6001B18C`, and `0x3F` again from
  `0x60009686`); STOP writes 0 to both.

**How the scatter reaches the sound** [code]. Not through the engine routines: the scatter
writes the DSP's memory directly. After a type or depth change, `0x60029BFC` runs the setup of
the type's algorithm. For algorithm 10 (types 1, 2, 5, 6, 9), `0x60029B5A` switches on the depth
(S +0x30) and calls `FUN_60028F36(S, type, offset, period)`, then sends a rate to the engine
coefficient `0x60062440` (`0x0100746F`):

| Depth | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|---|
| Period (steps) | 16 | 8 | 4 | 2 | 1 | 1 | 1 | 1 | 1 | 1 |
| Rate | 1 | 1 | 1 | 1 | 1 | 1/2 | 1/3 | 1/4 | 1/8 | 1/16 |

`FUN_60028F36` fills 32 slots (16 steps, twice): step *i* takes the per-step data (16 bytes at
type record +0x24) of step `(i mod period) + offset`, and `FUN_60028E72` writes four words for
the slot to `0x40101000 + 4 x (base + slot)`, with base = word +8 of the descriptors
`0x60061AD4`, `0x60061AEC`, `0x60061B04`, `0x60061B1C` (`0x3D`, `0x5D`, `0x7D`, `0x9D`). Word 0 of
S selects the bank: +0 or +0x400 (two banks, so the DSP never reads a half-written table
[hyp]). So the depth is the length of the loop that the scatter repeats: 16 steps down to one
step, then one step cut into 2 to 16 [code; the sound of each type is not checked]. On the unit,
the type change sent rate 1.0 to `0x60062440`: depth 0 [unit, 2026-12-05]. The rate row is
checked on the unit [unit, 2026-12-05, type 1, pattern playing, scatter on, depth 0 to 9 and
back]: `0x60062440` = 1.0 up to depth 4, then 0.5, 0.3333, 0.25, 0.125, 0.0625 at depths 5-9,
from `0x60029C2E`, at each change. The period row is checked by ear (it is written straight
into the DSP memory, which the monitor does not read): in the same test the owner heard the
loop get shorter from depth 0 to 4 (16, 8, 4, 2 steps, then one step) and the step cut faster
and faster from 5 to 9 [unit, 2026-12-05, by ear, type 1].

S is 0x34 bytes below the player object P (`0x6014A164`, section 7); whether both are parts of one
sequencer object is not known.

## 9. Buttons and panel mode

### Button events

The switch driver calls `FUN_60001360(id, 1 = press or 0 = release)`, which posts `{u8 2 or 1, u8 id}` with `FUN_60001A2E` to the panel FIFO
(section 8); the pop routine `0x6001406C` gives it to the functions below [code]. A repeated press or release is dropped (`FUN_600137DE`, `FUN_6001377C`
compare the held bit) [code].

The HMI dispatcher handles button press as type 5 (sets the button bit, see below) and type 6
[hyp: release]. Panel FIFO events 1 and 2 go to `FUN_60013BC2` / `FUN_60013CE0`. The main button
handler is `FUN_6001961E(ctx, id)`:

| Id | Button / action | Confidence |
|---|---|---|
| 0x00-0x0F | Step buttons 1-16. In step mode they call `FUN_6001B8D6` (write through the Ptn database) | code |
| 0x11 | **TR-REC**. Sets Setup[0] = 0 | **unit** |
| 0x12-0x16 | Mode buttons: Setup[0] = 1..5 (section 9, "Panel mode"). 0x13 with TR-REC (0x11) held gives Setup[0] = 8 and the step-loop screen 17 (section 7, "Step trigger") | code |
| 0x17, 0x18 | Write `VARI` = 0/1/2 (variation A, B, A+B): in `FUN_6001961E`, A pressed while B is held (or B while A is held) writes 2. A/B LEDs in A+B (`FUN_600169A4`): in TR-REC (Setup[0] = 0, with Setup[8] = 1) they show the side being edited (lit) and the other one blinking, which only a press changes (B held + A selects A); while playing in another mode they follow the variation that the sequencer passes to the step callback (`FUN_60012C22` stores it at Setup object +8), so the side that plays is lit [code; unit: INST PLAY follows the playing side, TR-REC stays on the edit side] | code |
| 0x19 | Cycles `SCALE` 0..3 | code |
| 0x1B | **START/STOP**: toggles Setup[0x15] (playing) and sends MIDI Start `0xFA` / Stop `0xFC` (`FUN_60006A94`). While playing with TAP (`0x2E`) held, it restarts the pattern from step 1 without stopping (`FUN_600099B6`, from the panel task, section 5) | code; **unit** (TAP + START/STOP restarts, SCATTER ON + START/STOP stops) |
| 0x1A | **LAST STEP** (modifier). A step pad with it held calls `FUN_6001B8D6(obj, pad)` (`0x60019A10`), which sets `LAST_A`/`LAST_B` (Ptn index 2 + variation) | **unit** (POLY.md test 2) |
| 0x1C | **CLEAR** (modifier). With CLEAR held, an instrument button clears its row (`FUN_600193E0`); `FUN_600192BA` (clear a step) also needs it | **unit** |
| 0x1D-0x2B | Row buttons: 0x1D-0x20 = AC RV EC SC; 0x21-0x2B = instruments BD SD LT MT HT **HC RS** CH OH CC RC: RS and HC are swapped compared with the pattern/player order (POLY.md test 2) | **unit** (RS/HC), code (others) |
| 0x2E | **TAP** (modifier of START/STOP, see 0x1B). Its press runs the tap tempo `FUN_6001A340(0x60149F28)`: halfword +0 counts the taps (0 idle, 1 armed by one tap, 3 s window; the second records the interval; the tempo, Setup `0x12`, changes from the third); writing 0 forgets them [code] | **unit** |
| other ids above 0x2B | Not mapped (0x37 is used as a modifier somewhere) | - |

### Button held state

`FUN_60013168(id)` returns 1 while button `id` is held. **[unit]** It reads one bit per id in a
bitmap at `0x6014893C` (`0x60148924 + 0x18`), set by the type-5 event. The firmware uses it for
button combinations; patches can use it the same way (the motion patch: TR-REC and CLEAR).
The bits of ids `0x10` and `0x30`, which have no known button, read 1 all the time on the owner's unit [unit]; why is not known.

### Press and release dispatch: the screen goes first

A press (event type 5) goes to `FUN_600137DE`, which sets the held bit and then calls
`FUN_60013B34(id)` (`bl` at `0x60013842`). That call offers the press to the **active screen**;
the global button handler `FUN_6001961E` runs only if the screen declines it (`0x60013F74`, i.e.
`FUN_60013F6A`). Releases (type 6) go to `FUN_6001377C`, which clears the held bit and calls
`FUN_60013B56(id)` (`bl` at `0x600137D2`) with the same screen-first order (`0x60013F7E`).

Consequences for patches:

- A **bare step pad** press is taken by the screen (step edit, sound audition), so it never
  reaches `FUN_6001961E`. LAST STEP + pad and the variation buttons are declined by the screen
  and do reach it; that is why the stock LAST STEP gesture is implemented there.
- A patch that must see **every** press (the bar chain, `docs/CHAIN.md`) has to replace the
  `bl` at `0x60013842`, before the screen, and swallow the matching release at `0x600137D2` if
  it takes the press.
- The held bitmap is already set when the dispatch is called, so `FUN_60013168` inside such a
  patch sees the pressing button itself as held. [unit: the first chain build's probe]

### INST PLAY and INST REC screens: the MUTE mode

Screens 7 (INST PLAY, Setup[0] = 2) and 8 (INST REC, mode 3) of the screen table `0x6006022C`
(factories `FUN_600148D0`, `FUN_60014968`) have the vtables `0x6007C6CC` and `0x6007BEB0`, with
the TR-REC layout [code]:

| Word | INST PLAY | INST REC | Role |
|---|---|---|---|
| +0x10 | `FUN_6004F44C` | `FUN_6004DB08` | enter: repaint bits, +0x2C = 1 [hyp] |
| +0x14 | `FUN_6004F470` | `FUN_6004DC2C` | leave: clears the roll bits (Setup 0xE-0x10) [hyp] |
| +0x18 | `FUN_6004F21C` | `FUN_6004D94C` | press (screen, id) -> 1 taken / 0 declined |
| +0x1C | `FUN_6004F054` | `FUN_6004D8A0` | release |

Press handler, INST PLAY [code] (INST REC is the same for these ids):
- Step 16 (id 15), LAST STEP not held: toggles Setup[0xD], the **MUTE mode** (global id `0x37`
  [unit]), with `FUN_6004D6F6` (toggle a Setup value). No modifier is checked: TAP or CLEAR held
  changes nothing.
- Pads 1-11 (ids 0-10): with CLEAR held, `FUN_600193E0(row id + 4)` clears the row; else
  `FUN_6004F124(pad, 1)`: in MUTE mode it toggles the instrument's mute (`FUN_6001B238(pad)`, the
  mute Setup index: table `0x6006165C` + 0x2C, 0x20 BD, 0x27 SD, ... 0x3B RS, 0x40 HC, ... = ids
  `0x4A`... `0x7E`), else it plays the pad (hit ids from the table at `0x6006165C`).
- Instrument buttons 0x21-0x2B: in MUTE mode, toggle the mute of `FUN_6001B238(id - 0x21)`, the
  same table as the pads; else declined [code]. The solo add-on uses the same index with the
  gain bits of "Mute gain mask": on the unit the HC button solos HC and the RS button RS [unit,
  build 47, 2026-12-21]. So 0x26 = RS and 0x27 = HC: a press of 0x27, then a pad, changed the
  tone of HC [unit, 2026-12-27]. The poly player's own order has HC before RS (POLY.md test 2).
- Pads 12-15 (ids 11-14): the roll bits (Setup[0xE]).
The release handler ends the pad hit of pads 1-11 [code: disassembly]. The step LEDs of these
modes are painted by `FUN_60016386` cases 2 and 3 (section 11): in MUTE mode pads 1-11 get colour
`0x15` (muted: white) or `0x14` (mauve), and step 16 `0x14` (`0x15` out of the MUTE mode) [code;
colours seen by the owner, 2026-12-21]; the calls to
`FUN_6001774E` are at `0x600165FA` and `0x60016654` (mode 2), `0x600166FC` and `0x60016754` (mode 3).
Palette: `0x14` = `(1, 9, 9)`, `0x15` = `(1, 0, 7)`, `0x12` = `(1, 9, 1)` [code].
The row button LEDs are painted by `FUN_60015EFA` (repaint bit `0x10`, its only call is
`0x60016C70` in `FUN_60016C08`): it sets LEDs `0x0B`-`0x19` off with `FUN_60017722(id, 0, 9)`
(AC RV EC SC = `0x0B`-`0x0E`, instruments `0x0F + i`); in modes 2 and 3 with the MUTE mode on it
lights `0x0F + i` for each instrument i that is not muted (i = the pad index, `FUN_6001B238`);
in mode 4 with a row button held, the kit's sends; else the selected instrument (Setup[7] + 0x0B)
when Setup[8] is set [code]. The INST PLAY and INST REC enter handlers set repaint bit `0x10`
(`0x14 | 0x08`, `0x0C | 0x10`) [code].

### The TR-REC screen: a step pad toggles on press

Screen 5 (TR-REC, entry 5 of the screen table `0x6006022C`, factory `FUN_60014BC8`) has the vtable
`0x6007B700`; its press handler is word +0x18 (`0x6007B718` -> `FUN_6004C2D0`) and its release
handler word +0x1C (`0x6007B71C` -> `FUN_6004C21C`), the same slots as the step-loop screen 17
(vtable `0x6007C778`) [code]. For a step pad (id 0-15), `FUN_6004C2D0` returns 0 (declines) with
LAST STEP held; with the sequencer stopped it toggles the step at once (`FUN_60018EDC(edit, pad,
-1, -1)`: XOR of the pad's bit in the row `Setup[7]` of the edit variation `FUN_60018D7A`), or
sets a weak or flam step when TR-REC or an instrument button is held; while playing it calls
`FUN_6001910C` (the row, with "held" when TR-REC or an instrument is held). It returns 1 (taken).
The release handler ignores step pads: it handles only TR-REC (0x11) and 0x1C, and returns 0
[code: capstone disassembly, the decompiler skipped it]. So a stock step pad acts on the press;
nothing happens at the release.

**A free call in the screen tick.** `FUN_60019F2A` calls `FUN_60008C98()` (no argument, its
result decides the return) at `0x60019F64` on every tick that reaches it [code]. No patch uses
that site (cond uses `0x60019F38`, the pattern memory `0x60019F56`).

### Panel mode

The mode chosen with the mode buttons is **Setup[0]** (object `0x60149F38`, global id `0x2A`),
read with `FUN_6001B12E(0x60149F38, 0, 0)`.

- `FUN_600192BA` (clear a step bit) works only in modes 0 and 3.
- `FUN_60004D8C` (incoming note) writes it into the pattern (`FUN_6001912C`) only in mode 3.
- 0 = TR-REC (step edit) [unit: 0x11 = TR-REC sets 0], 3 = INST REC (real-time record).
- Each mode button also requests a screen (`FUN_60013972`): 0x11 -> screen 5, 0x12 -> 6,
  0x13 -> 7, 0x14 -> 8, 0x15 -> 9, 0x16 -> 10; TR-REC + 0x13 -> screen 17 (mode 8, step loop).
- The step LED code `FUN_60016386` (switch on the mode) paints modes 2 and 3 the same way:
  pads 1-11 = instruments, 12-15 = the roll bits (Setup[0xE]), 16 = MUTE (Setup[0xD]). So
  2 = INST PLAY (button 0x13) [code; unit: TR-REC + INST PLAY opens the step loop]. Mode 5 shows the effect type on pads 1-8 for the RV, EC
  and SC rows (section 6, "Effects"), as the manual says for DRUM SELECT INST: 5 = INST
  (button 0x16) [code; unit, 2026-12-28: the button gives 5]. 1 = PTN SELECT (0x12) [unit, 2026-12-28: the button gives 1] and 4 = KIT (0x15) [hyp: the remaining button;
  0x12 held + pad selects a pattern (`FUN_6004CCEC`) and 0x15 is the case that the lock and recall hooks (`kitlink_kit`);
  mode 1 shows pattern values Setup[2], [3]].
- `FUN_6004D21C`, `FUN_6004D7C0` and `FUN_6004D814` seem to set 6 and 7.

Do not confuse it with the boot mode at `0x6007E574` (section 5).

## 10. Sound parameters (internal MIDI CC)

The global control table `0x60019B36` (reached from `FUN_60013F6A`) maps a control id to a
number and calls `FUN_60015906(obj, n, value)`. That function builds the 4-byte message
`{0x0B, 0xB0, n, value}`, a **MIDI Control Change** (status 0xB0), and gives it to
`FUN_60006E70`, the internal MIDI message queue. The numbers are the TR-8 MIDI implementation
CC numbers (BD tune 20, BD attack 21, ...; table in section 8). So:

- To change a sound parameter, a patch can call `FUN_60015906(0, cc, value)` with the panel's
  0-255 value [code; the value range on this path is the raw knob value].

**MIDI CC received** [unit, `tools/unitcheck.py`, 2026-12-05]. The receive switch `FUN_60004966` maps a CC to a global parameter id
and `FUN_60004804(id, v)` stores `v * max / 127` (max from the parameter table `0x6005D3EC`; 255
for all of these) in area 1 slot 0, the word at `0x60143DBC + 4 * (id - 0x2A)`. On the unit, every
CC below gives the expected value for 0, 127, 64 and 37, and changes no other id of area 1:

| CC | Id | CC | Id | CC | Id | CC | Id |
|---|---|---|---|---|---|---|---|
| 12 EXT level | `0x88` | 25 SD tune | `0x4C` | 52 HT tune | `0x5D` | 71 accent | `0x86` |
| 13 EXT side chain | `0x87` | 26 SD snappy | `0x4D` | 53 HT decay | `0x5E` | 80 OH tune | `0x71` |
| 16 delay level | `0x85` | 27 SD comp. | `0x4F` | 54 HT level | `0x5F` | 81 OH decay | `0x72` |
| 17 delay time | `0x83` | 28 SD decay | `0x4E` | 55 RS tune | `0x62` | 82 OH level | `0x73` |
| 18 delay feedback | `0x84` | 29 SD level | `0x50` | 56 RS decay | `0x63` | 83 CC tune | `0x76` |
| 20 BD tune | `0x45` | 46 LT tune | `0x53` | 57 RS level | `0x64` | 84 CC decay | `0x77` |
| 21 BD attack | `0x46` | 47 LT decay | `0x54` | 58 HC tune | `0x67` | 85 CC level | `0x78` |
| 22 BD comp. | `0x48` | 48 LT level | `0x55` | 59 HC decay | `0x68` | 86 RC tune | `0x7B` |
| 23 BD decay | `0x47` | 49 MT tune | `0x58` | 60 HC level | `0x69` | 87 RC decay | `0x7C` |
| 24 BD level | `0x49` | 50 MT decay | `0x59` | 61 CH tune | `0x6C` | 88 RC level | `0x7D` |
| | | 51 MT level | `0x5A` | 62 CH decay | `0x6D` | 89 reverb time | `0x80` |
| | | | | 63 CH level | `0x6E` | 90 reverb gate | `0x81` |
| | | | | | | 91 reverb level | `0x82` |

So the knob and fader values are in area 1, which has one slot: they are not kit or pattern
data [code]. Each instrument has 5 ids for BD and SD and 3 for the others, then gaps: `0x4A`,
`0x4B`, `0x51`, `0x52`, `0x56`, `0x57`, ... CC 120 and CC 123 (`FUN_60004840`) set `0x4B`, `0x52`,
`0x57`, `0x5C`, `0x61`, `0x66`, `0x6B`, `0x70`, `0x75`, `0x7A`, `0x7F` to 0, one per instrument
[code; what these ids are is not known, not sent to the unit]. Other CCs: 9 (shuffle) and 68-70
(scatter), below and in section 8.

**Per-instrument ids between the knobs** [code]. After the knob ids of each instrument come two
ids (BD `0x4A`, `0x4B`; SD `0x51`, `0x52`; LT `0x56`, `0x57`; ... RC `0x7E`, `0x7F`): the first
has the range 0..1, the second 0..127. The change group (byte 2 of the flags) is the
instrument's, as for its knobs. The first is the **mute**: `FUN_6000C15A` reads `0x4A` and calls
`FUN_60052664(pattern struct, v)`, which writes the mute bytes +0x34 and +0x76 (BD steps and BD
accents, section 7), and sets bit 0 of a halfword +0x38 that `FUN_6000E71C` checks before it
queues a MIDI-note trigger. The second is not known: `FUN_6000C09C` passes it to `FUN_60051A00`
(the MIDI-note trigger) when it is not 0, and CC 120 and 123 set it to 0. Both read 0 on the
unit at rest, and Note On did not change them [unit]. The owner muting BD, LT, CH, then BD and LT together (INST PLAY,
step 16 MUTE, then the step buttons and the instrument selectors) writes `0x4A`, `0x56`, `0x6F` =
1 then 0, from `0x6001B18C`. Id `0x37` is the MUTE mode: 1 when step 16 turns it on, 0 when it
ends, from the same place [unit, 2026-12-05, `prm` trace].

The second id is the **pad hit** of INST PLAY [unit, 2026-12-11, `dsp,prm,eng` trace, build 39,
sequencer stopped]: each OH pad press writes `0x75` = 80, then 0 at release, from `0x600071A2`;
the press then writes 12.25 to `0x60061A44` (OH, `0x600618C4 + 0x30 * 8`) from `0x60027332`
and calls `0x010081DA` (r2 `0x40101000`) with the same value. An OH MIDI note (velocity 127)
writes no `0x75`, but makes the same two calls with 36.5. So the pad and the note reach the
same engine call, with a different value.

**A MIDI note needs a gate of a few milliseconds** [unit, 2026-12-11, stock v1.61 after a
factory reset, OH on channel 10 over USB, 3 hits per gate]: a Note Off sent in the same USB
packet as the Note On (gate 0) or 1 ms later gives no sound; 3-5 ms sounds most of the time; 10
ms or more always sounds. The main processor writes the trigger value at Note On and 0 at Note
Off (records above), so the engine misses a trigger that is cleared before it reads it [hyp:
the engine reads it at a fixed rate]. The scripts of that day sent Note On and Note Off together,
so the notes sounded at random, then not at all; this looked like a state of the unit, and the
owner did a factory reset before the gate was found. Send MIDI notes with a gate of 20 ms or
more.

**Notes** (`FUN_60004BE8` for Note Off and velocity 0, its twin after `0x60004D8C` for Note On;
the TR-8's channel only). Besides the instrument notes of the MIDI chart (35-51), the switch
takes eight notes that the chart does not list [code]. While held, they force a row of the
effect steps (pattern struct +0x20, +0x24, +0x28, +0x2C: AC RV EC SC) to every step or to none;
on release the row of the pattern comes back:

| Note | While held | Note | While held |
|---|---|---|---|
| 12 (C) | accent on every step | 19 (G) | no accent |
| 14 (D) | reverb on every step | 21 (A) | no reverb step |
| 16 (E) | delay on every step | 23 (B) | no delay step |
| 17 (F) | 4th row (SC) on every step | 24 (C) | no 4th-row step |

The functions send the mask to the sound engine (`FUN_60026B48`, `FUN_60026B6E`, `FUN_60026B90`,
`FUN_60026BB2`: int to float, scaled by 2^-14, then the fast-code call `0x01007752`). Only the
accent keeps a copy, in the player object at +0x80 (word `0x20`). [unit, `tools/unitcheck.py`, 2026-12-05]: on USB port 1, note 12
sets `0x6014A1E4` to `0xFFFF`, note 19 then sets it to 0, Note Off or velocity 0 puts back the
pattern's mask, and the same note on another channel does nothing. Notes 14-24 send to the
engine only, so the monitor cannot see them: listen for them [hyp until heard]. The fast-code call
goes through a thunk at `0x6004BCBE` (`movw r12, #0x7753`; `movt r12, #0x0100`; `bx r12`) that
77 calls use, with (r0, r1, r2, r3) = (sound-engine object, handle, parameter, value as a float)
[code; the meaning of r1 and r2 is hyp]. The monitor's `dsp` trace (MIDIMON.md) logs r1, r2, r3 at
this thunk. [unit, 2026-12-05, `dsp` trace]: r1 is 0 in every record seen and r2 is an address in
the image (`0x6006xxxx`, a parameter descriptor [hyp]). Note 12 writes 3.99994 (`0xFFFF` x 2^-14)
to `0x600617BC` from `FUN_60026B48`, then 0 at Note Off; note 19 writes 0 there. Note 14 writes
3.99994 to `0x60061774` (from `0x60051EF4`) and 1.0 to `0x600617A4` (from `0x6000E018`), then 0
to both at Note Off. So notes 14-24 reach the sound engine [unit]. Note 16 held gives the delay to MIDI notes and
note 14 the reverb, in the USB capture [unit, 2026-12-06, section 6, "Effects in the USB capture"]. With the unit idle, no write goes through the thunk in 8 s.

**Sound-engine parameters while a pattern plays.** [unit, 2026-12-05, `dsp` trace, Start and 144
MIDI clocks on USB port 1 = 24 steps, 677 writes, none lost]:

| r2 (descriptor) | Written | Values | From |
|---|---|---|---|
| `0x60061714` | every half step | the step, 0 to 15 (each value twice); 15 after Stop | `0x60026378`; Stop: `0x600268F2` |
| `0x6006172C` | every step | 0 then 1 | `0x6002638E`, `0x600263A2` |
| `0x60061744` | Start, Stop | 1, 0 | `0x600268C8` |
| `0x600618AC` + `0x30 * i`, i = 0..10 | every half step | 0; for i = 0, 12.2498 on every 4th step (6 times in 24 steps) | `0x6002678A` + `0xC * i`, `0x60026422` |
| `0x60061834` | every beat (4 steps) | 0 then 1 | `0x60026810`, `0x60026824` |
| `0x6006184C`, `0x60061864`, `0x6006187C`, `0x60061894` | every beat | 0 | `0x60026830`-`0x60026854` |

So the eleven instruments have one engine parameter each at a stride of `0x30`, written at each
half step: the trigger [hyp: 12.2498 is BD's level in the pattern that played, a step every 4;
the other instruments had no step in it].

[unit, 2026-12-05, `dsp` trace]: each instrument's MIDI note (velocity 100, channel 12, USB port
1) writes a value to `0x600618C4 + 0x30 * i` at Note On and 0 at Note Off, from its own code
(`0x6002714C` for BD ... `0x6002739E` for RC). The order of i is the panel order: 0 BD, 1 SD,
2 LT, 3 MT, 4 HT, 5 RS, 6 HC, 7 CH, 8 OH, 9 CC, 10 RC. So instrument i has two descriptors,
`0x600618AC + 0x30 * i` (written by the sequencer) and `0x600618C4 + 0x30 * i` (written by a MIDI
note). The Note On value was 22.1 for eight instruments and 9 for CH, MT and HT at velocity 100.
It grows with the velocity, but not in proportion (velocity 1, 32, 64, 100, 127): BD 0.08, 2.56,
7.85, 22.1, 36.5; CH 0.01, 0.32, 2.13, 9, 16.31. (On 2026-12-28 LT, MT and HT got the same strength from a note: about 12.25 at velocity 100, 5.8 at 80, 2.6 at 60, 22.5 at
127, from the level of the FM toms [unit]. So the factor per instrument is not fixed; its cause is not known.) Linear up to 32, steeper after: a curve or a
table, with a factor per instrument. Not the level knob [unit]: BD level (CC 24) at 127, 64, 0 and
CH level (CC 63) at 127, 64 left the Note On value at 22.1 and 9, and a level change wrote nothing
through the thunk (the level goes to the engine another way).

**Knobs to sound-engine calls.** The thunks next to `0x6004BCBE` (row `0x6004B84A`-`0x6004BE4E`,
219 thunks in the image, each `movw r12`/`movt r12`/`bx r12`) lead into the fast code; eight of
them have their callers in `0x6001F000`-`0x6002DFFF` (the sound engine's driver) [code]:
`0x01006F71` (431 calls), `0x0100746F` (325), `0x010081DB` (59), `0x01008189` (38), `0x01006FC3`
(35), `0x01008107` (25), `0x01007F31` (22), `0x0100771B` (9). The calls of `0x01006F71` look like
`(engine, unit, parameter, float value, 0, 0)`: r0 a fixed object, r1 = 0 or 1, r2 a small
number, r3 the value, two more words on the stack. [unit, 2026-12-05, `eng` trace, each knob's CC
moved by 2 and back on USB port 1]:

| Knob (CC, id) | Engine call (`0x01006F71`, r1, r2: value) |
|---|---|
| BD tune (20, `0x45`) | 1, `0x05`: 0.9985 |
| BD attack (21, `0x46`) | 1, `0x03`: 1.62-1.65 |
| BD comp (22, `0x48`) | 0, `0x4A`: 0.98-1.0 |
| BD decay (23, `0x47`) | 1, `0x04`: 0.9998 |
| BD level (24, `0x49`) | 1, `0x02`: 1.7378 x value / 255 |
| SD tune (25, `0x4C`) | 1, `0x12`, `0x13`, `0x14` |
| SD snappy (26, `0x4D`) | 1, `0x17` |
| SD comp (27, `0x4F`) | 0, `0x4D` |
| SD decay (28, `0x4E`) | 1, `0x15`, `0x16` |
| SD level (29, `0x50`) | 1, `0x18` |
| HC tune (58, `0x67`) | 1, `0x27`, `0x28` |
| HC decay (59, `0x68`) | 1, `0x23`, `0x26` |
| HC level (60, `0x69`) | 1, `0x22`; 0, `0x43` |
| OH tune (80, `0x71`) | 1, `0x00`, `0x01` (1.0 each, first stack word 2) |
| reverb level (91, `0x82`) | 0, `0x51`: value / 255; 0, `0x2E`: 1 or 0 (on or off [hyp]) |
| CC 16 (`0x85`) | 0, `0x69`; 0, `0x2D`: 1 or 0 |
| CC 18 (`0x84`) | 0, `0x6B` |
| CC 12 (`0x88`) | 0, `0x02` |
| CC 13 (`0x87`) | 0, `0x65` |
| CC 89 (`0x80`) | 0, `0x41`; and `0x0100746F` with r2 = table addresses `0x60062370`-`0x600623C8` |
| CC 90 (`0x81`) | 0, `0x56`; and `0x0100746F` with r2 = `0x600623F8` |
| CC 17 (`0x83`) | `0x0100771B` with r2 = `0x6006D2D0`, `0x6006D2E8` |

So BD, SD, HC and the effects are set through `0x01006F71` when the knob moves; r2 numbers the
parameters of the whole engine (BD `0x02`-`0x05`, SD `0x12`-`0x18`, HC `0x22`-`0x28`, effects
`0x2D`-`0x6B`). **LT, MT, HT, RS, CH, CC, RC (tune, decay, level) and OH decay and level make no
call to the eight routines**, neither when the knob moves nor at the next note (LT tune checked
with an LT note before and after: the same calls) [unit]. A note writes its value through the
`dsp` thunk and then calls `0x010081DB(engine, 0)` (`0x600271CC`): r2 and r3 are what is left
from the call before, not arguments [code] (the trace shows them, e.g. r2 = `0x40101000`, the
DSP memory that the code before it wrote, see "Scatter").

The code agrees [code]. The sound driver has a table of 206 entries `{id, set, get}` (12 bytes
each, `0x6007ED88`-`0x6007F730`; `FUN_6001F0AC` copies it at boot into two arrays of `0x172`
function pointers, indexed by id). The ids are the parameter ids (`0x45` BD tune ... `0x88`), and
`0xFB`-`0x105` are the 11 instrument levels of another path. Ids with no set function include
exactly the knobs that made no call on the unit: LT `0x53`-`0x55`, MT `0x58`-`0x5A`, HT
`0x5D`-`0x5F`, RS `0x62`-`0x64`, CH `0x6C`-`0x6E`, OH `0x72`-`0x73`, CC `0x76`-`0x78`, RC
`0x7B`-`0x7D`, and the levels `0xFD`-`0x100`, `0x102`-`0x105` (all but BD, SD, HC). OH tune
(`0x71`) has one. So the main processor does not send these knobs to its own sound engine.

**The second processor plays the other instruments** [code]. `appB` has a table of the same
format (196 entries at file offset `0x26CEC`, set functions in `0x60007279`-`0x6000955F`) with a
set function for exactly the ids that `appA` leaves empty: LT, MT, HT, RS, CH, OH, CC, RC (tune,
decay, level: `0x53`-`0x7D`), their levels `0xFD`-`0x100` and `0x102`-`0x105`, `0x8E`-`0x91` and `0x93`-`0x96`,
and `0x15F`-`0x165`; and none for BD, SD, HC (`0x45`-`0x50`, `0x67`-`0x69`) or the effects. So
the main processor's engine makes BD, SD, HC and the effects, and the second processor's engine
makes the eight other instruments [code; agrees with the unit trace above]. `appB` has its own
`prm_mgr` (`\App_Master\prm_mgr\prm_area.cpp`, `prm_array.cpp`, `prmnotify_serv.cpp`),
`dsp_firm\task_dsp.cpp` and `esc2_dsp_drv.cpp`. OH tune (`0x71`) has a set function in both.

The set functions of BD, SD and HC switch on the instrument's **model** (TR-808, TR-909...): the
word `0x6009106C + 4 x instrument` (panel order) holds the model number, and each model has its own
engine object and handlers (`tbb` switches at `0x60023796`-`0x60024798`; BD has 11 models, SD 8,
HC 7) [code]. On the owner's unit the 11 words are `1 1 1 2 2 1 1 0 1 1 1` [unit, 2026-12-05].

A parameter write (`FUN_6000F920`) posts an 8-byte message `{4, area, 0, flag, id (16 bits),
value (16 bits)}` to a ring of `0x800` entries (`FUN_6000066E`) and calls the notify service
(`prm_mgr\prmnotify_serv.cpp`, `FUN_6000F756`), which stores a stamp at `0x20005948 + 4 x id`
[code]. On the unit, an LT tune change from 172 to 192 and back adds `04 01 00 00 53 00 C0 00`
then `04 01 00 00 53 00 AC 00` to the ring (object `0x6027B540`: entries at +8, read index
+0x4008, write index +0x400C), and the read index follows at once [unit, 2026-12-05]. The
reader (`FUN_60000580` -> `FUN_6000062A`, registered for message type 4 by `FUN_600005C8`) gives
each 8-byte entry to `FUN_600002C0`, which starts a transfer on the `0x40003000` block (length at
+0x94, source at +0x9C, start at +0xA0) [code]. This is how the knob values reach the second
processor [hyp: the destination of the transfer is not read yet]. A RAM diff (internal RAM, tightly
coupled RAM, SDRAM bss) of the same LT change shows no other value that follows it [unit].

These functions are in `cmni\task_cmni_evt.cpp` (the communication task; `appB` has the same file
and `cmni\cmni_usb_dev_drv.cpp`) [code]. `FUN_600002C0` has three callers: the drain above, a
type 1 message (`0x600006C2`), and one byte `0x77` sent once at start (`0x6000045C`, after the
USB host DMA wait of section 5). Its receive channel takes a 0x200-byte buffer at `0x20000148`;
a second ring (`0x6027A52C`, message type 2) is drained to fast code through the thunk
`0x6004B872` [code]. **Notes do not use this link**: a BD, an LT and a CH note on USB port 1 add
nothing to either ring, while each LT note writes its value through the main processor's `dsp`
thunk (`0x60061924`) [unit, 2026-12-05].

**The link, both sides** [code]. The hardware is channel 0 of the serial controller
`0x40028000` (channels 0x400 apart, channel *n* at `0x40028000 + (7 - n) x 0x400`, so channel 0
= `0x40029C00`), with the DMA block `0x40003000` (send: +0x94, +0x9C, +0xA0; receive: +0x14,
+0x1C, +0x20). The main processor's `cmni` start (`0x6000039A`) configures channel 0 through
`FUN_60002EBC(0, ...)`, then sends one byte `0x77`; `appB` waits for that byte (`0x60000440`).
`appB` uses the same blocks (`0x40003000`, `0x40029C10`) and the same send code (`0x6000026C`).
Its receive accepts 1-byte or 8-byte transfers; an 8-byte message goes to a callback in its fast
code, `0x010037D7` (`appB`'s fast code is at image `0x600FE740` = `0x01000000`: 9 of the 10 most
called thunk targets start a function there), which queues it; `0x60101F44` drains the queue and
switches on byte 0: types 1 and 3 are system messages (an answer, a wait), types 4 to 11 are
operations on the parameter areas (area, id, value; type 4 is the message of the main
processor's parameter write). **There is no note message.** So the second processor's
instruments do not get their notes over this link [code], nor over the link's other uses; the
main processor writes the trigger of all 11 instruments to its own DSP (LT included [unit]) and
mutes all 11 there [unit]. The triggers go from DSP to DSP, words `600E`-`6015` ("The interface of a tone"
below) [code].

**Search for the DSP program (static, 2026-12-05).** No separate DSP program image was found then: the
programs are many small ones, found on 2026-12-26 ("The DSP programs" below).
What the search found [code], in both programs unless stated:

| Item | Where | What |
|---|---|---|
| DSP memory blocks | `0x40140000`, `0x40144000`, `0x4014C000`, `0x4014E000`, `0x40150000`, and the same + `0x20000` | Two cores, one at `0x4014xxxx`-`0x4015xxxx`, one at `0x4016xxxx`-`0x4017xxxx`. `appA` and `appB` use the same addresses. |
| Memory test at start | `appA` `0x60024BFC` | Stops the DSP (`0x40100000` +0x7C bit 8, waits on +0x08 bit 30), writes and checks patterns in `0x40160000` and `0x40164000` (0x400 words each), then clears them. |
| Block write | `appA` `0x6012C48E` (fast code) | Writes words to core 0 (`0x40150000`) or core 1 (`0x40170000`) in chunks of 0x200 words. |
| Section loader | `appA` `0x6012DA3A` (fast code, run `0x0100784E`) | Writes a list of 12-byte entries {address, length, source}. No reference to it was found (not called directly, not in a table). |
| Development loader | `appA` `0x6001E95C` -> `0x6001E632` | Takes USB-MIDI SysEx packets (code index 4 to 7) and writes their (address, data) records into the DSP memory. A tool for the developers, not the start-up path. |
| Per-model tables | `appA` `0x60080448`-`0x60091000` | Read by the instrument model code (`0x60021198`, `0x60021A0C`, `0x60021E1C`, `0x60022B74`, `0x60022C98`). DSP programs and their data: see "The DSP programs" below. |
| **PCM samples** | `appA` `0x600910E0`-about `0x60126000` (about 600 KB) | 16-bit words, with 8-bit values in the BD, SD and HC sample tones. A fast-code routine (`appA` image `0x6012F774`, and a second one at `0x6012F87A`) reads them (`ldrh`, shift left 16) and writes them to the ports `0x40101420`-`0x4010148C`. `appB` has the same ports (`0x60105B08`...). |

On the unit (2026-12-05, monitor reads only):

- The sample area holds the same bytes as the image (`0x600C0000`, `0x60110000`) [unit]: it is
  fixed data.
- The vector table is in RAM at `0x01000000` (176 entries) [unit]. Neither stream routine
  (run `0x01009589`, `0x0100968F`) is in it, nor anywhere in the image.
- The stream routines keep their state in `0x600910E0`-`0x6009111F`. It stayed zero while MIDI
  notes on channel 12 played all 11 instruments, 30 rounds, with the kit then loaded (models
  `1 1 1 2 2 1 1 0 1 1 1`) [unit].

So this kit's sounds do not use the sample bank of `appA`. The reason is the tones it selects, see
the next section. The routines are called by a direct `bl` from the audio interrupt (below, "The
audio interrupt"), which is why no pointer to them exists.

### The DSP programs

Pointed out by **cold-inferno** ([issue #7](https://github.com/yo1frenchtoast/tr8-re/issues/7#issuecomment-8103032140), 2026-12-26), with the
instruction set documented for the SYSTEM-8 and the SYSTEM-1 by **enorrmann**
([roland-plugout-reveng](https://github.com/enorrmann/roland-plugout-reveng), MIT). Checked here in
the image, with enorrmann's disassembler; nothing of ours was run on a unit. "[unit, cold-inferno]" marks
what they report.

**Records** [code]. A program has a record {DSP byte address, length in bytes, pointer to the code}. The
tone tables point to these records: BD `0x6008FC94` (11), SD `0x6008FCEC` (8), HC `0x6008FD2C` (7),
delay types `0x6008FBE4` (17). The second table of each pair (`0x6008FCC0`, `0x6008FD0C`,
`0x6008FD50`, `0x6008FC28`) points to records of the same form for data, not code. Many tone records
are followed by a second one for address `0x7FF2`, 14 bytes: the "closing" that enorrmann describes on
the SYSTEM-1.

**Format** [code]. A 32-bit word holds two 16-bit words, the upper half first. The low 5 bits of an
instruction's first word are its length in words. `tools/dspprogs.py` finds 43 programs in `appA` and 57
in `appB`: with this rule all 100 end exactly on an instruction. As a control, 5 of 10,000 shuffled
programs do. 98% of the instructions of `appA` and 99% of those of `appB` have a class that is in
enorrmann's table, and their disassembler decodes 12,055 of the 12,419 instructions (97%). What each
instruction does was measured by them on the SYSTEM-8 and the SYSTEM-1, not on the TR-8.

| Program | DSP address | What | Instructions |
|---|---|---|---|
| `appA` | `0x0500` | BD tones | 90 to 170 |
| `appA` | `0x2100` | SD tones | 128 to 346 |
| `appA` | `0x3D00` | HC tones | 56 to 146 |
| `appA` | `0x2410` | delay types (the overlap with SD means core A [hyp]) | 48 to 102 |
| `appA` | `0x01B8` | triggers, mutes and clock (next section) | 170 |
| `appA` | `0x0178`, `0x0A7C`, `0x109C`, `0x1630`, `0x1CE8` | one program each, not identified; `0x1CE8` writes the outputs `6000`, `6001`, `6004`, `6005` | 18 to 83 |
| `appB` | `0x0500`, `0x2100`, `0x3D00`, `0x5900` | tones of its eight instruments, two cores with four each (next section) | 46 to 220 |
| `appB` | `0x01D4` | sends four tones to the main processor's DSP, words `6008`, `6009`, `600C`, `600D` | 10 |

BD, SD and HC run on core B of `appA` (below), so the heaviest choice of tones there is
170 + 346 + 146 = 662 instructions per sample, without the programs of that core that are not identified.

**Limits** [unit, cold-inferno], not checked here:

- Combine operations in one instruction only as Roland's code does: some combinations hang the chip.
- The reciprocal of exactly 0 hangs it; below 1/256 the result is 0.
- The work per sample is limited. They stay below about 784 instructions, their count for the heaviest
  combination of stock effects. enorrmann measured between 703 (runs) and 826 (hangs) on a SYSTEM-1 DSP.

**Condition flags.** The TR-8 programs set them without the `X9bY` transfer of the SYSTEM-1: the result of the
first A or MAC operation of an instruction goes to flag group 1, the second to 2, the first B operation to 3 and the
second to 4; a register copy does not count. enorrmann read this rule in the TB-03 code (`dsplift.md` section 5.1). With it, and with two
condition words in instruction class `0x590`, BD model 6 starts, decays and follows TUNE in the emulator;
without it, it stays silent after a silence [hyp: emulation of one tone, not measured on a unit].

### The interface of a tone

Read on 2026-12-26 in the disassembled programs, for issue #7. The memory banks are those that enorrmann
documents for the SYSTEM-1: the first hexadecimal digit of a DSP address is the bank.

**From the ARM to the DSP** [code]:

| DSP words | ARM address | Written by |
|---|---|---|
| `A000` + n | `0x40101000` + 4n | the `dsp` thunk, `0x01007752` (image `0x6012D93E`), r1 = 0; n is word 2 of the descriptor (`0x60061714` + 0x18 x i) |
| `A100` + n | `0x40101400` + 4n | the same, r1 = 1 |
| `C000` + n | `0x4014C000` + 16n (core A), `0x4016C000` + 16n (core B) | `0x01006F70` (image `0x6012D15C`), r1 = the core, r2 = n, r3 = the value (`float`); the stack words set the ramp |

So the table "Knobs to sound-engine calls" above gives real DSP addresses: r1 = 1 for BD, SD and HC
means that they run on **core B** [unit for the trace, code for the meaning].

**Triggers** [code]. Program `0x01B8` reads two words per instrument, `A026` + 2i (sequencer) and `A027` + 2i
(MIDI note), i in panel order. It multiplies by the mute `C03B` + i and writes the result where the tone
reads it. This is **how the notes reach the second processor**: words `600E`-`6015` are shared by the chips.

| Instrument | Trigger | Program at | Output |
|---|---|---|---|
| BD, SD, HC | `A100`, `A101`, `A102` | `appA` `0x0500`, `0x2100`, `0x3D00` | `A107`, `A108`, `A109` |
| LT, HT | `600E`, `6010` | `appB` `0x0500` | `2000` |
| MT, RS | `600F`, `6011` | `appB` `0x2100` | `2001` |
| CH, CC | `6012`, `6014` | `appB` `0x3D00` | `2002` |
| OH, RC | `6013`, `6015` | `appB` `0x5900` | `2003` |

The two instruments of a row have the same program address, so they are on different cores: LT, MT, CH and OH
on one, HT, RS, CC and RC on the other. Many tones of `appA` and `appB` also read `6016`, written by the
program `0x0178` of `appA`. It is **the noise** [unit, build 57: the FM snare (FMSD.md) makes noise with it, with the level that
white noise in -1..1 gives in emulation (above 1 kHz: -5.7 dB, emulator -6.2 dB); code: in SD model 1 it is the only source of the SNAPPY path, behind a filter that removes
a constant [code]; it comes from the instruction `0A02 8EF0`, for which enorrmann's emulator gives a constant].

**The shortest BD tone** [code]: model 6, code `0x6008F218`, 90 instructions, 87 decoded. It reads the trigger
`A100` and four parameters, and writes the result to `A107`. The stock knob functions, run in emulation
(`tools/dspknobs.py`), write:

| Knob | Parameter | Value for 0, 128, 255 |
|---|---|---|
| TUNE | `C002` | 0.00274, 0.00374, 0.00474 |
| ATTACK | `C003` | 0, 1.01, 4 |
| DECAY | `C004` | 0.22, 0.15, 0.025 |
| LEVEL | `C005` | proportional to the knob, the last multiplication of the program |
| COMP | `C04A`, core A | 0, 0.5, 1 (outside the tone) |

**SD** [code, `tools/dspknobs.py work/appA.bin sd1`], model 1 (tone 2), values for 0, 128, 255:

| Knob | Parameter | Value for 0, 128, 255 |
|---|---|---|
| TUNE | `C013` | 1.365, 2.091, 2.735 (`C012` and `C014` stay constant) |
| SNAPPY | `C017` | 0, 0.857, 2.55 |
| DECAY | `C016` | 0.000222, 0.0000368, 0.0000201 |
| DECAY | `C015` | 0.99968, 0.99986, 0.99988 |
| LEVEL | `C018` | 0, 0.00298, 0.00594 |
| COMP | `C04D`, core A | 0, 0.5, 1 (outside the tone) |

**The numbers depend on the model**: BD model 1 has the level in `C002`, the attack in `C003`, the decay in `C004` and
the tune in `C005`. The emulated values of model 1 agree with the unit's trace of 2026-12-05 (0.9985, 1.62-1.65
and 0.9998), except the scale of the level, which emulation does not set up.

Not known: how a program starts and stops when the tone changes, what the ARM writes when a tone
is loaded besides the knobs, and whether a longer or different program at `0x0500` runs on the unit.

### Sample tones and the wave servers

Found by andrdobr666 (Andrei Dabrakou) for [tr8-samples](https://github.com/andrdobr666/tr8-samples),
and tested on their TR-8 (v1.61 with the 7X7). "[unit, andrdobr666]" marks what they report; the
owner's unit has not repeated it. The addresses were read again here [code].

Each instrument has **one sample tone**: the other tones come from the sound models, this one from
a PCM wave in the program image [unit, andrdobr666: found with square-wave builds].

| Program | Wave server (image address) | State | Sample tone (as displayed, from 1) |
|---|---|---|---|
| `appA` | `0x6012F774` (run `0x01009588`) | `0x600910E0`, counters at +0, +4, +8 | BD 4, SD 3, HC 4 |
| `appB` | `0x601058D2` | `0x6006A50C`, one counter per voice | LT, MT, HT, RS 4; CH, OH, CC, RC 3 |

- The server reads one 16-bit word at the voice's counter, shifts it left by 16, writes it to a DSP
  port, and stops at a length limit (a `movw`, for example `0x400C` for the toms) [code].
- Nine of the ten stock waves use the high byte only: the low byte is 0 in all their words. The
  CH/OH wave (`appB` `0x6009270C`, `0x203F` words) is the exception: 7,904 of its 8,255 words have a
  low byte, but it holds only 190 different values, like an 8-bit sound with a gain applied [code].
  The servers do not mask the low byte [code], so 16-bit samples may work [hyp: whether the DSP
  uses these bits was not tested].
- CH and OH read one wave base in one instruction, with separate counters [code].
- WAV files put in place of these waves are heard on all 11 instruments [unit, andrdobr666].
- The model word `0x6009106C + 4 x instrument` is the tone number from 0 [code: the BD live tone
  change stores its range-checked argument there, `0x60023AEE`]. BD, SD and HC were 1, 1, 1 in the
  test above, so tone 2, not a sample tone. This explains why the `appA` state stayed zero [code
  and unit]. Not checked: the same test with BD on tone 4.
- Writing at run time into the fast-code copy of the program froze the unit [unit, andrdobr666].

### The audio interrupt

Studied on 2026-12-26 for issue #7, from the code and in emulation. Nothing here was tried on a unit.

**Who calls the wave servers** [code]. The DSP driver has a table of handlers per DSP core (object
`0x20000A2C` in `appA`, `0x200005D0` in `appB`; core 0 at +0x804, core 1 at +0x844). Handler 0 is
the audio routine:

| Program | Handler (image address) | Installed by | DSP core, IRQ, NVIC priority | Calls, in order |
|---|---|---|---|---|
| `appA` | `0x6012B450` (run `0x01005264`) | `0x60001C9C` | 0, `0x90`, 2 | USB audio, then `0x6012F774` (`bl` at `0x6012B6A4`), then `0x6012FB04` (`b.w` at `0x6012B6AC`) |
| `appB` | `0x60102118` (run `0x010039D8`) | `0x60001088` | 1, `0x91`, 2 | `0x60105684`, `0x601058D2` (`bl` at `0x6010211E`), `0x60105C60` |

The driver sets the priorities at `0x6012C1D4` (`appA`) and `0x60104FAC` (`appB`). The
other DSP interrupts of `appA` have 0, `0x10` or `0x14`, the timer interrupt `0x2A` has `0x14` and `0x2B` has
`0xB0`. A lower number is more urgent, so the audio routine preempts the timers and every task. `appA` also holds
`appB`'s versions of the servers (`0x6012F87A`, `0x6012FC08`); no direct call to them was found.

**Rate.** In `appA` the routine writes 14 words to the USB audio port `0x400101B8` at each call and
reads 4 from `0x400101F4`. The USB descriptors (`0x6007E3A2`-`0x6007E43A`) declare 14 and 4
channels, 24 bits, 96,000 Hz only [code]. So one call is one audio frame, 96,000 times a second,
10.4 us apart [hyp: follows from the two facts, not measured]. The same rate in `appB` is [hyp].

**One word per voice, on request** [code]. A voice's flag word comes from the DSP: bit 0 = back to
the start, bit 1 (or bit 2, a second wave) = send one word and move the counter. Without bit 1 the
server does nothing for this voice. andrdobr666's tool converts WAV files to 44.1 kHz, below the
rate of the interrupt, so the DSP probably asks for a word only when it needs one, and TUNE
probably changes how often [hyp].

**Format** [code]. A word goes to `0x4004056C` and is read back at `0x40040574` before it is
written to the voice's port; the USB input takes the same way. This is a converter from integer to
the DSP's number format [hyp]. `0x60105684` uses the other direction: it writes the DSP's flag word
to `0x40040574` and reads an integer at `0x40040568`.

**More sample voices than one per instrument** [code]. The second server of each program
(`0x6012FB04`, `0x60105C60`) serves the ports `0x40101478` and up, with its own waves. `appB` has a
third one, `0x60105684`: four voices at `0x40101400`-`0x4010141C`, 16-bit words packed two by two at
`0x6003A50C`, `0x6003E50C`, `0x6004A50C` and `0x6005A50C`. They hold only 30 to 64 different values
each, but most have a low byte that is not 0. Which tones use these voices is not known.

**Load** (instructions executed in emulation; the time they take is not known):

| Routine | All voices idle | All voices sending |
|---|---|---|
| `appA`, complete interrupt handler, no USB audio | 143 | 212 (6 voices) |
| the same, USB audio in and out running | 365 | 434 |
| `appB`, three servers | 53 + 81 + 98 = 232 | 113 + 176 + 189 = 478 (20 words) |

**CPU clock: not known.** The PLL is set by the ROM, which is not in the update file. No SysTick
is set up by the firmware, so the monitor cannot give it either.

### Tone numbers: range and tables

The kit parameter `_NUM` (ids `0x8C`-`0x96`) holds the tone number from 0. Its range record
(`0x6005D3EC + 16 x id`) accepts 0 to 15 for every instrument. The last tone that the panel can select
is in one of two tables, in the order BD SD LT MT HT RS HC CH OH CC RC. `FUN_6001AB08` takes the first when
Setup[5] is 0, else the second [code]:

| Setup[5] | Table | Last tone, from 0 |
|---|---|---|
| 0 | `0x600614A4` | 2 1 2 2 2 2 2 1 1 1 1 |
| not 0 | `0x600614D0` | 6 5 8 8 8 4 6 4 4 5 7 |

On the owner's unit, Setup[5] is 0: BD pads 1, 2 and 3 select a tone, pad 7 does nothing [unit, 2026-12-27]. So **BD has only
tones 1 to 3 there, and SD, CH, OH, CC and RC only 1 and 2**. The others come with the 7X7 expansion [hyp: Setup[5] tells that it is installed].
The selection on the panel also changes the stored kit (area 3 slot *n*+1), without a kit change [unit, 2026-12-27].
A patch for every unit must use a tone of the first table, or open a pad (below). tr8-samples counts BD 8 and SD 7 and 8 as 7X7 tones, but the
second table ends at BD 7 and SD 6 [code]: not checked on a unit with the 7X7.

**Pad 16 in INST** (`0x6004DEDC`) steps a value of the selected instrument: ids `0x106`-`0x110`, order BD to RC, range 0 to 2, factory value -1, stored with the kit (area 5) [code; toms on the unit, 2026-12-28].
At 2 the instrument's bit in the mute gain mask is set and it makes no sound; the mute setting itself stays 0, so the MUTE mode does not bring it back [unit]. The code gives two flags for each value: 0 = sound only, 1 = sound and
a second function, 2 = the second function only (`0x6000B0AA`) [code]; the second function is not known. A value of -1 sets nothing [code]. **A test that presses all 16 pads changes the kit:** use pads 1 to 15.

**Complete tones that no pad selects** [code]: **BD 8 to 11 and SD 7 and 8**. They have a program, a knob set and a table entry, and the kit load accepts them.
andrdobr666 selected and played BD 9 to 11 with their own sounds, after a change of the table [unit, andrdobr666].
Four calls of `FUN_6001AB08` decide what a pad may select: `0x60016808` (pad light), `0x6001AB68` and `0x6001AB9C` (tone group and colour), `0x6004DE6E` (pad press). At
all four, `r4` holds the tone, and the next instruction compares it with the result. So one small function in their place can open a single pad.
The knob set is chosen by `tbb` tables, one byte per tone: 10 tables for BD and 10 for SD between `0x60022900` and `0x60024A00`.
So a kit can hold a number that the panel cannot select. What the stock code does with it [code]:

| Where | Check | Table entries |
|---|---|---|
| `appA` kit load (`FUN_60022918`), BD (tables `0x6008FC94`, `0x6008FCC0`) | below 11 | 11, all valid: three more than the 8 known tones; their sound is not known |
| same, SD (`0x6008FCEC`, `0x6008FD0C`) | below 8 | 8 |
| same, HC (`0x6008FD2C`, `0x6008FD50`) | below 9 | **7, then two null words**: HC 8 and 9 read null |
| `appB` kit load (`0x60006DBE`-`0x60006FBA`), all 8 instruments | **none** | LT, MT, HT 9; RS, CH, OH 5; CC 6; RC 8. Above that it reads the next table, or a null word (RC 9) |
| `appB` live tone change | the table size, but RC accepts 9 | RC 8 |

In the `appA` checks, a number out of range becomes 0 (tone 1).

**The switches of HC** [code; emulation]: eight `tbb` tables choose by its tone, at `0x6002386E`, `0x600239D8`, `0x6002449E`, `0x600244EA`, `0x60024684` (LEVEL), `0x600246E0`, `0x6002473C` (TUNE) and `0x60024798` (DECAY).
Each has seven entries, a check `cmp #7`, and one padding byte that can serve an eighth tone. Tone 2 writes TUNE to `C027` (-1/3 to 1/3), DECAY to `C023` (0.99932 to 0.99967) and `C026` (0 to 4), LEVEL to `C022` (0 to 0.063).
Stock levels at velocity 20 / 60 / 100 / 127, knobs in the middle [unit, 2026-12-28] (loudest 100 ms with K-weighting): tone 1 -43.7 / -43.1 / -36.8 / -30.5, tone 2 -50.2 / -44.6 / -38.3 / -33.1.

**Correction after each kit load** [code; unit, 2026-12-27]: `FUN_6001AA9C` copies the kit into the working slot, then calls `FUN_60051098` (only caller, `0x6001AABA`). When Setup[5] is
not 1, it compares the 11 tones with a second copy of the first table (`0x6007D618`, literal at `0x60051110`) and writes the default (tone 1) over each one above it, in the working slot
only: the stored kit keeps the number. With the 7X7 it does nothing. On the owner's unit, BD and SD tone 8 were stored in the kit but tone 1 played after a power cycle.

andrdobr666 saw their unit fail twice on the stock firmware after tests with new tones: buttons
dead, sequence running [unit, andrdobr666]. Saved numbers above the stock count may be the cause:
the null words fit RC 9 and HC 8 and 9, which they had tested [hyp: not reproduced with one known
number]. Range checks for every instrument and a build with only these checks are proposed in
[tr8-samples pull request 1](https://github.com/andrdobr666/tr8-samples/pull/1), in emulation only.

Consequence for patches: a patch that lets a kit hold a higher tone number must say what the
stock firmware does with that kit after a reflash. For the FM drums, the stock kit load of `appB` with one number above its table (it loads two records per instrument, program and start values)
[code, emulation, 2026-12-28]:

| Tone (index) | Program record read | Start-value record read |
|---|---|---|
| RS 6 (5) | `0x6002BBF8`, the start values of RS 1 | `0x6002A9AC`, the program of CH 1 |
| CH 6 (5) | `0x6002A9DC`, the start values of CH 1 | `0x6002AF40`, the program of OH 1 |
| OH 6 (5) | `0x6002AF64`, the start values of OH 1 | `0x6002B7BC`, the program of CC 1 |
| CC 7 (6) | `0x6002B7EC`, the start values of CC 1 | `0x6002C278`, the program of RC 1 |
| RC 9 (8) | null | null |

On a unit without the 7X7, the main processor puts these numbers back to tone 1 first (above). With the 7X7 it does not: the effect on a unit is not known.

**RS on the second processor** [code]. Five tones, all of them selected by the panel with the 7X7. Program records: table `0x60039E38` (`appB`, five pointers, in RAM; a record is DSP address
`0x2100`, length, program). A tone change is limited at `0x600081AE`; the kit load takes the tone at `0x60006E7A`, from `sp+0x18`. Model word `0x6003A414`. Knob functions by tone: TUNE id `0x62`,
DECAY `0x63`, LEVEL `0x64`. For tone 3 they write `C016` (-0.5 to 1), `C017` (1.5 to -0.75; also `C015`) and `C014` (0 to 0.063). andrdobr666 found the two sites and the way to a sixth tone
(tr8-samples); `fmrs` uses them (FMRS.md).

**CH and OH on the second processor.** Five tones each [code]. Records: CH `0x60039E60` (DSP `0x3D00`, 105 to 137 instructions), OH `0x60039E88` (`0x5900`, 118 to 176). Limit checks of the tone change:
`0x60008504` (CH), `0x60008918` (OH) (andrdobr666, tr8-samples; read again here); the kit load has the tones at `sp+0x1C` and `sp+0x20`. Knobs, tone 5, for 0, 128, 255 [code, set functions in emulation]:

| Knob | CH | OH |
|---|---|---|
| TUNE | `C026` -0.8, 0.0015, 0.5 (also `C027`, `C028`) | `C037`, the same values (also `C038`, `C039`) |
| DECAY | `C025` 0.99909, 0.99939, 0.99969 | `C036` 0.00042, 0.00025, 0.00003 (also `C035`) |
| LEVEL | `C029` 0, 0.0317, 0.0631 | `C03A`, the same values |

**LT, MT and HT on the second processor.** Nine tones each. Tone 9 has the simplest knobs: each writes one or two parameters, linear or nearly so. For 0, 128, 255 [code, set functions in emulation]:

| Knob | LT | MT | HT |
|---|---|---|---|
| TUNE | `C005` 0.00439, 0.0059, 0.00739 | `C015` 0.00681, 0.00832, 0.00981 | `C004` 0.0119, 0.0134, 0.0149 |
| DECAY | `C006` 0.063, 0.043, 0.023; `C007` 0.999858, 0.999909, 0.999958 | `C016`, `C017`, the same values | `C005`, `C006`, the same values |
| LEVEL | `C008` 0, 0.0317, 0.0631 | `C018`, the same values | `C007`, the same values |

Stock levels, loudest 100 ms with K-weighting, velocity 100, LEVEL in the middle; frequency = strongest line from 50 to 300 ms [unit, 2026-12-28]:

| Tone | Knobs in the middle | DECAY 0 / max | -20 dB, DECAY 0 / middle / max | TUNE 0 / middle / max | Velocity 20 / 60 / 127, DECAY 0 |
|---|---|---|---|---|---|
| LT 1 | -41.6 | -44.1 / -39.6 | 94 / 188 / 372 ms | 84 / 93 / 107 Hz | -82.2 / -61.7 / -36.9 |
| LT 2 | -44.3 | -45.6 / -44.1 | 155 / 263 / 332 ms | 58 / 86 / 115 Hz | -64.9 / -54.3 / -41.8 |
| MT 1 | -42.5 | -45.3 / -40.0 | 61 / 121 / 238 ms | 125 / 135 / 152 Hz | -80.2 / -61.9 / -39.0 |
| MT 2 | -44.7 | -46.8 / -44.2 | 94 / 185 / 225 ms | 78 / 114 / 150 Hz | -65.5 / -55.1 / -42.7 |
| HT 1 | -41.5 | -44.6 / -38.8 | 47 / 94 / 188 ms | 166 / 183 / 208 Hz | -78.2 / -60.8 / -37.6 |
| HT 2 | -44.3 | -45.6 / -44.0 | 103 / 182 / 230 ms | 101 / 145 / 193 Hz | -64.2 / -54.2 / -41.7 |

So a tom's velocity covers 22 dB (tone 2) to 45 dB (tone 1), more than a hi-hat.

**CC and RC on the second processor.** Found with the method of andrdobr666 (tr8-samples). Records: CC `0x60039EB0`, 6 tones (DSP `0x3D00`, 117 to 220 instructions);
RC `0x60039EE0`, 8 tones and an empty ninth entry (`0x5900`, 101 to 151) [code]. Limit checks of the tone change: `0x60008CD6` (CC, `cmp r4, #6`), `0x6000901A` (RC, `cmp r4, #9`) [code].
Model words: `0x6003A420` (CC), `0x6003A424` (RC). The kit load has the tones at `sp+0x24` and `sp+0x28` at `0x60006E7A` [code, emulation]. Triggers `6014` (CC), `6015` (RC); outputs `2002`, `2003`.
State cells: CC `0190`-`01E5`, RC `0226`-`0259`. RC tone 5 also reads the trigger of CC (`6014`): its use is not studied. Knob ids: CC `0x76`/`0x77`/`0x78`, RC `0x7B`/`0x7C`/`0x7D` (TUNE, DECAY, LEVEL).
Knobs that suit a new voice, for 0, 128, 255 [code, set functions in emulation]:

| Knob | CC tone 6 | RC tone 1 |
|---|---|---|
| TUNE | `C025` -0.8, 0.0015, 0.5 | `C035` -0.5, 0.003, 1 |
| DECAY | `C024` 0.99988, 0.99997, 0.99999 | `C037` -0.0005, 0.0000006, 0.00015 |
| LEVEL | `C02A` 0 to 0.063 | `C034` 0 to 0.063 |

Stock cymbals, notes by MIDI at velocity 100, knobs in the middle [unit, 2026-12-28] (loudest 100 ms with K-weighting; time to fall by 20 dB):

| Tone | Level | -20 dB, DECAY left / middle / right | Velocity 20 to 127, DECAY at 0 |
|---|---|---|---|
| CC 1 | -45.2 | 230 / 368 / 576 ms | 11 dB |
| CC 2 | -47.5 | 36 / 677 / 859 ms | 17 dB |
| RC 1 (one tone near 850 Hz) | -55.7 | 27 / 99 / 288 ms | 11 dB |
| RC 2 | -56.1 | 37 / 595 / 946 ms | 17 dB |

**CH cuts OH inside the OH program** [code]: all five OH programs read the trigger of CH (`6012`) beside their own (`6013`). OH tone 2 sets its output to 0 on a CH trigger; on the unit it falls to silence
within about 10 ms, also with the CH LEVEL at 0. OH tone 1 fades out in about 150 ms after a CH [unit, 2026-12-27].
The stock hi-hats follow the velocity much less than RS or BD: 13 to 17 dB from velocity 20 to 127, 38 dB for RS tone 3 [unit] (table in FMHH.md).

### More engine calls and effects

**Effects to engine calls** [unit, 2026-12-05, `eng` and `prm` trace while the owner changed the
reverb type and back, the delay type and back, then turned REVERB TIME (CC 89, id `0x80`) and
DELAY TIME (CC 17, id `0x83`)]:

- The types are in area 2: reverb type id `0x89` (here 4, set to 0 and back), delay type id
  `0x8A` (here 3, set to 0 and back), written from `0x6001BD8C`. Area 1 ids `0x2A` (4, 5), `0x31`
  (1, 2) and `0x3B` (-1) were written just before, from the panel code (`0x6001B18C`): the menu
  page and the selected effect [hyp].
- A reverb type change rebuilds the reverb: `0x01008107` writes integers (`0x98`-`0x1B00`) for
  19 table entries `0x60061F9C`-`0x600621CC`, with `0x40100900` (the DSP interface, section 4)
  as its stack argument; `0x01007F31` writes the same entries with pointers; `0x0100746F` sets
  about 30 coefficients (`0x60062350`-`0x60062430`); `0x01006F71` sets `0x4E` and `0x4F` to 0
  during the change and back to 1, and sets `0x51`, `0x53`-`0x56`. The integers look like delay
  line lengths in the DSP memory [hyp].
- A delay type change: `0x01006FC3` writes `0x69`-`0x70`, `0x01006F71` writes `0x67`, `0x68`,
  `0x0100771B` writes table entries.
- REVERB TIME: `0x0100746F` writes four coefficients (`0x60062380`, `0x60062398`, `0x600623B0`,
  `0x600623C8`; 0.999 at 255) and `0x600623B8` (0 at 255), at each change.
- DELAY TIME: `0x0100771B` writes an integer to `0x6006D2D0` and half of it to `0x6006D2E8`:
  192 000 at 255, 31 998 at 108 (a length in samples [hyp]).
- REVERB GATE (CC 90, id `0x81`) moved by 2 steps: `0x01006F71` parameter `0x56`.

**Reverb types are presets of one algorithm; type 8 adds a fixed 800 Hz low cut.** The reverb
type callback (`0x600210C8`) calls `0x60021040`, which reads a record of 8 words for the type in
the table `0x60068BC0` and gives the words to setters of the reverb object (`0x20000A2C`) [code]:

| Pad | Word 0 | Word 1 | Word 2: low cut | Word 3: high cut | Word 4 | Word 5 | Word 6 | Word 7 |
|---|---|---|---|---|---|---|---|---|
| 1 | 1 | 20 | 5 (50 Hz) | 14 (off) | 9 | 0 | 0 | 1 |
| 2 | 1 | 20 | 5 (50 Hz) | 14 (off) | 9 | 0 | 0 | 0 |
| 3 | 1 | 75 | 8 (100 Hz) | 14 (off) | 10 | 0 | 0 | 0 |
| 4 | 7 | 20 | 5 (50 Hz) | 14 (off) | 9 | 0 | 1 | 0 |
| 5 | 7 | 20 | 5 (50 Hz) | 14 (off) | 9 | 0 | 1 | 0 |
| 6 | 8 | 20 | 8 (100 Hz) | 12 (about 4.4 kHz) | 6 | 40 | 0 | 0 |
| 7 | 0 | 20 | 8 (100 Hz) | 14 (off) | 6 | 0 | 0 | 1 |
| 8 | 1 | 20 | **17 (800 Hz)** | 14 (off) | 10 | 0 | 0 | 0 |

No stock pad gives the records 8-14 [code]. All seven sound [unit, 2026-12-13, USB capture]; the
measurements are in [EFX.md](EFX.md), "Hidden reverb types":

| Type | Word 0 | Word 1 | Word 2: low cut | Word 3: high cut | Word 4 | Word 5 | Word 6 | Word 7 |
|---|---|---|---|---|---|---|---|---|
| 8 | 1 | 20 | 0 (off) | 0 (about 290 Hz) | 0 | 0 | 0 | 0 |
| 9 | 9 | 8 | 5 (50 Hz) | 12 (about 4.4 kHz) | 9 | 0 | 0 | 0 |
| 10 | 2 | 20 | 5 (50 Hz) | 14 (off) | 9 | 0 | 0 | 0 |
| 11 | 0 | 0 | 5 (50 Hz) | 12 (about 4.4 kHz) | 8 | 0 | 0 | 0 |
| 12 | 1 | 20 | 5 (50 Hz) | 14 (off) | 0 | 0 | 0 | 0 |
| 13 | 4 | 20 | 5 (50 Hz) | 14 (off) | 9 | 0 | 0 | 0 |
| 14 | 7 | 20 | 5 (50 Hz) | 12 (about 4.4 kHz) | 9 | 0 | 0 | 0 |

- **Word 0, algorithm** (setter `0x6002C1AC`): 0..9, one case each; it chooses one of
  three sets of delay lengths, and gains. Stock pads use 0, 1, 7 and 8 [code].
- **Word 2, low cut** (setter `0x6002C57C`): an index into a table of 3 floats per entry at
  `0x6006A6AC`, written to the engine coefficients `0x600623F0`, `0x600623E0` and `0x600623E8`.
  Index 0 is {1, 0, 0}: no filter. Indexes 1-17 are {g, -g, 2g - 1}: a first-order high-pass
  filter, y = g (x[n] - x[n-1]) + p y[n-1] with p = 2g - 1 [code]. Their cutoffs, computed at
  44.1 kHz, are 20, 25, 31.5, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630 and
  800 Hz, the usual Roland "Low Cut" list; so the effects run at 44.1 kHz [hyp, from that match].
- **Word 3, high cut** (setter `0x6002C608`): an index into a table of 5 floats per entry at
  `0x6007107C` (a biquad: b0, b1, b2, a1, a2), written to `0x60062400`-`0x60062420`. Indexes
  0-13 are second-order low-pass filters, -3 dB from about 290 Hz to 5.5 kHz in steps of a third
  of an octave; index 14 is {1, 0, 0, 0, 0}: no filter [code].
- Word 1 (setter `0x6002C554`) gives n x 96 - 2 to the engine: a delay length (pre-delay? [hyp]).
  Word 4 is an index into floats 0.125-0.5 (`0x60070EBC`), word 5 into 0.00-0.47 in steps of
  0.01 (`0x6006A318`); their meaning is not known.

On the unit [unit, 2026-12-06, `eng,prm` trace while the owner selected pads 8, 2, 6 and 1]: each
type change wrote exactly these values. Pad 8 wrote 0.946027, -0.946027 and 0.892054 (index 17);
pads 1 and 2 wrote 0.996451 (index 5); pad 6 wrote 0.992926 (index 8) and the high-cut biquad of
index 12 (0.06831, 0.13662, 0.06831, 1.13680, -0.41004). With pad 8 active, REVERB TIME (1 to
255) wrote only the feedback coefficients (`0x60062370`-`0x600623C8`) and REVERB GATE (2 to 255)
only parameter `0x56`: no knob moves the filter. By ear, pad 8 is still a reverb that TIME and
GATE change as usual; only its frequency response sounds high-passed [unit, the owner,
2026-12-06].

So "High Pass" (pad 8) is the reverb of pads 1-3 (word 0 = 1) with an 800 Hz first-order low cut on the reverb
sound. The filter is part of the reverb engine object [code], so it filters the reverb sound,
not the dry mix [hyp]. A patch could move its cutoff continuously by writing g and p through the
same setter path (`0x6004BBB0`) from a knob [hyp, not tried].

At rest, `0x01006F71` is called about 5500 times a second [unit]: r2 = `0x3B`-`0x45`, r3 = 1.0,
11 calls 500 times a second (one per instrument [hyp]). The callers (`0x600273BA` and the next
ten functions) send 1.0 when their argument is 1, else 0.0, to the parameter number in the
instrument's descriptor (+8) [code]. It is the **mute**: while the owner mutes an instrument,
the parameter `0x3B + instrument` (panel order) gets 0.0, and 1.0 again when the mute ends: BD
`0x3B` (from `0x600273D4`), LT `0x3D` (`0x60027418`), CH `0x42` (`0x600274C2`) [unit,
2026-12-05]. LT and CH are played by the second processor, yet the main processor's engine mutes
them: their sound probably goes through the main processor's engine (a mixer with one gain per
instrument) [hyp]. Each note also writes `0x6006181C` (0 then 1), `0x6006184C`, `0x60061864`,
`0x6006187C`, `0x60061894` (0). The descriptors are a table of `0x18`-byte entries at `0x60061714`
(91 entries up to `0x60061F9C`; the last ones do not look like entries) [code]: word 0 = type
(1, 2 or 3), word 2 = an engine number (`0x15`, `0x16`, `0x17`...), word 3 = an index, word 4 =
a count, word 5 = a pointer to 16 bytes at `0x6007F730`-`0x6007FD9F`. Those 16 bytes did not
change while the pattern played (they equal the image): constant data, probably the parameter's
address in the sound engine (for example `00 02 0C 00 00 00 00 00 D0 01 00 00 18 00 00 00`) [hyp;
compare the "change_dramio_rw_adrs" error strings].

**Shuffle** [unit, `tools/unitcheck.py`, 2026-12-05]. CC 9 writes its value as it is to Setup `0x14` (id `0x3E`) when it is 0..100;
a value above 100 is ignored.
- Posting a control event (section 8, step 3) also updates the screen state and the display; a
  direct CC does not.

Exceptions in the table: id 0 (VOLM) sets Setup[6]; ids 45 and 46 (SHFL, FINE) set Setup 0x14 and
0x13 and, for FINE, recompute the tempo (`FUN_600089E6`, `FUN_60008A2A`). The tempo itself is
HMI index 0x12 / 10 (`FUN_600089E6`).

### SysEx (not in the MIDI implementation chart)

The chart says that the TR-8 neither sends nor receives SysEx. The firmware has a SysEx path all
the same. The MIDI monitor ([MIDIMON.md](MIDIMON.md)) uses it.

- **Receive** [code]. The MIDI assign task (`task_asgn.cpp`; its event handler `0x60004F7E` is
  installed by `FUN_600082C4`) gets USB-MIDI packets. `FUN_60007DC4` collects a SysEx (from a
  packet with code index 4 and `F0`) into a ring at `0x60129C64`: word 0 = write index, word 1 =
  read index, then 256 packets; +0x408 a length, +0x40A "in a SysEx". At the end of the message
  the caller (`0x60005048`) calls the dispatcher `FUN_60007FE6(ring, 3, ports)`, with ports = 1,
  2 or 4 for the packet's cable 0, 1 or 2, then resets the ring (`FUN_6004C5C4`).
- `FUN_60007E1A(ring, i)` returns byte `i` of the message (0 = `F0`) [unit]. It wraps the packet
  index with `> 0x100`, not `>= 0x100` [code: an off-by-one, harmless below 256 packets].
- **The dispatcher** stores its arguments at `0x6007E05C` (byte, 3) and `0x6007E068` (ports)
  [unit], then tries three handlers in order:
  1. `FUN_60007F62`: messages `F0 00 20 7F 20 7F cc ...`. cc 0 sets a flag (`0x6007E060`), calls
     `FUN_6001B432` and `FUN_60008A2A` (tempo) and sends one realtime byte, `FA` (Start) if
     `FUN_6001B12E(0x60149F38, 0x15)` is not 0, else `FC` (Stop); cc 1 sets `0x6007E064`; cc 2
     clears the flag and calls `FUN_60008AF6` [code]. It looks like a host sync protocol [hyp].
     Not tried on the unit.
  2. `FUN_60007E6E`: the Universal Identity Request `F0 7E 7F 06 01 F7` (device `7F` or `10`).
     Reply: `F0 7E 10 06 02 41 7D 02 00 00 00 03 01 00 F7`: device id `10`, Roland (`41`), family
     `7D 02`, model `00 00`, version `00 03 01 00` [unit, 2 ms after the request].
  3. `FUN_60007EB0`: Roland `F0 41 10 00 00 7D cmd a3 a2 a1 a0 ... sum F7` (model id `00 00 7D`
     at `0x600556A0`), with the Roland checksum. cmd `11` (RQ1) and `12` (DT1) look up a
     parameter table at `0x6007E02C` (16-byte entries `{address, size, set, get}`, ended by the
     address `FF FF FF FF` at `0x600556A3`). The table holds three dummy entries only (set =
     `FUN_60007CE8`, empty; get = `FUN_60007CEA`, returns 0) [code]. A DT1 to an address
     `70 xx xx xx` with up to 0x800 bytes goes to the fast-code routine `0x0100923A` [code; what
     it does is not known: do not send it to a unit]. Not tried on the unit.
- **Send** [code]. `FUN_60006C5A(bytes, len, arg, ports)` calls `FUN_60006B88`, which turns the
  bytes into USB-MIDI packets with `FUN_60006D14` (3 SysEx bytes per packet) and sends them to
  each port bit: bit 2 to `FUN_60006AAC` (the MIDI UART queue, the DIN jack), bits 0 and 1 to
  `FUN_600087E0`, bit 3 to `FUN_60005100`. Each send asserts (hangs) above 0x56 packets
  (`SIZE_OF_MIDI2PMIDI_BUF`, `midi_tx.cpp`).
- **USB-MIDI send** [code]. `FUN_600087C6(any, packet)` sends one packet, `FUN_600087E0(any, packets, count)` several. Both return 0 when
  USB is not ready (`FUN_600087A4`, called at `0x600087CA` and `0x600087E6`), then go to `0x60004440` and `0x600045AE`. The state is at `0x60129A34`: +0 open, +4 write and +8 read
  address, +0xC a task waits. When bit 2 of `0x40010124` (or `0x4001012C`, chosen by bits 20-21 of `0x4001017C`) is set and the ring is
  empty, packets go directly to `0x40010190` (or `0x40010194`), as many as bits 21-29 of `0x40010210` (or `0x40010218`) allow. The rest go
  to a ring of 32 packets at `0x20004514`, which the USB interrupt (`0x6012EF7E`, `0x6012EFEE`) empties. When the ring is full, the send waits for a semaphore, at most 200 ticks of 1 ms.
  After a timeout the ring is emptied (`FUN_600521D8`) and the link marked as closed (+0 = 0): the send of several packets then returns 0; the send of one packet
  clears the FIFO, writes its packet there and lets the interrupt open the link again.
  All callers hold the MIDI output's semaphore (`0x60280628`) meanwhile. So `0x40010000` is more than system control: it also holds the USB device.
- **The sequencer is late when nobody reads the USB MIDI** [unit, 2026-12-27]. amplogik described the cause in
  [tr8-bridge](https://github.com/amplogik/tr8-bridge). A pattern on the internal clock, USB connected to Linux, 12 s for each case, sound from
  the USB audio: with a program that reads a USB MIDI port, the hits are 479-481 ms apart; with no reader, 358-684 ms. Both cases were repeated with the same result.
  One reader on one of the two ports is enough. The longest gap is one wait of 200 ms more than the normal 480 ms. The wait above, again and again, is the cause
  [code; emulation: 7.4 s of waits in 20 s of MIDI clock].
  Without a patch on Linux: `amidi -p hw:CARD,0,0 -d > /dev/null`, or tr8-bridge. With one: [USBMIDI.md](USBMIDI.md).
- **Buffers seen in TCM** [unit, 2026-12-05, with `watch`]. Two areas of USB-MIDI packets change
  with every message: the ring above (`0x20004514`-`0x20004593`) and a 4 KB ring at
  `0x200047E4`-`0x200057E3` with clock (`1F F8`), active sensing (`0F FE`) and CC packets
  (`1B BB 47 xx`, CC 71 on channel 12, with values that move). What fills the 4 KB ring is
  not known. `tools/midimon.py` hides both by default.
- **Ports** [unit, 2026-12-05, with the MIDI monitor]. A request on the DIN jack, on USB MIDI port
  1 ("TR-8 MIDI 1") or on USB MIDI port 2 ("TR-8 MIDI 2") reaches the dispatcher, and the reply
  comes out on the same port only. So the USB MIDI ports reach the main processor's MIDI assign
  task, and the three port bits 4, 1 and 2 are DIN, USB 1 and USB 2 [hyp for the bit of each USB
  port: from the caller's cable 0/1/2 -> 1/2/4 mapping and the ports' order]. CCs work on all
  three; MIDI Start and clock work on DIN and USB port 1, not on USB port 2 (section 7) [unit].
- **Echo** [unit]. The TR-8 sends every message it receives on its MIDI IN back out of its MIDI
  OUT: Note On and Note Off with their velocity, SysEx (seen on channel 12, DIN, stock v1.61).
  The request comes out before the reply. With USB connected: a message received on DIN goes out
  on DIN and USB port 1; one received on USB port 1 goes out on DIN; one received on USB port 2
  is not echoed. Messages the TR-8 makes (a knob's CC) go out on all three. On DIN, the echo is a
  soft MIDI thru: CC, Note On and Off and Program Change come back unchanged, also on a channel
  that is not the TR-8's [unit, `tools/unitcheck.py`, 2026-12-05]. Whether a setting turns it off is not known.
- During a firmware update the MIDI OUT sends nothing [unit].

## 11. Display and LEDs

- **Text:** `FUN_60015980(any, const char *s)` loads the display object `0x6014891C` and jumps to
  the fast-code function `0x01000460` (thunk `0x6004BB24`). Screens build their text with
  `FUN_60049F9C` (an `sprintf`, for example `" %c%2d"`) and call it. The factory test shows the
  4-letter control names with the same call (`FUN_6001A406`). The active screen overwrites the
  text on its next refresh. [code]
- **The screen's repaint bits.** The screen object is `0x60149B8C` (not the Setup database object
  `0x60149F38`; the two are `0x3AC` apart). It keeps a halfword of dirty bits at +0. The panel
  dispatcher `FUN_60016C08(obj)` serves them one per pass and clears each: `0x01` the pad LEDs
  (`FUN_60016BB8`), `0x02` `FUN_600169A4`, `0x04` `FUN_60016386` (the view-0 step pads), `0x08`
  `FUN_60016026`, `0x10` `FUN_60015EFA`, `0x20` `FUN_60015C8C`, `0x40` the screen's own numeric
  text (`FUN_60015986`); any bit still left ends with the whole word cleared.
  The firmware's own "repaint pads and text" is `FUN_60051E20`: `ldr r0,[0x60051E2C]` =
  `0x60149B8C`, `ldrh r1,[r0]; orr r1,#0x44; strh r1,[r0]; bx lr` — thumb `0x60051E21`. The panel
  calls it at `0x60008CDA`, `0x60008D4C`, `0x60008DA4`, `0x60008DC8` and `0x60008E36`.
  The tick `FUN_60016D00` counts down and tail-calls the dispatcher, and the setter
  `FUN_60016D58(obj, value)` writes `value` at +8, sets `0x40` and lets the dispatcher draw it
  (`str r1,[r0,#8]; ldrh; orr #0x40; strh; bx lr`). So a patch can show its own text and then set
  `0x40` to have the screen paint its normal value again on the next tick; calling
  `FUN_60051E20` sets both `0x04` and `0x40`. The chain patch sets `0x04` itself (a halfword OR
  on `0x60149B8C`) to redraw the step view after it loads a bar into area 4 slot 0, and calls
  `FUN_60051E20` when the variation button is released. [code]
  **Never write `0x60149F38`:** it is the Setup parameter database (the `db` of
  `FUN_6001B12E(db, idx, def)`), and ORing a repaint bit into its first byte corrupts the
  database; the panel then reads through a bad pointer and the whole unit hangs (the chain
  builds `8941d9e` and `bd5fcdc` froze that way). [unit]
  Do not call the slot-0 notification `FUN_60010148` from inside the button dispatch either: the
  chain build that did froze the unit when a bar was changed. [unit]
- **Step cursor.** The step pad painter `FUN_60016386` reads the cursor step once, Setup `0x1A`
  (`bl FUN_6001B12E` at `0x600163CA`, only while Setup `0x15` = 1, playing), and paints that pad
  with colour 0 in every view (TR-REC row view, AC/RV/... rows, LAST STEP view). The step callback
  `FUN_60012C22` calls the painter at each step, so the cursor follows playback. The poly patch
  hooks that read (docs/POLY.md). [code; unit: the TR-REC cursor runs over the pattern steps]
- **LEDs:** `FUN_6001A7EC(id, a, b, c)` calls the fast-code function `0x01000536` with the LED
  object `0x601488D0`. Seen: `FUN_6001A7EC(0x2A, 1, 0, 0x10)`, instrument LEDs 0x1D-0x25. The
  argument meaning is not decoded. [hyp]
- **Button LEDs.** `FUN_60017722(id, a, b)` calls `FUN_6004BB4C(object, id, a, b, 0)`. The panel
  repaint `FUN_600169A4` (bit `0x02`) sets with it: LED `9` = LAST STEP, `(9, 1, 9)` when the
  pattern of the current variation is shorter than 16 steps, `(9, 0, 9)` at 16; while LAST STEP is
  held `(9, 3, 9)`, or `(9, 1, 9)` when Setup[3] = -1 (what `a = 3` looks like is not known). LEDs
  `6`/`7` are set next to it (variation A/B) [hyp], `8` and `0x42 + n` (n = 0..3, the scale) [hyp]. The
  last LED call of that repaint is a tail call (`b.w` at `0x60016B56`). `b = 0` blinks a pad
  (play colour `(1, 0, 2)`) [unit] and the LAST STEP button LED `(9, 1, 0)` [unit: the poly
  LAST STEP hook, [POLY.md](POLY.md) hardware test 5]. [code]
- **Step/pad pads and the palette.** Pads (step LEDs) are ids `0x1D`+step (`0x1D`-`0x2C`). All
  screens paint them through four small setters, and every one of them ends in
  `bl FUN_6004BB4C`, a veneer to the fast-code LED function `0x01000537` called as
  `(object 0x601488D0, led, a, b, c)`:
  - `FUN_6001773A(led, a, b, c)` raw levels (`0x60017748`),
  - `FUN_6001774E(led, colour)` palette lookup (`0x6001776C`),
  - `FUN_60017E08(led, a, b)` a copy of the raw setter that always passes c = 0 (`0x60017E18`),
  - `FUN_60017E1E(led, colour)` a copy of the palette setter (`0x60017E3A`).

  Because the hook can sit in the setters, one function covers the sequencer, PTN SELECT, TR-REC
  and every other view, and survives a pattern change (which switches screen and renderer). The
  palette table is at `0x6006061C`, 12-byte entries `{u8 a; u32 b; u32 c}`, looked up by
  `FUN_60015846(obj 0x6007EB08, colour, out)`. Resolved triples seen: `0` = `(1, 0, 2)` the play
  position (the firmware blinks it), `1`/`2` = red/orange, `3` = `(1, 9, 6)` the yellow step
  group, `4` = white, `0x2A` = `(1, 9, 2)` green (inside the pattern length in the LAST STEP
  view), `0x2D` = `(0, 0, 2)` off. The normal step view `FUN_600162D2` does not use the palette:
  it calls `FUN_6001773A(led, a, b, c)` with raw levels at `0x60016376`. The view-0 pad loop of
  `FUN_60016386` uses `FUN_6001774E` (for example `0x60016506`). [code]
  In PTN SELECT (mode 1, call at `0x60016554`) the colour of pattern pad *n* is `0x00` at the
  play position, `0x0C` (stopped) / `0x0D` (playing) for Setup[2], `0x0F` for Setup[3] while playing
  (`0x10` stopped), `0x10` for a pattern of the chain (`FUN_60018D36`), `0x0E` otherwise, and
  `0x0D`/`0x11` when `0x6001677C` = 2 or 3. Palette: `0x0C`/`0x0F` = `(3, 9, 18)`, `0x0D` =
  `(1, 9, 18)`, `0x0E` = `(1, 0, 16)`, `0x10` = `(1, 0, 18)`, `0x11` = `(3, 0, 16)`. [code]

## 12. Code space for patches

- **Developer dump cave** (used by the `motion`, `poly` and `motion-poly` patches): `FUN_6001114E`
  and `FUN_600113B2` are only called from a developer branch of the USB backup (`0x60011E00`,
  `0x60011E04` in `FUN_60011DBE`). With those two calls replaced by `nop.w`,
  `0x60011150`-`0x60011463` (788 bytes) and `0x60011488`-`0x60011BB5` (1838 bytes) are free. The
  literal pool `0x60011464`-`0x60011483` is still used and must stay. The motion patch uses
  737 + 1568 bytes, `poly` 691 + 120 bytes; `motion-poly` uses about 340 + 840 bytes, its zeroed
  data is in patch RAM (below). The bar chain used these regions in its earlier builds and no longer does.
- **Grow the image (used by the bar chain since the module build).** Code appended at the end of
  the image (`0x601309E0`) would be erased, because the bss zero-fill covers
  `0x601264EC`-`0x60280987`. Instead:
  1. extend the decompressed size so that the image reaches the new code. The bytes between
     `0x601309E0` and the code are zeros and compress well: reaching `0x60282FA0` costs about
     165 KB of compressed application (0xA5CF7 -> 0xCF305), and the module still ends at file
     offset 0xFF345, far below `appB` at 0x280000. `tr8patch.py` and the web flasher extend the
     application array themselves when a payload lies beyond the current end.
  2. put the new code and data at `0x60281200` (above the bss, so it is not zeroed). Not
     `0x60280988`: `motion-poly`'s patch RAM occupies `0x60280A00`-`0x60281183`, and the 64 KB
     below the moved pool is that reservation. The chain's `.text` is
     `0x60281200`-`0x602824B1` (4786 bytes) and its `.bss` (including the 2 KB playback cache)
     runs to `0x60282FA0`; the patcher reserves 8 KB, `0x60281200`-`0x60283200`.
  3. move the RTOS pool start by N: the literal `0x60280988` at `0x600104A8`
     (`FUN_60010430`) becomes `0x60290988`, the same move `motion-poly` makes. The other copy at
     `0x6012A2FC` is the startup stack top, not the pool (see the next item). The bss zero-fill
     has its own bounds, literals `0x601264EC` at `0x6000015C` and size `0x15A49C` at
     `0x60000160` (startup code `bl 0x6000009E` at `0x60000078`), so moving the pool start does
     **not** extend the zeroing over the new code.
  The boot loader decompresses any size into SDRAM: `FUN_01000B3C` reads the decompressed size
  from the header and `FUN_01000C76` is bounded only by `destination + size`, with no fixed cap.
  The updater only checks sizes and sums. Emulation passes (249 chain checks and the three
  combinations), and the `motion-poly-chain` build boots and works on a real TR-8. [unit]
- **Patch RAM by moving the pool start (used by `motion-poly`).** The pool setup `FUN_60010430`
  (called once at boot from `0x60010482`, before the RTOS starts) reads its start from the
  literal at `0x600104A8` and its end (`0x62000000`) from `0x600104A4`. Changing the start to
  `0x60290988` gives 64 KB of SDRAM, `0x60280988`-`0x60290987`, that nothing else uses: no other
  literal in the image (main or fast code) points into it [code]; **[unit]**: the `motion-poly`
  patch runs with it (COMBO.md test 1). The other copy of `0x60280988`
  (`0x6012A2FC`, fast code `0x01004100`) is the startup stack top returned by RVCT
  `__user_initial_stackheap` (stack `0x60280788`-`0x60280988`), not the pool: leave it. This RAM
  is not zeroed at boot; `patches/combo/ram.c` zeroes it before calling the pool setup. Do not
  move the pool end instead: a table at `0x6007638E` lists SDRAM blocks up to `0x62000000`. The
  chain only uses the pool move to keep the pool off its image region; it needs no patch RAM.
- **Add-on region (`efx`, `fxcc`, `motion2`, `solo`, `fxfocus`; after v1.6).** `0x60290988`-`0x602A0987`
  (64 KB) above the 64 KB, with the RTOS pool start moved to `0x602A0988`. Its parts:
  `0x60290988` efx and fxcc (256 bytes), `0x60290A88` motion v2 (36 KB; its payload ends at
  `0x60298F1D`), `0x60299A88` free (24640 bytes; `ADDON_FREE`), `0x6029FAC8` the FM shaker (768 bytes; `FMHC_IMAGE`), `0x6029FDC8` the pads of the FM toms (64 bytes more than those of the clave; `FMTOM_IMAGE`), `0x6029FE08` the pad of the FM clave (64 bytes; `FMRS_IMAGE`), `0x6029FE48` the pads of the FM drums (64 bytes; `TONEPAD_IMAGE`), `0x6029FE88` USB MIDI timing (256 bytes; `USBMIDI_IMAGE`), `0x6029FF88` solo
  (1 KB; `SOLO_IMAGE`), `0x602A0388` FX focus (1 KB; `FXFOCUS_IMAGE`), `0x602A0788` free
  (512 bytes). Its patches have their own hook sites
  and are applied after any other build (`ADDON_IMAGE` in `tools/tr8patch.py`; DEVELOPING.md,
  "Code space"); when two patches of a build move the pool start, the higher one is kept. No
  literal in the image points into `0x60290000`-`0x602A2FFF`: of the 17 aligned words with a
  value in that range, none is read by a PC-relative load (16-bit `ldr rt, [pc]` or `ldr.w`)
  [code]. [unit, build 42 `motion-poly-chain-cond-kitlink-kitlock` + `efx-fxcc-midimon`, 2026-12-11: boots
  and every feature works (owner); the monitor reads the pool start `0x602A2988` and each code
  region equal to its payload; CC 103 is written from `0x60290A20`].
- **MIDI monitor region (`midimon`, [MIDIMON.md](MIDIMON.md)).** `0x602A0988`-`0x602A2987`
  (8 KB) above the add-on region, with the RTOS pool start moved to `0x602A2988` (literal at
  `0x600104A8`). Until v1.6 it was at `0x60290988`-`0x60292987` with the pool start at
  `0x60292988`: **[unit]** builds 18 and 19 (4 KB, pool start `0x60291988`), then builds 26-39
  (8 KB, version 2 with the trace) booted and ran there. The new address runs too (build 42,
  2026-12-11, above).
- **Other dead code** (static search, 2026-12-21): a function counts as used when a branch, a
  literal or a table word points at it or into it. About 18 KB in 214 functions are left, in
  small pieces; the largest is `0x60039E90`-`0x6003A77F` (2288 bytes) [hyp: unused; a pointer
  computed at run time is not seen]. Not worth it while the regions above have room.

### Space of the second processor (2026-12-28)

The image of `appB` ends at `0x6010662C`. Its RTOS memory pool starts at `0x6010D760` (words `0x6000443C` and `0x601017AC`); the word before the first one is `0x60800000`, the end of the pool [hyp], so about 7 MB.
andrdobr666 found that the start can move and put code at `0x60110000` (tr8-samples). Our patches do the same: the pool starts at `0x60111000`, `0x60112000` with the FM cymbals (4400 bytes of code with all five drums), or
`0x60114000` with the FM toms and zaps (at most 12428 bytes; `0x60113000` before the zaps).
Four minutes of play with all these drums pass with `0x60112000` [unit, build 68] and with `0x60113000` [unit, build 69].

**After the nine tones of a tom.** The tables of LT, MT and HT (`0x60039D60`, `0x60039DA8`, `0x60039DF0`) have nine program records, then nine records of 8 bytes of data, one for each tone. So a tone
number 10 to 13 that nothing checks reads the data record of tone 1 to 4 in the place of a program [code].

### Space budget (2026-12-21)

Static analysis of the stock v1.61 file and of build 50 (every add-on, `poly`, `chain`, `cond`,
`kitlink-kitlock` and the monitor). Nothing here was tried on the unit.

| Resource | Used | Free |
|---|---|---|
| Flash for `appA`, `0x30040` to `appB` at `0x280000` | 875,024 bytes compressed in build 50 (stock 679,159) | 1,549,744 bytes [code] |
| Flash for logs, below the user area | `0x3AE000`-`0x3DFFFF` (200 KB) | `0x2F4000`-`0x3ADFFF` (744 KB), after the end of `appB` (`0x2F3F41`). No literal of the application points there [code]; [hyp: nothing uses it]. To take a part, lower `KEEP_FROM`; flashing an older build erases that part |
| SDRAM pool (`0x60010368` allocates) | The allocations with a constant size are 4 to 136 bytes, and one of 33,176 bytes in the development loader [code] | Most of its 29 MB [hyp: the use at run time was not measured] |
| Second RTOS pool, TCM `0x20006250`-`0x2000BFFF` (`FUN_60010456` creates it) | No direct call and no pointer to its allocator `0x600103CA` was found [code] | 23,984 bytes [hyp] |

Room left inside the patch regions, in the fullest payloads: `cond` 4 bytes, `kitlink-kitlock`
124 bytes, `chain` 524 bytes, the dump cave with `motion-poly` about 1.3 KB in two parts. 45,056 bytes
of `cond`'s region are its table `cond_tab`, which is RAM only and could move to the pool.
The zeros between the stock image and `0x60281200` cost 162,723 bytes of compressed flash.

## 13. Open questions

1. Panel mode values 6 and 7; confirm 4 = KIT.
2. Where the step callback (+0x14) is installed.
3. Is the 16-step limit only in the application, or also in the sound engine (fast code, second
   processor)?
4. What runs on the second processor (`appB`) and over which link? It is the same chip as the
   main processor, a Roland ESC2 [unit]. Partly answered: it plays LT, MT, HT, RS, CH, OH, CC
   and RC, and the main processor sends it the parameter changes (section 10, "Knobs to
   sound-engine calls") [code]. The link is serial channel 0 (`0x40029C00`) with the DMA
   `0x40003000`, and it carries parameters, not notes (same section) [code].
   The notes go from DSP to DSP, words `600E`-`6015` (section 10, "The interface of a tone") [code].
   Both programs have wave servers that send PCM samples to the DSP (section 10, "Sample tones
   and the wave servers" and "The audio interrupt") [code; unit, andrdobr666].
9. ~~Which chip is the main processor?~~ Answered: two Roland ESC2 chips, read on the board
   (section 4, "Processor and peripherals"). [unit]
5. LED function arguments; display text lifetime and how to keep a message visible.
6. Button ids above 0x2B (START/STOP, PATTERN, ...). LAST STEP is 0x1A (section 9).
7. ~~The "grow the image" method (section 12) on a real unit.~~ Answered: the bar chain's
   `motion-poly-chain` build uses it and works on a real TR-8 ([CHAIN.md](CHAIN.md)). [unit]
8. MIDI: the receive path (`midi\task_midi_rx.cpp`) and whether external CCs take the same path
   as `FUN_60015906`.
10. Effects (section 6, "Effects"): what the value -1 means; whether the setup-mode KIT button writes System id `0x16`. Scatter: what
    the 0x124-byte type records hold.
11. ~~How does the DSP receive its code?~~ Answered: the ARM loads a program for each tone and delay
    type (section 10, "The DSP programs") [code]. Our own programs run on both chips: eight FM voices
    ([FMDRUMS.md](FMDRUMS.md)) [unit]. Open: which core runs the effects, how much of
    each core's time is free, and whether the instructions that our voices do not use do on the TR-8 what enorrmann measured. ARM code can also send audio samples, the
    wave servers do (section 10, "Sample tones and the wave servers") [code; unit, andrdobr666].
    What calls them is known: the audio interrupt of each program, one word per voice and per call,
    probably at 96 kHz (section 10, "The audio interrupt") [code; rate hyp]. Still open: the CPU
    clock and the CPU time left in each chip, and whether the DSP uses all 16 bits. The CPU time
    decides if an engine computed by the ARM is possible (section 4, "Limits for new sound engines").
12. The SysEx `F0 00 20 7F 20 7F cc` handler (section 10, "SysEx"): which host sends it, and what
    its mode changes. Its flags (`0x6007E060`, `0x6007E064`) are both 0 at rest on the unit
    (2026-12-05) [unit].
13. The sequencer word +0x28 (`0x6007E128`): `0x32` in all four SCALE settings with the internal
    clock, and also with an external MIDI clock (section 7) [unit]. Its meaning is still open.
14. ~~Does the TR-8 echo the CCs too?~~ Yes: everything received on DIN, on every channel
    (section 10, "Echo") [unit]. Still open: whether a setting turns the echo off.
15. ~~What do the hidden delay types 8-16 sound like?~~ Heard on the unit (2026-12-06,
    [EFX.md](EFX.md), "Hardware test") [unit, by ear]: 8 delay with a high-pass filter, 9 flanger,
    10 and 11 phasers, 12 not clear (tremolo or low-pass?), 13 distortion, 14 LFO filter, 16
    resonant high-pass filter (TIME = cutoff, FEEDBACK = resonance). Type 16 filters all the
    instruments, also those not sent to the delay: it is on the whole mix [unit, by ear]. Type 15
    sounds like a distortion or a bit crusher [unit, by ear]. Still open: where the delay block
    sits in the DSP chain.
