/*
 * TR-8 v1.61 solo: play only the chosen instruments (docs/SOLO.md, issue #9 by
 * yesfuckingplease). An add-on: it has its own hook sites and combines with every build.
 *
 * Rules, in INST PLAY and INST REC (the screens of the stock MUTE mode):
 *   TAP held + step 16          -> SOLO mode on or off.
 *   CLEAR held + step 16        -> every solo is cleared.
 *   SOLO mode, pads 1-11 or an instrument button
 *                               -> that instrument's solo on or off.
 *   SOLO mode, step 16          -> SOLO mode off (the solos stay).
 * While at least one instrument is soloed, only the soloed instruments sound. The stock mutes
 * are not changed: a muted instrument that is soloed stays silent, and the mutes are as before
 * when the solos are cleared. Leaving the screen (another mode button) ends the SOLO mode; the
 * solos stay. Nothing is stored: the solos are lost at power off.
 *
 * LEDs: in SOLO mode, pads 1-11 are green for a soloed instrument and off for the others, and
 * step 16 is green. Out of the SOLO mode and of the MUTE mode, step 16 is green while a solo is
 * on.
 *
 * How: the mute gain function FUN_6000DF2A(ctx, mask) gets the mask of the stock mutes; the
 * payload adds the instruments that are not soloed. The sound is cut as the stock mute cuts it
 * (gain 0.0 in the sound engine) [hyp until the unit test: the stock mute also clears the
 * pattern's step masks]. The MIDI notes that the sequencer sends are not changed.
 *
 * Tasks: solo_press_*, solo_release_*, solo_exit_* and solo_led run in the panel task;
 * solo_gain in the sequencer task. solo_mask and solo_mode are written by the panel task only
 * (one store each); solo_gain only reads solo_mask. No flash access.
 *
 * Hooks (tools/tr8patch.py, PATCHES["solo"]):
 *   solo_press_play / solo_release_play / solo_exit_play
 *       INST PLAY vtable words 0x6007C6E4, 0x6007C6E8, 0x6007C6E0;
 *   solo_press_rec / solo_release_rec / solo_exit_rec
 *       INST REC vtable words 0x6007BEC8, 0x6007BECC, 0x6007BEC4;
 *   solo_gain  replaces the tail calls "b.w FUN_6000DF2A" at 0x6004C658 and 0x6004C684;
 *   solo_led   replaces "bl FUN_6001774E" at 0x600165FA, 0x60016654 (INST PLAY pads) and
 *              0x600166FC, 0x60016754 (INST REC pads) in FUN_60016386.
 */
#include "tr8_v161.h"

#define NINST      11
#define ALL        0x7FFu                        /* the 11 instruments of the gain mask */
#define PAD_MUTE   15                            /* step 16 */
#define BTN_INST0  0x21                          /* instrument buttons 0x21..0x2B */
#define COL_SOLO   0x2A                          /* green (1, 9, 2) */
#define COL_OFF    0x2D                          /* off */

volatile uint16_t solo_mask;                     /* bit i: instrument i soloed (panel order) */
volatile uint8_t  solo_mode;                     /* 1: pads and buttons toggle the solos */
static uint32_t   taken[2];                      /* button ids whose press the payload took */

static void repaint(void)
{
    *TR8_HMI_PANEL |= TR8_HMI_REPAINT_PADS;
}

/* The instrument of a step pad or an instrument button, as the stock MUTE mode reads it
 * (pads 0..10 and buttons 0x21..0x2B index the same table, FUN_6001B238), or -1. */
static int instrument(int id)
{
    if ((unsigned)id < NINST)
        return id;
    if ((unsigned)(id - BTN_INST0) < NINST)
        return id - BTN_INST0;
    return -1;
}

static int press(void *screen, int id, tr8_screen_btn_fn stock)
{
    int i, take = 0;

    if (TR8_BTN_HELD(TR8_BTN_LAST_STEP)) {
        /* LAST STEP + pad: the stock length gesture */
    } else if (id == PAD_MUTE) {
        if (TR8_BTN_HELD(TR8_BTN_TAP)) {
            solo_mode = !solo_mode;
            *TR8_TAP_STATE = 0;                  /* the TAP press was a modifier, not a tap */
            take = 1;
        } else if (TR8_BTN_HELD(TR8_BTN_CLEAR)) {
            solo_mask = 0;
            take = 1;
        } else if (solo_mode) {
            solo_mode = 0;
            take = 1;
        }
    } else if (solo_mode && !TR8_BTN_HELD(TR8_BTN_CLEAR) && (i = instrument(id)) >= 0) {
        solo_mask ^= (uint16_t)(1u << i);
        take = 1;
    }
    if (!take)
        return stock(screen, id);
    if ((unsigned)id < 64)
        taken[id >> 5] |= 1u << (id & 31);
    repaint();
    return 1;
}

/* The release of a press that the payload took is taken too: the stock release would end a
 * pad hit or a mute that never started. */
static int release(void *screen, int id, tr8_screen_btn_fn stock)
{
    if ((unsigned)id < 64 && (taken[id >> 5] >> (id & 31) & 1)) {
        taken[id >> 5] &= ~(1u << (id & 31));
        return 1;
    }
    return stock(screen, id);
}

static void leave(void)
{
    solo_mode = 0;
    taken[0] = taken[1] = 0;
}

int solo_press_play(void *s, int id)   { return press(s, id, TR8_FN_INSTPLAY_PRESS); }
int solo_press_rec(void *s, int id)    { return press(s, id, TR8_FN_INSTREC_PRESS); }
int solo_release_play(void *s, int id) { return release(s, id, TR8_FN_INSTPLAY_RELEASE); }
int solo_release_rec(void *s, int id)  { return release(s, id, TR8_FN_INSTREC_RELEASE); }
void solo_exit_play(void *s)           { leave(); TR8_FN_INSTPLAY_EXIT(s); }
void solo_exit_rec(void *s)            { leave(); TR8_FN_INSTREC_EXIT(s); }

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
    int pad = led - TR8_LED_STEP(0);
    if (solo_mode) {
        if ((unsigned)pad < NINST)
            colour = (solo_mask >> pad & 1) ? COL_SOLO : COL_OFF;
        else if (pad == PAD_MUTE)
            colour = COL_SOLO;
    } else if (pad == PAD_MUTE && solo_mask &&
               TR8_SETUP_GET(TR8_HMI_SETUP, TR8_SETUP_MUTE_MODE, 0) == 0) {
        colour = COL_SOLO;
    }
    TR8_FN_STEP_LED(led, colour);
}
