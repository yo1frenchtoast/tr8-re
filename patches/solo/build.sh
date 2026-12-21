#!/bin/bash
# Rebuild payload.json (solo: solo.c, docs/SOLO.md). An add-on: its own hook sites and region.
# Needs clang + ld.lld (LLVM). The patcher does not.
set -euo pipefail
cd "$(dirname "$0")"
LD=""
for c in ld.lld ld64.lld; do command -v $c >/dev/null && LD=$c && break; done
if [ -z "$LD" ]; then
    LLD=$(ls "$HOME"/.rustup/toolchains/*/lib/rustlib/*/bin/rust-lld 2>/dev/null | head -1)
    [ -n "$LLD" ] && LD="$LLD -flavor gnu"
fi
if [ -z "$LD" ]; then echo "need ld.lld (LLVM) or a Rust toolchain" >&2; exit 1; fi
CC="clang --target=thumbv7m-none-eabi -mcpu=cortex-m3 -mthumb -Oz -ffreestanding -fno-builtin
    -fno-common -ffunction-sections -fdata-sections -nostdlib -Wall -Wextra -I../include"
HOOKS="solo_press_play solo_release_play solo_exit_play solo_press_rec solo_release_rec
       solo_exit_rec solo_gain solo_led"
$CC -c solo.c -o solo.o
$LD -T link.ld --gc-sections -e solo_gain $(for h in $HOOKS; do echo -n "-u $h "; done) \
    solo.o -o payload.elf
python3 -I ../../tools/elf2payload.py payload.elf $HOOKS solo_mask solo_mode > payload.json
rm -f solo.o payload.elf
echo "payload.json updated"
