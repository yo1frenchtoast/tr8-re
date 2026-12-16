/*
 * TR-8 v1.61 motion v2: motion recording and step locks, per pattern, kept in flash
 * (docs/MOTION2.md). An add-on: it has its own hook sites and combines with every build.
 *
 * Rules:
 *   TR-REC held + sequencer running + control moved -> value stored at the current step
 *                                                       (live recording, as motion v1).
 *   TR-REC mode, a step pad held long (LONG ticks) or a control moved while it is held
 *                                                    -> step lock: the step is not toggled, and
 *                                                       each control moved while the pad is held
 *                                                       stores its value at that step (every
 *                                                       held step), running or stopped.
 *   TR-REC mode, a step pad pressed and released quickly with no control moved
 *                                                    -> the stock toggle, at the release.
 *   CLEAR held + control moved (running or stopped)  -> that control's motion is erased in the
 *                                                       pattern in use (A and B).
 *   No button held                                   -> live change of the control's value; the
 *                                                       motion is kept.
 * The motion belongs to the pattern in use (Setup[2] for the panel, the sequencer's current
 * pattern for playback). It is written to flash 2 s after the last change (store.c).
 *
 * Replay: on each step, before the step plays its notes, every lane with a value at this step
 * writes its sound parameter (area 1) directly, as the stock CC path does (FINDINGS section
 * 10). On the next step without a value the control's own value (m_base) is written back: a
 * value is a lock of its step only (the unit, build 43, test 5). Build 44 posted the value as a
 * control event instead: it went through the panel task and reached the sound 40-90 ms after
 * the step, so a lock was heard on the next step (the unit, build 44, test 5). VOLUME, SHUFFLE
 * and FINE have no such parameter: they are still posted as control events.
 * A direct write does not change the panel's value of the control (TR8_CTRL_VALUE), so m_base
 * follows that value, except while the hand sets a lock or records (touched) and until a value
 * posted by the panel task comes back (m_pend). When the hand stops (pads released, TR-REC
 * released) and when the sequencer stops, the controls they changed get m_base back, posted as
 * a control event (panel task: the panel's value changes too).
 * A lane is not replayed for 2 steps after it was recorded, so playback does not fight the hand.
 *
 * Tasks: m2_knob, m2_press, m2_release and m2_tick run in the panel task; m2_step in the
 * sequencer task. m_val, m_mask, m_base, m_pend and m_pendval are written by the panel task
 * only; m_last and the write context w_ctx only by the sequencer task; m_on by the sequencer
 * task while it runs and by the panel task while it is stopped; m_hold by both, byte by byte (as
 * motion v1: a lost update delays one replay by a step). No flash access outside m2_tick.
 *
 * Hooks (tools/tr8patch.py, PATCHES["motion2"]):
 *   m2_knob    replaces "bl FUN_60013242" at 0x600138C8 (control event, before the screen);
 *   m2_step    replaces "bl FUN_6000978E" at 0x60009862 and 0x60009808 (once per step);
 *   m2_press   is the TR-REC screen's press handler (vtable word 0x6007B718);
 *   m2_release is its release handler (vtable word 0x6007B71C);
 *   m2_tick    replaces "bl FUN_60008C98" at 0x60019F64 (screen tick, every 50 ms).
 */
#include "motion2.h"

#define LONG 6                                    /* ticks of 50 ms: a long press */

uint8_t  m_hold[NCTRL];
uint8_t  m_pend[NCTRL];
uint8_t  m_pendval[NCTRL];
uint8_t  m_last = 0xFF;                           /* slot of the step played last, 0xFF = none */
uint8_t  m_on[NCTRL];                             /* a motion value is applied to the control */
uint8_t  m_base[NCTRL];                           /* the control's own value (panel task) */
static uint8_t  touched[NCTRL];                   /* the hand set a lock or recorded on it */

/* Step pads of the TR-REC screen whose press was kept back (panel task only). */
static uint16_t p_down;                           /* bit n: pad n pressed, toggle kept back */
static uint16_t p_lock;                           /* bit n: pad n is a lock (no toggle) */
static uint8_t  p_age[16];                        /* ticks since the press */
static uint8_t  moved;                            /* a control moved since the last tick */

static inline int pat_play(void)                  /* sequencer task: pattern that plays */
{
    uint32_t p = TR8_SETUP_CUR_PATTERN;
    return p < NPAT ? (int)p : -1;
}

static inline int pat_edit(void)                  /* panel task: pattern in use */
{
    int p = TR8_SETUP_GET(TR8_HMI_SETUP, TR8_SETUP_PATTERN, 0);
    return (unsigned)p < NPAT ? p : -1;
}

static inline int cur_slot(void)
{
    return (TR8_SEQ_VARIATION ? 16 : 0) + (int)(TR8_SEQ_COUNTER & 15);
}

/* Control id -> its sound parameter (area 1 global id), as the stock CC path maps them
 * (FINDINGS section 10, [unit] for every one). 0: no parameter (VOLUME, SHUFFLE, FINE). */
static const uint8_t prm_id[NCTRL] = {
    0,    0x86, 0x81, 0x82, 0x80, 0x83, 0x84, 0x85,          /* VOLM ACLV GRGT GRLV GRTM SETM SEFB SELV */
    0x45, 0x46, 0x48, 0x47, 0x49,                            /* BD: tune attack comp decay level */
    0x4C, 0x4D, 0x4F, 0x4E, 0x50,                            /* SD: tune snappy comp decay level */
    0x53, 0x54, 0x55, 0x58, 0x59, 0x5A, 0x5D, 0x5E, 0x5F,    /* LT MT HT: tune decay level */
    0x62, 0x63, 0x64, 0x67, 0x68, 0x69, 0x6C, 0x6D, 0x6E,    /* RS HC CH */
    0x71, 0x72, 0x73, 0x76, 0x77, 0x78, 0x7B, 0x7C, 0x7D,    /* OH CC RC */
    0,    0,    0x88, 0x87,                                  /* SHFL FINE EXLV EXSC */
};
static uint32_t w_ctx[TR8_PW_CTX_BYTES / 4];      /* sequencer task only: not on its 1 KB stack */
/* A value the sequencer posts (no parameter) comes back as a control event: s_cnt/s_val written
 * by the sequencer task, s_seen by the panel task, so that each has one writer. */
static uint8_t s_cnt[NCTRL], s_val[NCTRL], s_seen[NCTRL];

/* Sequencer task: the value reaches the sound before the step plays. */
static void play(int id, int v)
{
    if (prm_id[id]) {
        TR8_FN_PW_INIT(w_ctx, TR8_AREA_SETUP, 0);
        TR8_FN_PW_WRITE(w_ctx, prm_id[id], v);
        TR8_FN_PW_COMMIT(w_ctx);
    } else {
        s_val[id] = (uint8_t)v;
        s_cnt[id]++;
        TR8_POST_CTRL(id, v);                     /* through the panel task, as build 44 */
    }
}

static void put(int id, int v)                    /* panel task: post a value (it comes back as an echo) */
{
    m_pendval[id] = (uint8_t)v;
    m_pend[id] = 1;
    TR8_POST_CTRL(id, v);
}

static inline int trrec_mode(void)
{
    return TR8_SETUP_GET(TR8_HMI_SETUP, TR8_SETUP_MODE, 0) == 0;
}

/* A bare step pad press: what the stock handler turns into a plain toggle. Any modifier (TR-REC,
 * LAST STEP, CLEAR, a mode or row button) goes to the stock handler at once. */
static int bare_pad(int id)
{
    if ((unsigned)id > 15)
        return 0;
    static const uint8_t mods[] = { 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x1A, 0x1C };
    for (unsigned i = 0; i < sizeof mods; i++)
        if (TR8_BTN_HELD(mods[i]))
            return 0;
    for (int b = 0x1D; b <= 0x2B; b++)
        if (TR8_BTN_HELD(b))
            return 0;
    return 1;
}

int m2_press(void *screen, int id)
{
    if (!bare_pad(id) || !trrec_mode())
        return TR8_FN_TRREC_PRESS(screen, id);
    p_down |= (uint16_t)(1u << id);
    p_lock &= (uint16_t)~(1u << id);
    p_age[id] = 0;
    return 1;                                     /* taken: the toggle waits for the release */
}

int m2_release(void *screen, int id)
{
    if ((unsigned)id <= 15 && (p_down >> id & 1)) {
        uint16_t bit = (uint16_t)(1u << id);
        p_down &= (uint16_t)~bit;
        if (!(p_lock & bit) && p_age[id] < LONG && trrec_mode())
            TR8_FN_TRREC_PRESS(screen, id);       /* a short press: the stock toggle */
        p_lock &= (uint16_t)~bit;
    }
    return TR8_FN_TRREC_RELEASE(screen, id);
}

/* ev = HMI event {s16 10, s16 control id, s16 value} */
int m2_knob(int screen, const int16_t *ev)
{
    int id = ev[1], value = ev[2];
    if ((unsigned)id < NCTRL) {
        if (s_seen[id] != s_cnt[id] && s_val[id] == (uint8_t)value) {
            s_seen[id] = s_cnt[id];               /* echo of a value the sequencer posted */
        } else if (m_pend[id] && m_pendval[id] == (uint8_t)value) {
            m_pend[id] = 0;                       /* echo of a value the panel task posted */
        } else {
            int p = pat_edit();
            m_pend[id] = 0;
            moved = 1;
            if (p < 0 || !store_ready()) {
                /* no pattern or the motion is not loaded yet: live change only */
            } else if (TR8_BTN_HELD(TR8_BTN_CLEAR)) {
                m_base[id] = (uint8_t)value;
                if (m_mask[p][id]) {
                    m_mask[p][id] = 0;            /* erase this lane (A and B) */
                    store_mark(p);
                }
            } else if (p_down && trrec_mode()) {
                int side = TR8_FN_EDIT_SIDE() ? 16 : 0;
                for (int n = 0; n < 16; n++) {
                    if (!(p_down >> n & 1))
                        continue;
                    m_val[p][id][side + n] = (uint8_t)value;
                    m_mask[p][id] |= 1u << (side + n);
                }
                p_lock = p_down;                  /* the held pads are locks now */
                touched[id] = 1;                  /* m_base back when the pads are released */
                if (TR8_SEQ_RUNNING)
                    m_hold[id] = 2;               /* playing: do not fight the hand */
                store_mark(p);
            } else if (TR8_SEQ_RUNNING && TR8_BTN_HELD(TR8_BTN_TR_REC)) {
                int s = cur_slot();
                if (m_last != 0xFF && (m_last & 15) == (s & 15))
                    s = m_last;                   /* same step: take the variation it played */
                m_val[p][id][s] = (uint8_t)value;
                m_mask[p][id] |= 1u << s;
                m_hold[id] = 2;
                touched[id] = 1;                  /* m_base back when TR-REC is released */
                store_mark(p);
            } else {
                m_base[id] = (uint8_t)value;      /* a live change: the control's own value */
            }
        }
    }
    return TR8_FN_SCREEN_EVENT(screen, ev);
}

static void values(void)
{
    int pat = pat_play();
    if (!TR8_SEQ_RUNNING || pat < 0) {
        m_last = 0xFF;
        return;
    }
    int s = cur_slot();
    if (s == m_last)
        return;                                   /* second call for the same step */
    m_last = (uint8_t)s;
    uint32_t bit = 1u << s;
    for (int id = 0; id < NCTRL; id++) {
        if (m_hold[id]) { m_hold[id]--; continue; }
        if (m_mask[pat][id] & bit) {
            m_on[id] = 1;
            play(id, m_val[pat][id][s]);
        } else if (m_on[id]) {
            m_on[id] = 0;                         /* a step without a value: the control's own */
            play(id, m_base[id]);
        }
    }
}

void m2_step(void *p, int step)
{
    values();                                     /* first: the notes of the step hear them */
    TR8_FN_STEP(p, step);
}

int m2_tick(void)
{
    if (p_down) {
        if (!trrec_mode()) {
            p_down = p_lock = 0;                  /* left TR-REC with a pad held: drop it */
        } else {
            for (int n = 0; n < 16; n++)
                if ((p_down >> n & 1) && p_age[n] < LONG && ++p_age[n] == LONG)
                    p_lock |= (uint16_t)(1u << n);   /* held long: a lock, even if nothing moves */
        }
    }
    int hand = p_down || (TR8_SEQ_RUNNING && TR8_BTN_HELD(TR8_BTN_TR_REC));
    int stopped = !TR8_SEQ_RUNNING;
    for (int id = 0; id < NCTRL; id++) {
        if ((touched[id] && !hand) || (stopped && m_on[id])) {
            touched[id] = 0;
            m_on[id] = 0;                         /* the sequencer does not write it while stopped */
            put(id, m_base[id]);                  /* the panel's value and the parameter */
        } else if (!touched[id] && !m_pend[id] && s_seen[id] == s_cnt[id]
                   && !(m_on[id] && !prm_id[id])) {   /* a posted value is in the panel's */
            m_base[id] = (uint8_t)TR8_CTRL_VALUE(id);   /* follows kit and pattern changes */
        }
    }
    if (!store_tick(!moved))
        TR8_DISPLAY_TEXT(0, "FAIL");              /* a write failed: tried again at the next change */
    moved = 0;
    return TR8_FN_TICK_POLL();
}
