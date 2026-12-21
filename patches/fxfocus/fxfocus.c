/*
 * TR-8 v1.61 FX focus: per-track live reverb and delay (docs/FXFOCUS.md, issue #10 by
 * yesfuckingplease). An add-on: it has its own hook sites and combines with every build.
 *
 * Rules, while the pattern plays:
 *   instrument button(s) held + REVERB knob (LEVEL, TIME, GATE) moved
 *       -> those instruments go into the reverb on every step;
 *   instrument button(s) held + DELAY knob (LEVEL, TIME, FEEDBACK) moved
 *       -> those instruments go into the delay on every step;
 *   each effect turned during the hold joins: hold SD, turn DELAY, then REVERB: SD goes into both;
 *   button released -> that instrument leaves both focuses.
 * The other instruments keep their programmed effect steps: on a step of the pattern's RV (EC)
 * row they keep the kit's send, on another step they get none. A bare button press stays stock:
 * only a knob move starts a focus. Nothing is stored and the kit is not written.
 *
 * How: while an effect has a focus, its step row is sent to the engine as every step, and at
 * each step, before the hits, the eleven sends of that effect are sent: 1 for an instrument in
 * focus, else the kit's send if the pattern's row has this step, else 0 (the send set functions
 * of the sound-driver table, FINDINGS "Sends per instrument"). When the focus ends, and at a
 * stop, the kit's sends and the pattern's row are sent back.
 *
 * Tasks:
 *   fxf_ctl   panel task: the global control table call, after the screen declined the move.
 *             It writes fxf_arm only (one byte store per instrument).
 *   fxf_tick  sequencer task only (the clock tick of the sequencer's message loop). It owns
 *             fxf_live and ack; it reads fxf_arm and the held buttons.
 *   fxf_step  per step, in the task that plays the step (the sequencer; the panel for a TAP
 *             restart): reads fxf_live, writes the engine only.
 *   fxf_run   start and stop (sequencer, panel or MIDI task): reads fxf_live, writes the engine
 *             only.
 * No variable has two writers. No flash access.
 *
 * Hooks (tools/tr8patch.py, PATCHES["fxfocus"]):
 *   fxf_ctl   replaces the tail call "b.w FUN_60013F6A" at 0x600138D8 (control event);
 *   fxf_tick  replaces "bl FUN_6000989C" at 0x600090D0 (sequencer clock tick);
 *   fxf_step_entry replaces "bl 0x6004BCBE" at 0x60026374 in FUN_600262F2 (the step number to
 *             the engine, before the step's hits; r7 = the step);
 *   fxf_run_entry  replaces "bl 0x6004BCBE" at 0x600268C4 in FUN_60026894 (the run flag to the
 *             engine; r5 = run).
 */
#include "tr8_v161.h"

#define NINST 11
#define NFX   2                                   /* 0 = reverb, 1 = delay */
#define ALL   0x7FFu

volatile uint8_t  fxf_arm[NFX][NINST];            /* panel: +1 per knob move with the button held */
volatile uint16_t fxf_live[NFX];                  /* sequencer: bit i = instrument i in focus */
uint8_t           fxf_ack[NFX][NINST];            /* sequencer: fxf_arm already taken */

/* The effect of a control id (FINDINGS section 8): 2-4 reverb GATE/LEVEL/TIME, 5-7 delay TIME/
 * FEEDBACK/LEVEL; -1 for the others. */
static int effect_of(int id)
{
    if ((unsigned)(id - 2) < 3)
        return 0;
    if ((unsigned)(id - 5) < 3)
        return 1;
    return -1;
}

void fxf_ctl(int id, int value)
{
    int fx = effect_of(id), i;

    if (fx >= 0 && TR8_SEQ_RUNNING)
        for (i = 0; i < NINST; i++)
            if (TR8_BTN_HELD(TR8_BTN_INST(i)))
                fxf_arm[fx][i]++;
    TR8_FN_CTRL_APPLY(id, value);
}

static uint32_t kit_send(const uint32_t *ctx, int fx, int i)
{
    const volatile uint32_t *val = (const volatile uint32_t *)ctx[0];

    return val[TR8_ID_SEND(fx, i) - (int)ctx[2]];
}

static void send_row(int fx, uint32_t mask)
{
    (fx ? TR8_FN_ROW_SEND_EC : TR8_FN_ROW_SEND_RV)(TR8_PLAYER, 0, mask);
}

/* Send the eleven sends of an effect: `force` = instruments at 1, the others at the kit's send
 * when `kit` is set, else at 0. */
static void send_all(int fx, unsigned force, int kit)
{
    uint32_t ctx[3];
    int i;

    TR8_FN_PCTX(ctx, TR8_AREA_KIT, 0);
    for (i = 0; i < NINST; i++)
        TR8_FN_SEND_SET(fx, i)(0, (force >> i & 1) ? 1 : kit ? (int)kit_send(ctx, fx, i) : 0);
}

/* The stock state of an effect: the kit's sends and the pattern's row. */
static void restore(int fx)
{
    send_all(fx, 0, 1);
    send_row(fx, TR8_FN_ROW_GET(TR8_PTN_STRUCT, fx ? TR8_ROW_EC : TR8_ROW_RV));
}

void fxf_tick(void *seq)
{
    int fx, i;

    for (fx = 0; fx < NFX; fx++) {
        unsigned was = fxf_live[fx], live = was;

        for (i = 0; i < NINST; i++) {
            uint8_t arm = fxf_arm[fx][i];

            if (!TR8_BTN_HELD(TR8_BTN_INST(i)))
                live &= ~(1u << i);
            else if (arm != fxf_ack[fx][i])
                live |= 1u << i;
            fxf_ack[fx][i] = arm;
        }
        fxf_live[fx] = (uint16_t)live;
        if (was && !live)
            restore(fx);
    }
    TR8_FN_CLOCK_TICK(seq);
}

void fxf_step(int step)
{
    int fx;

    if ((unsigned)step >= 32)
        return;
    for (fx = 0; fx < NFX; fx++) {
        unsigned live = fxf_live[fx];
        uint32_t row;

        if (!live)
            continue;
        row = TR8_FN_ROW_GET(TR8_PTN_STRUCT, fx ? TR8_ROW_EC : TR8_ROW_RV);
        send_all(fx, live, row >> step & 1);
        send_row(fx, 0xFFFF);
    }
}

void fxf_run(int run)
{
    int fx;

    if (run)
        return;
    for (fx = 0; fx < NFX; fx++)
        if (fxf_live[fx])
            restore(fx);
}

/* The two engine-thunk sites: keep r0-r3 for the thunk, hand on r7 (the step) or r5 (run). */
__attribute__((naked)) void fxf_step_entry(void)
{
    __asm__ volatile(
        "push {r0-r4, lr}\n"
        "mov r0, r7\n"
        "bl fxf_step\n"
        "pop {r0-r4, lr}\n"
        "movw r12, #0xBCBF\n"
        "movt r12, #0x6004\n"
        "bx r12\n");
}

__attribute__((naked)) void fxf_run_entry(void)
{
    __asm__ volatile(
        "push {r0-r4, lr}\n"
        "mov r0, r5\n"
        "bl fxf_run\n"
        "pop {r0-r4, lr}\n"
        "movw r12, #0xBCBF\n"
        "movt r12, #0x6004\n"
        "bx r12\n");
}
