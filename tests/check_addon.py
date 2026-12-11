#!/usr/bin/env python3
"""Check the add-on region (tools/tr8patch.py ADDON_IMAGE, FINDINGS section 12) on real builds.

  python3 -I tests/check_addon.py TR8_UPD.BIN

An add-on (efx, fxcc, efx-fxcc) is applied after another build: the RTOS pool start goes to the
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
        for n in names:
            app = T.apply(app, T.PATCHES[n])
    return app
pool = lambda app: struct.unpack_from("<I", app, T.POOL_SITE - T.BASE)[0]

for base in ("motion", "motion-poly", "chain", "motion-poly-chain-cond-kitlink-kitlock"):
    for addon in T.ADDONS:
        a, b = build(base, addon), build(addon, base)
        expect(f"{base} + {addon}: pool start at the end of the add-on region", hex(pool(a)), hex(T.ADDON_IMAGE[1]))
        expect(f"{base} + {addon}: same image in both orders", a == b, True)
expect("add-on alone moves the pool start", hex(pool(build("efx"))), hex(T.ADDON_IMAGE[1]))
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
    expect(f"{n}: payload inside EFX_IMAGE", (min(r["addr"] for r in pay["regions"]) >= T.EFX_IMAGE[0],
                                             end <= T.EFX_IMAGE[1]), (True, True))
bad = bytearray(stock); struct.pack_into("<I", bad, T.POOL_SITE - T.BASE, 0x60000000)
try:
    with contextlib.redirect_stdout(io.StringIO()):
        T.apply(bad, T.PATCHES["efx"])
    expect("a pool start below the stock one is refused", "accepted", "refused")
except SystemExit:
    expect("a pool start below the stock one is refused", "refused", "refused")
print("FAILED" if fails else "ALL PASS")
sys.exit(1 if fails else 0)
