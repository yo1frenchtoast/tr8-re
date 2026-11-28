#!/bin/bash
# Rebuild payload.json (conditional trigs: TAP + SCATTER dial, then TAP + pad).
# Needs clang + ld.lld (LLVM). The patcher itself does not.
set -euo pipefail
cd "$(dirname "$0")"
SYMS="cond_trig cond_run cond_press cond_release cond_dial cond_led4"
clang --target=thumbv7m-none-eabi -mcpu=cortex-m3 -mthumb -Oz -ffreestanding -fno-builtin \
      -fno-common -ffunction-sections -fdata-sections -nostdlib -Wall -Wextra -I../include \
      -c cond.c -o cond.o
ld.lld -T link.ld --gc-sections -e cond_trig $(printf -- '-u %s ' $SYMS) cond.o -o cond.elf
python3 -I ../../tools/elf2payload.py cond.elf $SYMS cond_tab cond_sel cond_state > payload.json
llvm-objdump -d --triple=thumbv7m cond.elf > cond.lst
rm -f cond.o
echo "payload.json updated"
