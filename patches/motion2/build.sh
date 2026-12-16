#!/bin/bash
# Rebuild payload.json (motion v2: motion2.c + store.c, docs/MOTION2.md). An add-on: its own
# hook sites and region, so no merged payloads. Needs clang + ld.lld (LLVM). The patcher does not.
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
    -fno-common -ffunction-sections -fdata-sections -nostdlib -Wall -Wextra -flto -I../include"
$CC -c motion2.c -o motion2.o
$CC -c store.c -o store.o
$LD -T link.ld --gc-sections -e m2_knob -u m2_step -u m2_press -u m2_release -u m2_tick \
    motion2.o store.o -o payload.elf
python3 -I ../../tools/elf2payload.py payload.elf m2_knob m2_step m2_press m2_release m2_tick \
    m_val m_mask m_base m_on m_last m_hold m_pend > payload.json
rm -f motion2.o store.o payload.elf
echo "payload.json updated"
