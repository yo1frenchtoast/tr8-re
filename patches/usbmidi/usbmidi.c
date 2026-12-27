/*
 * TR-8 v1.61: steady timing over USB when no program on the computer reads the MIDI (docs/USBMIDI.md).
 * The cause was described by amplogik (github.com/amplogik/tr8-bridge). An add-on: it has its own hook
 * sites and combines with every build.
 *
 * Stock: the USB MIDI packets wait in a ring of 32. When it is full, the send waits up to 200 ms for the
 * computer, with the MIDI output locked; the sequencer is late. After the timeout the stock empties the
 * ring and marks the link as closed; the next single packet opens it again, and all starts over.
 *
 * Here: the same recovery, but before the ring is full, so without the wait. The two send functions ask
 * "is USB ready?" before each send (FUN_600087A4). That call comes here. When packets are in the ring and
 * none left it for a while, nobody reads: empty the ring and mark the link as closed, as the stock does.
 * When the computer reads, the ring empties in a few milliseconds and nothing changes; a long SysEx still
 * waits as in the stock.
 *
 * Tasks: every task that sends USB MIDI, one at a time (the callers hold the MIDI output's semaphore).
 * The USB interrupt takes packets out of the ring, so the ring is emptied with that interrupt held off
 * (BASEPRI 0x80, the kernel's own lock level). No flash access, nothing is stored.
 */
#include "tr8_v161.h"

#define STUCK_MS      50    /* no packet left the ring for this time: nobody reads */
#define STUCK_FULL_MS 10    /* the same with half of the ring used */
#define HALF          16

static uint32_t um_last;    /* the read position at the last progress */
static uint32_t um_time;    /* and its time, ms */

__attribute__((used)) int um_ready(void)
{
    volatile tr8_usbmidi_ring *q = TR8_USBMIDI_RING;
    uint32_t now[2], rd, wr, age, lock;

    if (!TR8_FN_USB_READY())
        return 0;
    TR8_FN_GET_TIM(now);
    rd = q->rd;
    wr = q->wr;
    if (rd != um_last || rd == wr) {
        um_last = rd;
        um_time = now[1];
        return 1;
    }
    age = now[1] - um_time;
    if (age < STUCK_FULL_MS || (age < STUCK_MS && ((wr - rd) & (TR8_USBMIDI_RING_BYTES - 1)) / 4 < HALF))
        return 1;
    __asm volatile("mrs %0, basepri\n\tmsr basepri, %1" : "=&r"(lock) : "r"(0x80) : "memory");
    if (q->rd == rd) {      /* still nothing: what the stock does after its timeout (FUN_600521D8) */
        q->wr = q->rd = TR8_USBMIDI_RING_START;
        q->waiting = 0;
        q->open = 0;
    }
    __asm volatile("msr basepri, %0" : : "r"(lock) : "memory");
    return 1;
}
