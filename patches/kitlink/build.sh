#!/bin/bash
# Rebuild the kit-link payload, then merge it with every other build's payload:
#
#   payload.json             kitlink alone
#   payload_<base>.json      kitlink + <base> (motion, poly, motion_poly, chain, ..., motion_poly_chain_cond)
#
# kitlink shares no hook site and no memory with the other patches (link.ld), so a combined
# payload is a plain union (tools/merge_payloads.py). Rebuild the other payloads first when they
# change. Needs clang + ld.lld (LLVM). The patcher itself does not.
set -euo pipefail
cd "$(dirname "$0")"
CC="clang --target=thumbv7m-none-eabi -mcpu=cortex-m3 -mthumb -Oz -ffreestanding -fno-builtin \
    -fno-common -ffunction-sections -fdata-sections -nostdlib -Wall -Wextra -flto -I../include"
SYMS="kitlink_tick kitlink_kit kitlink_ctl kitlink_pad kitlink_led"
$CC -c core.c -o core.o
$CC -c link.c -o link.o
$CC -c store.c -o store.o
ld.lld -T link.ld --gc-sections -e kitlink_tick $(printf -- '-u %s ' $SYMS kitlink_kit_c kitlink_ctl_c) core.o link.o store.o -o kitlink.elf
python3 -I ../../tools/elf2payload.py kitlink.elf $SYMS > payload.json
llvm-objdump -d --triple=thumbv7m kitlink.elf > kitlink.lst
rm -f core.o link.o store.o
merge() { python3 -I ../../tools/merge_payloads.py "payload_$1.json" payload.json "../$2"; }
merge motion                 motion/payload.json
merge poly                   poly/payload.json
merge motion_poly            combo/payload.json
merge chain                  chain/payload.json
merge motion_chain           chain/payload_motion.json
merge poly_chain             chain/payload_poly.json
merge motion_poly_chain      chain/payload_motion_poly.json
merge cond                   cond/payload.json
merge motion_cond            cond/payload_motion.json
merge poly_cond              cond/payload_poly.json
merge motion_poly_cond       cond/payload_motion_poly.json
merge chain_cond             cond/payload_chain.json
merge motion_chain_cond      cond/payload_motion_chain.json
merge poly_chain_cond        cond/payload_poly_chain.json
merge motion_poly_chain_cond cond/payload_motion_poly_chain.json
echo "payload*.json updated"
