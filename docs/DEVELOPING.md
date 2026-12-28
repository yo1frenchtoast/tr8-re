# Writing your own TR-8 firmware feature

This guide shows how to add a feature to the TR-8 v1.61 firmware with the tools in this
repository. The motion recording patch (`patches/motion/`) is the worked example: read it next
to this guide. All firmware facts are in [FINDINGS.md](FINDINGS.md).

**Risk.** You flash your own code into an instrument. The boot loader and the updater are never
rewritten by an update, so a unit that does not start can be recovered with step [1] at
power-on ([UPDATE.md](UPDATE.md)). A power cut during the flash is the one case this does not
cover. Back up your patterns and kits first.

## 1. Tools

| Tool | For | Needed by |
|---|---|---|
| Python 3 | `tools/tr8fw.py`, `tools/tr8patch.py` | everyone |
| clang + ld.lld (LLVM, any recent version) | compile payloads for `thumbv7m` | patch authors |
| unicorn (`pip install -r requirements-dev.txt`) | emulation tests | patch authors |
| Ghidra (headless) | decompile the application (`tools/analyze.sh`) | research |
| llvm-objdump | disassembly: `llvm-objdump -d --triple=thumbv7m work/appA.elf` | research |

Get the original `tr8_sys_v161.zip` from Roland. Nothing from Roland is in this repository, and
nothing derived from it may be committed: `firmware/`, `work/` and `analysis/` are git-ignored.

```sh
mkdir -p firmware && unzip tr8_sys_v161.zip -d firmware
F=firmware/tr8_sys_v161/TR8_UPD.BIN
python3 -I tools/tr8fw.py info "$F"                 # modules, sums, trailer
python3 -I tools/tr8fw.py extract "$F" work         # work/appA.bin (+ .elf), boot, updater, appB
GHIDRA_HOME=/path/to/ghidra tools/analyze.sh work/appA.elf analysis/appA   # analysis/appA.c, .strings
llvm-objdump -d --triple=thumbv7m work/appA.elf > work/appA.dis
tests/run_all.sh "$F"                               # build every patch and run all tests
```

`analysis/appA.c` has every function as `//==== FUN_<addr> @ <addr>`; `analysis/appA.strings`
has each string with the functions that use it. Assert strings carry the original source file
names, which is the quickest way to find a subsystem.

## 2. How a patch works

```
original TR8_UPD.BIN ──► tr8patch.py ──► patched TR8_UPD.BIN ──► Roland updater (step [1])
                           │  1. check: trailer, module sums, SHA-256 of the application
                           │  2. replace a few 4-byte instructions ("sites")
                           │  3. copy the payload sections into free regions
                           │  4. recompress the application, fix size and byte-sum
                           └─ 5. re-check the output
```

A patch has three parts:

1. **Payload**: C code compiled for Cortex-M3 Thumb, linked at fixed addresses inside free
   regions of the application (`patches/<name>/link.ld`). `elf2payload.py` turns the linked ELF
   into `payload.json` (sections + the symbols the sites need). Users only need the JSON.
2. **Sites**: 4-byte instructions in the application that the patcher replaces, each with its
   original bytes (checked before writing). Usually a `bl` to a firmware function becomes a
   `bl` to your function, which then calls the original function itself.
3. **An entry in `PATCHES`** in `tools/tr8patch.py`: payload path, allowed regions, protected
   ranges, sites.

### The `bl` detour

The safest hook replaces a `bl FUN_x` with `bl my_function`. Your function receives the same
registers (r0-r3), so give it the same C signature as `FUN_x`, do your work, call `FUN_x`, and
return its result. The caller does not see a difference.

```c
#include "tr8_v161.h"

/* replaces "bl FUN_60013242" at 0x600138C8: every control event, before the firmware */
int my_knob(int screen, const int16_t *ev)        /* ev = {10, control id, value 0..255} */
{
    /* ... look at ev[1], ev[2] ... */
    return TR8_FN_SCREEN_EVENT(screen, ev);        /* the original call; return 1 to swallow */
}
```

```python
# tools/tr8patch.py
(0x600138C8, thumb_bl(0x600138C8, 0x60013242), "my_knob"),
```

Find a site in `work/appA.dis`; `thumb_bl(src, dst)` gives the bytes of `bl dst` at `src`, so the
patcher can verify them. Prefer sites where the firmware calls a function on the path you need
(event handlers, per-step functions) over patching inside a function body.

A call at the end of a function is often a tail call: `pop.w {..., lr}` then `b.w target`. Hook
it with a `b.w` of your own, never a `bl`, which would overwrite the restored `lr` and lose the
way back. The replacement `"b:my_fn"` writes `b.w my_fn`, and `thumb_bl(src, dst, link=False)`
gives the original bytes; `my_fn` then returns to the caller of the hooked function. Example: the
LAST STEP LED hook at `0x60016B56` (`patches/poly`, [POLY.md](POLY.md)).

### Compiling

`patches/motion/build.sh` is the template:

```sh
clang --target=thumbv7m-none-eabi -mcpu=cortex-m3 -mthumb -Os -ffreestanding -fno-builtin \
      -fno-common -ffunction-sections -fdata-sections -nostdlib -Wall -Wextra -I../include \
      -c my.c -o my.o
ld.lld -T link.ld --gc-sections -e my_entry -u my_other_entry my.o -o my.elf
python3 -I ../../tools/elf2payload.py my.elf my_entry my_other_entry > payload.json
```

Rules for payload code:

- No C library. Clang can still turn a large copy or zeroing loop into a `memset`/`memcpy`
  call; the link then fails with an undefined symbol. Write simpler loops or provide the function.
- Initialized globals (`.data`) and zeroed globals (`.bss`) work: the patcher writes their
  initial bytes into the image, and the application is reloaded from flash at every boot.
- Keep large tables in a separate section (the motion patch uses `.cave_b`) and place it in the
  linker script.
- Call firmware functions through pointers with the Thumb bit set (`(fn)0x60013243`).
  `patches/include/tr8_v161.h` defines the known ones.
- After a change, compare the listing (`llvm-objdump -d --triple=thumbv7m my.elf`) and check the
  sizes the patcher prints against the free regions.

### Code space

The developer dump cave holds 788 + 1838 bytes. The motion patch alone uses most of it; the
`motion-poly` patch moves all zeroed data to 64 KB of patch RAM taken from the RTOS pool
([COMBO.md](COMBO.md)) and leaves about 1.5 KB of code space. A single patch can make the same
move when its state does not fit: that is how the earlier eight-bar chain kept its 128-byte bar
index.

The **grow the image** method is now used by the chain and is the way to give a new feature its
own space without taking the cave from the others ([FINDINGS.md](FINDINGS.md) section 12):

1. Link the payload at `0x60281200`, above the firmware bss (`0x601264EC`-`0x60280987`, which the
   startup code zeroes) and above `motion-poly`'s patch RAM (`0x60280A00`-`0x60281183`). The link
   script is a single region, `patches/chain/link.ld`.
2. List the region in the patch spec's `allowed` bounds. `tr8patch.py` and the web flasher extend
   the application byte array with zeros when a payload lies beyond the current image end, then
   recompress it with the larger decompressed size. The boot loader decompresses any size up to
   its destination, so no loader change is needed.
3. Move the RTOS pool start literal (`0x600104A8`, `0x60280988` -> `0x60290988`) so the pool
   never covers the region. The existing startup zero-fill does not reach it.
4. Keep `.bss` in the region: the image is reloaded from flash at every boot, so it arrives
   zeroed. No `ram_init` hook is needed. A patch that needs RAM outside the image can still use
   patch RAM ([COMBO.md](COMBO.md)).

To combine such a patch with a cave patch, give each variant its own payload JSON that is the
union of the parts (`tools/merge_payloads.py`) and make its site list the union of the parts'
sites (`tools/tr8patch.py` `_merge_sites`; identical duplicates such as the pool literal are
allowed, conflicting ones are an error). Rebuild the parts first: the merged file is generated
from their payload JSONs.

**Add-on region.** `0x60290988`-`0x602A0988` (`ADDON_IMAGE` in `tools/tr8patch.py`), above the
64 KB that the other patches share, is for features with their own hook sites that combine with
every build without a merged payload: the patcher and the flasher apply the build, then the
add-on (`--patch <build> --patch efx-fxcc`; group `"addon"` in `site/patches.json`). Each add-on
moves the pool start to `0x602A0988`; when two patches of one build move it, `apply()` keeps the
higher start (`POOL_SITE`), in either order (`tests/check_addon.py`). `efx` and `fxcc` use its
first 256 bytes (`EFX_IMAGE`) and motion v2 the next 36 KB, up to `0x60299A87` (`MOTION2_IMAGE`).
Then 24640 bytes are free (`ADDON_FREE`, `0x60299A88`-`0x6029FAC7`), then come the FM shaker (768 bytes, `FMHC_IMAGE`), the pads of the FM toms (64 bytes more, `FMTOM_IMAGE`), the pad of the FM clave (64 bytes, `FMRS_IMAGE`), the pads of the FM drums (64 bytes, `TONEPAD_IMAGE`), USB MIDI timing (256 bytes, `USBMIDI_IMAGE`), solo (1 KB,
`SOLO_IMAGE`), FX focus (1 KB, `FXFOCUS_IMAGE`) and 512 free bytes. A new add-on takes its part from
the top of `ADDON_FREE`, below the FM shaker's part, so that motion v2 can still grow; lower the end of
`ADDON_FREE` in the same change.

**The second processor.** LT, MT, HT, RS, CH, OH, CC and RC play on it, from its own image (`appB`). A patch that changes it has a `"b"` part in its spec, with its own payload, `sites`, `allowed`
and `keep`; the patcher and the flasher then recompress both modules (`apply_all_b`, `site/tr8patch.js`). The method and the memory (code from `0x60110000`, the two words of the pool start moved
above it) are andrdobr666's, from tr8-samples. Never write the image's copy of the fast code (`0x600FE740`): the boot has copied it, and the RAM behind it is in use. `fmrs`, `fmhh`,
`fmcy` and `fmtom` do this (FMRS.md, FMHH.md, FMCY.md, FMTOM.md). They share the kit-load hook, the pad code and the memory, so each set of them is one patch (`_fm2` in `tools/tr8patch.py`; `patches/fmhh/build.py` builds all sets).

Data that must survive power off can go in unused pattern parameters, as the poly patch does
([POLY.md](POLY.md) "Storage"). A feature that needs neither method can use a new free region
(find dead code, replace its call sites with `nop.w`, keep its literal pools). Patches that use
the same region or disagree about a site cannot be combined.

The image-growth path works on a unit: the bar chain uses it, alone and combined with motion and
poly ([CHAIN.md](CHAIN.md) "Hardware check for the image build").

## 3. Firmware API

`patches/include/tr8_v161.h` lists every address with a confidence tag. The most useful:

| Need | Use | Notes |
|---|---|---|
| Is the sequencer playing? | `TR8_SEQ_RUNNING` | byte, 1 while playing [unit] |
| Current step | `TR8_SEQ_COUNTER` | the counter counts steps, 0..`TR8_SEQ_LAST` [unit] |
| Variation A/B | `TR8_SEQ_VARIATION` | 0 = A [unit] |
| Run code once per step | detour `bl FUN_6000978E` at `0x60009862` and `0x60009808` | runs twice per step: dedupe on the step number [unit] |
| See every control move | detour `bl FUN_60013242` at `0x600138C8` | before the screen and the global table [unit] |
| Move a control from code | `TR8_POST_CTRL(id, value)` | same event as the hardware; safe from the sequencer task [unit] |
| Is a button held? | `TR8_BTN_HELD(id)` | TR-REC 0x11, CLEAR 0x1C [unit] |
| Read the panel mode | `TR8_SETUP_GET(TR8_HMI_SETUP, 0, 0)` | 0 = TR-REC, 3 = INST REC |
| Set a sound parameter directly | `TR8_SEND_CC(0, cc, value)` | internal MIDI CC (FINDINGS section 10) |
| Read pattern data | `TR8_PTN_GET(obj, index, 0)` | step masks (FINDINGS section 6) |
| Show text | `TR8_DISPLAY_TEXT(0, "Hi ")` | the screen overwrites it later |

Control ids and names: [FINDINGS.md](FINDINGS.md) section 8. Buttons: section 9.

### Task context

The firmware is multi-task. The sequencer clock code (`FUN_6000989C` and the per-step functions)
must stay short and should not change HMI state directly. To act on the panel side from the
sequencer, post an event (`TR8_POST_CTRL`): the panel FIFO push is inside a critical section and
the panel task applies it with the normal code. The motion patch does exactly this.

**Know the task of every hook.** A patch with two or more hooks often has hooks in different
tasks, and then any state they share is shared between tasks. Before you write a hook, find which
task runs its site, and write it down in the patch document (a table: hook, site, task, tag).

| Site | Task | Tag |
|---|---|---|
| Per-step code, `bl FUN_6000978E` at `0x60009862` / `0x60009808` | sequencer | [unit] |
| Clock tick `FUN_6000989C` and everything it calls (`FUN_600095F0` on a wrap) | sequencer, and panel through `FUN_600099B6` (TAP + START/STOP while playing: restart from step 1, FINDINGS section 5) | [code] |
| Control event, `bl FUN_60013242` at `0x600138C8` | panel | [unit] |
| Global control table, `b.w FUN_60013F6A` at `0x600138D8` (the screen declined the move) | panel | [code] |
| Sequencer clock tick, `bl FUN_6000989C` at `0x600090D0` (the message loop, MIDI clock `0xF8`) | sequencer only | [code] |
| Step number to the engine, `bl 0x6004BCBE` at `0x60026374` in `FUN_600262F2` (before the hits) | sequencer; panel for a TAP restart | [code] |
| HMI dispatcher, screens, button press/release | panel | [code] |
| Mute gain, `b.w FUN_6000DF2A` at `0x6004C658` / `0x6004C684` (about 500 times a second, also stopped) | sequencer (FINDINGS.md "Mute gain mask") | [hyp] |

A function with more than one caller can run in more than one task: `FUN_600095F0` runs on a
wrap (sequencer) and on a start; check every caller before you assume one task.
`python3 -I tools/callgraph.py up 0x600095F0` prints the caller tree from your local disassembly,
and `refs` finds a function that is only reached through a pointer (a task table, a vtable).

**Priorities** (FINDINGS.md section 5, [code]): the sequencer task has priority 10 and the panel
task 15, and a lower number wins. The sequencer can therefore interrupt a panel-task payload
function at any instruction, and a sequencer-task function always runs to its end before the
panel task continues. Design shared state for that direction: the panel must leave every value
the sequencer reads consistent at every instruction (write the data first, then publish it with
one byte or word), while the sequencer may write several values in a row.

Not known yet (needs a `[code]` or `[unit]` answer before a patch depends on it):

- Whether a flash read through the mapping is safe while another task has a write session open
  (`FUN_600108AA` switches the chip to indirect mode, see FINDINGS.md). Because the sequencer can
  preempt the panel in the middle of a session, assume it is not.

Use these rules:

1. **Flash program and erase only in the panel task.** The raw primitives have no lock.
2. **No flash access from the sequencer task**, reads included. Read what the sequencer needs in
   the panel task, into RAM, before the sequencer needs it.
3. **No buffer or variable that two tasks write.** Give each task its own buffer. A value that
   one task writes and the other only reads must be one aligned word or byte, written last, after
   the data it describes.
4. **No flash access while the firmware writes its own data.** Its store runs in the system task
   (priority 20), which a panel-task payload can preempt in the middle of a write session. Skip
   the work while the byte `TR8_STORE_BUSY` is set and try again later, or sleep with
   `TR8_FN_DLY` until it clears, with a limit (FINDINGS.md section 6).
   Test: set the byte, check that the payload reads and writes nothing until it clears.

## 4. Testing

### Emulation (before every flash)

`tests/emu_motion.py` is the template. It loads the patched application into Unicorn at
`0x60000000`, replaces the firmware functions the payload calls with stubs that log their
arguments, writes the RAM state each scenario needs, and calls the payload functions.

Two kinds of tests are needed:

1. **Unit scenarios**: call your functions directly with chosen state.
2. **Integration**: run the **firmware's own code** that calls your hook (for example the event
   handler `0x60013892`), with only its far callees stubbed. This checks that your hook is on
   the path you think. The first motion prototype passed all unit scenarios and did nothing on
   the unit, because its hook was on a path normal play does not use.

`tests/run_all.sh TR8_UPD.BIN` builds every patch variant and runs all tests. It prints one line per
test group (the result, and the FAIL lines). `-v` prints every check; `-vv` adds the warnings
(build notes, Python warnings); `-vvv` adds each build command with its output and the time
after each group; `-vvvv` adds every shell command (`set -x`). To follow a long run from another
terminal: `tests/run_all.sh -v TR8_UPD.BIN > run.log 2>&1 &` then `tail -f run.log`.

The tests are grouped in **jobs** (a build with its tests; `--list` prints them with their
sections). The jobs run in parallel on 3/4 of the processors (`-j N` to change it; `-j 1` runs
one after the other and shows each line as it comes), at the lowest CPU and disk priority
(`SCHED_IDLE` and `ionice` idle; `--no-nice` for the normal priority), so that the desktop stays
smooth during a run. The output keeps the usual order: a job's lines appear
when it and the jobs before it have ended. Measured on 20 threads (i5-14600KF): 197 s with the
defaults, 180 s with `-j 20`, 1487 s with `-j 1`. A failed job does not stop the others: the run ends with
the list of failed jobs, exit 1. Each job's output is in `work/logs/<job>.log`, its start and end
times in `work/logs/<job>.time`. With `-v` and more, the lines of a job still come all at once when
it ends; use `-j 1` to see each line as it comes.

- `--only efx,fxcc` runs the jobs of these sections or names (globs work: `--only 'kitlock-*'`).
- `--changed main` runs the jobs that the files changed since `main` concern (commits, staged,
  unstaged and new files). A patch selects its tests, the combined builds that hold it and the
  web flasher check; `tr8patch.py`, `tr8fw.py`, the header and `run_all.sh` itself select all; a
  Markdown file selects the credits check. The map is the function `changed_sections` in
  `run_all.sh`: **a new patch, test or tool needs a line there**, or `--changed` misses it.
- Before a pull request or a release, run the whole suite (no `--only`, no `--changed`).

Rules for a new job: it writes only its own files (`work/TR8_UPD_<name>.BIN`, `work/<dir>`), and
never one that another job reads; an image that the web flasher must build the same is declared
with `site_ref`. The `site` job starts when every other job has ended and builds the reference
images that no job of the run built.

### Peripheral models

`tests/periph.py` has register models of the serial flash controller (with the 4 MB chip and its
window at `0x03000000`), the MIDI UART and the ROM function table at `0x02003000`. A test maps
them into Unicorn and runs the **firmware's own drivers** on them instead of stubbing the
drivers. `tests/emu_periph.py` does this for the flash read, erase and program functions, the
write session (`FUN_600108AA` ... `FUN_600108BA`), and the MIDI receive and transmit interrupts.
The flash model can cut the power halfway through an erase or a program (`cut_at`).
`tests/emu_chain.py` uses the flash model too: the bar chain's storage runs on the firmware's
drivers, with the protection, the dropped write and both kinds of power cut. A new patch that
stores data should do the same rather than stub `FUN_60003E54` and its neighbours.

The models follow our reading of the drivers. What the drivers do not show (the ROM routines,
the chip's protection and page behaviour) is marked [hyp] in `periph.py`. So a pass shows that the
firmware and the model agree, not that the unit behaves so.

### Limits of the emulation

The tests emulate the CPU only. A passing test does not prove that the unit works. These are
the gaps between the tests and a real TR-8, from the easiest to close to the hardest:

1. **No boot.** The test writes the RAM state by hand. A full boot needs the startup code, the
   fast-code copy to `0x01000300`, internal RAM, TCM and SDRAM ([FINDINGS.md](FINDINGS.md),
   section 4).
2. **No RTOS.** Firmware calls are stubs, so there is no task switch and no preemption. To run
   the real kernel (it is in the fast code), the emulator needs the Cortex-M exception model
   (NVIC, SVC, PendSV). Unicorn does not have it; Renode and QEMU do. The tick comes from a
   vendor timer, not from SysTick, so that timer needs a model too.
3. **No peripherals.** The processor is a Roland custom chip (ESC2) with no public datasheet
   ([FINDINGS.md](FINDINGS.md), "Processor and peripherals"). Each model (timers, ADC, buttons,
   display, LEDs, MIDI UART, SPI flash) must come from its driver in the fast code. The table
   of blocks in FINDINGS.md gives the known registers. The serial flash and the MIDI UART have
   models ("Peripheral models" above); the others do not.
4. **No second processor and no sound.** `appB` plays LT, MT, HT, RS, CH, OH, CC and RC, and the
   main processor sends it the parameter changes over serial channel 0 (`0x40029C00`) with the
   DMA `0x40003000` [code] ([FINDINGS.md](FINDINGS.md), section 10). The tests do not run it. At
   best, a model can record the commands that the main processor sends to it.
5. **No real timing.** No emulator here is cycle-accurate, so race windows differ from the unit.
   Preemption injected at random points finds more race bugs than exact timing does.
6. **No reference traces.** To show that an emulator behaves like the unit, compare it with
   traces from the unit: MIDI out, or the SPI flash bus on a logic analyser.

The tests on the unit (next section) cover these gaps. A test bench driven by MIDI (CCs, notes,
Start/Stop in; MIDI out and audio captured) can make them repeatable. Flashing stays manual,
because the updater needs step [1] held at power-on.

### On the unit

1. Flash ([UPDATE.md](UPDATE.md)), check that the unit starts and plays normally.
2. Test the feature with a short, written checklist.
3. If nothing happens, do not guess: build variants that remove conditions (`motion-diag`) or a
   probe that makes each link audible (`motion-probe`, `patches/motion/probe.c`). One flash per
   question.
   Better, when a MIDI interface is at hand: flash `<build>-midimon` and read the firmware's
   state and your patch's own variables over MIDI while the unit plays (`tools/midimon.py`,
   [MIDIMON.md](MIDIMON.md)). A measurement beats a guess from the sound: the motion patch had 8
   positions instead of 16 for three weeks, and the monitor showed it in one read of its table.
   Get the addresses of your variables with `llvm-nm` on your ELF. To find a firmware variable,
   run `tools/midimon.py --port <USB port 2> watch <ranges>` and change the value on the unit:
   the tool prints the bytes that change. To check a fact of FINDINGS.md that MIDI can reach,
   add a check to `tools/unitcheck.py` (it sends the MIDI, reads the RAM and compares), so that
   the `[unit]` tag has a test that anyone can run again.
4. Recover with step [1] at power-on and the original file whenever needed.
5. Record the result, even a failure, in the patch document ("History" in
   [MOTION.md](MOTION.md)) and update the confidence tags in FINDINGS.md.

### Beta builds

A new feature is developed on a branch `beta/<name>` (lower case, digits and `-`), not on `main`.
Users test it on their unit from its own web flasher before the merge:

1. Commit the feature with its `site/patches.json` (`tools/build_site.py`) and a
   `site/beta.json`: `{"title": {"en": ..., "fr": ...}, "issue": <number>, "features": [<ids>]}`.
   The listed features are ticked when the beta page opens.
2. Push the branch. `.github/workflows/beta.yml` starts `pages.yml` on `main` (only `main` can
   deploy to the `github-pages` environment). `tools/assemble_pages.py` publishes the stable
   flasher at the root and each `beta/*` branch at
   `https://yo1frenchtoast.github.io/tr8-re/beta/<name>/`. The stable page lists them under
   "Beta builds" (`#betas`), with a ribbon in the top right corner that links there while at
   least one beta exists. A beta page shows a banner with a link back.
3. Give the beta link and a written checklist in the reply on the issue.
4. Merge after a test on a unit. Delete `site/beta.json` in the merge, then delete the branch:
   the next deployment removes its page.

The beta page reads the payloads committed on the branch, so push again after every rebuild.

## 5. Lessons from the motion patch

- The decompiler can make a function look like the only path. Check the callers and the
  dispatchers: `FUN_6001446A` maps controls to parameters but is only used by some screens; the
  normal path is the HMI event handler and `FUN_60013F6A`.
- The per-step code runs twice per step.
- A fact can look confirmed because a feature "works" on the unit. The motion patch took the
  sequencer counter for half steps, and the tag said [unit] because motion worked: it worked
  with 8 positions instead of 16, and nobody heard the difference. The counter counts steps
  (MOTION.md, History 7). Tag a fact [unit] only when a test on the unit measures that fact.
- Your own posted events come back through your hook: filter the echo.
- Conditions taken from one code path (boot mode, knob redirect) can be wrong on another path.
  Remove what you cannot justify on the path you hook.
- The button-held bitmap (`FUN_60013168`) makes button combinations easy and was confirmed on the
  unit.

### Pitfalls found in review

- `VARI` (the panel variation) is 0 = A, 1 = B, **2 = A+B**. Do not reduce it with `& 1`, and do
  not write a 0/1 side back into it. Keep the panel setting and the side being played as two
  different values (`TR8_SEQ_VARI` and `TR8_SEQ_VARIATION` are two different words).
  Word 0 of the working copy (area 4 slot 0) is the same `VARI`: the firmware copies it to
  `TR8_SEQ_VARI` at every restart (`FUN_6000E0FE`). A load into the working copy that is not a
  side selection by the user (following playback, an expand) must put the old word 0 back, or A+B
  turns into one side at the next pass. Seen on the unit (chain, 2026-11-15). Test: play A+B
  through both sides with the panel loading each bar, and check that word 0 is still 2.
- When A+B plays two sequences one after the other, a bar index inside one side is not a position
  in the A+B sequence. Convert between them in one function, and test a start and a jump on the
  B side with VARI = 2.
- A value read from flash is not valid until its magic and its checksum are checked. Never use a
  field of an unchecked slot as an array index: an erased slot reads `0xFFFFFFFF`.
- When a patch stops redirecting a save, the data it stored before must not be loaded over the
  data the stock save now keeps: the next stock save would write the old data into the slot. Check
  the condition (for example "this pattern has a sequence") on every load path, not only on the
  save.
- `FUN_60003E54` (flash program) sends 256-byte page programs from the address it gets, not from
  page boundaries. A write that does not start on a 256-byte boundary and crosses a page end wraps
  inside the page on a standard SPI flash [hyp: chip not identified]. Keep each write inside one
  page, or start it on a page boundary. Test: `tests/emu_periph.py`, "page".
- A comment or a document that describes the code must change in the same commit as the code.
  Addresses, block counts and sizes in FINDINGS.md that no longer match the code mislead the next
  author and the reviewer.
- A hook that takes the place of a `bl` must hand on every register that the original callee
  reads, not only the ones that the call site sets just before the `bl`. Read the callee: r1-r3
  can still hold the caller's own arguments. The monitor's first `prm` hook kept r0 only, and the
  unit did not boot (MIDIMON.md, History). Test: an emulation test that stubs the callee checks
  r0-r3 and sp at its entry against the stock values (`tests/emu_midimon.py`, "kind 2").
- A value that the stock panel cannot give (a tone number, an effect type) can be put back to the default by
  the kit load. A limit table can exist twice: search the image for its values, not only for its address. Test: load a kit that holds the
  value, in emulation; on the unit, change the kit and turn the power off and on. (FM drums, build 61: `FUN_60051098`.)
- Say what a stored value does after a reflash **on each kind of unit**. The kit load has a check without the 7X7 and none with it, so "the kit plays tone 1" was true on the owner's unit only (FM drums of
  the second processor, found on 2026-12-28 after the beta). Test: run the stock kit load with the new value, in emulation, with Setup[5] at 0 and at 1.
- A drum voice gets other trigger strengths from the sequencer than from MIDI notes. Test: normal, accented and weak steps of a
  pattern, with ACCENT at both ends, against the stock tone. (FM bass drum, build 62; found by cold-inferno.)
- Two patches applied one after the other must not write the same free memory. The add-ons
  (group `"addon"`) combine with each other, so each one needs its own part of the add-on region
  (efx and fxcc share one part: they combine only as `efx-fxcc`). Until 2026-12-16 the patcher
  wrote `--patch efx --patch fxcc` without a word, fxcc's code over efx's; `apply_all` in
  `tools/tr8patch.py` and `build` in `site/tr8patch.js` now refuse it. Test:
  `tests/check_addon.py` and `tests/site_check.mjs`, "same free memory".

### Voices for the DSP

What the eight FM drums ([FMDRUMS.md](FMDRUMS.md)) taught us. The instruction set, the assembler and the emulator are [enorrmann](https://github.com/enorrmann)'s
([roland-plugout-reveng](https://github.com/enorrmann/roland-plugout-reveng), commit `83ead8f`, with `tools/dsp/emu_tr8.patch`); [cold-inferno](https://github.com/cold-inferno) gave the rules about hangs and triggers;
the way to add a tone on the second processor is [andrdobr666](https://github.com/andrdobr666)'s.

**The order of work**

1. Measure the stock tones of the instrument on the unit: level, length at both ends of DECAY, spectrum, and at least six velocities.
2. Read the interface of the tones in FINDINGS section 10: trigger, parameters, output, state cells, longest program, limit check. Choose the stock tone whose knob values suit the voice.
3. Make a model on the computer, write a sound file and let the owner listen. Nothing is built before that.
4. Write the voice, then run `tools/dsp/check_forms.py CLONE` and an emulator test (`tools/dsp/emu_*.py`).
5. Add the ARM code and its tests, the documents and the flasher card, run `tests/run_all.sh`, then give a build with the monitor.
6. On the unit: all 11 instruments, then the cases of step 1, tone changes while playing, four minutes of loaded play. The owner checks the sound, a kit change and a power cycle.

**Limits that we keep**

- The program is not longer than the longest stock program of the same instrument. The free time of a core is not known.
- State only in the cells that the stock tones of the instrument use. Two words for each value: the memory moves by one word per sample.
- No condition flags, no jumps, no reciprocal. Only instruction forms that one of Roland's 100 programs has.

**Mistakes that we made, and their test**

| Mistake | Effect | Test |
|---|---|---|
| `subxy a, b` is b - a, so `subxy r, r, #1` is 1 - r (made twice: snare, crash) | an envelope grows, or a knob does nothing | length at both ends of each knob |
| The two constants of a `mac_p1` can share bits; constants of 512 and more do not exist | wrong level or pitch, without a message | `check_forms.py` reads them back |
| A form that Roland never uses, such as `max` of two registers without a store | works in the emulator, unknown on the DSP | `check_forms.py` |
| `ph_*` with a middle register other than r3 | another operation is encoded | the emulator tests check the text |
| Another tone's values in the cells when the voice is loaded | a burst up to 19 times full scale, or a click | run with the cells full of 500, -500 and 37.3 |
| The limit before the amplitude and not after the mix | one very loud sample | the same test, from the first sample |
| A lower limit on the level of a hit | weak steps 8 to 15 dB wrong | triggers 0.5, 4, 12.25 and 36.5 |
| The velocity curve of another instrument (hi-hats and cymbals: 11 to 17 dB; RS: 38 dB) | weak hits much too quiet or too loud | measure the stock curve first |
| The peak as a measure of loudness | 5 dB wrong for the snare | loudest 100 ms with K-weighting |
| `.balign 16` in a payload whose region starts at a multiple of 8 | the linker moves the code by 8 bytes, but the payload keeps the old address | `patches/fmhc/build.py` compares the linked program and the record's address |
| A draw that compares the noise with a limit | too many or no grains if the real noise is not as in the emulator | noise of half the size and of another shape |
| Phase reset or a step in the envelope on a new hit | a click in a roll | hits every 60 to 125 ms with a long DECAY |

**On the unit**

- Read the panel mode (`0x60143DBC`), the kit and the pattern before a measurement, and give all of them back after it. Accept every mode: one script refused to start because the unit was in INST PLAY.
- Read the tone word after each pad press; do not trust the press.
- Never press pad 16 in INST: it steps a stored value of the instrument, and the third press can switch its sound off (FINDINGS section 10, "Pad 16 in INST"). Compare area 5 too when you check that the kit is unchanged.
- A note needs a gate of 20 ms. Record the TR-8's own USB audio, with the other instruments, reverb and delay at 0.
- The levels of the emulator and of the unit agree within about 1 dB for our voices. For some stock tones they do not: measure the stock on the unit.
- A test from the computer does not find a fault of the kit load at power-on. Ask for the power cycle.

## 6. Adding a patch: checklist

1. Find the hook sites and the state you need; write them down in FINDINGS.md with tags. For each
   hook, write down its task (section 3, "Task context").
2. Create `patches/<name>/` with the C file, `link.ld`, `build.sh` (copy from `motion`).
3. Add the `PATCHES` entry in `tools/tr8patch.py` (sites with original bytes, allowed regions,
   protected ranges).
4. Write `tests/emu_<name>.py` with unit and integration scenarios; add a job for it to
   `tests/run_all.sh` (`job`, and `site_ref` if the web flasher offers the build) and its files
   to `changed_sections` there (section 4, "Testing").
5. Write `docs/<NAME>.md`: use, behaviour, how it works, limitations, history. If the patch
   stores data, add the section 7 items.
6. Before a pull request, read section 7 (if the patch stores data), the pitfalls in section 5
   and [CLAUDE.md](../CLAUDE.md) "Review criteria": a review checks the same list.
7. Flash, test, record the result.
8. To offer it on the web flasher, add it to `SHOWN` in `tools/build_site.py` (several patches as one mod: `BUNDLES` in
   `tools/tr8patch.py`, and `features` in `SHOWN` so that the card has all their credits), and its line in the
   list (family and one short sentence, EN and FR) to `LINES`, run
   `python3 -I tools/build_site.py`, then `node tools/site_pages.mjs`, and commit `site/`. The second
   one writes what search engines read: the head and the static list of `site/index.html`, the
   French page `site/fr/index.html` (never edit it: the French texts are in `site/i18n.js`) and
   `site/sitemap.xml`. `tests/run_all.sh` checks that
   the site builds the same file as `tr8patch.py` (needs Node). For a new mod, or a new function of
   an existing one, add the release to `NEWS` in `tools/build_site.py`: the list shows a "New" tag
   for three releases, then the tag goes away by itself. Add a tutorial for a new feature
   to `site/tutorials.js` (English and French, taken from the "Use" section of its document), and
   update it when the gestures change. An animated tutorial is a scene in `site/scenes.js`, one
   per tutorial step, drawn by `site/panel.js` (our own schematic: no Roland picture or logo);
   change it with the gesture too, and `tests/scene_check.mjs` checks that it still matches.
   Pushing `site/` to `main` publishes it (`.github/workflows/pages.yml`).

**Combining with another patch.** Two patches that hook the same site cannot be merged as separate
payloads. Link them into one: the outer patch keeps the site and calls the inner one through a
macro (`NEXT_TRIGGER`, `NEXT_PRESS`...) that names the firmware when the patch is built alone. Run
each feature's own tests on every combined image, and check that both still work through the shared
hook (`patches/cond/build.sh`, [COMBO.md](COMBO.md) "With conditional trigs"). Data a feature keys
by something the other feature changes (a bar, a loop length) needs its own decision: write it
down in the patch document.

**Patch RAM** is not zeroed at boot. A table there needs a "loaded" flag in the zeroed image
data, checked by every reader in every task, and a test that fills the table with garbage before
the load.

**Credits.** A permanent rule of this project ([CLAUDE.md](../CLAUDE.md) "Permanent rule:
credits"). Every feature, idea or bug report that leads to a change names its author, as do code
and tests on a unit, with a link to their GitHub profile and to the issue or pull request. The
credit is put forward. Do it in the same change as the work:

1. add the entry to `tools/credits.py`, then run `python3 -I tools/build_site.py` and
   `node tools/site_pages.mjs` (the web flasher
   shows it on the feature's card);
2. [README.md](../README.md) "Credits", the first section;
3. the introduction of the patch document;
4. the [CHANGELOG.md](../CHANGELOG.md) entry, first under the feature's heading (it is also the
   release notes);
5. the reply on their issue or pull request.

Say what the person did and nothing more. Write a profile link, not an `@` mention, unless they
are to be notified. Never remove or shorten an existing credit. `tests/check_credits.py` checks
points 1 to 4. The repository owner's own ideas are not credited (the owner's choice,
2026-12-02).

**Releases.** A release is made only when a set of changes passed on the unit. Write its entry at
the top of [CHANGELOG.md](../CHANGELOG.md) (new features, fixes, what was checked on the unit),
set `RELEASE` in `tools/tr8patch.py`, run `python3 -I tools/build_site.py` and `node tools/site_pages.mjs` (the web flasher shows
the number from `site/patches.json`), run `tests/run_all.sh`, commit, then tag and publish:
`gh release create vX.Y --title "vX.Y" --notes-file <the CHANGELOG entry>`. Never attach a
`TR8_UPD.BIN` or any other file derived from Roland's: the release holds the sources only.

## 7. Patches that store data: the contract

A patch that keeps data across a power cycle (unused pattern parameters, or its own flash area)
must meet each rule below. Write in the patch document how it meets each one, and add an
emulation test for each rule that has a "Test" line.

1. **A power cut at any point loses nothing that was already stored.** This includes every step
   of a compaction or garbage collection. If live data is moved to a scratch area and its old
   place is erased, the boot scan must also read the scratch area.
   Test: stop the payload after each flash program and each erase, rescan, check every bar or
   value.
2. **A failed write changes no state in RAM.** Update the index, the "clean" hash and the write
   pointer only after the read-back confirms the write, so that the next save tries again. Show
   the failure to the user.
   Test: a flash that drops one program.
3. **Every slot is checked before use** (magic, checksum, the key it claims). Erased and torn
   slots are skipped everywhere, not only in the boot scan.
   Test: a block with erased and half-written slots, then a compaction of it.
4. **Sequence numbers survive their wrap.** Take the first valid entry as the starting point of
   the newest-entry search, not 0.
   Test: entries near 0x7FFF, 0x8000 and 0xFFFF.
5. **Flash program and erase run only in the panel task** (section 3).
6. **State what is lost, and when.** The patch document must say, for the patch's own data and for
   the stock data (patterns, kits), what happens on: a power cut, flashing the stock firmware,
   flashing another patch, and a firmware update. Note that the updater rewrites flash
   `0x30000`-`0x3DFFFF` (FINDINGS.md section 3), so any data stored there is erased by every
   update.
