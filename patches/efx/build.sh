#!/bin/bash
# Rebuild payload_probe.json (hardware probe for issue #8, probe.c, docs/EFX.md).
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
      -c probe.c -o probe.o
$LD -T probe.ld --gc-sections -e efx_delay_type probe.o -o probe.elf
python3 -I ../../tools/elf2payload.py probe.elf efx_delay_type > payload_probe.json
rm -f probe.o
echo "payload_probe.json updated"
