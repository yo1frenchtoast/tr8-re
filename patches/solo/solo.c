/*
 * TR-8 v1.61 solo: play only the chosen instruments (docs/SOLO.md, issue #9 by
 * yesfuckingplease). An add-on: it has its own hook sites and combines with every build.
 *
 * Rules, in INST PLAY and INST REC (the screens of the stock MUTE mode):
 *   TAP held + step 16          -> SOLO mode on or off.
 *   CLEAR held + step 16        -> MUTE mode: every stock mute is cleared; SOLO mode: every solo
 *                                  is; out of both: the solos if there are any, else the mutes.
 *   SOLO mode, pads 1-11 or an instrument button
 *                               -> that instrument's solo on or off.
 *   SOLO mode, step 16          -> SOLO mode off (the solos stay).
 * While at least one instrument is soloed, only the soloed instruments sound. A solo does not
 * change the stock mutes: a muted instrument that is soloed stays silent, and the mutes are as before
 * when the solos are cleared. Leaving the screen (another mode button) ends the SOLO mode; the
 * solos stay. Nothing is stored: the solos are lost at power off.
 *
 * LEDs: in SOLO mode, pads 1-11 are green for a soloed instrument and white for the others (as
 * the MUTE mode shows a muted one), step 16 is green, and only the buttons of the soloed
 * instruments are lit. Out of the SOLO mode and of the MUTE mode, step 16 is green while a solo
 * is on.
 *
 * How: the mute gain function FUN_6000DF2A(ctx, mask) gets the mask of the stock mutes; the
 * payload adds the instruments that are not soloed. The sound is cut as the stock mute cuts it
 * (gain 0.0 in the sound engine) [unit, build 47]. The mutes are cleared with the stock setter,
 * as the MUTE mode's own pads write them. The MIDI notes that the sequencer sends are not changed.
 *
 * Tasks: solo_press, solo_release, solo_exit, solo_led and solo_rows run in the panel task;
 * solo_gain in the sequencer task. solo_mask and solo_mode are written by the panel task only
 * (one store each); solo_gain only reads solo_mask. No flash access.
 *
 * Hooks (tools/tr8patch.py, PATCHES["solo"]):
 *   solo_press / solo_release / solo_exit
 *       INST PLAY vtable words 0x6007C6E4, 0x6007C6E8, 0x6007C6E0 and INST REC vtable words
 *       0x6007BEC8, 0x6007BECC, 0x6007BEC4; the screen's vtable picks the stock handler;
 *   solo_gain  replaces the tail calls "b.w FUN_6000DF2A" at 0x6004C658 and 0x6004C684;
 *   solo_led   replaces "bl FUN_6001774E" at 0x600165FA, 0x60016654 (INST PLAY pads) and
 *              0x600166FC, 0x60016754 (INST REC pads) in FUN_60016386;
 *   solo_rows  replaces "bl FUN_60015EFA" at 0x60016C70 (row button LEDs, repaint bit 0x10).
 */
#include "tr8_v161.h"

#define NINST      11
#define ALL        0x7FFu                        /* the 11 instruments of the gain mask */
#define PAD_MUTE   15                            /* step 16 */
#define BTN_INST0  0x21                          /* instrument buttons 0x21..0x2B */
#define COL_SOLO   0x2A                          /* green (1, 9, 2) */

volatile uint16_t solo_mask;                     /* bit i: instrument i soloed (panel order) */
volatile uint8_t  solo_mode;                     /* 1: pads and buttons toggle the solos */
static uint32_t   taken;                         /* presses the payload took: bit of tbit(id) */

static __attribute__((noinline)) void repaint(void)
{
    *TR8_HMI_PANEL |= TR8_HMI_REPAINT_MUTE;     /* pads, row buttons, and 0x08 as the stock */
}

/* The stock handlers of the screen: its first word is its vtable (the factories write it). */
struct ops { tr8_screen_fn1 exit; tr8_screen_btn_fn press, release; };
static const struct ops PLAY = { TR8_FN_INSTPLAY_EXIT, TR8_FN_INSTPLAY_PRESS, TR8_FN_INSTPLAY_RELEASE };
static const struct ops REC  = { TR8_FN_INSTREC_EXIT,  TR8_FN_INSTREC_PRESS,  TR8_FN_INSTREC_RELEASE };
static __attribute__((noinline)) const struct ops *stock(void *screen)
{
    return *(uint32_t *)screen == TR8_INSTPLAY_VTABLE ? &PLAY : &REC;
}

/* The bit of a button id that the payload can take: pads 0..15 -> 0..15, instrument buttons
 * 0x21..0x2B -> 16..26; 0 for any other id. */
static uint32_t tbit(int id)
{
    if ((unsigned)id < 16)
        return 1u << id;
    if ((unsigned)(id - BTN_INST0) < NINST)
        return 1u << (id - BTN_INST0 + 16);
    return 0;
}

/* CLEAR + step 16. The setter writes only the mutes that are on. */
static void clear_all(void)
{
    if (solo_mode || (solo_mask && !TR8_SETUP_GET(TR8_HMI_SETUP, TR8_SETUP_MUTE_MODE, 0))) {
        solo_mask = 0;
        return;
    }
    for (int i = 0; i < NINST; i++)
        TR8_HMI_SET(TR8_HMI_SETUP, TR8_FN_MUTE_IDX(TR8_HMI_SETUP, i), 0, 0);
}

int solo_press(void *screen, int id)
{
    /* the instrument of a pad (0..10) or an instrument button (0x21..0x2B), as the stock MUTE
     * mode reads it (the same table, FUN_6001B238); NINST or more for any other id */
    unsigned i = id < 16 ? (unsigned)id : (unsigned)(id - BTN_INST0);
    int clear = TR8_BTN_HELD(TR8_BTN_CLEAR);

    if (!TR8_BTN_HELD(TR8_BTN_LAST_STEP)) {      /* LAST STEP + pad: the stock length gesture */
        if (id == PAD_MUTE) {
            if (TR8_BTN_HELD(TR8_BTN_TAP)) {
                solo_mode ^= 1;
                *TR8_TAP_STATE = 0;              /* the TAP press was a modifier, not a tap */
                goto take;
            }
            if (clear) {
                clear_all();
                goto take;
            }
            if (solo_mode) {
                solo_mode = 0;
                goto take;
            }
        } else if (solo_mode && !clear && i < NINST) {
            solo_mask ^= (uint16_t)(1u << i);
            goto take;
        }
    }
    return stock(screen)->press(screen, id);
take:
    taken |= tbit(id);
    repaint();
    return 1;
}

/* The release of a press that the payload took is taken too: the stock release would end a
 * pad hit or a mute that never started. */
int solo_release(void *screen, int id)
{
    uint32_t b = tbit(id);
    if (taken & b) {
        taken &= ~b;
        return 1;
    }
    return stock(screen)->release(screen, id);
}

/* Leaving the screen (another mode): the SOLO mode ends, the solos stay. */
void solo_exit(void *screen)
{
    solo_mode = 0;
    taken = 0;
    repaint();
    stock(screen)->exit(screen);
}

/* Sequencer task: the stock mutes, plus every instrument that is not soloed. */
void solo_gain(void *ctx, unsigned mask)
{
    unsigned s = solo_mask;
    if (s)
        mask |= ~s & ALL;
    TR8_FN_MUTE_GAIN(ctx, mask);
}

/* Pad colours of INST PLAY and INST REC (FUN_60016386, modes 2 and 3). */
void solo_led(int led, unsigned colour)
{
    unsigned pad = (unsigned)(led - TR8_LED_STEP(0));
    if (pad == PAD_MUTE) {
        /* step 16: green in SOLO mode, and out of it while a solo is on, unless the stock paints
         * the MUTE mode (TR8_COL_MUTE_OFF is its colour out of MUTE mode) */
        if (solo_mode || (solo_mask && colour == TR8_COL_MUTE_OFF))
            colour = COL_SOLO;
    } else if (solo_mode && pad < NINST) {
        colour = (solo_mask >> pad & 1) ? COL_SOLO : TR8_COL_MUTE_OFF;
    }
    TR8_FN_STEP_LED(led, colour);
}

/* Row button LEDs: the stock ones, then in SOLO mode only the soloed instruments lit. */
void solo_rows(void)
{
    TR8_FN_ROW_LEDS();
    if (solo_mode)
        for (int i = 0; i < NINST; i++)
            TR8_FN_LED3(TR8_LED_INST(i), solo_mask >> i & 1, 9);
}
