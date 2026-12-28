#!/usr/bin/env python3
"""Apply feature patches to a user-supplied Roland TR-8 v1.61 TR8_UPD.BIN.

  tr8patch.py TR8_UPD.BIN OUT.BIN [--patch NAME]   build a patched update file (default: motion)
  tr8patch.py TR8_UPD.BIN --check                  only verify that the input is supported
  tr8patch.py --list                               list the available patches

Each combination of features has its own NAME: motion, poly, chain, cond (conditional trigs),
kitlink (pattern memory: kit and controls) and kitlock (lock and recall), and their combinations,
named in that order (motion-poly, chain-cond, motion-poly-chain-cond-kitlink-kitlock...).
Apply one of them only. --list prints every name with its description.

No Roland code is shipped here: the patcher reads the original file, checks it is exactly
the supported version, rewrites a few instructions, adds the payload and rebuilds the
module header (size and byte-sum) so that the official updater accepts it.
"""
import argparse, hashlib, json, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tr8fw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 0x60000000
# Release of this project (CHANGELOG.md). The web flasher shows it (site/patches.json "release").
RELEASE = "1.11"
APPA_SHA256 = "3685edab8bbeaef8752df9ef08a73a9fd2a2e69ba8210016132f6d141f6b452e"  # v1.61, decompressed
APPB_SHA256 = "39fb3f0ced350f223e72047ec15d42eac5b92e2da7acbd35027473a826045871"  # its second processor's image

def thumb_bl(src, dst, link=True):
    """Thumb-2 BL (link=True) or B.W (link=False, a tail call) from src to dst."""
    off = dst - (src + 4)
    assert -(1 << 24) <= off < (1 << 24) and off % 2 == 0
    s = (off >> 24) & 1; i1 = (off >> 23) & 1; i2 = (off >> 22) & 1
    j1 = (~i1 ^ s) & 1; j2 = (~i2 ^ s) & 1
    h1 = 0xF000 | (s << 10) | ((off >> 12) & 0x3FF)
    h2 = (0xD000 if link else 0x9000) | (j1 << 13) | (j2 << 11) | ((off >> 1) & 0x7FF)
    return struct.pack("<HH", h1, h2)

NOP_W = bytes.fromhex("aff30080")

def thumb_mov16(rd, imm16, top=False):
    """Thumb-2 MOVW (top=False) or MOVT (top=True) rd, #imm16."""
    i, imm4, imm3, imm8 = (imm16 >> 11) & 1, imm16 >> 12, (imm16 >> 8) & 7, imm16 & 0xFF
    return struct.pack("<HH", (0xF2C0 if top else 0xF240) | (i << 10) | imm4,
                       (imm3 << 12) | (rd << 8) | imm8)

# The RTOS pool start (literal at 0x600104A8 in FUN_60010430, stock 0x60280988): the patches that
# use the image above the firmware bss move it up (FINDINGS section 12). When two patches of one
# build move it, apply() keeps the higher start.
POOL_SITE, POOL_STOCK = 0x600104A8, struct.pack("<I", 0x60280988)
POOL_STOCK_START, POOL_END = 0x60280988, 0x62000000

PATCHES = {
    "motion": {
        "doc": "Motion recording: hold TR-REC to record, hold CLEAR to erase (docs/MOTION.md)",
        "payload": "patches/motion/payload.json",
        # free regions the payload may use, and ranges that must stay untouched
        "allowed": [(0x60011150, 0x60011464), (0x60011488, 0x60011BB6)],
        "keep": [(0x60011464, 0x60011484)],
        "sites": [
            # (address, original bytes, replacement: "nop", a payload symbol to bl to,
            # "b:symbol" to b.w to, for a tail call, or "ptr:symbol" for a Thumb pointer word)
            (0x60011E00, thumb_bl(0x60011E00, 0x6001114E), "nop"),          # dev dump 1 (frees the cave)
            (0x60011E04, thumb_bl(0x60011E04, 0x600113B2), "nop"),          # dev dump 2 (frees the cave)
            (0x600138C8, thumb_bl(0x600138C8, 0x60013242), "motion_knob"),  # HMI knob event -> screen
            (0x60009862, thumb_bl(0x60009862, 0x6000978E), "motion_step"),  # per step
            (0x60009808, thumb_bl(0x60009808, 0x6000978E), "motion_step"),  # per step (other scale path)
        ],
    },
}
# Diagnostic variant: same sites, payload built with -DMOTION_DIAG (records whatever the mode).
PATCHES["motion-diag"] = dict(PATCHES["motion"], doc="Motion recording, diagnostic build without mode conditions",
                              payload="patches/motion/payload_diag.json")
# Older rule: record while TR-REC mode is active, erase by turning a knob while stopped.
PATCHES["motion-mode"] = dict(PATCHES["motion"], doc="Motion recording, record in TR-REC mode (older rule)",
                              payload="patches/motion/payload_mode.json")
# Hardware probe: same sites, audible test of each link (patches/motion/probe.c, docs/MOTION.md).
PATCHES["motion-probe"] = dict(PATCHES["motion"], doc="Motion hooks hardware probe (no motion, audible test)",
                               payload="patches/motion/payload_probe.json")

# Per-instrument pattern length (patches/poly/poly.c, docs/POLY.md).
# Code in the first developer-dump region, data in the second (motion + poly is "motion-poly").
PATCHES["poly"] = {
    "doc": "Per-instrument length: hold LAST STEP + instrument, press a pad (docs/POLY.md)",
    "payload": "patches/poly/payload.json",
    "allowed": [(0x60011150, 0x60011464), (0x60011488, 0x60011BB6)],
    "keep": [(0x60011464, 0x60011484)],
    "sites": [
        (0x60011E00, thumb_bl(0x60011E00, 0x6001114E), "nop"),          # dev dump 1 (frees the cave)
        (0x60011E04, thumb_bl(0x60011E04, 0x600113B2), "nop"),          # dev dump 2 (frees the cave)
        (0x60009800, thumb_bl(0x60009800, 0x600262F2), "poly_trig"),    # step advance (pre-step path)
        (0x6000985A, thumb_bl(0x6000985A, 0x600262F2), "poly_trig"),    # step advance
        (0x60009884, thumb_bl(0x60009884, 0x600262F2), "poly_trig"),    # step advance at counter 0
        (0x60009A50, thumb_bl(0x60009A50, 0x600262F2), "poly_trig"),    # delayed flam hit
        (0x6000966E, thumb_bl(0x6000966E, 0x60026894), "poly_run"),     # sequencer start
        (0x600096AE, thumb_bl(0x600096AE, 0x60026894), "poly_run"),     # sequencer stop
        (0x60019A10, thumb_bl(0x60019A10, 0x6001B8D6), "poly_last"),    # pad with LAST STEP held
        (0x60016438, thumb_bl(0x60016438, 0x6001774E), "poly_led"),     # step LEDs, LAST STEP view
        (0x60016B56, thumb_bl(0x60016B56, 0x60017722, link=False), "b:poly_lsled"),  # LAST STEP LED
        (0x600163CA, thumb_bl(0x600163CA, 0x6001B12E), "poly_cursor"),  # step pads: cursor step
    ],
}

# Bar chain (patches/chain/chain.c, docs/CHAIN.md).
# Up to eight bars per pattern, each with its own A and B step set: A/B + pad 1..8 selects the bar
# and grows that side's sequence, A+B + pad sets both lengths. The code, the 128-byte index and a
# RAM cache of the bars live in the application image above the firmware bss (0x60281200): the
# patcher grows the image to cover them and the RTOS pool start moves by 64 KB, the motion-poly
# move. The developer-dump cave is left to motion/poly, so the chain combines with them.
CHAIN_IMAGE = (0x60281200, 0x60283200)
_chain_sites = [
    (0x60009614, thumb_bl(0x60009614, 0x6000E404), "chain_var"),    # restart: variation of the pass
    (0x600098CA, thumb_bl(0x600098CA, 0x600095F0), "chain_wrap"),   # pattern wrap: mark it as a wrap
    (0x60016C44, thumb_bl(0x60016C44, 0x60016386), "chain_view"),  # panel paints the step pads
    (0x60013842, thumb_bl(0x60013842, 0x60013B34), "chain_press"),  # button press: before the screen
    (0x600137D2, thumb_bl(0x600137D2, 0x60013B56), "chain_release"),# matching release of that pad
    (0x60017748, thumb_bl(0x60017748, 0x6004BB4C), "chain_led4"),  # raw pad setter
    (0x6001776C, thumb_bl(0x6001776C, 0x6004BB4C), "chain_led4"),  # palette pad setter
    (0x60017E18, thumb_bl(0x60017E18, 0x6004BB4C), "chain_led4"),  # raw pad setter (copy)
    (0x60017E3A, thumb_bl(0x60017E3A, 0x6004BB4C), "chain_led4"),  # palette pad setter (copy)
    (0x6001B7F4, thumb_bl(0x6001B7F4, 0x6000FC78), "chain_commit"), # pattern save: store the bar, not the slot
    (0x600104A8, struct.pack("<I", 0x60280988), struct.pack("<I", 0x60290988)),  # RTOS pool +64 KB
]
PATCHES["chain"] = {
    "doc": "Bar chain: A/B + pad 1..8 selects a bar and sets its side's length, A+B + pad both (docs/CHAIN.md)",
    "payload": "patches/chain/payload.json",
    "allowed": [CHAIN_IMAGE],
    "keep": [],
    "sites": _chain_sites,
}

# Hardware probe: the old cave build, display only (patches/chain/probe.c, docs/CHAIN.md). It
# keeps the LAST STEP fallback dropped in the real build, to show what that branch sees. It uses
# the developer-dump cave and no patch RAM, so it stays a standalone diagnostic.
_probe_sites = [
    (0x60011E00, thumb_bl(0x60011E00, 0x6001114E), "nop"),          # dev dump 1 (frees the cave)
    (0x60011E04, thumb_bl(0x60011E04, 0x600113B2), "nop"),          # dev dump 2 (frees the cave)
] + [s for s in _chain_sites if s[2] not in ("chain_view",)] + [
    (0x600199F6, thumb_bl(0x600199F6, 0x60013168), "chain_pad"),
]
PATCHES["chain-probe"] = {
    "doc": "Bar chain hardware probe: pads and modifiers on the display (no edits)",
    "payload": "patches/chain/payload_probe.json",
    "allowed": [(0x60011150, 0x60011464), (0x60011488, 0x60011BB6)],
    "keep": [(0x60011464, 0x60011484)],
    "sites": [s for s in _probe_sites if s[0] != 0x600104A8],
}

# Motion + poly together (patches/combo). Code in both developer-dump regions; tables in patch
# RAM: the RTOS pool start moves from 0x60280988 to 0x60290988 (64 KB), zeroed by ram_init at boot.
_motion_sites = [s for s in PATCHES["motion"]["sites"] if s[2] != "nop"]
_poly_sites = [s for s in PATCHES["poly"]["sites"] if s[2] != "nop"]
PATCHES["motion-poly"] = {
    "doc": "Motion recording + per-instrument length together (docs/COMBO.md)",
    "payload": "patches/combo/payload.json",
    "allowed": PATCHES["motion"]["allowed"],
    "keep": PATCHES["motion"]["keep"],
    "sites": PATCHES["motion"]["sites"][:2] + _motion_sites + _poly_sites + [
        (0x60010482, thumb_bl(0x60010482, 0x60010430), "ram_init"),     # pool setup: zero patch RAM first
        (0x600104A8, struct.pack("<I", 0x60280988), struct.pack("<I", 0x60290988)),  # RTOS pool start +64 KB
    ],
}

# Conditional trigs (patches/cond/cond.c, docs/COND.md). Code in the application image after the
# chain's region, the condition table in patch RAM after it, with the same pool move as the chain.
COND_IMAGE = (0x60283200, 0x6028F750)
PATCHES["cond"] = {
    "doc": "Conditional trigs: hold TAP, turn SCATTER, press a pad (docs/COND.md)",
    "payload": "patches/cond/payload.json",
    "allowed": [COND_IMAGE],
    "keep": [],
    "sites": [
        (0x60009800, thumb_bl(0x60009800, 0x600262F2), "cond_trig"),    # step advance (pre-step path)
        (0x6000985A, thumb_bl(0x6000985A, 0x600262F2), "cond_trig"),    # step advance
        (0x60009884, thumb_bl(0x60009884, 0x600262F2), "cond_trig"),    # step advance at counter 0
        (0x60009A50, thumb_bl(0x60009A50, 0x600262F2), "cond_trig"),    # delayed flam hit
        (0x6000966E, thumb_bl(0x6000966E, 0x60026894), "cond_run"),     # sequencer start
        (0x600096AE, thumb_bl(0x600096AE, 0x60026894), "cond_run"),     # sequencer stop
        (0x60013842, thumb_bl(0x60013842, 0x60013B34), "cond_press"),   # button press: before the screen
        (0x600137D2, thumb_bl(0x600137D2, 0x60013B56), "cond_release"), # button release
        (0x6001363A, thumb_bl(0x6001363A, 0x60013FB0), "cond_dial"),    # rotary encoders
        (0x60017748, thumb_bl(0x60017748, 0x6004BB4C), "cond_led4"),    # raw pad setter
        (0x6001776C, thumb_bl(0x6001776C, 0x6004BB4C), "cond_led4"),    # palette pad setter
        (0x60017E18, thumb_bl(0x60017E18, 0x6004BB4C), "cond_led4"),    # raw pad setter (copy)
        (0x60017E3A, thumb_bl(0x60017E3A, 0x6004BB4C), "cond_led4"),    # palette pad setter (copy)
        (0x60019F38, thumb_bl(0x60019F38, 0x60016D00), "cond_tick"),    # screen tick: load and save
        (0x600104A8, struct.pack("<I", 0x60280988), struct.pack("<I", 0x60290988)),  # RTOS pool +64 KB
    ],
}

def _merge_sites(*lists):
    """Union of hook lists; two lists may name the same site only with the same replacement."""
    out = {}
    for lst in lists:
        for site in lst:
            a, orig, repl = site
            if a in out and (out[a][1], out[a][2]) != (orig, repl):
                sys.exit(f"two patches disagree about site 0x{a:08x}")
            out[a] = site
    return [out[a] for a in sorted(out)]

# Bar chain on the image region, combined with the cave patches. Each variant has its own payload
# (chain regions + the other payloads) because the test and the web flasher read one file; the
# sites are the union. `patches/chain/build.sh` regenerates the merged payloads.
for _name, _payload, _others in (
        ("motion-chain", "patches/chain/payload_motion.json", ["motion"]),
        ("poly-chain", "patches/chain/payload_poly.json", ["poly"]),
        ("motion-poly-chain", "patches/chain/payload_motion_poly.json", ["motion-poly"])):
    PATCHES[_name] = {
        "doc": "Bar chain + " + " + ".join("per-instrument length" if o == "poly" else
                                           "motion recording" if o == "motion" else
                                           "motion recording + per-instrument length" for o in _others)
               + " together (docs/CHAIN.md, docs/COMBO.md)",
        "payload": _payload,
        "allowed": ([r for o in _others for r in PATCHES[o]["allowed"]] + [CHAIN_IMAGE]),
        "keep": PATCHES[_others[0]]["keep"],
        "sites": _merge_sites(*(PATCHES[o]["sites"] for o in _others), _chain_sites),
    }

# Conditional trigs with the other features (docs/COMBO.md, "With conditional trigs"). Poly and
# the chain keep the hook sites they share with cond and call it in place of the firmware.
_COND_INNER = {"poly_trig", "poly_run", "chain_press", "chain_release", "chain_led4"}

def _with_cond(base):
    sites = {s[0]: s for s in PATCHES[base]["sites"]}
    for site in PATCHES["cond"]["sites"]:
        old = sites.setdefault(site[0], site)
        if old[2] != site[2] and old[2] not in _COND_INNER:
            sys.exit(f"{base} + cond: site 0x{site[0]:08x} is taken by {old[2]}")
    return [sites[a] for a in sorted(sites)]

for _base, _doc in (
        ("motion", "motion recording"),
        ("poly", "per-instrument length"),
        ("motion-poly", "motion recording + per-instrument length"),
        ("chain", "bar chain"),
        ("motion-chain", "bar chain + motion recording"),
        ("poly-chain", "bar chain + per-instrument length"),
        ("motion-poly-chain", "bar chain + motion recording + per-instrument length")):
    PATCHES[_base + "-cond"] = {
        "doc": f"Conditional trigs + {_doc} together (docs/COND.md, docs/COMBO.md)",
        "payload": f"patches/cond/payload_{_base.replace('-', '_')}.json",
        "allowed": PATCHES[_base]["allowed"] + [COND_IMAGE],
        "keep": PATCHES[_base]["keep"],
        "sites": _with_cond(_base),
    }

# Pattern memory (patches/kitlink/core.c + link.c, docs/KITLINK.md). Code at the top of the 64 KB freed
# by the pool move, above the conditional trigs. Its five hook sites are its own, so it combines
# with every build: the sites are the union and the payload a merge (build.sh).
KITLINK_IMAGE = (0x6028F750, 0x60290988)
_kitlink_sites = [
    (0x600196FE, thumb_bl(0x600196FE, 0x600186FA), "b:kitlink_kit"),  # KIT button (global handler)
    (0x60019F56, thumb_bl(0x60019F56, 0x6001B12E), "kitlink_tick"),   # screen tick, every 50 ms
    (0x600138A0, thumb_bl(0x600138A0, 0x6001A27C), "kitlink_ctl"),    # control event (catch)
    (0x6004CE08, thumb_bl(0x6004CE08, 0x600186FA), "kitlink_pad"),    # PTN SELECT pad (double press)
    (0x60016554, thumb_bl(0x60016554, 0x6001774E), "kitlink_led"),    # PTN SELECT pad colour
    (0x600104A8, struct.pack("<I", 0x60280988), struct.pack("<I", 0x60290988)),  # RTOS pool +64 KB
]
PATCHES["kitlink"] = {
    "doc": "Pattern memory (kit + controls): hold PTN SELECT, press KIT (docs/KITLINK.md)",
    "payload": "patches/kitlink/payload.json",
    "allowed": [KITLINK_IMAGE],
    "keep": [],
    "sites": _kitlink_sites,
}
# Lock and recall (patches/kitlink/core.c + lock.c, docs/KITLOCK.md): the same core without the
# pattern memory's two PTN SELECT hooks; or both features in one payload.
_kitlock_sites = [s for s in _kitlink_sites if s[2] not in ("kitlink_pad", "kitlink_led")]
PATCHES["kitlock"] = {
    "doc": "Lock and recall (kit + controls): hold CLEAR, press KIT; hold TAP, press KIT (docs/KITLOCK.md)",
    "payload": "patches/kitlink/payload_lock.json",
    "allowed": [KITLINK_IMAGE],
    "keep": [],
    "sites": _kitlock_sites,
}
PATCHES["kitlink-kitlock"] = {
    "doc": "Pattern memory + lock and recall (docs/KITLINK.md)",
    "payload": "patches/kitlink/payload_both.json",
    "allowed": [KITLINK_IMAGE],
    "keep": [],
    "sites": _kitlink_sites,
}
_KIT_FEATURES = (("kitlink", "", _kitlink_sites, "Pattern memory", "KITLINK"),
                 ("kitlock", "_lock", _kitlock_sites, "Lock and recall", "KITLOCK"),
                 ("kitlink-kitlock", "_both", _kitlink_sites, "Pattern memory + lock and recall", "KITLINK"))
for _base in [n for n in list(PATCHES) if not n.startswith("kit") and not n.endswith(("-diag", "-mode", "-probe"))]:
    for _feat, _suffix, _sites, _title, _doc in _KIT_FEATURES:
        PATCHES[f"{_base}-{_feat}"] = {
            "doc": f"{_title} + {_base} together (docs/{_doc}.md)",
            "payload": f"patches/kitlink/payload{_suffix}_{_base.replace('-', '_')}.json",
            "allowed": PATCHES[_base]["allowed"] + [KITLINK_IMAGE],
            "keep": PATCHES[_base]["keep"],
            "sites": _merge_sites(PATCHES[_base]["sites"], _sites),
        }

# Add-on region (FINDINGS section 12): 64 KB of the image above the 64 KB that the other patches
# share, with the RTOS pool start moved to its end. Its patches (group "addon" in the web
# flasher) have their own hook sites, so they combine with every other build: the patcher and
# the flasher apply the build, then the add-on (--patch BUILD --patch efx-fxcc).
ADDON_IMAGE = (0x60290988, 0x602A0988)
EFX_IMAGE = (ADDON_IMAGE[0], ADDON_IMAGE[0] + 0x100)     # efx and fxcc: their first 256 bytes
_addon_pool = (POOL_SITE, POOL_STOCK, struct.pack("<I", ADDON_IMAGE[1]))   # RTOS pool +128 KB

# Hidden delay types on step pads 9-16 for issue #8 (patches/efx/efx.c, docs/EFX.md). The range
# max of Efx id 0x8A (delay type) in the parameter table goes from 7 to 15, so the panel handler
# FUN_6004DDF0 takes pads 9-16 (values 8..15); the delay type callback (table word 0x6007F260)
# maps 8..15 (pads 9-16) through the table efx_pick (default 8-11, 13-16; --efx-pick changes it).
# 32 bytes in the add-on region; nothing new is stored. The range max of Efx id 0x89 (reverb type)
# goes from 7 to 14: the firmware has 15 reverb presets (table 0x60068BC0), and the stock callback
# 0x600210C8 takes the value as it is, so pads 9-15 give the presets 8..14 without any code.
EFX_RANGE_MAX = 0x6005D3EC + 16 * 0x8A + 4        # max word of the id's 16-byte record
REVERB_RANGE_MAX = 0x6005D3EC + 16 * 0x89 + 4
PATCHES["efx"] = {
    "doc": "DELAY step pads 9-16 and REVERB step pads 9-15 select hidden effect types (docs/EFX.md)",
    "payload": "patches/efx/payload.json",
    "allowed": [EFX_IMAGE],
    "keep": [],
    "sites": [
        (EFX_RANGE_MAX, struct.pack("<i", 7), struct.pack("<i", 15)),       # delay type range max
        (0x6007F260, struct.pack("<I", 0x600216E3), "ptr:efx_delay_type"),  # delay type callback
        (REVERB_RANGE_MAX, struct.pack("<i", 7), struct.pack("<i", 14)),    # reverb type range max
        _addon_pool,
    ],
    # The types of pads 9-16 (efx_pick in efx.c): 8 bytes of the payload that --efx-pick and the
    # web flasher may change, each a delay type 0..16.
    "tables": {"efx-pick": {"symbol": "efx_pick", "size": 8, "min": 0, "max": 16}},
}

# Effect types and sends by MIDI CC (patches/fxcc/fxcc.c, docs/FXCC.md): the only call of the
# MIDI CC receive FUN_60004966 (0x600050CA, after the channel check) goes to the payload, which
# handles CC 102-119 and 72-78 and passes every other CC on. In the add-on region. With "efx",
# one payload holds both (patches/fxcc/payload_efx_fxcc.json).
_fxcc_site = (0x600050CA, thumb_bl(0x600050CA, 0x60004966), "fxcc_receive")
PATCHES["fxcc"] = {
    "doc": "Effect types and per-instrument effect sends by MIDI CC 102-119, 72-78 (docs/FXCC.md)",
    "payload": "patches/fxcc/payload.json",
    "allowed": [EFX_IMAGE],
    "keep": [],
    "sites": [_fxcc_site, _addon_pool],
}
PATCHES["efx-fxcc"] = {
    "doc": "Hidden delay and reverb types + effects by MIDI CC (docs/EFX.md, docs/FXCC.md)",
    "payload": "patches/fxcc/payload_efx_fxcc.json",
    "allowed": [EFX_IMAGE],
    "keep": [],
    "sites": PATCHES["efx"]["sites"][:3] + [_fxcc_site, _addon_pool],
    "tables": PATCHES["efx"]["tables"],
}

# Motion v2 (patches/motion2, docs/MOTION2.md): motion recording and step locks, per pattern, kept
# in flash at 0x3AE000. An add-on in the region after efx and fxcc: the control and step sites of
# motion v1 (so not with "motion"), the TR-REC screen's press and release words, and the free
# call in the screen tick. It has 36 KB; the space from there to the solo add-on is free.
SOLO_IMAGE = (ADDON_IMAGE[1] - 0xA00, ADDON_IMAGE[1] - 0x600)   # solo: 1 KB
FXFOCUS_IMAGE = (SOLO_IMAGE[1], ADDON_IMAGE[1] - 0x200)          # fxfocus: 1 KB; the last 512 bytes are free
MOTION2_IMAGE = (EFX_IMAGE[1], EFX_IMAGE[1] + 0x9000)            # motion v2: 36 KB
USBMIDI_IMAGE = (SOLO_IMAGE[0] - 0x100, SOLO_IMAGE[0])           # usbmidi: 256 bytes
TONEPAD_IMAGE = (USBMIDI_IMAGE[0] - 0x40, USBMIDI_IMAGE[0])       # fmbd, fmsd: 64 bytes
FMRS_IMAGE = (TONEPAD_IMAGE[0] - 0x40, TONEPAD_IMAGE[0])         # fmrs: 64 bytes
FMTOM_IMAGE = (FMRS_IMAGE[0] - 0x40, FMRS_IMAGE[1])               # fmtom, alone or with fmrs, fmhh, fmcy: 128 bytes
FMHC_IMAGE = (FMTOM_IMAGE[0] - 0x300, FMTOM_IMAGE[0])            # fmhc, alone or with fmbd and fmsd: 768 bytes
ADDON_FREE = (MOTION2_IMAGE[1], FMHC_IMAGE[0])                   # 24640 bytes for new add-ons: take them from the top
PATCHES["motion2"] = {
    "doc": "Motion v2: per-pattern motion in flash; TR-REC: hold a step pad and turn a control (docs/MOTION2.md)",
    "payload": "patches/motion2/payload.json",
    "allowed": [MOTION2_IMAGE],
    "keep": [],
    "sites": [
        (0x600138C8, thumb_bl(0x600138C8, 0x60013242), "m2_knob"),     # control event -> screen
        (0x60009862, thumb_bl(0x60009862, 0x6000978E), "m2_step"),     # per step
        (0x60009808, thumb_bl(0x60009808, 0x6000978E), "m2_step"),     # per step (other scale path)
        (0x6007B718, struct.pack("<I", 0x6004C2D1), "ptr:m2_press"),    # TR-REC screen: press
        (0x6007B71C, struct.pack("<I", 0x6004C21D), "ptr:m2_release"),  # TR-REC screen: release
        (0x60019F64, thumb_bl(0x60019F64, 0x60008C98), "m2_tick"),     # screen tick, every 50 ms
        _addon_pool,
    ],
}

# USB MIDI timing (patches/usbmidi/usbmidi.c, docs/USBMIDI.md): when no program on the computer reads
# the USB MIDI, the stock send waits 200 ms each time its ring is full, and the sequencer is late. The
# two "is USB ready?" calls of the send functions go to the payload, which empties a stuck ring first.
PATCHES["usbmidi"] = {
    "doc": "Steady timing over USB when nobody reads the MIDI (docs/USBMIDI.md)",
    "payload": "patches/usbmidi/payload.json",
    "allowed": [USBMIDI_IMAGE],
    "keep": [],
    "sites": [
        (0x600087CA, thumb_bl(0x600087CA, 0x600087A4), "um_ready"),    # send of one packet
        (0x600087E6, thumb_bl(0x600087E6, 0x600087A4), "um_ready"),    # send of several packets
        _addon_pool,
    ],
}

# Solo for issue #9 (patches/solo/solo.c, docs/SOLO.md): in INST PLAY and INST REC, TAP + step 16
# opens a SOLO mode where pads 1-11 and the instrument buttons toggle an instrument's solo;
# CLEAR + step 16 clears them. The two tail calls of the mute gain function FUN_6000DF2A get the
# instruments that are not soloed added to the mute mask; the stock mutes are not changed. The
# press, release and leave words of the two screens' vtables (one handler each: the screen's
# vtable picks the stock one), the pad colour calls of FUN_60016386 in modes 2 and 3 and the row
# button LED call. CLEAR + step 16 in MUTE mode clears the stock mutes. Nothing is stored.
PATCHES["solo"] = {
    "doc": "Solo: INST PLAY/REC, TAP + step 16 = SOLO mode, pads 1-11 solo (docs/SOLO.md)",
    "payload": "patches/solo/payload.json",
    "allowed": [SOLO_IMAGE],
    "keep": [],
    "sites": [
        (0x6007C6E0, struct.pack("<I", 0x6004F471), "ptr:solo_exit"),     # INST PLAY: leave
        (0x6007C6E4, struct.pack("<I", 0x6004F21D), "ptr:solo_press"),    # INST PLAY: press
        (0x6007C6E8, struct.pack("<I", 0x6004F055), "ptr:solo_release"),  # INST PLAY: release
        (0x6007BEC4, struct.pack("<I", 0x6004DC2D), "ptr:solo_exit"),      # INST REC: leave
        (0x6007BEC8, struct.pack("<I", 0x6004D94D), "ptr:solo_press"),     # INST REC: press
        (0x6007BECC, struct.pack("<I", 0x6004D8A1), "ptr:solo_release"),   # INST REC: release
        (0x6004C658, thumb_bl(0x6004C658, 0x6000DF2A, link=False), "b:solo_gain"),  # mute gain
        (0x6004C684, thumb_bl(0x6004C684, 0x6000DF2A, link=False), "b:solo_gain"),  # mute gain
        (0x600165FA, thumb_bl(0x600165FA, 0x6001774E), "solo_led"),     # INST PLAY pad colour
        (0x60016654, thumb_bl(0x60016654, 0x6001774E), "solo_led"),     # INST PLAY pad colour (MUTE)
        (0x600166FC, thumb_bl(0x600166FC, 0x6001774E), "solo_led"),     # INST REC pad colour
        (0x60016754, thumb_bl(0x60016754, 0x6001774E), "solo_led"),     # INST REC pad colour (MUTE)
        (0x60016C70, thumb_bl(0x60016C70, 0x60015EFA), "solo_rows"),    # row button LEDs (repaint 0x10)
        _addon_pool,
    ],
}
# FX focus for issue #10 (patches/fxfocus/fxfocus.c, docs/FXFOCUS.md): while the pattern plays,
# instrument button(s) held + a REVERB or DELAY knob moved put those instruments alone into that
# effect on every step; the other instruments keep their programmed effect steps. The global
# control table call (tail call at 0x600138D8) arms it, the sequencer clock tick (0x600090D0)
# reads the held buttons, and two calls of the engine thunk send the sends at each step
# (0x60026374, before the hits) and the stock sends back at a stop (0x600268C4). 1 KB of the
# add-on region; nothing is stored, the kit is not written.
PATCHES["fxfocus"] = {
    "doc": "FX focus: hold instrument button(s) + turn REVERB or DELAY = those tracks alone in the effect (docs/FXFOCUS.md)",
    "payload": "patches/fxfocus/payload.json",
    "allowed": [FXFOCUS_IMAGE],
    "keep": [],
    "sites": [
        (0x600138D8, thumb_bl(0x600138D8, 0x60013F6A, link=False), "b:fxf_ctl"),  # control table
        (0x600090D0, thumb_bl(0x600090D0, 0x6000989C), "fxf_tick"),       # sequencer clock tick
        (0x60026374, thumb_bl(0x60026374, 0x6004BCBE), "fxf_step_entry"),  # step -> engine
        (0x600268C4, thumb_bl(0x600268C4, 0x6004BCBE), "fxf_run_entry"),   # run flag -> engine
        _addon_pool,
    ],
}
ADDONS = ("efx", "fxcc", "efx-fxcc", "motion2", "solo", "fxfocus", "usbmidi", "fmbd", "fmsd", "fmbd-fmsd", "fmhc", "fmbd-fmsd-fmhc", "fmrs", "fmhh", "fmrs-fmhh",
          "fmcy", "fmrs-fmcy", "fmhh-fmcy", "fmrs-fmhh-fmcy", "fmtom", "fmrs-fmtom", "fmhh-fmtom", "fmcy-fmtom", "fmrs-fmhh-fmtom",
          "fmrs-fmcy-fmtom", "fmhh-fmcy-fmtom", "fmrs-fmhh-fmcy-fmtom")

# Effects probe for issue #8 (patches/efx/probe.c, docs/EFX.md): pads 1..8 of DELAY play the
# delay types 8..13, 16, 15 that the pads do not reach, and the display shows the type. The parameter-
# change table word of the delay type callback (0x6007F260, FUN_600216E2) points to the payload
# instead ("ptr:" replacement). Code in the developer-dump cave; nothing is stored.
PATCHES["efx-probe"] = {
    "doc": "Effects probe: DELAY pads 1..8 play the hidden delay types 8-13, 16, 15 (docs/EFX.md)",
    "payload": "patches/efx/payload_probe.json",
    "allowed": PATCHES["motion"]["allowed"],
    "keep": PATCHES["motion"]["keep"],
    "sites": PATCHES["motion"]["sites"][:2] + [
        (0x6007F260, struct.pack("<I", 0x600216E3), "ptr:efx_delay_type"),  # delay type callback
    ],
}

# CPU probe for issue #7 (patches/cpuprobe/cpuprobe.c, docs/CPUPROBE.md): the time in the audio
# interrupt and in the kernel's idle loop. Two pointers lead to the payload; read the result with the
# monitor (cpuprobe-midimon, tools/cpuprobe.py). Code in the developer-dump cave; nothing is stored.
PATCHES["cpuprobe"] = {
    "doc": "CPU probe: measures the free CPU time, for research (docs/CPUPROBE.md)",
    "payload": "patches/cpuprobe/payload.json",
    "allowed": PATCHES["motion"]["allowed"],
    "keep": PATCHES["motion"]["keep"],
    "sites": PATCHES["motion"]["sites"][:2] + [
        (0x60001CB8, struct.pack("<I", 0x01005265), "ptr:cp_audio"),   # audio interrupt handler
        (0x6012AF40, struct.pack("<I", 0x01004D65), "ptr:cp_idle"),    # kernel idle routine
    ],
}

# FM bass drums and FM snare drum, experiments for issue #7 (patches/fmbd, patches/fmsd, docs/FMBD.md, docs/FMSD.md): DSP programs
# written over those of BD tones 8 and 9 and SD tone 8, complete stock tones that no pad selects, and their length in the program record.
# These tones get the knob functions of BD tone 3 or SD tone 2: one byte in each "tbb" table (address of the word that holds it, the word, the new word).
# "tone_last" at the four calls of FUN_6001AB08 lets the panel select the pads; "tone_keep" keeps these tones after a kit load. The drums share it, so there is a third patch for all.
FMBD_CODE, FMBD_RECORD, FMBD_STOCK_LEN, FMBD_LEN = 0x60087610, 0x600879F4, 966, 580
FMBD9_CODE, FMBD9_RECORD, FMBD9_STOCK_LEN, FMBD9_LEN = 0x60087A68, 0x60087E70, 1004, 756
FMSD_CODE, FMSD_RECORD, FMSD_STOCK_LEN, FMSD_LEN = 0x6008BC28, 0x6008C698, 2630, 636
# address of the tables' word for tones 5 to 8, that word, the word for tones 9 to 11, the byte of BD tone 3
_BD_TABLES = [(0x6002379E, "152e2e1a", "1f242900", 0x0B), (0x600238FE, "152e2e1a", "1f242900", 0x0B), (0x60023AFC, "f4e0fbf1", "f0efee00", 0xD9),
              (0x60023BC0, "1b0d2229", "30373e00", 0x06), (0x60023DA0, "10151a1f", "24292e00", 0x06), (0x60023E14, "10151a1f", "24292e00", 0x06),
              (0x60023E88, "10151a1f", "24292e00", 0x06), (0x60023EFC, "10151a1f", "24292e00", 0x06), (0x60023F70, "10151a1f", "24294500", 0x06)]
FMBD_KNOBS = [(a, w, w[:6] + "%02x" % new) for a, w, _, new in _BD_TABLES]
FMBD9_KNOBS = [(a + 4, w, "%02x" % new + w[2:]) for a, _, w, new in _BD_TABLES]
FMSD_KNOBS = [(a, w, w[:6] + "%02x" % new) for a, w, new in (
              (0x60023810, "1f1f151a", 0x06), (0x60023970, "24151a1f", 0x06), (0x6002406E, "91a6adb4", 0x91),
              (0x600240BA, "091e252c", 0x09), (0x6002424C, "12171c21", 0x12), (0x600242A6, "12171c21", 0x12),
              (0x60024300, "12171c21", 0x12), (0x6002435A, "12171c21", 0x12), (0x600243B4, "12171c40", 0x12))]
_tonepad_sites = [(a, thumb_bl(a, 0x6001AB08), "tone_last") for a in (0x60016808, 0x6001AB68, 0x6001AB9C, 0x6004DE6E)] + \
                 [(0x600510FA, thumb_bl(0x600510FA, 0x6000FA2C), "tone_keep")]


def _fm_tone(record, stock_len, length, knobs):
    return [(record + 4, struct.pack("<I", stock_len), struct.pack("<I", length))] + \
           [(a, bytes.fromhex(w), bytes.fromhex(new)) for a, w, new in knobs]


_fmbd_sites = _fm_tone(FMBD_RECORD, FMBD_STOCK_LEN, FMBD_LEN, FMBD_KNOBS) + \
              _fm_tone(FMBD9_RECORD, FMBD9_STOCK_LEN, FMBD9_LEN, FMBD9_KNOBS)
_fmsd_sites = _fm_tone(FMSD_RECORD, FMSD_STOCK_LEN, FMSD_LEN, FMSD_KNOBS)
_fmbd_room = [(FMBD_CODE, FMBD_CODE + FMBD_STOCK_LEN), (FMBD9_CODE, FMBD9_CODE + FMBD9_STOCK_LEN)]
_fmsd_room = [(FMSD_CODE, FMSD_CODE + FMSD_STOCK_LEN)]
PATCHES["fmbd"] = {
    "doc": "FM bass drums on BD pads 8 and 9, an experiment (docs/FMBD.md)",
    "payload": "patches/fmbd/payload.json",
    "allowed": _fmbd_room + [TONEPAD_IMAGE],
    "keep": [],
    "sites": _fmbd_sites + _tonepad_sites + [_addon_pool],
}
PATCHES["fmsd"] = {
    "doc": "FM snare drum on SD pad 8, an experiment (docs/FMSD.md)",
    "payload": "patches/fmsd/payload.json",
    "allowed": _fmsd_room + [TONEPAD_IMAGE],
    "keep": [],
    "sites": _fmsd_sites + _tonepad_sites + [_addon_pool],
}
PATCHES["fmbd-fmsd"] = {
    "doc": "FM bass drums on BD pads 8 and 9, FM snare drum on SD pad 8 (docs/FMBD.md, docs/FMSD.md)",
    "payload": "patches/fmsd/payload_fmbd_fmsd.json",
    "allowed": _fmbd_room + _fmsd_room + [TONEPAD_IMAGE],
    "keep": [],
    "sites": _fmbd_sites + _fmsd_sites + _tonepad_sites + [_addon_pool],
}

# FM shaker on HC pad 8 (patches/fmhc, docs/FMHC.md, issue #7): an eighth tone, so no stock tone is replaced. The two tables of program records have two empty
# entries after HC tone 7. Eight switches choose what HC does by its tone: "cmp #7" becomes "cmp #8", and the padding byte after each "tbb" table becomes the
# byte of HC tone 2, whose knob functions the shaker uses. (address of the tbb, the 4 bytes before it, the bytes for tones 5 to 8). BD and SD share the pads' code.
FMHC_RECORD = FMHC_IMAGE[0] + 0x48
_HC_TBB = [(0x6002386E, "072828d2", "181d2200"), (0x600239D8, "072828d2", "181d2200"), (0x6002449E, "072c7bd2", "aab1b800"),
              (0x600244EA, "072c35d2", "20272e00"), (0x60024684, "072a28d2", "181d2200"), (0x600246E0, "072a28d2", "181d2200"),
              (0x6002473C, "072a28d2", "181d2200"), (0x60024798, "072a28d2", "181d2200")]
_fmhc_sites = [(0x6008FD48, bytes(4), struct.pack("<I", FMHC_RECORD)), (0x6008FD6C, bytes(4), struct.pack("<I", 0x6008D7E4))] + \
              [(a - 4, bytes.fromhex(c), b"\x08" + bytes.fromhex(c)[1:]) for a, c, _ in _HC_TBB] + \
              [(a + 8, bytes.fromhex(w), bytes.fromhex(w)[:3] + new) for (a, _, w), new in zip(_HC_TBB, (b"\x09", b"\x09", b"\x95", b"\x0b", b"\x09", b"\x09", b"\x09", b"\x09"))]
PATCHES["fmhc"] = {
    "doc": "FM shaker on HC pad 8, an experiment (docs/FMHC.md)",
    "payload": "patches/fmhc/payload.json",
    "allowed": [FMHC_IMAGE],
    "keep": [],
    "sites": _fmhc_sites + _tonepad_sites + [_addon_pool],
}
PATCHES["fmbd-fmsd-fmhc"] = {
    "doc": "all FM drums of the main processor: bass drums, snare, shaker (docs/FMDRUMS.md)",
    "payload": "patches/fmhc/payload_fmbd_fmsd_fmhc.json",
    "allowed": _fmbd_room + _fmsd_room + [FMHC_IMAGE],
    "keep": [],
    "sites": _fmbd_sites + _fmsd_sites + _fmhc_sites + _tonepad_sites + [_addon_pool],
}

# FM clave and bell on RS pad 6 (patches/fmrs, docs/FMRS.md, issue #7): a sixth tone, so no stock tone is replaced. RS plays on the second processor:
# "b" is what changes in its image (appB). The way to a tone above the stock ones there is andrdobr666's (tr8-samples, MIT): the selector
# at the limit check of the tone change and at the kit load, code at 0x60110000, the start of the RTOS memory pool moved above it.
FMRS_B_IMAGE = (0x60110000, 0x60111000)
_APPB_POOL = (struct.pack("<I", 0x6010D760), struct.pack("<I", FMRS_B_IMAGE[1]))
PATCHES["fmrs"] = {
    "doc": "FM clave and bell on RS pad 6, an experiment (docs/FMRS.md)",
    "payload": "patches/fmrs/payload.json",
    "allowed": [FMRS_IMAGE],
    "keep": [],
    "sites": [(0x6001AB40, bytes.fromhex("50f82400"), "rs_last"), (0x600510E4, thumb_bl(0x600510E4, 0x6000F844), "rs_read"), _addon_pool],
    "b": {
        "payload": "patches/fmrs/payload_b.json",
        "allowed": [FMRS_B_IMAGE],
        "keep": [],
        "sites": [(0x600081AE, bytes.fromhex("052c00d3"), "rs_select"), (0x600081B2, bytes.fromhex("0024844e"), bytes.fromhex("00bf844e")),
                  (0x60006E7A, bytes.fromhex("a6484038"), "rs_kit"), (0x6000443C, *_APPB_POOL), (0x601017AC, *_APPB_POOL)],
    },
}

# FM hi-hats on CH and OH pad 6 (patches/fmhh, docs/FMHH.md, issue #7), the same way as fmrs. They use its hook sites and its memory, so "fmrs-fmhh" is a patch too.
# FM cymbals on CC pad 7 and RC pad 9 (patches/fmcy, docs/FMCY.md) share them too: one patch for each set of these drums.
FMCY_B_IMAGE = (FMRS_B_IMAGE[0], 0x60112000)
# drum: limit check of its tone change on the second processor, the eight stock bytes there, selector
_FM2 = {"fmhh": [(0x60008504, "052c00d30024b94e", "ch_select"), (0x60008918, "052c00d30024ca4d", "oh_select")],
        "fmrs": [(0x600081AE, "052c00d30024844e", "rs_select")],
        "fmcy": [(0x60008CD6, "062c00d30024e64e", "cc_select"), (0x6000901A, "092c00d30024154e", "rc_select")],
        "fmtom": [(0x60007420, "092c00d30024a04e", "lt_select"), (0x60007892, "092c00d30024974e", "mt_select"), (0x60007D1E, "092c00d300248c4e", "ht_select")]}
def _fm2(path, drums, last, read, room, doc, pads=FMRS_IMAGE):
    checks = [(at, bytes.fromhex(b), sym) for d in drums for at, b, sym in _FM2[d]]
    pool = (0x6010D760).to_bytes(4, "little"), room[1].to_bytes(4, "little")
    return {
        "doc": doc,
        "payload": f"patches/{path}.json",
        "allowed": [pads],
        "keep": [],
        "sites": [(0x6001AB40, bytes.fromhex("50f82400"), last), (0x600510E4, thumb_bl(0x600510E4, 0x6000F844), read), _addon_pool],
        "b": {
            "payload": f"patches/{path}_b.json",
            "allowed": [room],
            "keep": [],
            "sites": [(at, b[:4], sym) for at, b, sym in checks] + [(at + 4, b[4:], b"\x00\xbf" + b[6:]) for at, b, _ in checks] +
                     [(0x60006E7A, bytes.fromhex("a6484038"), "pad6_kit"), (0x6000443C, *pool), (0x601017AC, *pool)],
        },
    }
PATCHES["fmhh"] = _fm2("fmhh/payload", ["fmhh"], "pad6_last", "pad6_read", FMRS_B_IMAGE,
                       "FM closed and open hi-hat on CH and OH pad 6, an experiment (docs/FMHH.md)")
PATCHES["fmrs-fmhh"] = _fm2("fmhh/payload_fmrs_fmhh", ["fmhh", "fmrs"], "pad6_last", "pad6_read", FMRS_B_IMAGE,
                            "FM clave on RS pad 6 and FM hi-hats on CH and OH pad 6 (docs/FMHH.md)")
for _drums, _doc in ((("fmcy",), "FM crash on CC pad 7 and FM ride on RC pad 9, an experiment (docs/FMCY.md)"),
                     (("fmrs", "fmcy"), "FM clave on RS pad 6 and FM cymbals (docs/FMCY.md)"),
                     (("fmhh", "fmcy"), "FM hi-hats on CH and OH pad 6 and FM cymbals (docs/FMCY.md)"),
                     (("fmrs", "fmhh", "fmcy"), "all FM drums of the second processor: clave, hi-hats, cymbals (docs/FMCY.md)")):
    _tail = "" if len(_drums) == 1 else "_" + "_".join(_drums)
    PATCHES["-".join(_drums)] = _fm2("fmcy/payload" + _tail, _drums, "fm_last", "fm_read", FMCY_B_IMAGE, _doc)
# FM toms on pads 10 and 11 of LT, MT and HT, FM zaps on pads 12 and 13 (patches/fmtom, docs/FMTOM.md): the same again, with every set of the drums above.
FMTOM_B_IMAGE = (FMRS_B_IMAGE[0], 0x60114000)
for _name in (n for n in ADDONS if n.endswith("fmtom")):
    _drums = _name.split("-")
    _tail = "" if len(_drums) == 1 else "_" + "_".join(_drums)
    PATCHES[_name] = _fm2("fmtom/payload" + _tail, _drums, "tom_last", "tom_read", FMTOM_B_IMAGE, "FM toms and zaps on LT, MT and HT pads 10 to 13" + (
        ", an experiment" if len(_drums) == 1 else ", with " + ", ".join({"fmrs": "FM clave", "fmhh": "FM hi-hats", "fmcy": "FM cymbals"}[d] for d in _drums[:-1])) + " (docs/FMTOM.md)", FMTOM_IMAGE)

# One name for several patches: all the FM drums (docs/FMDRUMS.md). The web flasher offers only this one, as one mod.
BUNDLES = {"fmdrums": ("fmbd-fmsd-fmhc", "fmrs-fmhh-fmcy-fmtom")}

# MIDI monitor, a research tool (patches/midimon/midimon.c, docs/MIDIMON.md): SysEx requests
# F0 7D 54 38 ... read the unit's memory and its trace. The stock SysEx dispatcher's first call
# (to FUN_60007F62) goes to the payload, which passes every other message on. Three trace hooks:
# the sound-engine thunk (its movw/movt target), the parameter write and Roland's printf. The
# payload has its own 8 KB above the add-on region, and the RTOS pool start moves to its end
# (0x602A2988), so "<build>-midimon" exists for every build. Nothing is stored.
MIDIMON_IMAGE = (ADDON_IMAGE[1], ADDON_IMAGE[1] + 0x2000)
# Trace kind 4: thunks into the sound engine's fast code (thunk, target), in the order of the
# entries mm_tr_e0..e7 in midimon.c.
MIDIMON_ENGINE = [(0x6004BB88, 0x01006F71), (0x6004BBB0, 0x0100746F), (0x6004B962, 0x010081DB),
                  (0x6004BB9C, 0x01008189), (0x6004BB92, 0x01006FC3), (0x6004BCDC, 0x01008107),
                  (0x6004BCD2, 0x01007F31), (0x6004BCC8, 0x0100771B)]
_POOL_SITE, _POOL_STOCK = POOL_SITE, POOL_STOCK
_midimon_sites = [
    (0x60007FF8, thumb_bl(0x60007FF8, 0x60007F62), "midimon_sysex"),  # SysEx dispatcher
    (0x6004BCBE, thumb_mov16(12, 0x7753), "movw12:mm_tr_dsp"),        # sound-engine thunk
    (0x6004BCC2, thumb_mov16(12, 0x0100, True), "movt12:mm_tr_dsp"),
    (0x6000F930, thumb_bl(0x6000F930, 0x6000F694), "mm_tr_prm"),      # parameter write
    (0x60049F8E, thumb_bl(0x60049F8E, 0x6004AC2C), "mm_tr_txt"),      # Roland's printf
] + [
    site for n, (thunk, target) in enumerate(MIDIMON_ENGINE) for site in (
        (thunk, thumb_mov16(12, target & 0xFFFF), f"movw12:mm_tr_e{n}"),
        (thunk + 4, thumb_mov16(12, target >> 16, True), f"movt12:mm_tr_e{n}"))
] + [
    (_POOL_SITE, _POOL_STOCK, struct.pack("<I", MIDIMON_IMAGE[1])),   # RTOS pool +136 KB
]
PATCHES["midimon"] = {
    "doc": "MIDI monitor: read the unit's memory with SysEx, for research (docs/MIDIMON.md)",
    "payload": "patches/midimon/payload.json",
    "allowed": [MIDIMON_IMAGE],
    "keep": [],
    "sites": _midimon_sites,
}
for _base in [n for n in list(PATCHES) if n != "midimon"]:
    PATCHES[f"{_base}-midimon"] = {
        "doc": f"MIDI monitor + {_base} (docs/MIDIMON.md)",
        "payload": [PATCHES[_base]["payload"], "patches/midimon/payload.json"],
        "allowed": PATCHES[_base]["allowed"] + [MIDIMON_IMAGE],
        "keep": PATCHES[_base]["keep"],
        # the monitor's pool move (+136 KB) replaces the build's own, if it has one
        "sites": [s for s in PATCHES[_base]["sites"] if s[0] != _POOL_SITE] + _midimon_sites,
        "tables": PATCHES[_base].get("tables", {}),
        **({"b": PATCHES[_base]["b"]} if "b" in PATCHES[_base] else {}),
    }

def load_payload(spec):
    """The spec's payload; a list of payloads (a "-midimon" build) is merged as a union, as
    tools/merge_payloads.py does: the parts were linked for disjoint regions."""
    paths = spec["payload"] if isinstance(spec["payload"], list) else [spec["payload"]]
    pay = {"regions": [], "symbols": {}, "ram": []}
    for path in paths:
        p = json.load(open(os.path.join(ROOT, path)))
        for r in p["regions"]:
            a, n = r["addr"], len(r["data"]) // 2
            for q in pay["regions"]:
                if q["addr"] < a + n and a < q["addr"] + len(q["data"]) // 2 and q != r:
                    sys.exit(f"payload regions overlap at 0x{a:08x} ({path})")
            if r not in pay["regions"]:
                pay["regions"].append(r)
        for k, v in p["symbols"].items():
            if pay["symbols"].setdefault(k, v) != v:
                sys.exit(f"symbol {k} differs between payloads ({path})")
        pay["ram"] += [r for r in p.get("ram", []) if r not in pay["ram"]]
    return pay

def load_app(img):
    m = tr8fw.parse(img, dict(tr8fw.MODULES)["appA"])
    if not m["name"].startswith("TR-8:Appli      18-0926_11:19:43"):
        sys.exit(f"unsupported application module: {m['name']!r} (only v1.61 is supported)")
    if not m["sum_ok"]:
        sys.exit("application module byte-sum is wrong: corrupted input file")
    app, used = tr8fw.lzss(m["payload"], m["dsz"])
    if hashlib.sha256(app).hexdigest() != APPA_SHA256:
        sys.exit("application does not match the known v1.61 image (already patched, or another version)")
    return bytearray(app)

def load_app_b(img):
    """The second processor's image, which only a patch with a "b" part changes."""
    m = tr8fw.parse(img, dict(tr8fw.MODULES)["appB"])
    app, used = tr8fw.lzss(m["payload"], m["dsz"])
    if not m["sum_ok"] or hashlib.sha256(app).hexdigest() != APPB_SHA256:
        sys.exit("the second application does not match the known v1.61 image")
    return bytearray(app)

# The updater erases and writes only the blocks first..last of the trailer, one 4 KB sector each
# (FINDINGS section 3). Motion v2 keeps its log in 0x3AE000..0x3B9FFF, the pattern memory and the
# lock theirs in 0x3BA000..0x3C1FFF, the conditional trigs theirs in 0x3C2000..0x3D9FFF and the
# bar chain its log and scratch block in 0x3DA000..0x3DFFFF, which the v1.61 file fills with 0xFF
# padding. A patched file ends its range at block 0x3AD, so flashing another build keeps all
# four. Roland's own file still rewrites them, and a build of v1.6 or earlier (range end 0x3B9)
# rewrites the motion v2 log.
KEEP_FROM = 0x3AE

def keep_log(out):
    """End the trailer's block range below the patches' logs; only padding is left out."""
    first, last, bsz, total = tr8fw.trailer(out)
    if any(b != 0xFF for b in out[KEEP_FROM * bsz:(last + 1) * bsz]):
        sys.exit(f"blocks from 0x{KEEP_FROM:X} on are not padding: refusing to shorten the update range")
    struct.pack_into("<I", out, len(out) - 12, KEEP_FROM - 1)

def check_container(img, last_block=0x3DF):
    first, last, bsz, total = tr8fw.trailer(img)
    if total != len(img) - 16 or (first, last, bsz) != (0x30, last_block, 0x1000):
        sys.exit("unexpected trailer: not a TR-8 v1.61 TR8_UPD.BIN")
    for key, base in tr8fw.MODULES:
        if not tr8fw.parse(img, base)["sum_ok"]:
            sys.exit(f"module {key} byte-sum is wrong: corrupted input file")

def set_table(app, spec, syms, regions, name, values):
    """Write a patch table (spec["tables"]) into the image: each value checked, inside the payload."""
    t = spec["tables"][name]
    if len(values) != t["size"] or any(not t["min"] <= v <= t["max"] for v in values):
        sys.exit(f"{name}: give {t['size']} values from {t['min']} to {t['max']}")
    a = syms[t["symbol"]]
    if not any(r["addr"] <= a and a + t["size"] <= r["addr"] + len(r["data"]) // 2 for r in regions):
        sys.exit(f"{name}: the table is not in the payload")
    app[a - BASE:a - BASE + t["size"]] = bytes(values)
    print(f"  table    {name} = {','.join(map(str, values))}")

def apply(app, spec, tables=None):
    pay = load_payload(spec)
    syms = pay["symbols"]
    for addr, orig, repl in spec["sites"]:
        o = addr - BASE
        if addr == POOL_SITE and isinstance(repl, bytes):   # the pool start: the higher of the moves
            cur, want = struct.unpack_from("<I", app, o)[0], struct.unpack("<I", repl)[0]
            if orig != POOL_STOCK or not POOL_STOCK_START <= cur < POOL_END or want < POOL_STOCK_START:
                sys.exit(f"unexpected bytes at the RTOS pool start 0x{addr:08x}")
            struct.pack_into("<I", app, o, max(cur, want))
            continue
        if app[o:o + 4] != orig:
            sys.exit(f"unexpected bytes at 0x{addr:08x}: {app[o:o+4].hex()} (expected {orig.hex()})")
        if isinstance(repl, bytes):                     # raw replacement (a literal)
            app[o:o + 4] = repl
        else:
            sym, top = repl.split(":")[-1], repl.startswith("movt")
            app[o:o + 4] = NOP_W if repl == "nop" else \
                thumb_mov16(int(repl[4:repl.index(":")]), (syms[sym] >> 16) if top
                            else syms[sym] & 0xFFFF, top) if repl.startswith(("movw", "movt")) else \
                struct.pack("<I", syms[repl[4:]] | 1) if repl.startswith("ptr:") else \
                thumb_bl(addr, syms[repl[2:]] & ~1, link=False) if repl.startswith("b:") else \
                thumb_bl(addr, syms[repl] & ~1)
    for r in pay["regions"]:
        a, data = r["addr"], bytes.fromhex(r["data"])
        if not any(lo <= a and a + len(data) <= hi for lo, hi in spec["allowed"]):
            sys.exit(f"payload section {r['section']} at 0x{a:08x} is outside the free regions")
        for lo, hi in spec["keep"]:
            if a < hi and lo < a + len(data):
                sys.exit(f"payload section {r['section']} overlaps a protected range")
        end = a - BASE + len(data)
        if end > len(app):                      # image region above the bss: grow the image
            app.extend(b"\0" * (end - len(app)))
        app[a - BASE:end] = data
        print(f"  {r['section']:8s} 0x{a:08x} {len(data)} bytes")
    for name, values in (tables or {}).items():
        if name in spec.get("tables", {}):
            set_table(app, spec, syms, pay["regions"], name, values)
    for r in pay.get("ram", []):
        print(f"  {r['section']:8s} 0x{r['addr']:08x} {r['size']} bytes (patch RAM, not in the image)")
    for addr, _, repl in spec["sites"]:
        print(f"  site     0x{addr:08x} -> {repl.hex() if isinstance(repl, bytes) else repl}")
    return app

def apply_all(app, names, tables=None):
    """Apply the patches in order. Two patches must not share free memory: before 2026-12-16,
    efx then fxcc wrote fxcc's code over efx's without a word (site/tr8patch.js checks the same)."""
    used = []
    for name in names:
        print(f"patch {name}: {PATCHES[name]['doc']}")
        mine = [(r["addr"], r["addr"] + len(r["data"]) // 2) for r in load_payload(PATCHES[name])["regions"]]
        if any(lo < h and l < hi for lo, hi in mine for l, h in used):
            sys.exit(f"{name}: its code uses the same free memory as a patch before it: these patches "
                     "cannot be combined (efx + fxcc: use efx-fxcc; fmbd + fmsd: use fmbd-fmsd, with fmhc: fmbd-fmsd-fmhc; fmrs, fmhh, fmcy, fmtom: one patch with these names in this order, as fmrs-fmhh)")
        used += mine
        app = apply(app, PATCHES[name], tables)
    return app

def apply_all_b(img, names):
    """The second processor's image with the "b" parts of the patches, or None when no patch has one."""
    specs = [(name, PATCHES[name]["b"]) for name in names if "b" in PATCHES[name]]
    if not specs:
        return None
    app, used = load_app_b(img), []
    for name, spec in specs:
        print(f"patch {name}, second processor")
        mine = [(r["addr"], r["addr"] + len(r["data"]) // 2) for r in load_payload(spec)["regions"]]
        if any(lo < h and l < hi for lo, hi in mine for l, h in used):
            sys.exit(f"{name}: its code uses the same free memory of the second processor as a patch before it")
        used += mine
        app = apply(app, spec)
    return app

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", nargs="?"); ap.add_argument("output", nargs="?")
    ap.add_argument("--patch", action="append", choices=sorted([*PATCHES, *BUNDLES]), help="default: motion")
    ap.add_argument("--check", action="store_true", help="only verify the input file")
    ap.add_argument("--efx-pick", metavar="T9,...,T16",
                    help="efx: the delay types (0-16) of DELAY pads 9-16, default 8,9,10,11,13,14,15,16")
    ap.add_argument("--list", action="store_true", help="list the available patches")
    ap.add_argument("--version", action="version", version=f"tr8-re {RELEASE} (TR-8 system v1.61)")
    a = ap.parse_args()
    if a.list:
        for name, spec in PATCHES.items():
            print(f"{name:14s} {spec['doc']}")
        for name, parts in BUNDLES.items():
            print(f"{name:14s} = {' + '.join(parts)}")
        return
    names = [p for n in a.patch or ["motion"] for p in BUNDLES.get(n, (n,))]
    if not a.input: ap.error("input file required")
    img = open(a.input, "rb").read()
    check_container(img)
    app = load_app(img)
    print("input: TR-8 v1.61 TR8_UPD.BIN, all checks OK")
    if a.check: return
    if not a.output: ap.error("output path required")
    tables = {}
    if a.efx_pick:
        try:
            tables["efx-pick"] = [int(v) for v in a.efx_pick.split(",")]
        except ValueError:
            ap.error("--efx-pick: comma-separated numbers")
        if not any("efx-pick" in PATCHES[n].get("tables", {}) for n in names):
            ap.error("--efx-pick needs a patch with the hidden delay types (efx)")
    app = apply_all(app, names, tables)
    app_b = apply_all_b(img, names)
    tr8fw.pack(img, "appA", bytes(app), a.output)
    if app_b is not None:
        tr8fw.pack(open(a.output, "rb").read(), "appB", bytes(app_b), a.output)
    out = bytearray(open(a.output, "rb").read())
    keep_log(out)
    open(a.output, "wb").write(out)
    check_container(out, KEEP_FROM - 1)
    print(f"written {a.output}: rename it to TR8_UPD.BIN and flash it as described in docs/UPDATE.md")

if __name__ == "__main__":
    main()
