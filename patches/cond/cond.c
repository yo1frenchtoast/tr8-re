/*
 * TR-8 v1.61 conditional trigs: a step plays only on some passes (A:B) or with a probability.
 *
 * Panel (TR-REC, an instrument row selected):
 *   hold TAP, turn the SCATTER dial -> choose the condition. Centre "OFF"; to the left the
 *                                      probabilities P 90, 75, 50, 33, 25, 10; to the right the
 *                                      ratios 1-2, 2-2, 1-3 ... 8-8 ("A-B").
 *   hold TAP, press pad n           -> give step n that condition (the step must be on); the same
 *                                      condition again, or "OFF", removes it. The step is not
 *                                      toggled. An empty step shows "----".
 *   release TAP                     -> the display and the pads go back to the screen.
 *
 * Pressing TAP shows the dial's value. While TAP is held the pads show the row's conditions: off = step off, green = step without a
 * condition, red = step with one, blinking red = its condition is the dial's value.
 *
 * A:B: the step plays on pass A of every B passes of the variation that plays, counted from the
 * start. A probability is drawn again at every pass. Conditions are kept per pattern, bar,
 * variation, instrument and step, and saved in flash (store.c) when TAP is released. A step that
 * a button press turns off loses its condition.
 *
 * With the bar chain (WITH_CHAIN) each bar has its own conditions and its own pass count: 1:2 on
 * a bar plays every other time that bar comes back. With the per-instrument length (WITH_POLY),
 * an instrument with a length takes the condition of the step it really plays and counts its own
 * loops.
 *
 * How (docs/FINDINGS.md section 7, "Step trigger"): the trigger FUN_600262F2(P, step, flam) tests
 * one bit, 1 << step, in each instrument mask. cond_trig predicts the step, clears that bit in the
 * mask of every instrument whose condition is false, calls the firmware and restores the masks.
 * Flam (and weak note) of a refused step are refused with it. While the step loop holds steps
 * (TR-REC + INST PLAY), conditions are ignored.
 *
 * Hooks (tools/tr8patch.py):
 *   cond_trig    replaces "bl FUN_600262F2" at 0x60009800, 0x6000985A, 0x60009884, 0x60009A50;
 *   cond_run     replaces "bl FUN_60026894" at 0x6000966E (start) and 0x600096AE (stop);
 *   cond_press   replaces "bl FUN_60013B34" at 0x60013842 (button press);
 *   cond_release replaces "bl FUN_60013B56" at 0x600137D2 (button release);
 *   cond_dial    replaces "bl FUN_60013FB0" at 0x6001363A (rotary encoder);
 *   cond_led4    replaces "bl FUN_6004BB4C" at 0x60017748, 0x6001776C, 0x60017E18, 0x60017E3A
 *                (the four pad LED setters);
 *   cond_tick    replaces "bl FUN_60016D00" at 0x60019F38 (the panel's periodic screen tick).
 * In the combined patches the other feature keeps the shared sites and calls cond in place of the
 * firmware: poly_trig -> cond_trig, poly_run -> cond_run, chain_press/chain_release/chain_led4
 * -> cond_press/cond_release/cond_led4.
 *
 * Tasks (docs/DEVELOPING.md section 3): cond_trig and cond_run run in the sequencer task, and in
 * the panel task during TAP + START/STOP; the others run in the panel task. The panel writes
 * cond_tab one byte at a time and the sequencer only reads it, once store_ready() says it is
 * loaded. The pass counts, the last step and the random counter are words changed atomically
 * (they can be advanced from both tasks), cond_mute is one word stored at each advance. Flash
 * access is in store.c and runs in the panel task only.
 */
#include "cond.h"

#define CYCLE  840                /* lcm(2..8): every ratio repeats within it */

__attribute__((section(".ram_cond")))
volatile int8_t cond_tab[NPAT][NBAR][2][NI][16];   /* cond.h; row order: docs/COND.md */
volatile int8_t cond_sel;         /* the dial's value (panel) */

volatile uint32_t cond_last;              /* step of the last advance + 1, 0 = none since the start */
volatile uint32_t cond_pass[2][NBAR];     /* passes started per variation and bar, 1..CYCLE */
volatile uint32_t cond_rnd;       /* random counter */
volatile uint32_t cond_mute;      /* instruments refused at the last advance | step << 16 */

static uint8_t text_up;           /* panel: our text is on the display */
static uint16_t swallow;          /* panel: pads whose press we took */

/* Player instrument i <-> pattern row: the masks of players 5 and 6 are rows 6 and 5. */
static int swap56(int i)
{
    return i == 5 || i == 6 ? i ^ 3 : i;
}

/* ---------------------------------------------------------------- sequencer */

static uint32_t random32(void)
{
    uint32_t h = __atomic_add_fetch(&cond_rnd, 0x9E3779B9u, __ATOMIC_RELAXED);
    h = (h ^ (h >> 16)) * 0x85EBCA6Bu;
    h = (h ^ (h >> 13)) * 0xC2B2AE35u;
    return h ^ (h >> 16);
}

/* Does condition c hold on pass `pass` (0 = the first)? */
static int holds(int c, uint32_t pass)
{
    static const uint8_t prob[NPROB] = { 90, 75, 50, 33, 25, 10 };
    if (c < 0)
        return random32() % 100 < prob[-c - 1];
    int n = c - 1, b = 2;
    while (n >= b)
        n -= b++;
    return pass % (uint32_t)b == (uint32_t)n;
}

/* Note the advance to step s of a bar and variation and return the pass it belongs to. */
static uint32_t advance(int s, int v, int bar)
{
    uint32_t old = __atomic_exchange_n(&cond_last, (uint32_t)s + 1, __ATOMIC_RELAXED);
    volatile uint32_t *c = &cond_pass[v][bar];
    uint32_t seen = __atomic_load_n(c, __ATOMIC_RELAXED);
    if (s == 0 && old != 1) {
        uint32_t new;
        do
            new = seen % CYCLE + 1;
        while (!__atomic_compare_exchange_n(c, &seen, new, 1, __ATOMIC_RELAXED, __ATOMIC_RELAXED));
        seen = new;
    }
    return seen ? seen - 1 : 0;
}

/* Instruments (bit i) whose condition at step s is false on this pass. */
static uint32_t refused(volatile uint32_t *p, int s, int v, int bar, uint32_t pass)
{
    uint32_t pat = TR8_SETUP_CUR_PATTERN, m = 0;
    if (pat >= NPAT || !store_ready())
        return 0;
    for (int i = 0; i < NI; i++) {
        int step = s;
        uint32_t k = pass;
#ifdef WITH_POLY
        uint32_t len = TR8_PTN2_CUR[TR8_PTN2_SPARE + i];
        if (len - 1 < 16) {                        /* its own loop: poly.c put that step's bit */
            uint32_t n = poly_n ? poly_n - 1 : 0;  /* at s                                    */
            step = (int)(n % len);
            k = n / len % CYCLE;
        }
#endif
        int c = cond_tab[pat][bar][v][swap56(i)][step];
        if (c && (p[TR8_PL_INST + i] >> s & 1) && !holds(c, k))
            m |= 1u << i;
    }
    return m;
}

uint32_t cond_trig(volatile uint32_t *p, int step, int flam)
{
    int s = step;
    uint32_t m = 0;

    if (*(volatile int16_t *)((volatile uint8_t *)p + TR8_PL_HELD_IDX) != -1)
        return TR8_FN_TRIGGER(p, step, flam);        /* step loop: the steps as written */
    if (step == -1) {
        s = (int)p[TR8_PL_POS];
        if (p[TR8_PL_RUN])
            s = (s >= (int)p[TR8_PL_LAST]) ? 0 : s + 1;   /* what the firmware will do */
        if ((unsigned)s <= 15) {
            int v = TR8_SEQ_VARIATION != 0, bar = chain_play_bar() & (NBAR - 1);
            m = refused(p, s, v, bar, advance(s, v, bar));
            cond_mute = m | (uint32_t)s << 16;
        }
    } else if ((uint32_t)step == cond_mute >> 16) {
        m = cond_mute & 0x7FF;                        /* flam hit: same decision as the step */
    }
    if (!m)
        return TR8_FN_TRIGGER(p, step, flam);

    uint32_t saved[NI];
    for (int i = 0; i < NI; i++)
        if (m >> i & 1) {
            saved[i] = p[TR8_PL_INST + i];
            p[TR8_PL_INST + i] = saved[i] & ~(1u << s);
        }
    uint32_t r = TR8_FN_TRIGGER(p, step, flam);
    for (int i = 0; i < NI; i++)                      /* a panel edit made meanwhile wins */
        if (m >> i & 1 && p[TR8_PL_INST + i] == (saved[i] & ~(1u << s)))
            p[TR8_PL_INST + i] = saved[i];
    return r;
}

void cond_run(void *p, int a, int run)
{
    cond_last = 0;                                /* the next advance starts pass 1 */
    for (int b = 0; b < NBAR; b++) {
        cond_pass[0][b] = 0;
        cond_pass[1][b] = 0;
    }
    cond_mute = 0;
    TR8_FN_PLAYER_RUN(p, a, run);
}

/* ---------------------------------------------------------------- panel */

/* Pattern row (0..10) whose steps the pads show in TR-REC, else -1. */
static int rec_row(void)
{
    if (TR8_SETUP_GET(TR8_HMI_SETUP, TR8_SETUP_MODE, 0) != 0 ||
        TR8_SETUP_GET(TR8_HMI_SETUP, TR8_SETUP_ROWSHOWN, 0) != 1)
        return -1;
    int t = TR8_SETUP_GET(TR8_HMI_SETUP, TR8_SETUP_ROW, 0) - 4;
    return t >= 0 && t < NI ? t : -1;
}

/* Step mask of row t, variation v, in the working copy. */
static uint32_t row_mask(int t, int v)
{
    return (uint32_t)TR8_PTN_GET(TR8_HMI_PTN, 4 + 2 * (4 + t) + v, 0);
}

static void show(int c)
{
    static char txt[5];
    const char *s = " OFF";
    for (int k = 0; k < 4; k++)
        txt[k] = s[k];
    if (c > 0) {
        int n = c - 1, b = 2;
        while (n >= b)
            n -= b++;
        txt[1] = (char)('1' + n);
        txt[2] = '-';
        txt[3] = (char)('0' + b);
    } else if (c < 0) {
        static const uint8_t prob[NPROB] = { 90, 75, 50, 33, 25, 10 };
        if (c < -NPROB) {                             /* an empty step */
            for (int k = 0; k < 4; k++)
                txt[k] = '-';
        } else {
            int v = prob[-c - 1];
            txt[0] = 'P';
            txt[1] = ' ';
            txt[2] = (char)('0' + v / 10);
            txt[3] = (char)('0' + v % 10);
        }
    }
    text_up = 1;
    TR8_DISPLAY_TEXT(0, txt);
}

/* Ask the panel task to paint the step pads again on its next pass. */
static void repaint_pads(void)
{
    *TR8_HMI_PANEL |= TR8_HMI_REPAINT_PADS;
}

/* Replaces the "bl FUN_6004BB4C" of the four pad setters. While TAP is held in TR-REC, pad n
 * shows step n of the selected row instead of what the screen wants: off (0, 0, 2), green
 * (1, 9, 2), red (1, 9, 4) for a condition, b = 0 (blink) when it is the dial's value. */
void cond_led4(void *obj, int led, int a, int b, int c)
{
    int s = led - TR8_LED_STEP(0), t;
    if ((unsigned)s <= 15 && TR8_BTN_HELD(TR8_BTN_TAP) == 1 && (t = rec_row()) >= 0) {
        uint32_t pat = TR8_SETUP_CUR_PATTERN;
        int v = TR8_FN_EDIT_SIDE() != 0;
        if (pat < NPAT && store_ready()) {
            int k = cond_tab[pat][chain_edit_bar()][v][t][s];
            a = row_mask(t, v) >> s & 1;
            b = !a ? 0 : k && k == cond_sel ? 0 : 9;
            c = a && k ? 4 : 2;
        }
    }
    TR8_FN_LED_SET(obj, led, a, b, c);
}

/* TAP + pad. */
static void assign(int pad, int t)
{
    uint32_t pat = TR8_SETUP_CUR_PATTERN;
    int v = TR8_FN_EDIT_SIDE() != 0;
    if (!store_ready() || pat >= NPAT || !(row_mask(t, v) >> pad & 1)) {
        show(-128);
        return;
    }
    int bar = chain_edit_bar();
    volatile int8_t *c = &cond_tab[pat][bar][v][t][pad];
    int new = *c == cond_sel ? 0 : cond_sel;
    if (*c != new) {
        *c = (int8_t)new;
        store_mark((int)pat, bar, v);
    }
    show(new);
}

#ifdef WITH_CHAIN
/* The chain copied side sv of bar sbar to side dv of bar dbar: the conditions follow. */
void cond_copy(int pat, int sbar, int sv, int dbar, int dv)
{
    if (!store_ready())
        return;
    volatile int8_t *src = &cond_tab[pat][sbar][sv][0][0], *dst = &cond_tab[pat][dbar][dv][0][0];
    for (int i = 0; i < NI * 16; i++)
        if (dst[i] != src[i]) {
            dst[i] = src[i];
            store_mark(pat, dbar, dv);
            store_request();
        }
}

/* The chain doubled the steps of bar 0: steps 0..count-1 of side v were copied to len... */
void cond_copy_steps(int pat, int v, int len, int count)
{
    if (!store_ready())
        return;
    for (int t = 0; t < NI; t++)
        for (int i = 0; i < count; i++) {
            volatile int8_t *row = &cond_tab[pat][0][v][t][0];
            if (row[len + i] != row[i]) {
                row[len + i] = row[i];
                store_mark(pat, 0, v);
                store_request();
            }
        }
}
#endif

/* Replaces "bl FUN_60013B34" at 0x60013842: button press, id in r0. */
int cond_press(int id)
{
    if ((unsigned)id < 16 && TR8_BTN_HELD(TR8_BTN_TAP) == 1 &&
        !TR8_BTN_HELD(TR8_BTN_LAST_STEP) && !TR8_BTN_HELD(TR8_BTN_CLEAR)) {
        int t = rec_row();
        if (t >= 0) {
            assign(id, t);
            repaint_pads();
            swallow |= (uint16_t)(1u << id);
            return 1;                          /* taken: the screen never sees this pad */
        }
    }
    if (TR8_SETUP_GET(TR8_HMI_SETUP, TR8_SETUP_MODE, 0) != 0)
        return TR8_FN_BTN_PRESS(id);
    if (id == TR8_BTN_TAP && rec_row() >= 0) {
        int r = TR8_FN_BTN_PRESS(id);
        repaint_pads();                        /* the held bit is set: the pads show conditions */
        show(cond_sel);
        return r;
    }

    /* TR-REC: a step this press turns off (pad, CLEAR + instrument) loses its condition. */
    uint32_t pat = TR8_SETUP_CUR_PATTERN;
    int v = TR8_FN_EDIT_SIDE() != 0;
    int bar = chain_edit_bar();
    uint16_t before[NI];
    for (int t = 0; t < NI; t++)
        before[t] = (uint16_t)row_mask(t, v);
    int r = TR8_FN_BTN_PRESS(id);
    if (pat < NPAT && pat == TR8_SETUP_CUR_PATTERN && bar == chain_edit_bar() && store_ready())
        for (int t = 0; t < NI; t++) {
            uint32_t off = before[t] & ~row_mask(t, v);
            for (int s = 0; off; s++, off >>= 1)
                if (off & 1 && cond_tab[pat][bar][v][t][s]) {
                    cond_tab[pat][bar][v][t][s] = 0;
                    store_mark((int)pat, bar, v);
                    store_request();
                }
        }
    return r;
}

/* Replaces "bl FUN_60013B56" at 0x600137D2: button release, id in r0. */
int cond_release(int id)
{
    if ((unsigned)id < 16 && (swallow >> id & 1)) {
        swallow &= (uint16_t)~(1u << id);
        return 0;                              /* the press was taken: so is the release */
    }
    if (id == TR8_BTN_TAP) {
        store_request();                       /* the gestures made with TAP held */
        repaint_pads();                        /* the held bit is clear: the screen's own pads */
        if (text_up) {
            text_up = 0;
            *TR8_HMI_PANEL |= TR8_HMI_REPAINT; /* the screen draws its number again */
        }
    }
    return TR8_FN_BTN_RELEASE(id);
}

/* Replaces "bl FUN_60016D00" at 0x60019F38: the panel's screen tick. Loads the stored
 * conditions once, then writes the changes. */
void cond_tick(void *obj, int elapsed)
{
    TR8_FN_TICK(obj, elapsed);
    if (!store_tick()) {
        text_up = 1;
        TR8_DISPLAY_TEXT(0, "FAIL");
    }
}

/* Replaces "bl FUN_60013FB0" at 0x6001363A: rotary encoder `enc` moved by `delta`. Encoder 0 is
 * the SCATTER dial. */
int cond_dial(int enc, int delta)
{
    if (enc == 0 && TR8_BTN_HELD(TR8_BTN_TAP) == 1 &&
        !TR8_BTN_HELD(TR8_BTN_LAST_STEP) && rec_row() >= 0) {
        int c = cond_sel + delta;
        cond_sel = (int8_t)(c < -NPROB ? -NPROB : c > NRATIO ? NRATIO : c);
        show(cond_sel);
        repaint_pads();                        /* which steps blink follows the value */
        return 1;                              /* the scatter type and depth stay */
    }
    return TR8_FN_DIAL(enc, delta);
}
