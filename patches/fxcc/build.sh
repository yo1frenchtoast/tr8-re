#!/bin/bash
# Rebuild payload.json (effects by MIDI CC, fxcc.c) and payload_efx_fxcc.json (with the hidden
# delay types, ../efx/efx.c); docs/FXCC.md. Needs clang + ld.lld (LLVM). The patcher does not.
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
$CC -c fxcc.c -o fxcc.o
$CC -c ../efx/efx.c -o efx.o
$LD -T ../efx/efx.ld --gc-sections -e fxcc_receive fxcc.o -o fxcc.elf
python3 -I ../../tools/elf2payload.py fxcc.elf fxcc_receive > payload.json
$LD -T ../efx/efx.ld --gc-sections -e fxcc_receive -u efx_delay_type fxcc.o efx.o -o efx_fxcc.elf
python3 -I ../../tools/elf2payload.py efx_fxcc.elf fxcc_receive efx_delay_type efx_pick > payload_efx_fxcc.json
rm -f fxcc.o efx.o fxcc.elf efx_fxcc.elf
echo "payload.json and payload_efx_fxcc.json updated"
