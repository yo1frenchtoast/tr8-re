#!/bin/bash
# Rebuild the pattern state payloads, then merge each with every other build's payload:
#
#   payload.json                  pattern memory (core + link.c)          patch "kitlink"
#   payload_lock.json             lock and recall (core + lock.c)         patch "kitlock"
#   payload_both.json             both (core + link.c + lock.c)           patch "kitlink-kitlock"
#   payload[_lock|_both]_<base>.json   the same + <base> (motion, poly, ..., motion_poly_chain_cond)
#
# The core shares no hook site and no memory with the other patches (link.ld), so a combined
# payload is a plain union (tools/merge_payloads.py). Rebuild the other payloads first when they
# change. Needs clang + ld.lld (LLVM). The patcher itself does not.
#
# Built with link-time optimization (-flto): the core's helpers are inlined into the features as
# if they were one file. The naked hook stubs call kitlink_kit_c and kitlink_ctl_c from inline
# assembly, which LTO does not see, so they are kept with -u.
set -euo pipefail
cd "$(dirname "$0")"
CC="clang --target=thumbv7m-none-eabi -mcpu=cortex-m3 -mthumb -Oz -ffreestanding -fno-builtin \
    -fno-common -ffunction-sections -fdata-sections -nostdlib -Wall -Wextra -flto -I../include"
BASES="motion:motion/payload.json poly:poly/payload.json motion_poly:combo/payload.json
       chain:chain/payload.json motion_chain:chain/payload_motion.json
       poly_chain:chain/payload_poly.json motion_poly_chain:chain/payload_motion_poly.json
       cond:cond/payload.json motion_cond:cond/payload_motion.json poly_cond:cond/payload_poly.json
       motion_poly_cond:cond/payload_motion_poly.json chain_cond:cond/payload_chain.json
       motion_chain_cond:cond/payload_motion_chain.json poly_chain_cond:cond/payload_poly_chain.json
       motion_poly_chain_cond:cond/payload_motion_poly_chain.json"

# build <payload prefix> <KL_LINK> <KL_LOCK> <sources...>
build() {
    local out=$1 link=$2 lock=$3; shift 3
    local syms="kitlink_tick kitlink_kit kitlink_ctl" objs=""
    [ "$link" = 1 ] && syms="$syms kitlink_pad kitlink_led"
    for src in "$@"; do
        $CC -DKL_LINK=$link -DKL_LOCK=$lock -c "$src" -o "${src%.c}.o"
        objs="$objs ${src%.c}.o"
    done
    ld.lld -T link.ld --gc-sections -e kitlink_tick $(printf -- '-u %s ' $syms kitlink_kit_c kitlink_ctl_c) \
        $objs -o "$out.elf"
    python3 -I ../../tools/elf2payload.py "$out.elf" $syms > "$out.json"
    llvm-objdump -d --triple=thumbv7m "$out.elf" > "$out.lst"
    rm -f $objs
    for b in $BASES; do
        python3 -I ../../tools/merge_payloads.py "${out}_${b%%:*}.json" "$out.json" "../${b#*:}"
    done
    printf '%-14s ' "$out"; size "$out.elf" | tail -1
}
build payload      1 0 core.c link.c store.c
build payload_lock 0 1 core.c lock.c store.c
build payload_both 1 1 core.c link.c lock.c store.c
echo "payload*.json updated"
