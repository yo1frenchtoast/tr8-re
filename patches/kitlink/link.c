/* Pattern memory (docs/KITLINK.md), on the pattern state core (core.c). Idea: Guntheriscariot
 * (issue #5).
 *
 *   hold PTN SELECT, press KIT -> memory on for the current pattern: it is linked to the kit in
 *                                 use ("L  2" for kit 2) and the values of the 48 controls are its
 *                                 snapshot. If it was on: off (" OFF"), and unlocked.
 *                                 Several patterns can share a kit.
 *   leave a pattern with memory, or leave its controls still for 2 s -> its snapshot = the
 *                                  values of the controls in use (written to flash if changed),
 *                                  unless it is locked (lock.c).
 *   double press on a pattern pad (PTN SELECT, the same pad twice within 0.3 s) -> the change
 *                                  is stock even if the pattern has memory: no kit load, no recall.
 *                                  The pattern's snapshot is kept until a control is moved on it.
 *   PTN SELECT pads -> the patterns with memory are green (the stock colour of other patterns
 *                                  otherwise; current, pending and chained pads stay stock).
 *
 * Hooks (panel task):
 *   kitlink_pad  replaces "bl FUN_600186FA" (Setup[3] = pad) at 0x6004CE08, a bare pad press in
 *                the PTN SELECT screen's press handler FUN_6004CCEC: times the press.
 *   kitlink_led  replaces "bl FUN_6001774E" at 0x60016554, the PTN SELECT pad loop of the step
 *                LED painter FUN_60016386: the colour of a pattern with memory.
 */
#include "core.h"

#define DOUBLE_TICKS 6              /* a second press of the same pad within 0.3 s: double press */
#define COL_OTHER  0x0E             /* stock PTN SELECT colour of a pattern that is not in use */
#define COL_MEMORY TR8_COL_IN       /* green: a pattern with memory */

/* Panel task only. */
static uint8_t since_pad = 0xFF; /* ticks since the last PTN SELECT pad press (saturates) */
static int8_t last_press = -1;   /* pad of that press */
static int8_t skip_pad = -1;     /* pattern chosen by a double press: changed to without recall */

void link_tick(void)
{
    if (since_pad < 0xFF)
        since_pad++;
}

int link_wait(void)
{
    return since_pad < DOUBLE_TICKS;
}

int link_skip(int pat)
{
    int skip = skip_pad == pat;
    skip_pad = -1;
    return skip;
}

void link_same(void)
{
    if (skip_pad == last_pat && since_pad >= DOUBLE_TICKS)
        skip_pad = -1;                    /* double press on the pattern in use: nothing */
}

/* PTN SELECT + KIT on pattern pat (in use): memory on or off. */
int link_press(int pat)
{
    int kit = TR8_SETUP_GET(TR8_HMI_SETUP, TR8_SETUP_KIT, 0);
    if (links[pat]) {
        set_link(pat, 0);
        if (is_locked(pat)) {
            locked &= (uint16_t)~(1u << pat);
            store_mark(pat);
        }
        show(" OFF");
    } else if ((unsigned)kit < NKIT) {
        set_link(pat, kit + 1);
        bare = 0;
        take(pat);                       /* the kit and the controls are already in use */
        show_kit(kit);
    } else {
        show("----");                    /* no valid kit in use: nothing linked */
    }
    return 1;
}

/* Replaces "bl FUN_600186FA" at 0x6004CE08: the PTN SELECT screen sets Setup[3] (the pattern
 * chosen) to a bare pad. The same pad again within DOUBLE_TICKS is a double press: the change to
 * that pattern will be stock. Then the stock setter. */
void kitlink_pad(void *db, int idx, int pad, int arg)
{
    if (last_pat >= 0) {
        skip_pad = (int8_t)(pad == last_press && since_pad < DOUBLE_TICKS ? pad : -1);
        last_press = (int8_t)pad;
        since_pad = 0;
    }
    TR8_HMI_SET(db, idx, pad, arg);
}

/* Replaces "bl FUN_6001774E" at 0x60016554 (PTN SELECT pads, led = 0x1D + pattern): a pattern
 * with memory that has the stock "other pattern" colour gets its own. */
void kitlink_led(int led, unsigned colour)
{
    unsigned p = (unsigned)(led - TR8_LED_STEP(0));
    if (colour == COL_OTHER && last_pat >= 0 && p < NPAT && links[p])
        colour = COL_MEMORY;
    TR8_FN_STEP_LED(led, colour);
}
