#!/usr/bin/env python3
"""Export the patch table of tr8patch.py to site/patches.json for the web flasher.

  python3 -I tools/build_site.py

The web flasher (site/tr8patch.js) applies exactly the same sites and payloads as
tools/tr8patch.py; tests/site_check.mjs checks that both produce the same file.
Run it after every payload rebuild. No Roland data is written: only our payloads,
the original bytes of the patched sites (4 bytes each, used as a check) and the
SHA-256 of the supported application.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tr8patch
from credits import CREDITS

ROOT = tr8patch.ROOT

# What the site offers. Patches not listed here are left out of the site.
# provides: the features a patch gives. The site shows one checkbox per feature
# (the patches that give one feature) and builds the patch whose features are
# exactly the selected ones (motion + poly -> motion-poly).
# group: patches of the same group cannot be combined (same free region).
SHOWN = {
    "motion": dict(group="cave", provides=["motion"], status="tested", doc="docs/MOTION.md",
                   title={"en": "Motion recording", "fr": "Enregistrement de motion"},
                   text={"en": "Hold TR-REC and move a knob or fader while the pattern plays: the moves are "
                               "replayed on each pass. Hold CLEAR and move a control to erase it. RAM only.",
                         "fr": "Maintenir TR-REC et tourner un potentiomètre ou un fader pendant la lecture : "
                               "les mouvements sont rejoués à chaque passage. Maintenir CLEAR et tourner pour "
                               "effacer. En RAM uniquement."}),
    "poly": dict(group="cave", provides=["poly"], status="tested", doc="docs/POLY.md",
                 title={"en": "Per-instrument length (polyrhythm)", "fr": "Longueur par instrument (polyrythme)"},
                 text={"en": "Hold LAST STEP + an instrument button and press a pad: that instrument loops over "
                             "that many steps. The same gesture again goes back to the pattern length. Saved with "
                             "each pattern.",
                       "fr": "Maintenir LAST STEP + un bouton d'instrument et appuyer sur un pad : l'instrument "
                             "boucle sur ce nombre de pas. Le même geste à nouveau revient à la longueur du "
                             "pattern. Sauvegardé avec chaque pattern."}),
    "motion-poly": dict(group="combo", provides=["motion", "poly"], status="tested", doc="docs/COMBO.md",
                        title={"en": "Motion + polyrhythm", "fr": "Motion + polyrythme"},
                        text={"en": "Both mods in one firmware. Their tables move to 64 KB of RAM taken from the "
                                    "system memory pool, which frees the code space. Lengths saved with each pattern, "
                                    "motion in RAM only.",
                              "fr": "Les deux mods dans un seul firmware. Leurs tables passent dans 64 Ko de RAM "
                                    "pris au pool mémoire du système, ce qui libère la place pour le code. Les "
                                    "longueurs sont sauvegardées avec chaque pattern, motion en RAM uniquement."}),
}

# The bar chain lives in the application image above the firmware bss (the patcher grows the
# image and moves the RTOS pool start), so it no longer takes the cave and combines with every
# cave patch. Each combination is a manifest entry whose features are exactly the ticked ones.
_CHAIN_TEXT = {
    "en": "Hold A or B and press pad 1..8 to select that bar and make the side that long; A+B + pad "
          "sets both sides, A+B + CLEAR + pad resets. Each bar keeps its own A and B steps in flash, "
          "so the phrase survives a power cycle.",
    "fr": "Maintenir A ou B et appuyer sur un pad 1..8 pour choisir la mesure et donner cette longueur "
          "au côté ; A+B + pad règle les deux côtés, A+B + CLEAR + pad remet à zéro. Chaque mesure garde "
          "ses propres pas A et B en flash : la phrase survit à une extinction.",
}
def _chain(title_en, title_fr, extra_en, extra_fr):
    return dict(group="image",
                provides=None,   # set below
                status="tested", doc="docs/CHAIN.md",
                title={"en": title_en, "fr": title_fr},
                text={"en": _CHAIN_TEXT["en"] + " " + extra_en,
                      "fr": _CHAIN_TEXT["fr"] + " " + extra_fr})

SHOWN["chain"] = dict(_chain("Bar chain", "Chaîne de mesures",
                             "Works on a real TR-8.",
                             "Fonctionne sur une vraie TR-8."),
                      provides=["chain"])
SHOWN["motion-chain"] = dict(_chain("Bar chain + motion", "Chaîne de mesures + motion",
                                    "Motion recording is included in the same firmware.",
                                    "L'enregistrement de motion est inclus dans le même firmware."),
                             provides=["motion", "chain"])
SHOWN["poly-chain"] = dict(_chain("Bar chain + polyrhythm", "Chaîne de mesures + polyrythme",
                                  "Per-instrument lengths are included in the same firmware.",
                                  "Les longueurs par instrument sont incluses dans le même firmware."),
                           provides=["poly", "chain"])
SHOWN["motion-poly-chain"] = dict(_chain("Bar chain + motion + polyrhythm",
                                         "Chaîne de mesures + motion + polyrythme",
                                         "All three mods in one firmware.",
                                         "Les trois mods dans un seul firmware."),
                                  provides=["motion", "poly", "chain"])

# Conditional trigs, alone and with every combination of the mods above (docs/COND.md "Status").
_COND_TEXT = {
    "en": "Give a step a condition: play on pass A of every B passes, or with a probability. Hold "
          "TAP, choose with the SCATTER dial, press the step's pad. Saved in flash.",
    "fr": "Donnez une condition à un pas : jouer au passage A sur B, ou avec une probabilité. "
          "Maintenez TAP, choisissez avec la molette SCATTER, appuyez sur le pad du pas. "
          "Sauvegardé en flash.",
}
SHOWN["cond"] = dict(group="image", provides=["cond"], status="tested", doc="docs/COND.md",
                     title={"en": "Conditional trigs", "fr": "Trigs conditionnels"},
                     text=_COND_TEXT)
for _base in [n for n in SHOWN if n != "cond"]:
    _meta = SHOWN[_base]
    SHOWN[_base + "-cond"] = dict(
        group="image", provides=_meta["provides"] + ["cond"], status="tested",
        doc="docs/COMBO.md",
        title={k: v + (" + conditional trigs" if k == "en" else " + trigs conditionnels")
               for k, v in _meta["title"].items()},
        text={k: _meta["text"][k] + " " + _COND_TEXT[k] for k in _meta["text"]})


# Pattern memory, alone and with every build above (docs/KITLINK.md). Its hook sites and memory
# are its own, so it combines with all of them. Tested on the owner's unit (KITLINK.md, hardware
# tests; build 40 = motion-poly-chain-cond-kitlink-kitlock, 2026-12-11); released in v1.5.
_KIT_TEXT = {
    "en": "Hold PTN SELECT and press KIT: the pattern keeps the kit in use and the values of the "
          "knobs and faders (all but the master volume). Changing to it loads its kit and brings "
          "each control back; a knob or fader acts again once it reaches the recalled value. "
          "Several patterns can share a kit. In PTN SELECT their pads are green; a double press on "
          "a pad changes to the pattern without bringing its state back.",
    "fr": "Maintenez PTN SELECT et appuyez sur KIT : le pattern garde le kit en cours et les "
          "valeurs des potards et faders (sauf le volume général). Passer à ce pattern charge son "
          "kit et remet chaque contrôle à sa valeur ; un potard ou fader agit à nouveau quand il "
          "atteint la valeur rappelée. Plusieurs patterns peuvent partager un kit. En PTN SELECT, "
          "leurs pads sont verts ; un double appui sur un pad change de pattern sans rappeler son "
          "état.",
}
SHOWN["kitlink"] = dict(group="image", provides=["kitlink"], status="tested", doc="docs/KITLINK.md",
                        title={"en": "Pattern memory", "fr": "Mémoire du pattern"},
                        text=_KIT_TEXT)
for _base in [n for n in SHOWN if n != "kitlink"]:
    _meta = SHOWN[_base]
    SHOWN[_base + "-kitlink"] = dict(
        group="image", provides=_meta["provides"] + ["kitlink"], status=_meta["status"],
        doc="docs/KITLINK.md",
        title={k: v + (" + pattern memory" if k == "en" else " + mémoire du pattern")
               for k, v in _meta["title"].items()},
        text={k: _meta["text"][k] + " " + _KIT_TEXT[k] for k in _meta["text"]})

# Lock and recall, alone, with the pattern memory and with every build above (docs/KITLOCK.md).
# Its hook sites and memory are its own, so it combines with all of them. Tested on a unit: kitlock alone, and with the
# pattern memory and every mod (hardware tests 21-26); the other combinations in emulation.
_LOCK_TEXT = {
    "en": "Hold CLEAR and press KIT: the pattern's kit and the values of the knobs and faders are "
          "locked. Change anything (a drop, a build-up), then hold TAP and press KIT to come back "
          "to the locked state; a knob or fader acts again once it reaches the recalled value. "
          "CLEAR + KIT again unlocks.",
    "fr": "Maintenez CLEAR et appuyez sur KIT : le kit du pattern et les valeurs des potards et "
          "faders sont verrouillés. Changez ce que vous voulez (un drop, une montée), puis "
          "maintenez TAP et appuyez sur KIT pour revenir à l'état verrouillé ; un potard ou fader "
          "agit à nouveau quand il atteint la valeur rappelée. CLEAR + KIT à nouveau déverrouille.",
}
_LOCK_TITLE = {"en": "Lock and recall", "fr": "Verrou et rappel"}
# A build keeps the status of its base.
for _base in [n for n in SHOWN if not n.endswith("kitlink")] + [n for n in SHOWN if n.endswith("kitlink")]:
    _meta = SHOWN[_base]
    SHOWN[_base + "-kitlock"] = dict(
        group="image", provides=_meta["provides"] + ["kitlock"],
        status=_meta["status"],
        doc="docs/KITLOCK.md",
        title={k: v + (" + lock and recall" if k == "en" else " + verrou et rappel")
               for k, v in _meta["title"].items()},
        text={k: _meta["text"][k] + " " + _LOCK_TEXT[k] for k in _meta["text"]})
SHOWN["kitlock"] = dict(group="image", provides=["kitlock"], status="tested", doc="docs/KITLOCK.md",
                        title=_LOCK_TITLE, text=_LOCK_TEXT)


# Hidden delay types (docs/EFX.md, issue #8). Its 32 bytes are in the add-on region (group
# "addon"): the flasher builds the ticked patch, then the add-on, so it combines with every mod.
SHOWN["efx"] = dict(group="addon", provides=["efx"], status="tested", doc="docs/EFX.md",
                    title={"en": "Hidden delay and reverb types", "fr": "Types de delay et de reverb cachés"},
                    text={"en": "In the DELAY type selection, step pads 9-16 select eight delay types "
                                "that the TR-8 has but does not offer: a band-reject filter, a flanger, a short "
                                "comb delay, a phaser, a distortion, an LFO filter, a low-pass filter and a resonant high-pass "
                                "filter on the whole mix (pad 16). Pads 1-8 are unchanged. Saved with the kit. The "
                                "type of each DELAY pad 9-16 can be chosen before you build. In the REVERB type selection, pads 9-15 "
                                "select seven hidden reverbs.",
                          "fr": "Dans la sélection du type de DELAY, les pads 9 à 16 choisissent huit types "
                                "de delay que la TR-8 contient sans les proposer : un filtre coupe-bande, un "
                                "flanger, un delay court en peigne, un phaser, une distorsion, un filtre à LFO, un filtre passe-bas et un "
                                "filtre passe-haut résonant sur tout le mix (pad 16). Les pads 1 à 8 ne "
                                "changent pas. Sauvegardé avec le kit. Le type de chaque pad DELAY 9 à 16 peut être "
                                "choisi avant de construire. Dans la sélection du type de REVERB, les pads 9 à 15 choisissent "
                                "sept reverbs cachées."})

# Effect types and sends by MIDI CC (docs/FXCC.md), alone and with the hidden delay types. Also
# in the add-on region (group "addon").
_FXCC_TEXT = {
    "en": "Set the effect types and the per-instrument effect sends by MIDI CC: CC 102-104 = reverb, "
          "delay, side chain type (0-7 = pad 1-8, hidden types from 8); CC 105-115 = delay send, CC 116-119 and 72-78 = "
          "reverb send of the 11 instruments (64 and up = on).",
    "fr": "Réglez les types d'effet et les départs d'effet par instrument en MIDI CC : CC 102-104 = type "
          "de reverb, de delay, de side chain (0-7 = pad 1-8, types cachés à partir de 8) ; CC 105-115 = départ delay, CC 116-119 et "
          "72-78 = départ reverb des 11 instruments (64 et plus = actif).",
}
SHOWN["fxcc"] = dict(group="addon", provides=["fxcc"], status="tested", doc="docs/FXCC.md",
                     title={"en": "Effects by MIDI CC", "fr": "Effets en MIDI CC"}, text=_FXCC_TEXT)
SHOWN["efx-fxcc"] = dict(group="addon", provides=["efx", "fxcc"], status="tested", doc="docs/FXCC.md",
                         title={"en": "Hidden delay and reverb types + effects by MIDI CC",
                                "fr": "Types de delay et de reverb cachés + effets en MIDI CC"},
                         text={k: SHOWN["efx"]["text"][k] + " " + _FXCC_TEXT[k] for k in _FXCC_TEXT})

# Motion v2 (docs/MOTION2.md): an add-on after efx and fxcc in the add-on region, so it combines
# with every build, except those with motion v1 (same hook sites; "excludes"). Experimental: the
# last unit fix is checked in emulation only.
SHOWN["motion2"] = dict(group="addon", provides=["motion2"], status="experimental", excludes=["motion"],
                        doc="docs/MOTION2.md",
                        title={"en": "Motion v2", "fr": "Motion v2"},
                        text={"en": "In TR-REC, hold a step pad and turn a knob or fader: the value is set on that "
                                    "step only. A short press still toggles the step. Live recording (TR-REC held "
                                    "while playing) and erase (CLEAR) as with motion v1. Each pattern has its own "
                                    "motion, kept in flash. Not with motion recording (v1). Experimental: if a lock "
                                    "plays on the wrong step or anything goes wrong, please open an issue.",
                              "fr": "En TR-REC, maintenez un pad de pas et tournez un potentiomètre ou un fader : "
                                    "la valeur est réglée sur ce pas seulement. Un appui court active ou coupe "
                                    "toujours le pas. Enregistrement en jouant (TR-REC maintenu) et effacement "
                                    "(CLEAR) comme avec motion v1. Chaque pattern a son propre motion, gardé en "
                                    "flash. Pas avec l'enregistrement de motion (v1). Expérimental : si un lock "
                                    "joue sur le mauvais pas ou si quelque chose ne va pas, ouvrez une issue."})

# Solo (docs/SOLO.md, issue #9): an add-on at the end of the add-on region, so it combines with
# every build and with the other add-ons.
SHOWN["solo"] = dict(group="addon", provides=["solo"], status="tested", doc="docs/SOLO.md",
                     title={"en": "Solo", "fr": "Solo"},
                     text={"en": "Play only the instruments you choose. In INST PLAY or INST REC, TAP + step 16 "
                                 "opens the SOLO mode: pads 1-11 (or the instrument buttons) turn the solo of "
                                 "an instrument on or off (pad green, button lit); step 16 leaves. CLEAR + step 16 clears every solo, or in MUTE mode every mute. "
                                 "Your mutes are kept and come back when the solos are cleared.",
                           "fr": "Ne jouez que les instruments choisis. En INST PLAY ou INST REC, TAP + pas 16 "
                                 "ouvre le mode SOLO : les pads 1-11 (ou les boutons d'instrument) activent ou "
                                 "coupent le solo d'un instrument (pad vert, bouton allumé) ; le pas 16 en sort. CLEAR + pas 16 efface "
                                 "tous les solos, ou en mode MUTE tous les mutes. Vos mutes sont gardés et reviennent quand les solos sont "
                                 "effacés."})

# FX focus (docs/FXFOCUS.md, issue #10): an add-on in its own part of the add-on region, so it
# combines with every build and with the other add-ons.
SHOWN["fxfocus"] = dict(group="addon", provides=["fxfocus"], status="tested", doc="docs/FXFOCUS.md",
                        title={"en": "FX focus", "fr": "FX focus"},
                        text={"en": "While the pattern plays, hold an instrument button and turn REVERB or DELAY: "
                                    "that track goes into the effect on every step, until you release the button. "
                                    "Turn the other effect too and it goes into both; hold several buttons for "
                                    "several tracks. The other tracks keep their programmed effect steps.",
                              "fr": "Pendant la lecture, maintenez un bouton d'instrument et tournez REVERB ou "
                                    "DELAY : cette piste part dans l'effet à chaque pas, jusqu'au relâchement du "
                                    "bouton. Tournez aussi l'autre effet et elle part dans les deux ; maintenez "
                                    "plusieurs boutons pour plusieurs pistes. Les autres pistes gardent leurs pas "
                                    "d'effet programmés."})

# FM bass drum and FM snare drum (docs/FMBD.md, docs/FMSD.md, issue #7): DSP programs on BD pads 8 and 9 and SD pad 8, in the place of tones that no pad selects.
# Add-ons; the two share the code that opens the pad, so fmbd-fmsd is a patch too.
_FM_END = {"en": "All the original sounds stay. Experimental: the sound ran on one TR-8 only. If the sound stops or the unit hangs, start with step [1] held and flash Roland's file again.",
           "fr": "Tous les sons d'origine restent. Expérimental : le son n'a tourné que sur une seule TR-8. Si le son s'arrête ou si la machine se bloque, allumez-la avec le pas [1] maintenu et reflashez le fichier de Roland."}
_FMBD_TEXT = {"en": "BD pad 8 selects a two-operator FM bass drum, calculated live by the TR-8's sound chip. ATTACK sets the amount of FM, TUNE the "
                    "pitch, DECAY the length. BD pad 9 selects a hard, industrial one with the same knobs. ",
              "fr": "Le pad 8 de la BD choisit une grosse caisse FM à deux opérateurs, calculée en direct par la puce sonore de la TR-8. ATTACK règle la "
                    "quantité de FM, TUNE la hauteur, DECAY la longueur. Le pad 9 en choisit une version dure, industrielle, avec les mêmes potards. "}
_FMSD_TEXT = {"en": "SD pad 8 selects an FM snare drum, calculated live by the TR-8's sound chip. TUNE sets the pitch, SNAPPY the noise, DECAY the length. ",
              "fr": "Le pad 8 de la SD choisit une caisse claire FM, calculée en direct par la puce sonore de la TR-8. TUNE règle la hauteur, SNAPPY le "
                    "bruit, DECAY la longueur. "}
SHOWN["fmbd"] = dict(group="addon", provides=["fmbd"], status="experimental", doc="docs/FMBD.md",
                     title={"en": "FM bass drum", "fr": "Grosse caisse FM"}, text={k: _FMBD_TEXT[k] + _FM_END[k] for k in _FM_END})
SHOWN["fmsd"] = dict(group="addon", provides=["fmsd"], status="experimental", doc="docs/FMSD.md",
                     title={"en": "FM snare drum", "fr": "Caisse claire FM"}, text={k: _FMSD_TEXT[k] + _FM_END[k] for k in _FM_END})
SHOWN["fmbd-fmsd"] = dict(group="addon", provides=["fmbd", "fmsd"], status="experimental", doc="docs/FMSD.md",
                          title={"en": "FM bass drum + FM snare drum", "fr": "Grosse caisse FM + caisse claire FM"},
                          text={k: _FMBD_TEXT[k] + _FMSD_TEXT[k] + _FM_END[k] for k in _FM_END})

# FM clave and bell (docs/FMRS.md, issue #7): a sixth tone for RS, which plays on the second processor. Its own code, so it combines with the two above.
SHOWN["fmrs"] = dict(group="addon", provides=["fmrs"], status="experimental", doc="docs/FMRS.md",
                     title={"en": "FM clave and bell", "fr": "Clave et cloche FM"},
                     text={"en": "RS pad 6 selects an FM percussion, calculated live by the TR-8's second sound chip. DECAY goes from a dry clave to a bell, "
                                 "TUNE sets the pitch. All the original sounds stay. Experimental: it ran on one TR-8 only. If the sound stops or the unit "
                                 "hangs, start with step [1] held and flash Roland's file again.",
                           "fr": "Le pad 6 du RS choisit une percussion FM, calculée en direct par la seconde puce sonore de la TR-8. DECAY va d'une clave sèche à "
                                 "une cloche, TUNE règle la hauteur. Tous les sons d'origine restent. Expérimental : elle n'a tourné que sur une seule TR-8. Si le son "
                                 "s'arrête ou si la machine se bloque, allumez-la avec le pas [1] maintenu et reflashez le fichier de Roland."})

# FM hi-hats (docs/FMHH.md, issue #7): a sixth tone for CH and OH. They share hook sites and memory with fmrs, so fmrs-fmhh is a patch too.
_FMHH_TEXT = {"en": "CH pad 6 and OH pad 6 select a closed and an open FM hi-hat, calculated live by the TR-8's second sound chip. They have the same metallic sound, and "
                    "CH cuts OH. TUNE sets the pitch, DECAY the length. All the original sounds stay. ",
              "fr": "Le pad 6 de CH et le pad 6 de OH choisissent un charley FM fermé et un charley FM ouvert, calculés en direct par la seconde puce sonore de la TR-8. Ils ont "
                    "le même son métallique, et CH coupe OH. TUNE règle la hauteur, DECAY la longueur. Tous les sons d'origine restent. "}
_FMHH_END = {"en": "Experimental: they ran on one TR-8 only. If the sound stops or the unit hangs, start with step [1] held and flash Roland's file again.",
             "fr": "Expérimental : ils n'ont tourné que sur une seule TR-8. Si le son s'arrête ou si la machine se bloque, allumez-la avec le pas [1] maintenu et reflashez le fichier de Roland."}
SHOWN["fmhh"] = dict(group="addon", provides=["fmhh"], status="experimental", doc="docs/FMHH.md",
                     title={"en": "FM hi-hats", "fr": "Charleys FM"}, text={k: _FMHH_TEXT[k] + _FMHH_END[k] for k in _FMHH_END})
SHOWN["fmrs-fmhh"] = dict(group="addon", provides=["fmrs", "fmhh"], status="experimental", doc="docs/FMHH.md",
                          title={"en": "FM clave and bell + FM hi-hats", "fr": "Clave et cloche FM + charleys FM"},
                          text={"en": "RS pad 6 selects an FM clave and bell. " + _FMHH_TEXT["en"] + _FMHH_END["en"],
                                "fr": "Le pad 6 du RS choisit une clave et cloche FM. " + _FMHH_TEXT["fr"] + _FMHH_END["fr"]})

# FM cymbals (docs/FMCY.md, issue #7): CC tone 7 and RC tone 9. They share hook sites and memory with fmrs and fmhh, so each set is a patch.
_FMCY_TEXT = {"en": "CC pad 7 selects an FM crash and RC pad 9 an FM ride, calculated live by the TR-8's second sound chip. The crash starts bright and ends darker; the ride has a "
                    "short ping on a metallic ring. TUNE sets the pitch, DECAY the length. All the original sounds stay. ",
              "fr": "Le pad 7 de CC choisit une crash FM et le pad 9 de RC une ride FM, calculées en direct par la seconde puce sonore de la TR-8. La crash commence brillante et finit "
                    "plus sombre ; la ride a un ping court sur un fond métallique. TUNE règle la hauteur, DECAY la longueur. Tous les sons d'origine restent. "}
_FMCY_END = {"en": "Experimental: they ran on one TR-8 only. If the sound stops or the unit hangs, start with step [1] held and flash Roland's file again.",
             "fr": "Expérimental : elles n'ont tourné que sur une seule TR-8. Si le son s'arrête ou si la machine se bloque, allumez-la avec le pas [1] maintenu et reflashez le fichier de Roland."}
_FMRS_TEXT = {"en": "RS pad 6 selects an FM clave and bell. ", "fr": "Le pad 6 du RS choisit une clave et cloche FM. "}
_FM2_TITLE = {"fmrs": {"en": "FM clave and bell", "fr": "Clave et cloche FM"}, "fmhh": {"en": "FM hi-hats", "fr": "Charleys FM"}, "fmcy": {"en": "FM cymbals", "fr": "Cymbales FM"}}
for _set in (("fmcy",), ("fmrs", "fmcy"), ("fmhh", "fmcy"), ("fmrs", "fmhh", "fmcy")):
    SHOWN["-".join(_set)] = dict(group="addon", provides=list(_set), status="experimental", doc="docs/FMCY.md",
                                 title={k: " + ".join(_FM2_TITLE[m][k] for m in _set) for k in ("en", "fr")},
                                 text={k: "".join({"fmrs": _FMRS_TEXT, "fmhh": _FMHH_TEXT, "fmcy": _FMCY_TEXT}[m][k] for m in _set) + _FMCY_END[k] for k in ("en", "fr")})

# FM toms (docs/FMTOM.md, issue #7): two more tones for LT, MT and HT, again a patch for each set.
_FMTOM_TEXT = {"en": "Four new sounds for LT, MT and HT, calculated live by the TR-8's second sound chip. Pad 10: a round sine with sub bass. Pad 11: the same low end with an FM attack. Pad 12: a zap, a sine that falls fast. Pad 13: the same with FM, like a laser. "
                     "TUNE sets the pitch, DECAY the length. The toms go lower than the original ones and the zaps start high: turn your speakers down first. All the original sounds stay. ",
               "fr": "Quatre nouveaux sons pour LT, MT et HT, calculés en direct par la seconde puce sonore de la TR-8. Pad 10 : un sinus rond avec du sub. Pad 11 : le même grave avec une attaque FM. Pad 12 : un zap, un sinus qui chute très vite. Pad 13 : le même avec de la FM, façon laser. "
                     "TUNE règle la hauteur, DECAY la longueur. Les toms descendent plus bas que ceux d'origine et les zaps partent des aigus : baissez d'abord vos enceintes. Tous les sons d'origine restent. "}
_FM2_TITLE["fmtom"] = {"en": "FM toms and zaps", "fr": "Toms et zaps FM"}
for _name in (n for n in tr8patch.ADDONS if n.endswith("fmtom")):
    _set = _name.split("-")
    SHOWN[_name] = dict(group="addon", provides=_set, status="experimental", doc="docs/FMTOM.md",
                        title={k: " + ".join(_FM2_TITLE[m][k] for m in _set) for k in ("en", "fr")},
                        text={k: "".join({"fmrs": _FMRS_TEXT, "fmhh": _FMHH_TEXT, "fmcy": _FMCY_TEXT, "fmtom": _FMTOM_TEXT}[m][k] for m in _set) + _FMHH_END[k] for k in ("en", "fr")})

# Steady timing over USB (docs/USBMIDI.md): an add-on in its own part of the add-on region, combines with every build.
SHOWN["usbmidi"] = dict(group="addon", provides=["usbmidi"], status="tested", doc="docs/USBMIDI.md",
                        title={"en": "Steady timing over USB", "fr": "Rythme stable en USB"},
                        text={"en": "When USB is connected and no program on the computer reads the TR-8's MIDI, the original firmware "
                                    "waits up to 200 ms, again and again, and the pattern plays unevenly. This mod removes these waits. "
                                    "Nothing to set. When a program reads the MIDI, nothing changes.",
                              "fr": "Quand l'USB est branché et qu'aucun programme de l'ordinateur ne lit le MIDI de la TR-8, le firmware "
                                    "d'origine attend jusqu'à 200 ms, encore et encore, et le pattern joue de façon irrégulière. Ce mod "
                                    "supprime ces attentes. Rien à régler. Quand un programme lit le MIDI, rien ne change."})

# The line of each mod in the list of the site: its family (FAMILIES in site/app.js) and one
# sentence that says what it is for. The gestures and details are in "text", which the user unfolds.
LINES = {
    "motion": ("seq", "Records knob and fader moves and replays them; lost at power-off",
               "Enregistre et rejoue les mouvements des potards ; perdus à l'extinction"),
    "motion2": ("seq", "Knob values per step and recorded moves, kept with each pattern",
                "Valeurs de potards par pas et mouvements enregistrés, gardés avec chaque pattern"),
    "poly": ("seq", "Each instrument loops over its own number of steps",
             "Chaque instrument boucle sur son propre nombre de pas"),
    "chain": ("seq", "Up to 8 bars per side, each with its own steps",
              "Jusqu'à 8 mesures par côté, chacune avec ses propres pas"),
    "cond": ("seq", "A step plays on some passes only, or by chance",
             "Un pas ne joue qu'à certains passages, ou au hasard"),
    "kitlink": ("kit", "Each pattern recalls its kit and its knob and fader values",
                "Chaque pattern rappelle son kit et les valeurs des potards et faders"),
    "kitlock": ("kit", "Lock a state, change anything, come back to it in one gesture",
                "Verrouillez un état, changez tout, revenez-y d'un geste"),
    "efx": ("fx", "Eight more delay types and seven more reverbs",
            "Huit types de delay et sept reverbs en plus"),
    "fxcc": ("fx", "Effect types and sends controlled by MIDI",
             "Types d'effet et départs d'effet pilotés en MIDI"),
    "fxfocus": ("fx", "Send one track into the reverb or delay while you hold its button",
                "Envoie une piste dans la reverb ou le delay tant que son bouton est maintenu"),
    "solo": ("live", "Hear only the instruments you choose",
             "N'entendre que les instruments choisis"),
    "fmbd": ("snd", "New sounds on BD pads 8 and 9: ATTACK = amount of FM",
             "De nouveaux sons sur les pads 8 et 9 de la BD : ATTACK = quantité de FM"),
    "fmsd": ("snd", "A new sound on SD pad 8: SNAPPY = noise",
             "Un nouveau son sur le pad 8 de la SD : SNAPPY = bruit"),
    "fmrs": ("snd", "A new sound on RS pad 6: DECAY = from clave to bell",
             "Un nouveau son sur le pad 6 du RS : DECAY = de la clave à la cloche"),
    "fmhh": ("snd", "New sounds on CH and OH pad 6: metallic hi-hats, CH cuts OH",
             "De nouveaux sons sur le pad 6 de CH et OH : charleys métalliques, CH coupe OH"),
    "fmcy": ("snd", "New sounds on CC pad 7 and RC pad 9: crash and ride",
             "De nouveaux sons sur le pad 7 de CC et le pad 9 de RC : crash et ride"),
    "fmtom": ("snd", "New sounds on LT, MT and HT: pads 10 and 11 = FM toms, pads 12 and 13 = zaps",
              "De nouveaux sons sur LT, MT et HT : pads 10 et 11 = toms FM, pads 12 et 13 = zaps"),
    "usbmidi": ("live", "The pattern stays even when a computer is connected by USB",
                "Le pattern reste régulier quand un ordinateur est branché en USB"),
}

# The "New" tag in the list of the site: the release that added the mod, or its last new function,
# which the tag then names (EN, FR). The tag goes away by itself: it shows for NEW_FOR releases.
NEW_FOR = 3
NEWS = {
    "chain": ("1.10", "copy B to A", "copie B vers A"),
    "usbmidi": ("1.11", "", ""),
    "fxfocus": ("1.9", "", ""),
    "solo": ("1.8", "", ""),
    "motion2": ("1.8", "", ""),
}

def news(feature, release=tr8patch.RELEASE):
    """The text of the tag, {"en", "fr"} ("" = only the word "New"), or None: not new any more."""
    since, en, fr = NEWS.get(feature, ("0.0", "", ""))
    (major, minor), (now_major, now_minor) = ([int(n) for n in v.split(".")[:2]] for v in (since, release))
    return {"en": en, "fr": fr} if major == now_major and now_minor - minor < NEW_FOR else None

def code(spec, pay):
    """The part of a patch that changes one image: hook sites, regions, symbols."""
    return dict(sites=[{"addr": a, "orig": o.hex(), "repl": {"bytes": r.hex()} if isinstance(r, bytes) else r}
                       for a, o, r in spec["sites"]],
                allowed=spec["allowed"], keep=spec["keep"],
                regions=pay["regions"], symbols=pay["symbols"], ram=pay.get("ram", []))

def main():
    out = {"app_sha256": tr8patch.APPA_SHA256, "appb_sha256": tr8patch.APPB_SHA256, "app_name": "TR-8:Appli      18-0926_11:19:43",
           "version": "1.61", "release": tr8patch.RELEASE, "patches": {}}
    for name, meta in SHOWN.items():
        spec = tr8patch.PATCHES[name]
        pay = json.load(open(os.path.join(ROOT, spec["payload"])))
        out["patches"][name] = dict(meta, credits=[c for c in CREDITS if c["feature"] in meta["provides"]], **code(spec, pay))
        if "b" in spec:                          # what changes in the second processor's image
            out["patches"][name]["b"] = code(spec["b"], tr8patch.load_payload(spec["b"]))
        if len(meta["provides"]) == 1:
            family, en, fr = LINES[meta["provides"][0]]
            out["patches"][name].update(family=family, short={"en": en, "fr": fr})
            if news(meta["provides"][0]):
                out["patches"][name]["news"] = news(meta["provides"][0])
        if spec.get("tables"):
            out["patches"][name]["tables"] = spec["tables"]
    path = os.path.join(ROOT, "site", "patches.json")
    with open(path, "w") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    print(f"written {os.path.relpath(path, ROOT)}: {', '.join(out['patches'])}")

if __name__ == "__main__":
    main()
