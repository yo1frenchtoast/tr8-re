/*
 * CPU probe: how much CPU time does the main processor have left? A research build for issue #7
 * (an FM engine computed by the ARM, docs/FEASIBILITY.md section F). Not a feature: nothing is
 * stored, nothing changes in the sound. docs/CPUPROBE.md.
 *
 * Two pointers of the firmware are changed, no instruction of the code they lead to:
 *   0x60001CB8  the audio interrupt handler (0x01005265)   -> cp_audio, which calls it
 *   0x6012AF40  the kernel's idle routine (0x01004D65: wfi; bx lr) -> cp_idle, in its place
 *
 * Clock: SysTick, which the firmware does not use, free running on the core clock, without its
 * interrupt. CYCCNT (DWT) is read too, as a second opinion.
 *
 * Contexts: cp_audio runs in the audio interrupt (NVIC priority 2) and is the only writer of
 * cp_stat and of the window counters. cp_idle runs in the scheduler's idle loop and is the only
 * writer of cp_idle_total and cp_idle_min. All are aligned words. No flash access.
 *
 * Every CP_WINDOW audio interrupts, cp_audio publishes one record in cp_stat. tools/cpuprobe.py
 * reads it through the MIDI monitor and takes the time from the computer's clock.
 */
#include <stdint.h>

#define SYST_CSR  (*(volatile uint32_t *)0xE000E010)
#define SYST_RVR  (*(volatile uint32_t *)0xE000E014)
#define SYST_CVR  (*(volatile uint32_t *)0xE000E018)
#define DEMCR     (*(volatile uint32_t *)0xE000EDFC)
#define DWT_CTRL  (*(volatile uint32_t *)0xE0001000)
#define DWT_CYC   (*(volatile uint32_t *)0xE0001004)
#define MASK24    0xFFFFFFu
#define CP_WINDOW 96000u        /* about 1 s if the audio interrupt runs at 96 kHz */
#define CP_SPIN   4096u         /* cp_idle returns after so many turns, whatever happens */

typedef struct {
    uint32_t magic, version;
    uint32_t seq;               /* windows published; written before the record */
    uint32_t calls;             /* audio interrupts in the window */
    uint32_t cycles;            /* length of the window */
    uint32_t audio_sum, audio_min, audio_max;   /* time in the stock audio handler, per call */
    uint32_t period_min, period_max;            /* time between two calls */
    uint32_t idle;              /* time in the idle loop */
    uint32_t idle_step;         /* shortest turn of the idle loop */
    uint32_t cyccnt;            /* the window's length by CYCCNT; 0 = there is none */
    uint32_t fm_first, fm_again;    /* one FM voice: first run, then at once again */
    uint32_t seq_end;           /* = seq when the record is complete */
} cp_stat_t;

volatile cp_stat_t cp_stat = { .magic = 0x50555043 /* "CPUP" */, .version = 1 };

static volatile uint32_t cp_idle_total;
static volatile uint32_t cp_idle_min = MASK24;

static struct {
    uint32_t started, last, calls, cycles, sum, min, max, pmin, pmax, idle0, cyc0;
} w;

/* A minimal FM voice: two sine operators, exponential amplitude and depth envelopes, a pitch
 * sweep. Its result goes to cp_sink only: it is timed, never heard. */
typedef struct { uint32_t p1, p2, i1, i2; int32_t a, m, sw, ka, km, ks; } fm_t;
static fm_t cp_fm = { 0, 0, 2000000, 3000000, 1 << 30, 1 << 30, 1 << 20, 9000, 20000, 40000 };
int16_t cp_sine[256];                   /* zeros: only the time matters. Not static: the compiler
                                         * would see that nothing writes it and drop the reads */
static volatile int32_t cp_sink;

static __attribute__((noinline)) int32_t fm_voice(fm_t *v)
{
    v->p2 += v->i2;
    v->p1 += v->i1 + (uint32_t)v->sw;
    int32_t mod = cp_sine[v->p2 >> 24] * (v->m >> 15);
    int32_t out = cp_sine[(v->p1 + ((uint32_t)mod << 3)) >> 24] * (v->a >> 15);
    v->a -= (int32_t)(((int64_t)v->a * v->ka) >> 32);
    v->m -= (int32_t)(((int64_t)v->m * v->km) >> 32);
    v->sw -= (int32_t)(((int64_t)v->sw * v->ks) >> 32);
    return out;
}

static inline void clock_on(void)
{
    if (SYST_CSR & 1)
        return;
    SYST_RVR = MASK24;
    SYST_CVR = 0;
    SYST_CSR = 5;                       /* on, core clock, no interrupt */
    DEMCR |= 1u << 24;                  /* TRCENA: CYCCNT may count */
    DWT_CTRL |= 1;
}

static inline uint32_t since(uint32_t t0, uint32_t t1) { return (t0 - t1) & MASK24; }  /* counts down */

static void window_reset(void)
{
    w.calls = w.cycles = w.sum = w.max = w.pmax = 0;
    w.min = w.pmin = MASK24;
    w.idle0 = cp_idle_total;
    w.cyc0 = DWT_CYC;
}

static void window_publish(void)
{
    uint32_t s = cp_stat.seq + 1;
    cp_stat.seq = s;
    cp_stat.calls = w.calls;
    cp_stat.cycles = w.cycles;
    cp_stat.audio_sum = w.sum; cp_stat.audio_min = w.min; cp_stat.audio_max = w.max;
    cp_stat.period_min = w.pmin; cp_stat.period_max = w.pmax;
    cp_stat.idle = cp_idle_total - w.idle0;
    cp_stat.idle_step = cp_idle_min;
    cp_stat.cyccnt = DWT_CYC - w.cyc0;
    uint32_t a = SYST_CVR;
    cp_sink = fm_voice(&cp_fm);
    uint32_t b = SYST_CVR;
    cp_sink = fm_voice(&cp_fm);
    uint32_t c = SYST_CVR;
    cp_stat.fm_first = since(a, b);
    cp_stat.fm_again = since(b, c);
    cp_stat.seq_end = s;
}

/* The DSP driver calls the handler with r0 = its index; the stock one ignores it. */
void cp_audio(uint32_t index)
{
    clock_on();
    uint32_t t0 = SYST_CVR;
    ((void (*)(uint32_t))0x01005265)(index);
    uint32_t d = since(t0, SYST_CVR);

    if (!w.started) {                   /* no period yet */
        w.started = 1;
        window_reset();
    } else {
        uint32_t p = since(w.last, t0);
        w.calls++;
        w.cycles += p;
        w.sum += d;
        if (d < w.min) w.min = d;
        if (d > w.max) w.max = d;
        if (p < w.pmin) w.pmin = p;
        if (p > w.pmax) w.pmax = p;
        if (w.calls >= CP_WINDOW) {
            window_publish();
            window_reset();
        }
    }
    w.last = t0;
}

/* In place of "wfi; bx lr". The kernel calls it in a loop while no task is ready, and looks at
 * its ready list after each return. Here the CPU does not sleep: it reads the clock again and
 * again. A turn longer than twice the shortest one was interrupted: it does not count as idle, and
 * the routine returns, as wfi does after an interrupt. So the idle time is a little too low,
 * never too high. */
void cp_idle(void)
{
    clock_on();
    uint32_t t = SYST_CVR, sum = 0;
    for (uint32_t n = 0; n < CP_SPIN; n++) {
        uint32_t u = SYST_CVR, d = since(t, u);
        t = u;
        if (d && d < cp_idle_min)
            cp_idle_min = d;
        if (d > 2 * cp_idle_min + 16)
            break;
        sum += d;
    }
    cp_idle_total += sum;
}
