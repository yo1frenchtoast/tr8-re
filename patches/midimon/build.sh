#!/bin/bash
# Rebuild payload.json (MIDI monitor, midimon.c, docs/MIDIMON.md).
# Needs clang + ld.lld (LLVM). The patcher itself does not.
set -euo pipefail
cd "$(dirname "$0")"
LD=""
for c in ld.lld ld64.lld; do command -v $c >/dev/null && LD=$c && break; done
if [ -z "$LD" ]; then
    LLD=$(ls "$HOME"/.rustup/toolchains/*/lib/rustlib/*/bin/rust-lld 2>/dev/null | head -1)
    [ -n "$LLD" ] && LD="$LLD -flavor gnu"
fi
if [ -z "$LD" ]; then echo "need ld.lld (LLVM) or a Rust toolchain" >&2; exit 1; fi
clang --target=thumbv7m-none-eabi -mcpu=cortex-m3 -mthumb -Oz -ffreestanding -fno-builtin \
      -fno-common -ffunction-sections -fdata-sections -nostdlib -Wall -Wextra -I../include \
      -c midimon.c -o midimon.o
$LD -T midimon.ld --gc-sections -e midimon_sysex -u mm_tr_dsp -u mm_tr_prm -u mm_tr_txt -u mm_tr_eng midimon.o -o midimon.elf
python3 -I ../../tools/elf2payload.py midimon.elf midimon_sysex mm_tr_dsp mm_tr_prm mm_tr_txt mm_tr_eng mm_tr_e0 mm_tr_e1 mm_tr_e2 mm_tr_e3 mm_tr_e4 mm_tr_e5 mm_tr_e6 mm_tr_e7 mm_trace > payload.json
rm -f midimon.o midimon.elf
echo "payload.json updated"
