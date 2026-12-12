#!/bin/bash
# Build every patch variant from an original v1.61 TR8_UPD.BIN and run all emulation tests.
#
#   tests/run_all.sh path/to/TR8_UPD.BIN
#
# Needs: Python 3 with unicorn (pip install -r requirements-dev.txt).
# Output files go to work/ (git-ignored).
set -euo pipefail
[ $# -eq 1 ] || { sed -n '2,7p' "$0"; exit 1; }
cd "$(dirname "$0")/.."
PY=${PYTHON:-python3}
mkdir -p work
run() {   # patch name, output dir, test script, extra test args
    local name=$1 dir=$2 test=$3; shift 3
    $PY -I tools/tr8patch.py "$IN" "work/TR8_UPD_${name//-/_}.BIN" --patch "$name" > /dev/null
    $PY -I tools/tr8fw.py extract "work/TR8_UPD_${name//-/_}.BIN" "work/$dir" > /dev/null
    printf '%-14s ' "$name"; $PY "tests/$test" "work/$dir/appA.bin" "$@" | tail -1
}
IN=$1
$PY -I tools/tr8patch.py "$IN" --check
$PY -I tools/tr8fw.py extract "$IN" work/patched_stock > /dev/null       # the stock image, for tests that compare
run motion       patched       emu_motion.py
run motion-mode  patched_mode  emu_motion.py --mode
run motion-diag  patched_diag  emu_motion.py --diag
run motion-probe patched_probe emu_probe.py
run poly       patched_poly  emu_poly.py
run chain      patched_chain emu_chain.py
run chain-probe patched_chain_probe emu_chain.py --payload patches/chain/payload_probe.json --probe
run midimon   patched_midimon emu_midimon.py
run motion-midimon patched_motion_midimon emu_midimon.py
printf '%-14s ' "  + motion";  $PY tests/emu_motion.py work/patched_motion_midimon/appA.bin | tail -1
printf '%-14s ' "  tool";      $PY -I tests/check_midimon_tool.py | tail -1
printf '%-14s ' "  unitcheck"; $PY -I tests/check_unitcheck.py | tail -1
printf '%-14s ' "  fxmeasure"; $PY -I tests/check_fxmeasure.py | tail -1
run efx      patched_efx   emu_efx_pads.py work/patched_stock/appA.bin
# The pad table chosen at build time (--efx-pick, and the web flasher's picker).
PICK=16,13,14,8,9,10,11,12
$PY -I tools/tr8patch.py "$IN" work/TR8_UPD_efx_pick.BIN --patch efx --efx-pick $PICK > /dev/null
$PY -I tools/tr8fw.py extract work/TR8_UPD_efx_pick.BIN work/patched_efx_pick > /dev/null
printf '%-14s ' "  + pick";    $PY tests/emu_efx_pads.py work/patched_efx_pick/appA.bin --pick $PICK | tail -1
run fxcc     patched_fxcc  emu_fxcc.py
run efx-fxcc patched_efx_fxcc emu_fxcc.py --efx
printf '%-14s ' "  + efx";     $PY tests/emu_efx_pads.py work/patched_efx_fxcc/appA.bin work/patched_stock/appA.bin --payload patches/fxcc/payload_efx_fxcc.json | tail -1
run efx-probe patched_efx_probe emu_efx.py
run efx-probe-midimon patched_efx_probe_midimon emu_midimon.py
printf '%-14s ' "  + efx";     $PY tests/emu_efx.py work/patched_efx_probe_midimon/appA.bin | tail -1
run motion-poly patched_combo emu_combo.py
printf '%-14s ' "  + motion";  $PY tests/emu_motion.py work/patched_combo/appA.bin --payload patches/combo/payload.json | tail -1
printf '%-14s ' "  + poly";    $PY tests/emu_poly.py   work/patched_combo/appA.bin --payload patches/combo/payload.json | tail -1
# The chain in the image combines with the cave patches: one payload, one set of hook sites.
run motion-chain patched_motion_chain emu_chain.py
printf '%-14s ' "  + motion";  $PY tests/emu_motion.py work/patched_motion_chain/appA.bin | tail -1
run poly-chain patched_poly_chain emu_chain.py
printf '%-14s ' "  + poly";    $PY tests/emu_poly.py work/patched_poly_chain/appA.bin | tail -1
run motion-poly-chain patched_mpc emu_chain.py
printf '%-14s ' "  + combo";   $PY tests/emu_combo.py work/patched_mpc/appA.bin --payload patches/chain/payload_motion_poly.json | tail -1
# Conditional trigs, alone and with each combination of the other features. Every build runs its
# own feature tests (the chain test has the scenarios with conditions per bar).
for base in "" motion poly motion-poly chain motion-chain poly-chain motion-poly-chain; do
    name=${base:+$base-}cond
    file=${base//-/_}
    payload=patches/cond/payload${file:+_$file}.json
    dir=patched_${name//-/_}
    run "$name" "$dir" emu_cond.py --payload "$payload"
    for t in motion poly chain combo; do
        case $t in
            combo) [[ $base == *motion-poly* ]] || continue ;;
            *)     [[ $base == *$t* ]] || continue ;;
        esac
        printf '%-14s ' "  + $t"; $PY "tests/emu_$t.py" "work/$dir/appA.bin" --payload "$payload" | tail -1
    done
done
# Kit linked to the pattern, alone and with every build above: its own test, then the tests of
# the features it is combined with, on the combined image with the merged payload.
run kitlink patched_kitlink emu_kitlink.py --payload patches/kitlink/payload.json
for base in motion poly motion-poly chain motion-chain poly-chain motion-poly-chain \
            cond motion-cond poly-cond motion-poly-cond chain-cond motion-chain-cond poly-chain-cond motion-poly-chain-cond; do
    name=$base-kitlink
    payload=patches/kitlink/payload_${base//-/_}.json
    dir=patched_${name//-/_}
    run "$name" "$dir" emu_kitlink.py --payload "$payload"
    for t in motion poly chain combo cond; do
        case $t in
            combo) [[ $base == *motion-poly* ]] || continue ;;
            *)     [[ $base == *$t* ]] || continue ;;
        esac
        printf '%-14s ' "  + $t"; $PY "tests/emu_$t.py" "work/$dir/appA.bin" --payload "$payload" | tail -1
    done
done
# Lock and recall, alone and with the pattern memory, then with every build above: the lock test,
# the pattern memory's test when it is there, and the tests of the features it is combined with.
for base in "" motion poly motion-poly chain motion-chain poly-chain motion-poly-chain \
            cond motion-cond poly-cond motion-poly-cond chain-cond motion-chain-cond poly-chain-cond motion-poly-chain-cond; do
    for feat in kitlock kitlink-kitlock; do
        name=${base:+$base-}$feat
        suffix=$([ $feat = kitlock ] && echo _lock || echo _both)
        payload=patches/kitlink/payload${suffix}${base:+_${base//-/_}}.json
        dir=patched_${name//-/_}
        run "$name" "$dir" emu_kitlock.py --payload "$payload"
        [ $feat = kitlink-kitlock ] && { printf '%-14s ' "  + kitlink"; $PY tests/emu_kitlink.py "work/$dir/appA.bin" --payload "$payload" | tail -1; }
        for t in motion poly chain combo cond; do
            case $t in
                combo) [[ $base == *motion-poly* ]] || continue ;;
                *)     [[ $base == *$t* ]] || continue ;;
            esac
            printf '%-14s ' "  + $t"; $PY "tests/emu_$t.py" "work/$dir/appA.bin" --payload "$payload" | tail -1
        done
    done
done
# The firmware's flash and MIDI drivers on the register models (tests/periph.py), stock and grown image
printf '%-14s ' "periph";      $PY tests/emu_periph.py work/patched/appA.bin | tail -1
printf '%-14s ' "  + mpc";     $PY tests/emu_periph.py work/patched_mpc/appA.bin | tail -1
# Credits are a permanent rule (CLAUDE.md)
printf '%-14s ' "credits";     $PY -I tests/check_credits.py | tail -1
# Web flasher: same output as tr8patch.py (needs Node 18+; skipped without it)
if command -v node > /dev/null; then
    printf '%-14s ' "scenes";      node tests/scene_check.mjs | tail -1
    $PY -I tools/build_site.py > /dev/null
    git diff --quiet site/patches.json 2> /dev/null || echo "note: site/patches.json changed, commit it with the payloads"
    printf '%-14s ' "site default"; node tests/site_default.mjs | tail -1
    printf '%-14s ' "site"; node tests/site_check.mjs "$IN" work/TR8_UPD_motion.BIN work/TR8_UPD_poly.BIN \
        work/TR8_UPD_motion_poly.BIN work/TR8_UPD_chain.BIN work/TR8_UPD_motion_chain.BIN \
        work/TR8_UPD_poly_chain.BIN work/TR8_UPD_motion_poly_chain.BIN \
        work/TR8_UPD_cond.BIN work/TR8_UPD_*_cond.BIN work/TR8_UPD_kitlink.BIN work/TR8_UPD_*_kitlink.BIN \
        work/TR8_UPD_kitlock.BIN work/TR8_UPD_*_kitlock.BIN work/TR8_UPD_efx.BIN work/TR8_UPD_fxcc.BIN work/TR8_UPD_efx_fxcc.BIN \
        "work/TR8_UPD_efx_pick.BIN:efx=efx-pick=$PICK" | tail -1
fi
