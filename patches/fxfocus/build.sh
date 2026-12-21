#!/bin/bash
# Rebuild payload.json (FX focus: fxfocus.c, docs/FXFOCUS.md). An add-on: its own hook sites and
# region. Needs clang + ld.lld (LLVM). The patcher does not.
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
HOOKS="fxf_ctl fxf_tick fxf_step_entry fxf_run_entry"
$CC -c fxfocus.c -o fxfocus.o
$LD -T link.ld --gc-sections -e fxf_ctl $(for h in $HOOKS; do echo -n "-u $h "; done) \
    fxfocus.o -o payload.elf
python3 -I ../../tools/elf2payload.py payload.elf $HOOKS fxf_step fxf_run fxf_arm fxf_live \
    fxf_ack > payload.json
rm -f fxfocus.o payload.elf
echo "payload.json updated"
