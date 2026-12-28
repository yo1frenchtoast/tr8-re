#!/usr/bin/env python3
"""Check the add-on region (tools/tr8patch.py ADDON_IMAGE, FINDINGS section 12) on real builds.

  python3 -I tests/check_addon.py TR8_UPD.BIN

An add-on (efx, fxcc, efx-fxcc, motion2, solo, fxfocus, usbmidi, fmbd, fmsd, fmbd-fmsd, fmhc, fmbd-fmsd-fmhc, fmrs, fmhh, fmrs-fmhh, and fmcy and fmtom alone or with them) is applied after another build: the RTOS pool start goes to the
higher of the two moves, the order of the patches does not change the image, the add-on's code
is above every other payload and below the pool, and a pool start that is not a known move is
refused.
"""
import contextlib, io, os, struct, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import tr8patch as T

fails = 0
def expect(name, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name}" + ("" if ok else f"  got {got!r}, want {want!r}"))

img = open(sys.argv[1], "rb").read()
stock = T.load_app(img)
def build(*names):
    app = bytearray(stock)
    with contextlib.redirect_stdout(io.StringIO()):
        return T.apply_all(app, names)
pool = lambda app: struct.unpack_from("<I", app, T.POOL_SITE - T.BASE)[0]

for base in ("motion", "motion-poly", "chain", "motion-poly-chain-cond-kitlink-kitlock",
             "poly-chain-cond-kitlink-kitlock"):
    for addon in T.ADDONS:
        if addon == "motion2" and "motion" in base.split("-"):
            continue                                   # motion v2 takes motion v1's sites
        a, b = build(base, addon), build(addon, base)
        expect(f"{base} + {addon}: pool start at the end of the add-on region", hex(pool(a)), hex(T.ADDON_IMAGE[1]))
        expect(f"{base} + {addon}: same image in both orders", a == b, True)
expect("add-on alone moves the pool start", hex(pool(build("efx"))), hex(T.ADDON_IMAGE[1]))
expect("two add-ons together: efx-fxcc + motion2 on the fullest build", hex(pool(build(
    "poly-chain-cond-kitlink-kitlock", "efx-fxcc", "motion2"))), hex(T.ADDON_IMAGE[1]))
expect("every add-on together on the fullest build: efx-fxcc + motion2 + solo + fxfocus + usbmidi + fmbd-fmsd-fmhc + fmrs-fmhh-fmcy-fmtom", hex(pool(build(
    "poly-chain-cond-kitlink-kitlock", "efx-fxcc", "motion2", "solo", "fxfocus", "usbmidi", "fmbd-fmsd-fmhc", "fmrs-fmhh-fmcy-fmtom"))), hex(T.ADDON_IMAGE[1]))
expect("the pad code of fmrs and of the FM drums, usbmidi, then solo: after motion v2 and the free space, inside the add-on region",
       (T.MOTION2_IMAGE[1] == T.ADDON_FREE[0] <= T.ADDON_FREE[1] == T.FMHC_IMAGE[0] < T.FMHC_IMAGE[1] == T.FMTOM_IMAGE[0] < T.FMRS_IMAGE[0] < T.FMRS_IMAGE[1] == T.FMTOM_IMAGE[1] == T.TONEPAD_IMAGE[0] < T.TONEPAD_IMAGE[1] == T.USBMIDI_IMAGE[0] < T.USBMIDI_IMAGE[1] == T.SOLO_IMAGE[0],
        T.SOLO_IMAGE[1] <= T.ADDON_IMAGE[1]), (True, True))
full = build("poly-chain-cond-kitlink-kitlock", "efx-fxcc", "motion2", "solo", "fxfocus", "usbmidi", "fmbd-fmsd-fmhc", "fmrs-fmhh-fmcy-fmtom")
expect("the free space of the add-on region is empty in the fullest build",
       any(full[T.ADDON_FREE[0] - T.BASE:T.ADDON_FREE[1] - T.BASE]), False)
expect("no add-on may use the free space",
       [n for n in T.ADDONS for lo, hi in T.PATCHES[n]["allowed"] if lo < T.ADDON_FREE[1] and T.ADDON_FREE[0] < hi], [])
expect("fxfocus: after solo, inside the add-on region",
       (T.SOLO_IMAGE[1] == T.FXFOCUS_IMAGE[0], T.FXFOCUS_IMAGE[1] <= T.ADDON_IMAGE[1]), (True, True))
try:   # before 2026-12-16 the patcher wrote fxcc over efx without a word (same free memory)
    with contextlib.redirect_stdout(io.StringIO()):
        build("efx", "fxcc")
    expect("efx + fxcc as two patches is refused (same free memory)", "accepted", "refused")
except SystemExit:
    expect("efx + fxcc as two patches is refused (same free memory)", "refused", "refused")
try:
    with contextlib.redirect_stdout(io.StringIO()):
        build("fmbd", "fmsd")
    expect("fmbd + fmsd as two patches is refused (same pad code)", "accepted", "refused")
except SystemExit:
    expect("fmbd + fmsd as two patches is refused (same pad code)", "refused", "refused")
try:
    with contextlib.redirect_stdout(io.StringIO()):
        build("fmbd-fmsd", "fmhc")
    expect("fmbd-fmsd + fmhc as two patches is refused (same hooks)", "accepted", "refused")
except SystemExit:
    expect("fmbd-fmsd + fmhc as two patches is refused (same hooks)", "refused", "refused")
try:
    with contextlib.redirect_stdout(io.StringIO()):
        build("fmrs", "fmhh")
    expect("fmrs + fmhh as two patches is refused (same pad code)", "accepted", "refused")
except SystemExit:
    expect("fmrs + fmhh as two patches is refused (same pad code)", "refused", "refused")
try:
    with contextlib.redirect_stdout(io.StringIO()):
        build("fmhh", "fmcy")
    expect("fmhh + fmcy as two patches is refused (same pad code)", "accepted", "refused")
except SystemExit:
    expect("fmhh + fmcy as two patches is refused (same pad code)", "refused", "refused")
try:
    with contextlib.redirect_stdout(io.StringIO()):
        build("fmcy", "fmtom")
    expect("fmcy + fmtom as two patches is refused (same hooks)", "accepted", "refused")
except SystemExit:
    expect("fmcy + fmtom as two patches is refused (same hooks)", "refused", "refused")
try:
    with contextlib.redirect_stdout(io.StringIO()):
        build("motion", "motion2")
    expect("motion v1 + motion v2 is refused (same sites)", "accepted", "refused")
except SystemExit:
    expect("motion v1 + motion v2 is refused (same sites)", "refused", "refused")
expect("monitor + add-on: the monitor's higher start wins", hex(pool(build("motion-midimon", "efx-fxcc"))),
       hex(T.MIDIMON_IMAGE[1]))
expect("monitor region above the add-on region", T.MIDIMON_IMAGE[0] >= T.ADDON_IMAGE[1], True)
others = [r for n, s in T.PATCHES.items() if n not in T.ADDONS and not n.endswith("midimon")
          for r in s["allowed"]]
expect("no other build may use the add-on region",
       [hex(lo) for lo, hi in others if lo < T.ADDON_IMAGE[1] and T.ADDON_IMAGE[0] < hi], [])
for n in T.ADDONS:
    pay = T.load_payload(T.PATCHES[n])
    end = max(r["addr"] + len(r["data"]) // 2 for r in pay["regions"])
    lo, hi = {"motion2": T.MOTION2_IMAGE, "solo": T.SOLO_IMAGE, "fxfocus": T.FXFOCUS_IMAGE,
              "usbmidi": T.USBMIDI_IMAGE, "fmbd": T.TONEPAD_IMAGE, "fmsd": T.TONEPAD_IMAGE, "fmbd-fmsd": T.TONEPAD_IMAGE, "fmhc": T.FMHC_IMAGE, "fmbd-fmsd-fmhc": T.FMHC_IMAGE, "fmrs": T.FMRS_IMAGE, "fmhh": T.FMRS_IMAGE, "fmrs-fmhh": T.FMRS_IMAGE, "fmcy": T.FMRS_IMAGE, "fmrs-fmcy": T.FMRS_IMAGE, "fmhh-fmcy": T.FMRS_IMAGE,
              "fmrs-fmhh-fmcy": T.FMRS_IMAGE}.get(n, T.FMTOM_IMAGE if n.endswith("fmtom") else T.EFX_IMAGE)
    expect(f"{n}: payload inside its part of the region", (min(r["addr"] for r in pay["regions"] if ".dsp" not in r["section"]) >= lo,
                                                          end <= hi), (True, True))
bad = bytearray(stock); struct.pack_into("<I", bad, T.POOL_SITE - T.BASE, 0x60000000)
try:
    with contextlib.redirect_stdout(io.StringIO()):
        T.apply(bad, T.PATCHES["efx"])
    expect("a pool start below the stock one is refused", "accepted", "refused")
except SystemExit:
    expect("a pool start below the stock one is refused", "refused", "refused")
print("FAILED" if fails else "ALL PASS")
sys.exit(1 if fails else 0)
