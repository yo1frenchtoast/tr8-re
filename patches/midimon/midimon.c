/*
 * MIDI monitor: read the TR-8's memory over MIDI with SysEx, and record what the firmware does
 * (a trace), to check firmware facts on a real unit. A research tool, not a feature. See
 * docs/MIDIMON.md.
 *
 * The stock SysEx dispatcher FUN_60007FE6 first calls FUN_60007F62. This build replaces that
 * call (0x60007FF8) with midimon_sysex. A message that starts with F0 7D 54 38 ("T8" under the
 * non-commercial id 7D) is a monitor request; every other message goes to FUN_60007F62 and the
 * stock dispatcher, unchanged (the Identity Reply still works).
 *
 *   request                                  reply
 *   F0 7D 54 38 01 F7                        F0 7D 54 38 41 vv F7             ping, vv = version
 *   F0 7D 54 38 02 a4 a3 a2 a1 a0 nn F7      F0 7D 54 38 42 a4..a0 nn d.. F7  read, 2 nibbles a byte
 *   F0 7D 54 38 03 a4..a0 n1 n0 F7           F0 7D 54 38 43 a4..a0 n1 n0 p.. F7  fast read, packed
 *   F0 7D 54 38 04 F7                        F0 7D 54 38 44 a4..a0 F7         address of the trace
 *   F0 7D 54 38 05 m4..m0 F7                 F0 7D 54 38 45 m4..m0 F7         set the trace mask
 *   F0 7D 54 38 06 id st F7                  F0 7D 54 38 46 id st F7          panel button: st 1 = press, 0 = release
 *   (any other monitor request)              F0 7D 54 38 7F cc ee F7          error
 *
 * Address and mask: 32 bits in five 7-bit groups, a4 first (a4 = bits 31..28). Read (02):
 * nn = 1..32, each byte as two nibbles, high first. Fast read (03): n = n1 << 7 | n0 = 1..203;
 * the bytes go in groups of 7: one byte with their bit 7 (bit i = byte i of the group), then the
 * 7 bytes with bit 7 cleared (the last group can be shorter). Error ee: 1 = bad message,
 * 2 = address not allowed, 3 = unknown command; cc = the command byte.
 *
 * Button (06): id = 0..0x2E (FINDINGS section 9). The switch driver's own callback FUN_60001360 posts the press
 * to the panel FIFO, so the panel task handles it as a press by hand, with every effect of one (a press can store
 * a kit). The reply says that the event was posted, not that it was handled. No other write exists.
 *
 * Only these ranges can be read, because a read elsewhere can fault (MPU, unmapped addresses)
 * or change a peripheral (a FIFO register):
 *   0x01000000-0x01027FFF  internal RAM (fast code, data, stacks)
 *   0x20000000-0x2000624F  tightly coupled RAM, data + bss
 *   0x60000000-0x61FFFFFF  SDRAM (image, bss, RTOS pool)
 * Not the serial flash window 0x03000000: it is readable only while the flash controller is in
 * memory-mapped mode, and another task can switch it to command mode at any time.
 *
 * Trace: hooks write records to a ring in this payload's own memory (mm_trace); the host finds
 * it with request 04 and reads it with fast reads. Record kinds (bit k of the mask turns kind k
 * on; at boot only kind 3 is on):
 *   1  sound engine write: the args r1, r2, r3 of the fast-code routine 0x01007752 and its caller
 *   2  parameter write: the word at ctx + 4 (byte 0 = area), id, value, caller of FUN_6000F920
 *   3  debug text: fmt (an address in the image), the first three arguments, 0
 *   4  other sound-engine calls (MM_ENGINE below): r1, r2, r3, the first stack argument; the
 *      caller in the SysTick word; the routine called (its low 16 bits, 0x0100xxxx) in the high
 *      half of the IPSR word. Only calls whose r3 changed, unless mask bit 8 is set (mm_eng).
 *   5  call chain of a parameter write: written just after its kind-2 record, up to 6 return
 *      addresses found on the stack above FUN_6000F920's frame, nearest first (mm_stk).
 * Each hook hands on r0-r3, sp and lr as it got them: the code after it reads its arguments.
 * Record (8 words): seq + 1 (written last; 0 = empty), kind, w0, w1, w2, w3, SysTick value
 * (kind 4: the caller), IPSR (0 = a task, other = an exception number; kind 4: | target << 16).
 * Kind 5 uses the last two words for its addresses 5 and 6.
 * The record of seq s is at index s % nrec.
 *
 * Tasks: the requests run in the MIDI assign task (the dispatcher's caller at 0x60005048). The
 * hooks run in the task (or interrupt) of the code they hook; a record is written with
 * interrupts off (a few stores), so writers from several tasks do not mix. No flash access. The
 * monitor writes only its own memory (the trace and the reply buffer) and, for request 06, one event in the
 * panel FIFO (its push is a critical section; when it is full, the MIDI assign task waits, as the stock posters do).
 *
 * Space: its own 8 KB at 0x602A0988 (midimon.ld), above the 64 KB that the other patches share and
 * the add-on region; the RTOS pool start moves to 0x602A2988. So "<build>-midimon" exists for
 * every build. Its data is in the image, so every boot starts with an empty trace.
 */
#include "tr8_v161.h"

#define MM_VERSION 3
#define MM_MAXBTN  0x2E        /* 06: the last known button id (TAP) */
#define MM_MAXREQ  16          /* longest request is 13 bytes */
#define MM_MAXREAD 32          /* 02: reply 12 + 2 * 32 = 76 bytes = 26 packets */
#define MM_MAXFAST 203         /* 03: reply 12 + 29 + 203 + 1 = 245 bytes = 82 packets; limit 0x56 */
#define MM_NREC    160         /* trace records of 32 bytes: 5 KB */
#define MM_KINDS   0x13E       /* kinds 1..5, and bit 8: kind 4 without the filter */
#define MM_ALL     (1u << 8)
#define MM_NSEEN   64          /* kind 4 filter: last r3 per (routine, r1, r2) */
#define MM_PROBE   4           /* slots searched for a key */
#define MM_NSTK    6           /* kind 5: return addresses kept */
#define MM_STKWORDS 128        /* kind 5: stack words searched (512 bytes) */
#define MM_STR_(x) #x
#define MM_STR(x)  MM_STR_(x)

typedef struct {
    uint32_t magic, version, rec_words, nrec;
    volatile uint32_t seq, mask, reserved[2];
    volatile uint32_t rec[MM_NREC][8];
} mm_trace_t;

mm_trace_t mm_trace = { 0x45435254 /* "TRCE" */, 1, 8, MM_NREC, 0, 1u << 3, { 0, 0 }, { { 0 } } };
static uint8_t mm_out[12 + 29 + MM_MAXFAST + 1];
static uint32_t mm_seen[MM_NSEEN][4];                  /* routine (0 = empty), r1, r2, r3 */

static const uint32_t mm_ranges[][2] = {
    { 0x01000000, 0x01028000 },
    { 0x20000000, 0x20006250 },
    { 0x60000000, 0x62000000 },
};

static int mm_allowed(uint32_t a, uint32_t n)
{
    for (unsigned i = 0; i < sizeof mm_ranges / sizeof mm_ranges[0]; i++)
        if (a >= mm_ranges[i][0] && a < mm_ranges[i][1] && n <= mm_ranges[i][1] - a)
            return 1;
    return 0;
}

/* ---------------------------------------------------------------- trace */

void mm_log(uint32_t kind, const uint32_t *w)
{
    if (!(mm_trace.mask & (1u << kind)))
        return;
    uint32_t pm, ipsr;
    __asm volatile("mrs %0, primask\n\tcpsid i" : "=r"(pm) :: "memory");
    __asm volatile("mrs %0, ipsr" : "=r"(ipsr));
    uint32_t s = mm_trace.seq;
    mm_trace.seq = s + 1;
    volatile uint32_t *r = mm_trace.rec[s % MM_NREC];
    r[0] = 0;
    r[1] = kind;
    r[2] = w[0]; r[3] = w[1]; r[4] = w[2]; r[5] = w[3];
    if (kind == 4) {                                /* w[4] = caller, w[5] = target */
        r[6] = w[4];
        r[7] = w[5] << 16 | ipsr;
    } else if (kind == 5) {                         /* addresses 5 and 6 */
        r[6] = w[4];
        r[7] = w[5];
    } else {
        r[6] = *(volatile uint32_t *)0xE000E018;   /* SysTick value (counts down) */
        r[7] = ipsr;
    }
    r[0] = s + 1;
    __asm volatile("msr primask, %0" :: "r"(pm) : "memory");
}

/* Kind 1: the thunk at 0x6004BCBE jumps here instead of 0x01007752 (tr8patch.py changes its
 * movw/movt). Every register and the stack are as the thunk got them when we jump on. */
__attribute__((naked)) void mm_tr_dsp(void)
{
    __asm volatile(
        "push {r0-r4, lr}\n\t"
        "sub sp, #16\n\t"
        "str r1, [sp, #0]\n\t"
        "str r2, [sp, #4]\n\t"
        "str r3, [sp, #8]\n\t"
        "str lr, [sp, #12]\n\t"
        "movs r0, #1\n\t"
        "mov r1, sp\n\t"
        "bl mm_log\n\t"
        "add sp, #16\n\t"
        "pop {r0-r4, lr}\n\t"
        "ldr r12, =" MM_STR(TR8_FN_DSP_WRITE) "\n\t"
        "bx r12\n\t"
        ".ltorg\n\t");
}

/* Kind 5: the return addresses on the stack from sp up, at most MM_STKWORDS words and never past
 * the end of the allowed range that holds sp (a read outside can fault). A word is kept when it
 * is odd, points into the image code (0x60000004-0x6005FFFF) or the fast code
 * (0x01000304-0x0100A673), and follows a call: a 32-bit BL or BLX, or a 16-bit BLX rm. Old
 * values left on the stack can pass this test too: the chain is a list of candidates. */
void mm_stk(const uint32_t *sp)
{
    if (!(mm_trace.mask & (1u << 5)))
        return;
    uint32_t w[MM_NSTK], a = (uint32_t)sp, end = 0;
    w[0] = w[1] = w[2] = w[3] = w[4] = w[5] = 0;      /* no memset: the payload has no library */
    unsigned n = 0;
    for (unsigned i = 0; i < sizeof mm_ranges / sizeof mm_ranges[0]; i++)
        if (a >= mm_ranges[i][0] && a < mm_ranges[i][1])
            end = mm_ranges[i][1] - a < 4 * MM_STKWORDS ? mm_ranges[i][1] : a + 4 * MM_STKWORDS;
    for (a &= ~3u; a + 4 <= end && n < MM_NSTK; a += 4) {
        uint32_t v = *(const volatile uint32_t *)a, pc = v - 1;
        if (!(v & 1) || !((pc >= 0x60000004 && pc < 0x60060000) || (pc >= 0x01000304 && pc < 0x0100A674)))
            continue;
        uint16_t h1 = *(const uint16_t *)(pc - 4), h2 = *(const uint16_t *)(pc - 2);
        if (((h1 & 0xF800) == 0xF000 && (h2 & 0xC000) == 0xC000) || (h2 & 0xFF87) == 0x4780)
            w[n++] = v;
    }
    mm_log(5, w);
}

/* Kind 2: replaces "bl FUN_6000F694" at 0x6000F930 in FUN_6000F920(ctx, id, value), which has
 * r4 = ctx, r5 = value, r6 = id and its caller's lr at sp + 28. FUN_6000F694(ctx, id, value) is
 * the range check: it reads r0, r1 and r2, so they go on unchanged (a first version restored only
 * r0, and the unit did not boot). Then kind 5 (mm_stk) from FUN_6000F920's sp. */
__attribute__((naked)) void mm_tr_prm(void)
{
    __asm volatile(
        "push {r0, r1, r2, r3, r4, lr}\n\t"
        "ldr r3, [sp, #52]\n\t"              /* 24 (this push) + 28 */
        "sub sp, #16\n\t"
        "ldr r0, [r4, #4]\n\t"
        "str r0, [sp, #0]\n\t"
        "str r6, [sp, #4]\n\t"
        "str r5, [sp, #8]\n\t"
        "str r3, [sp, #12]\n\t"
        "movs r0, #2\n\t"
        "mov r1, sp\n\t"
        "bl mm_log\n\t"
        "add r0, sp, #40\n\t"              /* FUN_6000F920's sp: 16 + 24 */
        "bl mm_stk\n\t"
        "add sp, #16\n\t"
        "pop {r0, r1, r2, r3, r4, lr}\n\t"
        "ldr r12, =" MM_STR(TR8_FN_PRM_CHECK) "\n\t"   /* returns to FUN_6000F920 */
        "bx r12\n\t"
        ".ltorg\n\t");
}

/* Kind 4 filter: the engine gets the same calls again and again (on the owner's unit, 5500 a
 * second at rest: 11 instruments x 500 Hz, always the same value). A call is logged only when
 * its r3 differs from the last one seen for the same routine, r1 (the instrument's handle) and
 * r2 (the parameter), unless the mask has MM_ALL. w = r1, r2, r3, [sp], caller, routine. The
 * key is exact and looked for in 4 slots; when all 4 hold other keys, one is taken over, and
 * the next call of the key that lost it is logged (a collision never hides a call). Request
 * 05 empties the table, so that the first call of each key after a mask change is logged. */
void mm_eng(const uint32_t *w)
{
    if (!(mm_trace.mask & (1u << 4)))
        return;
    if (!(mm_trace.mask & MM_ALL)) {
        uint32_t h = w[5] ^ w[0] ^ w[0] >> 8 ^ w[1] * 0x9E37u;
        h = (h ^ h >> 6 ^ h >> 12) % MM_NSEEN;
        uint32_t pm;
        __asm volatile("mrs %0, primask\n\tcpsid i" : "=r"(pm) :: "memory");
        uint32_t *e = 0, *empty = 0;
        for (unsigned i = 0; i < MM_PROBE; i++) {      /* the key, or a free slot, near h */
            uint32_t *x = mm_seen[(h + i) % MM_NSEEN];
            if (x[0] == w[5] && x[1] == w[0] && x[2] == w[1]) { e = x; break; }
            if (!x[0] && !empty) empty = x;
        }
        int same = e && e[3] == w[2];
        if (!e)
            e = empty ? empty : mm_seen[h];             /* full: the slot at h is taken over */
        e[0] = w[5]; e[1] = w[0]; e[2] = w[1]; e[3] = w[2];
        __asm volatile("msr primask, %0" :: "r"(pm) : "memory");
        if (same)
            return;
    }
    mm_log(4, w);
}

/* Kind 4: eight more thunks of the row at 0x6004B84A-0x6004BE4E lead into the sound engine's
 * fast code (their callers are in 0x6001F000-0x6002DFFF, FINDINGS section 10). tr8patch.py
 * changes the movw/movt of each to the entry mm_tr_e<n> below, which keeps the target in r4 and
 * goes on to the common code. The calls have up to 6 arguments: r0 = engine object, r1 = handle,
 * r2, r3, then [sp] and [sp + 4]. The order must match MIDIMON_ENGINE in tr8patch.py; the
 * emulation test calls each thunk and checks that its own target is reached. */
#define MM_ENGINE(n, target)                         \
    ".global mm_tr_e" #n "\n\t"                       \
    ".thumb_func\n"                                   \
    "mm_tr_e" #n ":\n\t"                              \
    "push {r0-r4, lr}\n\t"                            \
    "ldr r4, =" #target "\n\t"                        \
    "b mm_tr_eng\n\t"

__attribute__((naked)) void mm_tr_eng(void)
{
    __asm volatile(
        "ldr r0, [sp, #24]\n\t"              /* the first stack argument, above our push */
        "sub sp, #24\n\t"
        "str r1, [sp, #0]\n\t"
        "str r2, [sp, #4]\n\t"
        "str r3, [sp, #8]\n\t"
        "str r0, [sp, #12]\n\t"
        "str lr, [sp, #16]\n\t"
        "str r4, [sp, #20]\n\t"
        "mov r0, sp\n\t"
        "bl mm_eng\n\t"
        "add sp, #24\n\t"
        "mov r12, r4\n\t"
        "pop {r0-r4, lr}\n\t"
        "bx r12\n\t"
        MM_ENGINE(0, 0x01006F71)              /* thunk 0x6004BB88, 431 calls */
        MM_ENGINE(1, 0x0100746F)              /* 0x6004BBB0, 325 calls */
        MM_ENGINE(2, 0x010081DB)              /* 0x6004B962, 59 */
        MM_ENGINE(3, 0x01008189)              /* 0x6004BB9C, 38 */
        MM_ENGINE(4, 0x01006FC3)              /* 0x6004BB92, 35 */
        MM_ENGINE(5, 0x01008107)              /* 0x6004BCDC, 25 */
        MM_ENGINE(6, 0x01007F31)              /* 0x6004BCD2, 22 */
        MM_ENGINE(7, 0x0100771B)              /* 0x6004BCC8, 9 */
        ".ltorg\n\t");
}

/* Kind 3: replaces "bl FUN_6004AC2C" at 0x60049F8E in Roland's printf FUN_60049F84. */
int mm_tr_txt(const char *fmt, void *sink, const uint32_t *va)
{
    uint32_t w[4] = { (uint32_t)fmt, va[0], va[1], va[2] };
    mm_log(3, w);
    return TR8_FN_VPRINT(fmt, sink, va);
}

/* ---------------------------------------------------------------- requests */

static void mm_send(unsigned len)
{
    TR8_FN_SYX_SEND(mm_out, len, TR8_SYX_ARG, TR8_SYX_PORTS);
}

static void mm_error(unsigned cmd, unsigned code)
{
    mm_out[4] = 0x7F; mm_out[5] = cmd & 0x7F; mm_out[6] = code; mm_out[7] = 0xF7;
    mm_send(8);
}

static int mm_word(const uint8_t *m, uint32_t *v)      /* five 7-bit groups */
{
    uint32_t a = 0;
    for (unsigned i = 0; i < 5; i++) {
        if (m[i] & 0x80)
            return 0;
        a = a << 7 | m[i];
    }
    *v = a;
    return m[0] <= 0x0F;
}

static unsigned mm_put_word(unsigned o, uint32_t v)
{
    for (int s = 28; s >= 0; s -= 7)
        mm_out[o++] = (v >> s) & 0x7F;
    return o;
}

int midimon_sysex(const void *ring)
{
    uint8_t m[MM_MAXREQ];
    unsigned len = 0;

    for (unsigned i = 0; i < 4; i++)
        m[i] = TR8_FN_SYX_BYTE(ring, i);
    if (m[0] != 0xF0 || m[1] != 0x7D || m[2] != 0x54 || m[3] != 0x38)
        return TR8_FN_SYX_207F(ring);

    for (unsigned i = 4; i < MM_MAXREQ; i++) {
        m[i] = TR8_FN_SYX_BYTE(ring, i);
        if (m[i] == 0xF7) { len = i + 1; break; }
    }

    mm_out[0] = 0xF0; mm_out[1] = 0x7D; mm_out[2] = 0x54; mm_out[3] = 0x38;
    unsigned cmd = len > 5 ? m[4] : 0;
    if (len < 6) {                      /* no F7 in time, or no command byte */
        mm_error(cmd, 1);
        return 1;
    }
    uint32_t a;
    unsigned o;

    switch (cmd) {
    case 0x01:
        if (len != 6) break;
        mm_out[4] = 0x41; mm_out[5] = MM_VERSION; mm_out[6] = 0xF7;
        mm_send(7);
        return 1;
    case 0x02: {
        if (len != 12) break;
        unsigned n = m[10];
        if (!mm_word(m + 5, &a) || n == 0 || n > MM_MAXREAD) break;
        if (!mm_allowed(a, n)) { mm_error(cmd, 2); return 1; }
        mm_out[4] = 0x42;
        for (unsigned i = 5; i < 11; i++)
            mm_out[i] = m[i];
        o = 11;
        for (unsigned i = 0; i < n; i++) {
            uint8_t b = *(volatile const uint8_t *)(a + i);
            mm_out[o++] = b >> 4;
            mm_out[o++] = b & 0x0F;
        }
        mm_out[o++] = 0xF7;
        mm_send(o);
        return 1;
    }
    case 0x03: {
        if (len != 13 || (m[10] | m[11]) & 0x80) break;
        unsigned n = (unsigned)m[10] << 7 | m[11];
        if (!mm_word(m + 5, &a) || n == 0 || n > MM_MAXFAST) break;
        if (!mm_allowed(a, n)) { mm_error(cmd, 2); return 1; }
        mm_out[4] = 0x43;
        for (unsigned i = 5; i < 12; i++)
            mm_out[i] = m[i];
        o = 12;
        for (unsigned i = 0; i < n; i += 7) {
            unsigned head = o++, hi = 0;
            for (unsigned k = 0; k < 7 && i + k < n; k++) {
                uint8_t b = *(volatile const uint8_t *)(a + i + k);
                hi |= (unsigned)(b >> 7) << k;
                mm_out[o++] = b & 0x7F;
            }
            mm_out[head] = hi;
        }
        mm_out[o++] = 0xF7;
        mm_send(o);
        return 1;
    }
    case 0x04:
        if (len != 6) break;
        mm_out[4] = 0x44;
        o = mm_put_word(5, (uint32_t)&mm_trace);
        mm_out[o++] = 0xF7;
        mm_send(o);
        return 1;
    case 0x05:
        if (len != 11 || !mm_word(m + 5, &a)) break;
        mm_trace.mask = a & MM_KINDS;
        for (unsigned i = 0; i < MM_NSEEN; i++)
            mm_seen[i][0] = 0;
        mm_out[4] = 0x45;
        o = mm_put_word(5, mm_trace.mask);
        mm_out[o++] = 0xF7;
        mm_send(o);
        return 1;
    case 0x06:
        if (len != 8 || m[5] > MM_MAXBTN || m[6] > 1) break;
        TR8_BTN_EVENT(m[5], m[6]);
        mm_out[4] = 0x46; mm_out[5] = m[5]; mm_out[6] = m[6]; mm_out[7] = 0xF7;
        mm_send(8);
        return 1;
    default:
        mm_error(cmd, 3);
        return 1;
    }
    mm_error(cmd, 1);
    return 1;
}
