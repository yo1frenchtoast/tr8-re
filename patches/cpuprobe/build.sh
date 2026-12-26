#!/bin/bash
# Rebuild payload.json (CPU probe, cpuprobe.c, docs/CPUPROBE.md).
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
clang --target=thumbv7m-none-eabi -mcpu=cortex-m3 -mthumb -O2 -ffreestanding -fno-builtin \
      -fno-common -ffunction-sections -fdata-sections -nostdlib -fno-unroll-loops -Wall -Wextra \
      -c cpuprobe.c -o cpuprobe.o
$LD -T cpuprobe.ld --gc-sections -e cp_audio -u cp_idle cpuprobe.o -o cpuprobe.elf
python3 -I ../../tools/elf2payload.py cpuprobe.elf cp_audio cp_idle cp_stat > payload.json
rm -f cpuprobe.o cpuprobe.elf
echo "payload.json updated"
