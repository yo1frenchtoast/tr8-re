#!/bin/bash
# Build every patch variant from an original v1.61 TR8_UPD.BIN and run all emulation tests.
#
#   tests/run_all.sh [options] path/to/TR8_UPD.BIN
#   tests/run_all.sh --list [--only LIST | --changed REF]
#
#   (none)  one line per test group: its result (ALL PASS or FAILED), and the FAIL lines
#   -v      every check of every group (each PASS and FAIL line)
#   -vv     warning: also the warnings and notes of the build steps, and Python warnings
#   -vvv    info: also each build and extract command with its whole output (sections, hook
#           sites), and the time since the start after each group
#   -vvvv   debug: also every shell command as it runs (set -x)
#   -j N    run N jobs at once (default: 3/4 of the processors, so that the desktop keeps whole
#           cores and its turbo: 20 threads -> 15). A job is a test group with its sub-groups.
#           Its output is shown in the usual order, as soon as it and the jobs before it have
#           ended. -j 1 runs the jobs one after the other, each line as it comes.
#   --only LIST    only these jobs: a comma-separated list of job names, globs on job names
#           ('kitlock-*') or sections (motion, motion2, solo, fxfocus, usbmidi, poly, chain, cond, kitlink, kitlock, efx,
#           fxcc, addon, midimon, cpuprobe, fmbd, fmsd, fmrs, fmhh, fmcy, fmtom, combo, probe, periph, tools, credits, site)
#   --changed REF  only the jobs that concern the files changed since REF (commits, staged,
#           unstaged and new files). The function changed_sections below maps a file to its
#           sections; a file that every build uses (tr8patch.py, the header...) selects all.
#           With --only too, --only wins.
#   --list  print the jobs that would run, with their sections, and stop
#   --no-nice  normal priority. By default the jobs run at the lowest CPU and disk priority
#           (SCHED_IDLE, ionice idle), so that the desktop stays smooth: they get only the CPU
#           time that no other program wants.
#
# A failed job does not stop the others: the run ends with the list of failed jobs and exit 1.
# Needs: Python 3 with unicorn (pip install -r requirements-dev.txt).
# Output files go to work/ (git-ignored); each job's output to work/logs/<job>.log, its exit
# status to <job>.rc and its start and end times (seconds) to <job>.time. To watch
# a run from another terminal, send its output to a file and follow it:
#   tests/run_all.sh -v TR8_UPD.BIN > run.log 2>&1 & tail -f run.log
set -euo pipefail
usage() { awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "$0"; exit 1; }
V=0 IN='' NJ=$(( $(nproc 2> /dev/null || echo 1) * 3 / 4 )) ONLY='' CHANGED='' LIST=0 NICE=1
(( NJ > 0 )) || NJ=1   # one processor: 3/4 of it is 0
while (( $# )); do
    case $1 in
        -v) V=1 ;; -vv) V=2 ;; -vvv) V=3 ;; -vvvv) V=4 ;;
        -j) NJ=${2:-x}; shift ;; -j*) NJ=${1#-j} ;;
        --only) ONLY=${2:-}; shift ;; --only=*) ONLY=${1#*=} ;;
        --changed) CHANGED=${2:-}; shift ;; --changed=*) CHANGED=${1#*=} ;;
        --list) LIST=1 ;;
        --no-nice) NICE=0 ;;
        -*) usage ;;
        *)  [ -z "$IN" ] || usage; IN=$1 ;;
    esac
    shift || usage
done
[[ $NJ =~ ^[1-9][0-9]*$ ]] || usage
[ -n "$IN" ] || (( LIST )) || usage
cd "$(dirname "$0")/.."
PY=${PYTHON:-python3}
(( V >= 2 )) && export PYTHONWARNINGS=default

# ---------------------------------------------------------------------------------------------
# Helpers used inside the jobs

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
build() { # output file (work/TR8_UPD_<x>.BIN), extract dir (work/<dir>), tr8patch.py arguments
    local file=$1 dir=$2; shift 2
    quiet $PY -I tools/tr8patch.py "$IN" "$file" "$@"
    quiet $PY -I tools/tr8fw.py extract "$file" "$dir"
}
run() {   # patch name, output dir, test script, extra test args
    local name=$1 dir=$2 test=$3; shift 3
    build "work/TR8_UPD_${name//-/_}.BIN" "work/$dir" --patch "$name"
    printf '%-14s ' "$name"; $PY "tests/$test" "work/$dir/appA.bin" "$@" | show
}
also() {  # label, test script, test args: one more test on an image already built
    local label=$1 test=$2; shift 2
    printf '%-14s ' "  + $label"; $PY "tests/$test" "$@" | show
}
plus() {  # the tests of the features that a combined build holds: base, dir, payload, features
    local base=$1 dir=$2 payload=$3 t; shift 3
    for t in "$@"; do
        case $t in
            combo) [[ $base == *motion-poly* ]] || continue ;;
            *)     [[ $base == *$t* ]] || continue ;;
        esac
        also "$t" "emu_$t.py" "work/$dir/appA.bin" --payload "$payload"
    done
}

# ---------------------------------------------------------------------------------------------
# The jobs. job NAME "SECTIONS" COMMAND...: the command runs in its own process, so jobs must not
# write the same file; the sections select it (--only, --changed). site_ref FILE ARGS...: an image
# that the web flasher must build the same (job "site"), and the tr8patch.py arguments that build it.

J_NAME=() J_TAGS=() J_CMD=() S_FILE=() S_ARGS=()
job() { J_NAME+=("$1"); J_TAGS+=("$2"); shift 2; J_CMD+=("$*"); }
site_ref() { S_FILE+=("$1"); shift; S_ARGS+=("$*"); }
feats() { echo "${1//-/ }"; }   # the sections of a build name: motion-poly -> motion poly

PICK=16,13,14,8,9,10,11,12   # the pad table chosen at build time (--efx-pick, the flasher's picker)

job motion        "motion"           run motion       patched       emu_motion.py
job motion-mode   "motion"           run motion-mode  patched_mode  emu_motion.py --mode
job motion-diag   "motion"           run motion-diag  patched_diag  emu_motion.py --diag
job motion-probe  "motion probe"     run motion-probe patched_probe emu_probe.py
job poly          "poly"             run poly         patched_poly  emu_poly.py
job chain         "chain"            run chain        patched_chain emu_chain.py
job chain-probe   "chain probe"      run chain-probe  patched_chain_probe emu_chain.py --payload patches/chain/payload_probe.json --probe
job midimon       "midimon"          run midimon      patched_midimon emu_midimon.py
j_motion_midimon() {
    run motion-midimon patched_motion_midimon emu_midimon.py
    also motion emu_motion.py work/patched_motion_midimon/appA.bin
}
job motion-midimon "motion midimon"  j_motion_midimon
j_tools() {
    printf '%-14s ' "  tool";      $PY -I tests/check_midimon_tool.py | show
    printf '%-14s ' "  unitcheck"; $PY -I tests/check_unitcheck.py | show
    printf '%-14s ' "  fxmeasure"; $PY -I tests/check_fxmeasure.py | show
}
job tools         "tools"            j_tools
j_efx() {
    run efx patched_efx emu_efx_pads.py work/patched_stock/appA.bin
    build work/TR8_UPD_efx_pick.BIN work/patched_efx_pick --patch efx --efx-pick $PICK
    also pick emu_efx_pads.py work/patched_efx_pick/appA.bin --pick $PICK
}
job efx           "efx"              j_efx
job fxcc          "fxcc"             run fxcc patched_fxcc emu_fxcc.py
j_efx_fxcc() {
    run efx-fxcc patched_efx_fxcc emu_fxcc.py --efx
    also efx emu_efx_pads.py work/patched_efx_fxcc/appA.bin work/patched_stock/appA.bin --payload patches/fxcc/payload_efx_fxcc.json
}
job efx-fxcc      "efx fxcc"         j_efx_fxcc
site_ref work/TR8_UPD_efx.BIN --patch efx
site_ref work/TR8_UPD_fxcc.BIN --patch fxcc
site_ref work/TR8_UPD_efx_fxcc.BIN --patch efx-fxcc
site_ref "work/TR8_UPD_efx_pick.BIN:efx=efx-pick=$PICK" --patch efx --efx-pick $PICK
# The add-ons in their own region combine with every build: the add-on's tests and the build's own
# tests on the combined image (two --patch, file TR8_UPD_<build>__<add-on>.BIN).
j_addon() { printf '%-14s ' "addon"; $PY -I tests/check_addon.py "$IN" | show; }
job addon         "addon efx fxcc"   j_addon
j_addon_on() {
    local base=$1 f=${1//-/_}__efx_fxcc dir=patched_${1//-/_}__efx_fxcc
    build "work/TR8_UPD_$f.BIN" "work/$dir" --patch "$base" --patch efx-fxcc
    printf '%-14s ' "$base + efx-fxcc"; echo
    printf '%-14s ' "  fxcc";      $PY tests/emu_fxcc.py "work/$dir/appA.bin" --efx | show
    printf '%-14s ' "  efx";       $PY tests/emu_efx_pads.py "work/$dir/appA.bin" --payload patches/fxcc/payload_efx_fxcc.json | show
    case $base in
        motion)      printf '%-14s ' "  motion"; $PY tests/emu_motion.py "work/$dir/appA.bin" | show ;;
        motion-poly) printf '%-14s ' "  combo";  $PY tests/emu_combo.py "work/$dir/appA.bin" --payload patches/combo/payload.json | show ;;
        *)           local p=patches/kitlink/payload_both_motion_poly_chain_cond.json
                     printf '%-14s ' "  kitlock"; $PY tests/emu_kitlock.py "work/$dir/appA.bin" --payload $p | show
                     printf '%-14s ' "  kitlink"; $PY tests/emu_kitlink.py "work/$dir/appA.bin" --payload $p | show
                     printf '%-14s ' "  cond";    $PY tests/emu_cond.py "work/$dir/appA.bin" --payload $p | show ;;
    esac
}
for base in motion motion-poly motion-poly-chain-cond-kitlink-kitlock; do
    tags="addon efx fxcc $(feats $base)"; [ $base = motion-poly ] && tags+=" combo"
    job "addon-$base" "$tags" j_addon_on $base
    site_ref "work/TR8_UPD_${base//-/_}__efx_fxcc.BIN" --patch $base --patch efx-fxcc
done
# Motion v2 (an add-on), alone and on the fullest build without motion v1, with efx-fxcc too
# (three --patch, file TR8_UPD_<build>__<add-on>__<add-on>.BIN).
job motion2       "motion2 addon"    run motion2 patched_motion2 emu_motion2.py
site_ref work/TR8_UPD_motion2.BIN --patch motion2
j_motion2_full() {
    local f=poly_chain_cond_kitlink_kitlock__efx_fxcc__motion2 p=patches/kitlink/payload_both_poly_chain_cond.json
    build "work/TR8_UPD_$f.BIN" "work/patched_$f" --patch poly-chain-cond-kitlink-kitlock --patch efx-fxcc --patch motion2
    printf '%-14s ' "poly-chain-cond-kitlink-kitlock + efx-fxcc + motion2"; echo
    printf '%-14s ' "  motion2";   $PY tests/emu_motion2.py "work/patched_$f/appA.bin" | show
    printf '%-14s ' "  fxcc";      $PY tests/emu_fxcc.py "work/patched_$f/appA.bin" --efx | show
    printf '%-14s ' "  kitlock";   $PY tests/emu_kitlock.py "work/patched_$f/appA.bin" --payload $p | show
    printf '%-14s ' "  kitlink";   $PY tests/emu_kitlink.py "work/patched_$f/appA.bin" --payload $p | show
    printf '%-14s ' "  cond";      $PY tests/emu_cond.py "work/patched_$f/appA.bin" --payload $p | show
}
job addon-motion2-full "motion2 addon efx fxcc poly chain cond kitlink kitlock" j_motion2_full
site_ref work/TR8_UPD_poly_chain_cond_kitlink_kitlock__efx_fxcc__motion2.BIN --patch poly-chain-cond-kitlink-kitlock --patch efx-fxcc --patch motion2
# Solo (an add-on, issue #9), alone and with every other add-on on the fullest build.
job solo          "solo addon"       run solo patched_solo emu_solo.py
site_ref work/TR8_UPD_solo.BIN --patch solo
j_solo_full() {
    local f=poly_chain_cond_kitlink_kitlock__efx_fxcc__motion2__solo p=patches/kitlink/payload_both_poly_chain_cond.json
    build "work/TR8_UPD_$f.BIN" "work/patched_$f" --patch poly-chain-cond-kitlink-kitlock --patch efx-fxcc --patch motion2 --patch solo
    printf '%-14s ' "poly-chain-cond-kitlink-kitlock + efx-fxcc + motion2 + solo"; echo
    printf '%-14s ' "  solo";      $PY tests/emu_solo.py "work/patched_$f/appA.bin" | show
    printf '%-14s ' "  motion2";   $PY tests/emu_motion2.py "work/patched_$f/appA.bin" | show
    printf '%-14s ' "  fxcc";      $PY tests/emu_fxcc.py "work/patched_$f/appA.bin" --efx | show
    printf '%-14s ' "  kitlock";   $PY tests/emu_kitlock.py "work/patched_$f/appA.bin" --payload $p | show
    printf '%-14s ' "  kitlink";   $PY tests/emu_kitlink.py "work/patched_$f/appA.bin" --payload $p | show
    printf '%-14s ' "  cond";      $PY tests/emu_cond.py "work/patched_$f/appA.bin" --payload $p | show
}
job addon-solo-full "solo motion2 addon efx fxcc poly chain cond kitlink kitlock" j_solo_full
site_ref work/TR8_UPD_poly_chain_cond_kitlink_kitlock__efx_fxcc__motion2__solo.BIN --patch poly-chain-cond-kitlink-kitlock --patch efx-fxcc --patch motion2 --patch solo
# FX focus (an add-on, issue #10), alone and with every other add-on on the fullest build.
job fxfocus       "fxfocus addon"    run fxfocus patched_fxfocus emu_fxfocus.py
site_ref work/TR8_UPD_fxfocus.BIN --patch fxfocus
j_fxfocus_full() {
    local f=poly_chain_cond_kitlink_kitlock__efx_fxcc__motion2__solo__fxfocus p=patches/kitlink/payload_both_poly_chain_cond.json
    build "work/TR8_UPD_$f.BIN" "work/patched_$f" --patch poly-chain-cond-kitlink-kitlock --patch efx-fxcc --patch motion2 --patch solo --patch fxfocus
    printf '%-14s ' "poly-chain-cond-kitlink-kitlock + efx-fxcc + motion2 + solo + fxfocus"; echo
    printf '%-14s ' "  fxfocus";   $PY tests/emu_fxfocus.py "work/patched_$f/appA.bin" | show
    printf '%-14s ' "  solo";      $PY tests/emu_solo.py "work/patched_$f/appA.bin" | show
    printf '%-14s ' "  motion2";   $PY tests/emu_motion2.py "work/patched_$f/appA.bin" | show
    printf '%-14s ' "  fxcc";      $PY tests/emu_fxcc.py "work/patched_$f/appA.bin" --efx | show
    printf '%-14s ' "  kitlock";   $PY tests/emu_kitlock.py "work/patched_$f/appA.bin" --payload $p | show
    printf '%-14s ' "  kitlink";   $PY tests/emu_kitlink.py "work/patched_$f/appA.bin" --payload $p | show
    printf '%-14s ' "  cond";      $PY tests/emu_cond.py "work/patched_$f/appA.bin" --payload $p | show
}
job addon-fxfocus-full "fxfocus solo motion2 addon efx fxcc poly chain cond kitlink kitlock" j_fxfocus_full
site_ref work/TR8_UPD_poly_chain_cond_kitlink_kitlock__efx_fxcc__motion2__solo__fxfocus.BIN --patch poly-chain-cond-kitlink-kitlock --patch efx-fxcc --patch motion2 --patch solo --patch fxfocus
job usbmidi       "usbmidi addon"    run usbmidi patched_usbmidi emu_usbmidi.py work/patched_stock/appA.bin
j_usbmidi_full() {   # with every other mod: same hooks, same code
    local f=poly_chain_cond_kitlink_kitlock__efx_fxcc__motion2__solo__fxfocus__usbmidi
    build "work/TR8_UPD_$f.BIN" "work/patched_$f" --patch poly-chain-cond-kitlink-kitlock --patch efx-fxcc --patch motion2 --patch solo --patch fxfocus --patch usbmidi
    printf '%-14s ' "every mod + usbmidi"; $PY tests/emu_usbmidi.py "work/patched_$f/appA.bin" | show
    printf '%-14s ' "  fxfocus";           $PY tests/emu_fxfocus.py "work/patched_$f/appA.bin" | show
    printf '%-14s ' "  solo";              $PY tests/emu_solo.py "work/patched_$f/appA.bin" | show
}
job addon-usbmidi-full "usbmidi addon solo fxfocus" j_usbmidi_full
j_usbmidi_midimon() {
    run usbmidi-midimon patched_usbmidi_midimon emu_midimon.py
    also usbmidi emu_usbmidi.py work/patched_usbmidi_midimon/appA.bin
}
job usbmidi-midimon "usbmidi midimon" j_usbmidi_midimon
job efx-probe     "efx probe"        run efx-probe patched_efx_probe emu_efx.py
j_efx_probe_midimon() {
    run efx-probe-midimon patched_efx_probe_midimon emu_midimon.py
    also efx emu_efx.py work/patched_efx_probe_midimon/appA.bin
}
job efx-probe-midimon "efx probe midimon" j_efx_probe_midimon
job cpuprobe      "cpuprobe probe"   run cpuprobe patched_cpuprobe emu_cpuprobe.py
j_cpuprobe_midimon() {
    run cpuprobe-midimon patched_cpuprobe_midimon emu_midimon.py
    also cpuprobe emu_cpuprobe.py work/patched_cpuprobe_midimon/appA.bin
}
job cpuprobe-midimon "cpuprobe probe midimon" j_cpuprobe_midimon
j_fmbd() {
    run fmbd patched_fmbd emu_fmbd.py work/patched_stock/appA.bin
    also "pad 8" emu_fmpad.py work/patched_fmbd/appA.bin work/patched_stock/appA.bin bd
}
job fmbd          "fmbd"             j_fmbd
site_ref work/TR8_UPD_fmbd.BIN --patch fmbd
j_fmbd_full() {   # with every other mod: the program and its record stay as they are alone
    local f=poly_chain_cond_kitlink_kitlock__efx_fxcc__motion2__solo__fxfocus__fmbd
    build "work/TR8_UPD_$f.BIN" "work/patched_$f" --patch poly-chain-cond-kitlink-kitlock --patch efx-fxcc --patch motion2 --patch solo --patch fxfocus --patch fmbd
    printf '%-14s ' "every mod + fmbd"; $PY tests/emu_fmbd.py "work/patched_$f/appA.bin" | show
    printf '%-14s ' "  solo";           $PY tests/emu_solo.py "work/patched_$f/appA.bin" | show
    printf '%-14s ' "  fxfocus";        $PY tests/emu_fxfocus.py "work/patched_$f/appA.bin" | show
}
job addon-fmbd-full "fmbd addon"      j_fmbd_full
site_ref work/TR8_UPD_poly_chain_cond_kitlink_kitlock__efx_fxcc__motion2__solo__fxfocus__fmbd.BIN --patch poly-chain-cond-kitlink-kitlock --patch efx-fxcc --patch motion2 --patch solo --patch fxfocus --patch fmbd
j_fmbd_midimon() {
    run fmbd-midimon patched_fmbd_midimon emu_midimon.py
    also fmbd emu_fmbd.py work/patched_fmbd_midimon/appA.bin
}
job fmbd-midimon  "fmbd midimon"     j_fmbd_midimon
j_fmsd() {
    run fmsd patched_fmsd emu_fmsd.py work/patched_stock/appA.bin
    also "pad 8" emu_fmpad.py work/patched_fmsd/appA.bin work/patched_stock/appA.bin sd
}
job fmsd          "fmsd"             j_fmsd
j_fmsd_full() {   # with every other mod, the FM bass drum included
    local f=poly_chain_cond_kitlink_kitlock__efx_fxcc__motion2__solo__fxfocus__usbmidi__fmbd_fmsd
    build "work/TR8_UPD_$f.BIN" "work/patched_$f" --patch poly-chain-cond-kitlink-kitlock --patch efx-fxcc --patch motion2 --patch solo --patch fxfocus --patch usbmidi --patch fmbd-fmsd
    printf '%-14s ' "every mod + fmbd-fmsd"; $PY tests/emu_fmsd.py "work/patched_$f/appA.bin" | show
    printf '%-14s ' "  usbmidi";        $PY tests/emu_usbmidi.py "work/patched_$f/appA.bin" | show
    printf '%-14s ' "  fmbd";           $PY tests/emu_fmbd.py "work/patched_$f/appA.bin" | show
    printf '%-14s ' "  pad 8";          $PY tests/emu_fmpad.py "work/patched_$f/appA.bin" work/patched_stock/appA.bin | show
}
job addon-fmsd-full "fmsd addon"      j_fmsd_full
site_ref work/TR8_UPD_fmsd.BIN --patch fmsd
site_ref work/TR8_UPD_usbmidi.BIN --patch usbmidi
site_ref work/TR8_UPD_poly_chain_cond_kitlink_kitlock__efx_fxcc__motion2__solo__fxfocus__usbmidi__fmbd_fmsd.BIN --patch poly-chain-cond-kitlink-kitlock --patch efx-fxcc --patch motion2 --patch solo --patch fxfocus --patch usbmidi --patch fmbd-fmsd
j_fmsd_midimon() {
    run fmsd-midimon patched_fmsd_midimon emu_midimon.py
    also fmsd emu_fmsd.py work/patched_fmsd_midimon/appA.bin
}
job fmsd-midimon  "fmsd midimon"     j_fmsd_midimon
j_fmrs() {        # RS plays on the second processor: its image has the program and the selector
    build work/TR8_UPD_fmrs.BIN work/patched_fmrs --patch fmrs
    printf '%-14s ' fmrs; $PY tests/emu_fmrs.py work/patched_fmrs/appB.bin work/patched_stock/appB.bin work/patched_fmrs/appA.bin work/patched_stock/appA.bin | show
    also "pad 6" emu_fmpad.py work/patched_fmrs/appA.bin work/patched_stock/appA.bin rs
}
job fmrs          "fmrs"             j_fmrs
j_fmhh() {        # the FM hi-hats alone, then with the clave (their code is common)
    build work/TR8_UPD_fmhh.BIN work/patched_fmhh --patch fmhh
    printf '%-14s ' fmhh; $PY tests/emu_fmhh.py work/patched_fmhh/appB.bin work/patched_stock/appB.bin work/patched_fmhh/appA.bin work/patched_stock/appA.bin | show
    also "pad 6" emu_fmpad.py work/patched_fmhh/appA.bin work/patched_stock/appA.bin ch oh
}
job fmhh          "fmhh"             j_fmhh
j_fmrs_fmhh() {
    build work/TR8_UPD_fmrs_fmhh.BIN work/patched_fmrs_fmhh --patch fmrs-fmhh
    printf '%-14s ' fmrs-fmhh; $PY tests/emu_fmhh.py work/patched_fmrs_fmhh/appB.bin work/patched_stock/appB.bin fmrs-fmhh work/patched_fmrs_fmhh/appA.bin work/patched_stock/appA.bin | show
    also "pad 6" emu_fmpad.py work/patched_fmrs_fmhh/appA.bin work/patched_stock/appA.bin rs ch oh
}
job fmrs-fmhh     "fmrs fmhh"        j_fmrs_fmhh
j_fmhh_full() {   # with every other mod, all the FM drums included
    local f=poly_chain_cond_kitlink_kitlock__efx_fxcc__motion2__solo__fxfocus__usbmidi__fmbd_fmsd__fmrs_fmhh
    build "work/TR8_UPD_$f.BIN" "work/patched_$f" --patch poly-chain-cond-kitlink-kitlock --patch efx-fxcc --patch motion2 --patch solo --patch fxfocus --patch usbmidi --patch fmbd-fmsd --patch fmrs-fmhh
    printf '%-14s ' "every mod + fmrs-fmhh"; $PY tests/emu_fmhh.py "work/patched_$f/appB.bin" work/patched_stock/appB.bin fmrs-fmhh | show
    printf '%-14s ' "  pads";          $PY tests/emu_fmpad.py "work/patched_$f/appA.bin" work/patched_stock/appA.bin bd sd rs ch oh | show
}
job addon-fmhh-full "fmrs fmhh addon"  j_fmhh_full
site_ref work/TR8_UPD_fmrs.BIN --patch fmrs
site_ref work/TR8_UPD_fmhh.BIN --patch fmhh
site_ref work/TR8_UPD_poly_chain_cond_kitlink_kitlock__efx_fxcc__motion2__solo__fxfocus__usbmidi__fmbd_fmsd__fmrs_fmhh.BIN --patch poly-chain-cond-kitlink-kitlock --patch efx-fxcc --patch motion2 --patch solo --patch fxfocus --patch usbmidi --patch fmbd-fmsd --patch fmrs-fmhh
j_fmhh_midimon() {
    run fmrs-fmhh-midimon patched_fmrs_fmhh_midimon emu_midimon.py
    also fmhh emu_fmhh.py work/patched_fmrs_fmhh_midimon/appB.bin work/patched_stock/appB.bin fmrs-fmhh
}
job fmrs-fmhh-midimon "fmrs fmhh midimon" j_fmhh_midimon
j_fmcy() {        # the FM cymbals: $1 = patch, then its instruments
    local p=$1 d=patched_${1//-/_}; shift
    build "work/TR8_UPD_${p//-/_}.BIN" "work/$d" --patch "$p"
    printf '%-14s ' "$p"; $PY tests/emu_fmhh.py "work/$d/appB.bin" work/patched_stock/appB.bin "$p" "work/$d/appA.bin" work/patched_stock/appA.bin | show
    also pads emu_fmpad.py "work/$d/appA.bin" work/patched_stock/appA.bin "$@"
}
j_fmcy_1() { j_fmcy fmcy cc rc; }
j_fmcy_2() { j_fmcy fmrs-fmcy rs cc rc; }
j_fmcy_3() { j_fmcy fmhh-fmcy ch oh cc rc; }
j_fmcy_4() { j_fmcy fmrs-fmhh-fmcy rs ch oh cc rc; }
job fmcy            "fmcy"             j_fmcy_1
job fmrs-fmcy       "fmcy fmrs"        j_fmcy_2
job fmhh-fmcy       "fmcy fmhh"        j_fmcy_3
job fmrs-fmhh-fmcy  "fmcy fmrs fmhh"   j_fmcy_4
j_fmcy_full() {   # with every other mod, all the FM drums included
    local f=poly_chain_cond_kitlink_kitlock__efx_fxcc__motion2__solo__fxfocus__usbmidi__fmbd_fmsd__fmrs_fmhh_fmcy
    build "work/TR8_UPD_$f.BIN" "work/patched_$f" --patch poly-chain-cond-kitlink-kitlock --patch efx-fxcc --patch motion2 --patch solo --patch fxfocus --patch usbmidi --patch fmbd-fmsd --patch fmrs-fmhh-fmcy
    printf '%-14s ' "every mod + all FM"; $PY tests/emu_fmhh.py "work/patched_$f/appB.bin" work/patched_stock/appB.bin fmrs-fmhh-fmcy | show
    printf '%-14s ' "  pads";          $PY tests/emu_fmpad.py "work/patched_$f/appA.bin" work/patched_stock/appA.bin bd sd rs ch oh cc rc | show
    printf '%-14s ' "  tones of the 7X7"; $PY tests/emu_fm7x7.py "work/patched_$f/appA.bin" "work/patched_$f/appB.bin" work/patched_stock/appA.bin work/patched_stock/appB.bin fmbd-fmsd fmrs-fmhh-fmcy | show
}
job addon-fmcy-full "fmcy fmrs fmhh addon" j_fmcy_full
site_ref work/TR8_UPD_fmcy.BIN --patch fmcy
site_ref work/TR8_UPD_fmhh_fmcy.BIN --patch fmhh-fmcy
site_ref work/TR8_UPD_poly_chain_cond_kitlink_kitlock__efx_fxcc__motion2__solo__fxfocus__usbmidi__fmbd_fmsd__fmrs_fmhh_fmcy.BIN --patch poly-chain-cond-kitlink-kitlock --patch efx-fxcc --patch motion2 --patch solo --patch fxfocus --patch usbmidi --patch fmbd-fmsd --patch fmrs-fmhh-fmcy
j_fmtom() {       # the FM toms with $1 = the other FM drums of the second processor (- between them), then the instruments of that patch
    local p=${1:+$1-}fmtom; shift
    local d=patched_${p//-/_}
    build "work/TR8_UPD_${p//-/_}.BIN" "work/$d" --patch "$p"
    printf '%-14s ' "$p"; $PY tests/emu_fmhh.py "work/$d/appB.bin" work/patched_stock/appB.bin "$p" "work/$d/appA.bin" work/patched_stock/appA.bin | show
    also toms emu_fm7x7.py "work/$d/appA.bin" "work/$d/appB.bin" work/patched_stock/appA.bin work/patched_stock/appB.bin "$p"
    also pads emu_fmpad.py "work/$d/appA.bin" work/patched_stock/appA.bin lt mt ht "$@"
}
j_fmtom_1() { j_fmtom ""; }
j_fmtom_2() { j_fmtom fmrs rs; j_fmtom fmhh ch oh; }
j_fmtom_3() { j_fmtom fmcy cc rc; j_fmtom fmrs-fmhh rs ch oh; }
j_fmtom_4() { j_fmtom fmrs-fmcy rs cc rc; j_fmtom fmhh-fmcy ch oh cc rc; }
j_fmtom_5() { j_fmtom fmrs-fmhh-fmcy rs ch oh cc rc; }
job fmtom              "fmtom"           j_fmtom_1
job fmtom-two          "fmtom"           j_fmtom_2
job fmtom-three        "fmtom"           j_fmtom_3
job fmtom-four         "fmtom"           j_fmtom_4
job fmtom-all          "fmtom"           j_fmtom_5
j_fmtom_full() {  # with every other mod, all the FM drums included
    local f=poly_chain_cond_kitlink_kitlock__efx_fxcc__motion2__solo__fxfocus__usbmidi__fmbd_fmsd__fmrs_fmhh_fmcy_fmtom
    build "work/TR8_UPD_$f.BIN" "work/patched_$f" --patch poly-chain-cond-kitlink-kitlock --patch efx-fxcc --patch motion2 --patch solo --patch fxfocus --patch usbmidi --patch fmbd-fmsd --patch fmrs-fmhh-fmcy-fmtom
    printf '%-14s ' "every mod + toms"; $PY tests/emu_fm7x7.py "work/patched_$f/appA.bin" "work/patched_$f/appB.bin" work/patched_stock/appA.bin work/patched_stock/appB.bin | show
    printf '%-14s ' "  pads";          $PY tests/emu_fmpad.py "work/patched_$f/appA.bin" work/patched_stock/appA.bin bd sd rs ch oh cc rc lt mt ht | show
}
job addon-fmtom-full   "fmtom fmcy fmrs fmhh addon" j_fmtom_full
site_ref work/TR8_UPD_fmtom.BIN --patch fmtom
site_ref work/TR8_UPD_fmhh_fmtom.BIN --patch fmhh-fmtom
site_ref work/TR8_UPD_poly_chain_cond_kitlink_kitlock__efx_fxcc__motion2__solo__fxfocus__usbmidi__fmbd_fmsd__fmrs_fmhh_fmcy_fmtom.BIN --patch poly-chain-cond-kitlink-kitlock --patch efx-fxcc --patch motion2 --patch solo --patch fxfocus --patch usbmidi --patch fmbd-fmsd --patch fmrs-fmhh-fmcy-fmtom
j_fmtom_midimon() {
    run fmrs-fmhh-fmcy-fmtom-midimon patched_fmrs_fmhh_fmcy_fmtom_midimon emu_midimon.py
    also toms emu_fm7x7.py work/patched_fmrs_fmhh_fmcy_fmtom_midimon/appA.bin work/patched_fmrs_fmhh_fmcy_fmtom_midimon/appB.bin work/patched_stock/appA.bin work/patched_stock/appB.bin fmrs-fmhh-fmcy-fmtom
}
job fmtom-midimon      "fmtom midimon"   j_fmtom_midimon
j_fmcy_midimon() {
    run fmrs-fmhh-fmcy-midimon patched_fmrs_fmhh_fmcy_midimon emu_midimon.py
    also fmcy emu_fmhh.py work/patched_fmrs_fmhh_fmcy_midimon/appB.bin work/patched_stock/appB.bin fmrs-fmhh-fmcy
}
job fmcy-midimon    "fmcy midimon"     j_fmcy_midimon
j_fmrs_midimon() {
    run fmrs-midimon patched_fmrs_midimon emu_midimon.py
    also fmrs emu_fmrs.py work/patched_fmrs_midimon/appB.bin work/patched_stock/appB.bin
}
job fmrs-midimon  "fmrs midimon"     j_fmrs_midimon
j_motion_poly() {
    run motion-poly patched_combo emu_combo.py
    also motion emu_motion.py work/patched_combo/appA.bin --payload patches/combo/payload.json
    also poly   emu_poly.py   work/patched_combo/appA.bin --payload patches/combo/payload.json
}
job motion-poly   "motion poly combo" j_motion_poly
# The chain in the image combines with the cave patches: one payload, one set of hook sites.
j_motion_chain() { run motion-chain patched_motion_chain emu_chain.py; also motion emu_motion.py work/patched_motion_chain/appA.bin; }
j_poly_chain()   { run poly-chain patched_poly_chain emu_chain.py;     also poly emu_poly.py work/patched_poly_chain/appA.bin; }
j_mpc()          { run motion-poly-chain patched_mpc emu_chain.py;     also combo emu_combo.py work/patched_mpc/appA.bin --payload patches/chain/payload_motion_poly.json; }
job motion-chain  "motion chain"      j_motion_chain
job poly-chain    "poly chain"        j_poly_chain
job motion-poly-chain "motion poly chain combo" j_mpc
for n in motion poly motion-poly chain motion-chain poly-chain motion-poly-chain; do
    site_ref "work/TR8_UPD_${n//-/_}.BIN" --patch $n
done
# Conditional trigs, alone and with each combination of the other features. Every build runs its
# own feature tests (the chain test has the scenarios with conditions per bar).
j_cond() {
    local base=$1 name=${1:+$1-}cond file=${1//-/_}
    local payload=patches/cond/payload${file:+_$file}.json dir=patched_${name//-/_}
    run "$name" "$dir" emu_cond.py --payload "$payload"
    plus "$base" "$dir" "$payload" motion poly chain combo
}
for base in "" motion poly motion-poly chain motion-chain poly-chain motion-poly-chain; do
    name=${base:+$base-}cond
    tags=$(feats $name); [[ $base == *motion-poly* ]] && tags+=" combo"
    job "$name" "$tags" j_cond "'$base'"
    site_ref "work/TR8_UPD_${name//-/_}.BIN" --patch $name
done
# Kit linked to the pattern, alone and with every build above: its own test, then the tests of
# the features it is combined with, on the combined image with the merged payload.
KIT_BASES="motion poly motion-poly chain motion-chain poly-chain motion-poly-chain
           cond motion-cond poly-cond motion-poly-cond chain-cond motion-chain-cond poly-chain-cond motion-poly-chain-cond"
job kitlink       "kitlink"          run kitlink patched_kitlink emu_kitlink.py --payload patches/kitlink/payload.json
site_ref work/TR8_UPD_kitlink.BIN --patch kitlink
j_kitlink() {
    local base=$1 name=$1-kitlink payload=patches/kitlink/payload_${1//-/_}.json dir=patched_${1//-/_}_kitlink
    run "$name" "$dir" emu_kitlink.py --payload "$payload"
    plus "$base" "$dir" "$payload" motion poly chain combo cond
}
for base in $KIT_BASES; do
    tags=$(feats $base-kitlink); [[ $base == *motion-poly* ]] && tags+=" combo"
    job "$base-kitlink" "$tags" j_kitlink $base
    site_ref "work/TR8_UPD_${base//-/_}_kitlink.BIN" --patch $base-kitlink
done
# Lock and recall, alone and with the pattern memory, then with every build above: the lock test,
# the pattern memory's test when it is there, and the tests of the features it is combined with.
j_kitlock() {
    local base=$1 feat=$2 name=${1:+$1-}$2 suffix
    suffix=$([ $feat = kitlock ] && echo _lock || echo _both)
    local payload=patches/kitlink/payload${suffix}${base:+_${base//-/_}}.json dir=patched_${name//-/_}
    run "$name" "$dir" emu_kitlock.py --payload "$payload"
    if [ $feat = kitlink-kitlock ]; then also kitlink emu_kitlink.py "work/$dir/appA.bin" --payload "$payload"; fi
    plus "$base" "$dir" "$payload" motion poly chain combo cond
}
for base in "" $KIT_BASES; do
    for feat in kitlock kitlink-kitlock; do
        name=${base:+$base-}$feat
        tags=$(feats $name); [[ $base == *motion-poly* ]] && tags+=" combo"
        job "$name" "$tags" j_kitlock "'$base'" $feat
        site_ref "work/TR8_UPD_${name//-/_}.BIN" --patch $name
    done
done
# The firmware's flash and MIDI drivers on the register models (tests/periph.py), stock and grown
# image. Own copies of the builds, so that this job does not wait for the motion and chain jobs.
j_periph() {
    build work/TR8_UPD_periph_motion.BIN work/periph_motion --patch motion
    build work/TR8_UPD_periph_mpc.BIN work/periph_mpc --patch motion-poly-chain
    printf '%-14s ' "periph";      $PY tests/emu_periph.py work/periph_motion/appA.bin | show
    printf '%-14s ' "  + mpc";     $PY tests/emu_periph.py work/periph_mpc/appA.bin | show
}
job periph        "periph"           j_periph
# Credits are a permanent rule (CLAUDE.md)
j_credits() { printf '%-14s ' "credits"; $PY -I tests/check_credits.py | show; }
job credits       "credits"          j_credits
# Web flasher: same output as tr8patch.py (needs Node 18+; skipped without it). It starts when
# every other job has ended, and builds the reference images that no job of this run built.
j_site() {
    command -v node > /dev/null || { echo "site           skipped: no node"; return 0; }
    printf '%-14s ' "scenes";      node tests/scene_check.mjs | show
    printf '%-14s ' "site pick";   node tests/site_pick.mjs | show
    quiet $PY -I tools/build_site.py
    git diff --quiet site/patches.json 2> /dev/null || echo "note: site/patches.json changed, commit it with the payloads"
    printf '%-14s ' "site pages";  node tools/site_pages.mjs --check | show
    printf '%-14s ' "site default"; node tests/site_default.mjs | tail -1
    local i f refs=()
    for i in "${!S_FILE[@]}"; do
        f=${S_FILE[$i]%%:*}; refs+=("${S_FILE[$i]}")
        if [ "$f" -nt work/.run_start ]; then continue; fi
        while (( $(jobs -rp | wc -l) >= NJ )); do wait -n; done
        # shellcheck disable=SC2086  # S_ARGS holds several arguments
        $PY -I tools/tr8patch.py "$IN" "$f" ${S_ARGS[$i]} > /dev/null &
    done
    while (( $(jobs -rp | wc -l) )); do wait -n; done
    printf '%-14s ' "site"; node tests/site_check.mjs "$IN" "${refs[@]}" | show
}
job site          "site"             j_site

# ---------------------------------------------------------------------------------------------
# Selection

changed_sections() {  # a changed file -> the sections it concerns ("all": every build uses it)
    case $1 in
        patches/include/*|tools/tr8patch.py|tools/tr8fw.py|tools/merge_payloads.py|tools/elf2payload.py|\
        tests/run_all.sh|tests/kitemu.py|requirements*.txt) echo all ;;
        # a patch: its tests, and the web flasher, which must build the same image
        patches/combo/*)    echo combo site ;;
        patches/kitlink/*)  echo kitlink kitlock site ;;
        patches/*/*)        f=${1#patches/}; echo "${f%%/*}" site ;;
        tests/emu_efx*.py)  echo efx ;;
        tests/emu_probe.py) echo probe ;;
        tests/emu_periph.py|tests/periph.py) echo periph ;;
        tests/emu_*.py)     f=${1#tests/emu_}; echo "${f%.py}" ;;
        tools/cpuprobe.py)  echo cpuprobe ;;
        tests/check_addon.py) echo addon ;;
        tests/check_credits.py|tools/credits.py|*.md) echo credits ;;
        tests/check_*.py|tools/midimon.py|tools/unitcheck.py|tools/fxmeasure.py) echo tools ;;
        site/*|tools/build_site.py|tools/site_pages.mjs|tests/*.mjs) echo site ;;
        *) ;;   # analysis tools, workflows, other files: no test reads them
    esac
}
if [ -n "$ONLY" ]; then
    WANT=" ${ONLY//,/ } "
elif [ -n "$CHANGED" ]; then
    git rev-parse --verify --quiet "$CHANGED^{commit}" > /dev/null || { echo "unknown revision: $CHANGED"; exit 1; }
    WANT=" $( { git diff --name-only "$CHANGED"; git ls-files --others --exclude-standard; } | sort -u |
              while read -r f; do changed_sections "$f"; done | tr '\n' ' ') "
else
    WANT=" all "
fi
SEL=()
for i in "${!J_NAME[@]}"; do
    ok=0
    if [[ $WANT == *" all "* ]]; then ok=1
    else
        for w in $WANT; do
            # shellcheck disable=SC2053  # a glob on the job name is wanted
            if [[ ${J_NAME[$i]} == $w || " ${J_TAGS[$i]} " == *" $w "* ]]; then ok=1; fi
        done
    fi
    if (( ok )); then SEL+=("$i"); fi
done
if (( LIST )); then
    for i in "${SEL[@]}"; do printf '%-48s %s\n' "${J_NAME[$i]}" "${J_TAGS[$i]}"; done
    exit 0
fi
(( ${#SEL[@]} )) || { echo "no test group concerned"; exit 0; }

# ---------------------------------------------------------------------------------------------
# Run

# Lowest priority, so that the desktop stays smooth while every processor runs a job: CPU time
# only when no other program wants it (SCHED_IDLE, else nice 19), disk only when idle. The jobs
# inherit it. --no-nice keeps the normal priority.
if (( NICE )); then
    chrt -i -p 0 $$ > /dev/null 2>&1 || renice -n 19 -p $$ > /dev/null 2>&1 || true
    ionice -c 3 -p $$ > /dev/null 2>&1 || true
fi
mkdir -p work
rm -rf work/logs; mkdir -p work/logs
touch work/.run_start
(( V >= 4 )) && set -x
$PY -I tools/tr8patch.py "$IN" --check
quiet $PY -I tools/tr8fw.py extract "$IN" work/patched_stock       # the stock image, for tests that compare
(( ${#SEL[@]} < ${#J_NAME[@]} )) && echo "${#SEL[@]} of ${#J_NAME[@]} jobs"

onejob() {  # job index: runs the job (it stops at its first failure), saves its exit status
    local log=work/logs/${J_NAME[$1]} t0=$EPOCHREALTIME
    if (( NJ == 1 )); then
        set +e; ( set -e; eval "${J_CMD[$1]}" ); echo $? > "$log.rc"; set -e
    else
        ( set +e; ( set -e; eval "${J_CMD[$1]}" ) > "$log.log" 2>&1; echo $? > "$log.rc" )
    fi
    echo "$t0 $EPOCHREALTIME" > "$log.time"   # start and end, seconds (work/logs/*.time: durations)
}
if (( NJ == 1 )); then
    for i in "${SEL[@]}"; do onejob "$i"; done
else
    (   # the printer: the output of each job in the usual order, once it and those before it ended
        for i in "${SEL[@]}"; do
            until [ -e "work/logs/${J_NAME[$i]}.rc" ]; do sleep 0.2; done
            cat "work/logs/${J_NAME[$i]}.log"
        done
    ) &
    PRINTER=$!
    for i in "${SEL[@]}"; do
        if [ "${J_NAME[$i]}" = site ]; then   # site after every other job: only the printer left
            while (( $(jobs -rp | wc -l) > 1 )); do wait -n || true; done
        fi
        while (( $(jobs -rp | wc -l) > NJ )); do wait -n || true; done   # NJ jobs + the printer
        onejob "$i" &
    done
    wait $PRINTER
    wait
fi
FAILED=()
for i in "${SEL[@]}"; do [ "$(cat "work/logs/${J_NAME[$i]}.rc")" = 0 ] || FAILED+=("${J_NAME[$i]}"); done
echo "${#SEL[@]} jobs, ${#FAILED[@]} failed, $SECONDS s"
(( ${#FAILED[@]} == 0 )) || { echo "failed: ${FAILED[*]}"; echo "logs: work/logs/<job>.log"; exit 1; }
