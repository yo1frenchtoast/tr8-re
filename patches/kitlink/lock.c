/* Lock and recall (docs/KITLOCK.md), on the pattern state core (core.c).
 *
 *   hold CLEAR, press KIT -> lock the pattern in use: its snapshot = the controls in use, the kit
 *                            in use is linked to it and saved into its own memory if edited (the
 *                            effect types too with the "effects with kit" option). "LOCK".
 *                            On a locked pattern: unlock ("UNLK"); without the pattern memory
 *                            (link.c) the link is removed too.
 *   hold TAP, press KIT   -> recall: the locked pattern's kit is loaded again from its memory
 *                            and the controls take their locked values (catch). " RCL".
 *                            "----" when the pattern in use is not locked.
 * While a pattern is locked, the core takes no snapshot of it and never saves its kit (edits of
 * that kit made on any pattern are not kept), and a change to it loads its kit again from memory.
 * Patterns that share a kit share its locked sound: locking one saves the kit for all. The lock
 * is kept in the pattern's record in the flash log (store.c).
 *
 * The TAP press reaches the stock tap tempo FUN_6001A340 first; one tap only arms it. The tap
 * state (TR8_TAP_STATE) is cleared here, so repeated recalls never set a tempo.
 */
#include "core.h"

static void set_locked(int pat, int on)
{
    uint16_t bit = (uint16_t)(1u << pat);
    locked = on ? locked | bit : locked & (uint16_t)~bit;
    store_mark(pat);
}

/* CLEAR + KIT on pattern pat (in use). */
int lock_press(int pat)
{
    if (is_locked(pat)) {
        set_locked(pat, 0);
        if (!KL_LINK)
            set_link(pat, 0);
        show("UNLK");
        return 1;
    }
    int kit = TR8_SETUP_GET(TR8_HMI_SETUP, TR8_SETUP_KIT, 0);
    if ((unsigned)kit >= NKIT) {
        show("----");                    /* no valid kit in use: nothing locked */
        return 1;
    }
    if (links[pat] != kit + 1)
        set_link(pat, kit + 1);
    save_kit(kit, 1);                    /* the lock is the sound in use, even of a locked kit */
    bare = 0;
    take(pat);
    set_locked(pat, 1);
    show("LOCK");
    return 1;
}

/* TAP + KIT on pattern pat (in use). */
int recall_press(int pat)
{
    *TR8_TAP_STATE = 0;                  /* this TAP press does not count for the tap tempo */
    if (!is_locked(pat) || !links[pat]) {
        show("----");
        return 1;
    }
    use_kit(links[pat] - 1, 1);
    if (have >> pat & 1)
        recall(pat);
    show(" RCL");
    return 1;
}
