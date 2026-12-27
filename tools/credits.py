"""Who is credited for what (CLAUDE.md "Permanent rule: credits").

One entry per feature, idea or report that led to a change. Entries are only added: never remove
one or shorten what it says. tools/build_site.py shows them on the web flasher's mod cards;
tests/check_credits.py checks that every one is also in the README, the patch document and the
CHANGELOG.
"""
CREDITS = [
    # feature: the web flasher card it appears on; doc: the patch document.
    {"feature": "chain", "doc": "docs/CHAIN.md", "name": "Andrei Dabrakou", "login": "andrdobr666",
     "role": {"en": "Designed and written by", "fr": "Conçu et écrit par"}},
    {"feature": "chain", "doc": "docs/CHAIN.md", "name": "Marizu", "login": "Marizu",
     "role": {"en": "Copy between A and B, both ways: request by", "fr": "Copie entre A et B, dans les deux sens : demande de"}},
    {"feature": "cond", "doc": "docs/COND.md", "name": "jkanizzle", "login": "jkanizzle",
     "role": {"en": "Idea and request by", "fr": "Idée et demande de"}},
    {"feature": "kitlink", "doc": "docs/KITLINK.md", "name": "Guntheriscariot", "login": "Guntheriscariot",
     "role": {"en": "Idea and request by", "fr": "Idée et demande de"}},
    {"feature": "efx", "doc": "docs/EFX.md", "name": "h7g8yf7n6t-alt", "login": "h7g8yf7n6t-alt",
     "role": {"en": "Idea and request by", "fr": "Idée et demande de"}},
    {"feature": "solo", "doc": "docs/SOLO.md", "name": "yesfuckingplease", "login": "yesfuckingplease",
     "role": {"en": "Idea and request by", "fr": "Idée et demande de"}},
    {"feature": "fxfocus", "doc": "docs/FXFOCUS.md", "name": "yesfuckingplease", "login": "yesfuckingplease",
     "role": {"en": "Idea and request by", "fr": "Idée et demande de"}},
    {"feature": "fmbd", "doc": "docs/FMBD.md", "name": "yesfuckingplease", "login": "yesfuckingplease",
     "role": {"en": "Idea of an FM engine by", "fr": "Idée d'un moteur FM de"}},
    {"feature": "fmbd", "doc": "docs/FMBD.md", "name": "wtkdwc", "login": "wtkdwc",
     "role": {"en": "Request for more drum engines by", "fr": "Demande de nouveaux moteurs de batterie de"}},
    {"feature": "fmbd", "doc": "docs/FMBD.md", "name": "cold-inferno", "login": "cold-inferno",
     "role": {"en": "DSP programs of the TR-8 found by", "fr": "Programmes DSP de la TR-8 trouvés par"}},
    {"feature": "fmbd", "doc": "docs/FMBD.md", "name": "enorrmann", "login": "enorrmann",
     "role": {"en": "DSP instruction set, assembler and emulator by", "fr": "Jeu d'instructions du DSP, assembleur et émulateur de"}},
    {"feature": "usbmidi", "doc": "docs/USBMIDI.md", "name": "amplogik", "login": "amplogik",
     "role": {"en": "Cause of the uneven timing found by", "fr": "Cause du rythme irrégulier trouvée par"}},
    {"feature": "fmsd", "doc": "docs/FMSD.md", "name": "yesfuckingplease", "login": "yesfuckingplease",
     "role": {"en": "Idea of an FM engine by", "fr": "Idée d'un moteur FM de"}},
    {"feature": "fmsd", "doc": "docs/FMSD.md", "name": "wtkdwc", "login": "wtkdwc",
     "role": {"en": "Request for more drum engines by", "fr": "Demande de nouveaux moteurs de batterie de"}},
    {"feature": "fmsd", "doc": "docs/FMSD.md", "name": "cold-inferno", "login": "cold-inferno",
     "role": {"en": "DSP programs of the TR-8 found by", "fr": "Programmes DSP de la TR-8 trouvés par"}},
    {"feature": "fmsd", "doc": "docs/FMSD.md", "name": "enorrmann", "login": "enorrmann",
     "role": {"en": "DSP instruction set, assembler and emulator by", "fr": "Jeu d'instructions du DSP, assembleur et émulateur de"}},
    {"feature": "fmsd", "doc": "docs/FMSD.md", "name": "Emilie Gillet", "login": "pichenettes",
     "role": {"en": "Recipe of the synthetic snare (Mutable Instruments Plaits) by", "fr": "Recette de la caisse claire synthétique (Mutable Instruments Plaits) de"}},
    {"feature": "fmrs", "doc": "docs/FMRS.md", "name": "yesfuckingplease", "login": "yesfuckingplease",
     "role": {"en": "Idea of an FM engine by", "fr": "Idée d'un moteur FM de"}},
    {"feature": "fmrs", "doc": "docs/FMRS.md", "name": "wtkdwc", "login": "wtkdwc",
     "role": {"en": "Request for more drum engines by", "fr": "Demande de nouveaux moteurs de batterie de"}},
    {"feature": "fmrs", "doc": "docs/FMRS.md", "name": "Andrei Dabrakou", "login": "andrdobr666",
     "role": {"en": "Way to add a tone on the second processor (tr8-samples) by", "fr": "Méthode pour ajouter un son sur le second processeur (tr8-samples) de"}},
    {"feature": "fmrs", "doc": "docs/FMRS.md", "name": "cold-inferno", "login": "cold-inferno",
     "role": {"en": "DSP programs of the TR-8 found by", "fr": "Programmes DSP de la TR-8 trouvés par"}},
    {"feature": "fmrs", "doc": "docs/FMRS.md", "name": "enorrmann", "login": "enorrmann",
     "role": {"en": "DSP instruction set, assembler and emulator by", "fr": "Jeu d'instructions du DSP, assembleur et émulateur de"}},
]
