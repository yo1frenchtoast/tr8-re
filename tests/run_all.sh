#!/bin/bash
# Build every patch variant from an original v1.61 TR8_UPD.BIN and run all emulation tests.
#
#   tests/run_all.sh [-v | -vv | -vvv | -vvvv] path/to/TR8_UPD.BIN
#
#   (none)  one line per test group: its result (ALL PASS or FAILED), and the FAIL lines
#   -v      every check of every group (each PASS and FAIL line)
#   -vv     warning: also the warnings and notes of the build steps, and Python warnings
#   -vvv    info: also each build and extract command with its whole output (sections, hook
#           sites), and the time since the start after each group
#   -vvvv   debug: also every shell command as it runs (set -x)
#
# Needs: Python 3 with unicorn (pip install -r requirements-dev.txt).
# Output files go to work/ (git-ignored). To watch a run from another terminal, send its output
# to a file and follow it: tests/run_all.sh -v TR8_UPD.BIN > run.log 2>&1 & tail -f run.log
set -euo pipefail
V=0 IN=
for a in "$@"; do
    case $a in
        -v) V=1 ;; -vv) V=2 ;; -vvv) V=3 ;; -vvvv) V=4 ;;
        -*) sed -n '2,16p' "$0"; exit 1 ;;
        *)  [ -z "$IN" ] || { sed -n '2,16p' "$0"; exit 1; }; IN=$a ;;
    esac
done
[ -n "$IN" ] || { sed -n '2,16p' "$0"; exit 1; }
cd "$(dirname "$0")/.."
PY=${PYTHON:-python3}
mkdir -p work
(( V >= 2 )) && export PYTHONWARNINGS=default
(( V >= 4 )) && set -x
show() {  # a test's output: the last line (the result) and the FAIL lines; every line with -v
    if (( V == 0 )); then
        awk '/^FAIL/ { fails = fails "    " $0 "\n" } { last = $0 } END { printf "%s\n%s", last, fails }'
    else
        echo; sed 's/^/    /'
        (( V >= 3 )) && echo "    ($SECONDS s since the start)"
    fi
    return 0
}
quiet() {  # a build step: silent; its warnings with -vv; the command and its output with -vvv
    if (( V >= 3 )); then
        echo "  \$ $*"; "$@" | sed 's/^/      /'
    elif (( V == 2 )); then
        "$@" | { grep -iE 'warn|note|deprecat' || true; } | sed "s|^|  warning ($(basename "$3")): |"
    else
        "$@" > /dev/null
    fi
}
run() {   # patch name, output dir, test script, extra test args
    local name=$1 dir=$2 test=$3; shift 3
    quiet $PY -I tools/tr8patch.py "$IN" "work/TR8_UPD_${name//-/_}.BIN" --patch "$name"
    quiet $PY -I tools/tr8fw.py extract "work/TR8_UPD_${name//-/_}.BIN" "work/$dir"
    printf '%-14s ' "$name"; $PY "tests/$test" "work/$dir/appA.bin" "$@" | show
}
$PY -I tools/tr8patch.py "$IN" --check
quiet $PY -I tools/tr8fw.py extract "$IN" work/patched_stock       # the stock image, for tests that compare
run motion       patched       emu_motion.py
run motion-mode  patched_mode  emu_motion.py --mode
run motion-diag  patched_diag  emu_motion.py --diag
run motion-probe patched_probe emu_probe.py
run poly       patched_poly  emu_poly.py
run chain      patched_chain emu_chain.py
run chain-probe patched_chain_probe emu_chain.py --payload patches/chain/payload_probe.json --probe
run midimon   patched_midimon emu_midimon.py
run motion-midimon patched_motion_midimon emu_midimon.py
printf '%-14s ' "  + motion";  $PY tests/emu_motion.py work/patched_motion_midimon/appA.bin | show
printf '%-14s ' "  tool";      $PY -I tests/check_midimon_tool.py | show
printf '%-14s ' "  unitcheck"; $PY -I tests/check_unitcheck.py | show
printf '%-14s ' "  fxmeasure"; $PY -I tests/check_fxmeasure.py | show
run efx      patched_efx   emu_efx_pads.py work/patched_stock/appA.bin
# The pad table chosen at build time (--efx-pick, and the web flasher's picker).
PICK=16,13,14,8,9,10,11,12
quiet $PY -I tools/tr8patch.py "$IN" work/TR8_UPD_efx_pick.BIN --patch efx --efx-pick $PICK
quiet $PY -I tools/tr8fw.py extract work/TR8_UPD_efx_pick.BIN work/patched_efx_pick
printf '%-14s ' "  + pick";    $PY tests/emu_efx_pads.py work/patched_efx_pick/appA.bin --pick $PICK | show
run fxcc     patched_fxcc  emu_fxcc.py
run efx-fxcc patched_efx_fxcc emu_fxcc.py --efx
printf '%-14s ' "  + efx";     $PY tests/emu_efx_pads.py work/patched_efx_fxcc/appA.bin work/patched_stock/appA.bin --payload patches/fxcc/payload_efx_fxcc.json | show
# The add-ons in their own region combine with every build: the add-on's tests and the build's own
# tests on the combined image (two --patch, file TR8_UPD_<build>__<add-on>.BIN).
printf '%-14s ' "addon";       $PY -I tests/check_addon.py "$IN" | show
# Motion v2 (an add-on), alone and on the fullest build without motion v1, with efx-fxcc
run motion2 patched_motion2 emu_motion2.py
f=poly_chain_cond_kitlink_kitlock__efx_fxcc__motion2 dir=patched_$f
quiet $PY -I tools/tr8patch.py "$IN" "work/TR8_UPD_$f.BIN" --patch poly-chain-cond-kitlink-kitlock --patch efx-fxcc --patch motion2
quiet $PY -I tools/tr8fw.py extract "work/TR8_UPD_$f.BIN" "work/$dir"
printf '%-14s ' "poly-chain-cond-kitlink-kitlock + efx-fxcc + motion2"; echo
printf '%-14s ' "  motion2";   $PY tests/emu_motion2.py "work/$dir/appA.bin" | show
printf '%-14s ' "  fxcc";      $PY tests/emu_fxcc.py "work/$dir/appA.bin" --efx | show
p=patches/kitlink/payload_both_poly_chain_cond.json
printf '%-14s ' "  kitlock";   $PY tests/emu_kitlock.py "work/$dir/appA.bin" --payload $p | show
printf '%-14s ' "  kitlink";   $PY tests/emu_kitlink.py "work/$dir/appA.bin" --payload $p | show
printf '%-14s ' "  cond";      $PY tests/emu_cond.py "work/$dir/appA.bin" --payload $p | show
for base in motion motion-poly motion-poly-chain-cond-kitlink-kitlock; do
    f=${base//-/_}__efx_fxcc dir=patched_${base//-/_}__efx_fxcc
    quiet $PY -I tools/tr8patch.py "$IN" "work/TR8_UPD_$f.BIN" --patch "$base" --patch efx-fxcc
    quiet $PY -I tools/tr8fw.py extract "work/TR8_UPD_$f.BIN" "work/$dir"
    printf '%-14s ' "$base + efx-fxcc"; echo
    printf '%-14s ' "  fxcc";      $PY tests/emu_fxcc.py "work/$dir/appA.bin" --efx | show
    printf '%-14s ' "  efx";       $PY tests/emu_efx_pads.py "work/$dir/appA.bin" --payload patches/fxcc/payload_efx_fxcc.json | show
    case $base in
        motion)      printf '%-14s ' "  motion"; $PY tests/emu_motion.py "work/$dir/appA.bin" | show ;;
        motion-poly) printf '%-14s ' "  combo";  $PY tests/emu_combo.py "work/$dir/appA.bin" --payload patches/combo/payload.json | show ;;
        *)           p=patches/kitlink/payload_both_motion_poly_chain_cond.json
                     printf '%-14s ' "  kitlock"; $PY tests/emu_kitlock.py "work/$dir/appA.bin" --payload $p | show
                     printf '%-14s ' "  kitlink"; $PY tests/emu_kitlink.py "work/$dir/appA.bin" --payload $p | show
                     printf '%-14s ' "  cond";    $PY tests/emu_cond.py "work/$dir/appA.bin" --payload $p | show ;;
    esac
done
run efx-probe patched_efx_probe emu_efx.py
run efx-probe-midimon patched_efx_probe_midimon emu_midimon.py
printf '%-14s ' "  + efx";     $PY tests/emu_efx.py work/patched_efx_probe_midimon/appA.bin | show
run motion-poly patched_combo emu_combo.py
printf '%-14s ' "  + motion";  $PY tests/emu_motion.py work/patched_combo/appA.bin --payload patches/combo/payload.json | show
printf '%-14s ' "  + poly";    $PY tests/emu_poly.py   work/patched_combo/appA.bin --payload patches/combo/payload.json | show
# The chain in the image combines with the cave patches: one payload, one set of hook sites.
run motion-chain patched_motion_chain emu_chain.py
printf '%-14s ' "  + motion";  $PY tests/emu_motion.py work/patched_motion_chain/appA.bin | show
run poly-chain patched_poly_chain emu_chain.py
printf '%-14s ' "  + poly";    $PY tests/emu_poly.py work/patched_poly_chain/appA.bin | show
run motion-poly-chain patched_mpc emu_chain.py
printf '%-14s ' "  + combo";   $PY tests/emu_combo.py work/patched_mpc/appA.bin --payload patches/chain/payload_motion_poly.json | show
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
        printf '%-14s ' "  + $t"; $PY "tests/emu_$t.py" "work/$dir/appA.bin" --payload "$payload" | show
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
        printf '%-14s ' "  + $t"; $PY "tests/emu_$t.py" "work/$dir/appA.bin" --payload "$payload" | show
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
        [ $feat = kitlink-kitlock ] && { printf '%-14s ' "  + kitlink"; $PY tests/emu_kitlink.py "work/$dir/appA.bin" --payload "$payload" | show; }
        for t in motion poly chain combo cond; do
            case $t in
                combo) [[ $base == *motion-poly* ]] || continue ;;
                *)     [[ $base == *$t* ]] || continue ;;
            esac
            printf '%-14s ' "  + $t"; $PY "tests/emu_$t.py" "work/$dir/appA.bin" --payload "$payload" | show
        done
    done
done
# The firmware's flash and MIDI drivers on the register models (tests/periph.py), stock and grown image
printf '%-14s ' "periph";      $PY tests/emu_periph.py work/patched/appA.bin | show
printf '%-14s ' "  + mpc";     $PY tests/emu_periph.py work/patched_mpc/appA.bin | show
# Credits are a permanent rule (CLAUDE.md)
printf '%-14s ' "credits";     $PY -I tests/check_credits.py | show
# Web flasher: same output as tr8patch.py (needs Node 18+; skipped without it)
if command -v node > /dev/null; then
    printf '%-14s ' "scenes";      node tests/scene_check.mjs | show
    printf '%-14s ' "site pick";   node tests/site_pick.mjs | show
    quiet $PY -I tools/build_site.py
    git diff --quiet site/patches.json 2> /dev/null || echo "note: site/patches.json changed, commit it with the payloads"
    printf '%-14s ' "site"; node tests/site_check.mjs "$IN" work/TR8_UPD_motion.BIN work/TR8_UPD_poly.BIN \
        work/TR8_UPD_motion_poly.BIN work/TR8_UPD_chain.BIN work/TR8_UPD_motion_chain.BIN \
        work/TR8_UPD_poly_chain.BIN work/TR8_UPD_motion_poly_chain.BIN \
        work/TR8_UPD_cond.BIN work/TR8_UPD_*_cond.BIN work/TR8_UPD_kitlink.BIN work/TR8_UPD_*_kitlink.BIN \
        work/TR8_UPD_kitlock.BIN work/TR8_UPD_*_kitlock.BIN work/TR8_UPD_efx.BIN work/TR8_UPD_fxcc.BIN work/TR8_UPD_efx_fxcc.BIN \
        "work/TR8_UPD_efx_pick.BIN:efx=efx-pick=$PICK" work/TR8_UPD_*__efx_fxcc.BIN | show
fi
