#!/bin/bash
# Rebuild the conditional-trig payloads: alone and with each combination of the other features.
#
#   payload.json                    cond
#   payload_motion.json             cond + motion
#   payload_poly.json               cond + poly
#   payload_motion_poly.json        cond + motion + poly
#   payload_chain.json              cond + chain
#   payload_motion_chain.json       cond + chain + motion
#   payload_poly_chain.json         cond + chain + poly
#   payload_motion_poly_chain.json  cond + chain + motion + poly
#
# Poly and the chain call cond in the shared hooks (-DWITH_COND), so they are linked with it into
# one payload. Motion shares no hook with cond: its own payload is merged in, except with poly,
# where the two are linked together as in patches/combo. Rebuild ../motion first if its source
# changed. Needs clang + ld.lld (LLVM). The patcher itself does not.
set -euo pipefail
cd "$(dirname "$0")"
CC="clang --target=thumbv7m-none-eabi -mcpu=cortex-m3 -mthumb -Oz -ffreestanding -fno-builtin \
    -fno-common -ffunction-sections -fdata-sections -nostdlib -Wall -Wextra -I../include -I."
OBJDUMP=llvm-objdump

COND="cond_trig cond_run cond_press cond_release cond_dial cond_led4 cond_tick"
COND_DATA="cond_tab cond_sel cond_last cond_pass"
POLY="poly_trig poly_run poly_last poly_led poly_lsled poly_cursor poly_n"
CHAIN="chain_var chain_wrap chain_view chain_press chain_release chain_commit chain_led4 chain_pos chain_side chain_row chain_wrapping chain_swallow chain_sel chain_jump chain_play_bar chain_edit_bar"
MOTION="motion_knob motion_step m_last ram_init"

build() {   # suffix, link script, parts ("motion poly chain", any subset)
    local sfx=$1 script=$2 parts=" $3 " defs="" objs="" syms="$COND"
    local data="$COND_DATA"
    [[ $parts == *" poly "* ]] && defs="$defs -DWITH_POLY"
    [[ $parts == *" chain "* ]] && defs="$defs -DWITH_CHAIN"
    rm -f ./*.o
    $CC $defs -c cond.c -o cond.o
    $CC $defs -c store.c -o store.o
    if [[ $parts == *" motion "* ]]; then
        $CC -c ../motion/motion.c -o motion.o
        $CC -c ../combo/ram.c -o ram.o
        objs="$objs motion.o ram.o"
        syms="$syms $MOTION"
    fi
    if [[ $parts == *" poly "* ]]; then
        $CC -DWITH_COND -c ../poly/poly.c -o poly.o
        objs="$objs poly.o"
        syms="$syms $POLY"
    fi
    if [[ $parts == *" chain "* ]]; then
        $CC -fno-inline -DWITH_COND -DWITH_CHAIN -c ../chain/chain.c -o chain.o
        objs="$objs chain.o"
        syms="$syms $CHAIN"
    fi
    ld.lld -T $script --gc-sections -e cond_trig $(printf -- '-u %s ' $syms) $objs cond.o store.o -o cond$sfx.elf
    python3 -I ../../tools/elf2payload.py cond$sfx.elf $syms $data > payload$sfx.json
    $OBJDUMP -d --triple=thumbv7m cond$sfx.elf > cond$sfx.lst
    rm -f ./*.o
}

build ""                   link.ld      ""
build _poly                link_poly.ld "poly"
build _motion_poly         link_mpc.ld  "motion poly"
build _chain               link.ld      "chain"
build _poly_chain          link_poly.ld "poly chain"
build _motion_poly_chain   link_mpc.ld  "motion poly chain"
python3 -I ../../tools/merge_payloads.py payload_motion.json payload.json ../motion/payload.json
python3 -I ../../tools/merge_payloads.py payload_motion_chain.json payload_chain.json ../motion/payload.json
echo "payload*.json updated"
