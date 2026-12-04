/*
 * MIDI monitor: read the TR-8's memory over MIDI with SysEx, to check firmware facts on a real
 * unit. A research tool, not a feature. See docs/MIDIMON.md.
 *
 * The stock SysEx dispatcher FUN_60007FE6 first calls FUN_60007F62. This build replaces that
 * call (0x60007FF8) with midimon_sysex. A message that starts with F0 7D 54 38 ("T8" under the
 * non-commercial id 7D) is a monitor request; every other message goes to FUN_60007F62 and the
 * stock dispatcher, unchanged (the Identity Reply still works).
 *
 *   request                                  reply
 *   F0 7D 54 38 01 F7                        F0 7D 54 38 41 vv F7            ping, vv = version
 *   F0 7D 54 38 02 a4 a3 a2 a1 a0 nn F7      F0 7D 54 38 42 a4..a0 nn d.. F7 read nn bytes
 *   (any other monitor request)              F0 7D 54 38 7F cc ee F7         error
 *
 * Address: 32 bits in five 7-bit groups, a4 first (a4 = bits 31..28). nn = 1..32. Each data
 * byte is sent as two nibbles, high first. Error ee: 1 = bad message, 2 = address not
 * allowed, 3 = unknown command; cc = the command byte.
 *
 * Only these ranges can be read, because a read elsewhere can fault (MPU, unmapped addresses)
 * or change a peripheral (a FIFO register):
 *   0x01000000-0x01027FFF  internal RAM (fast code, data, stacks)
 *   0x20000000-0x2000624F  tightly coupled RAM, data + bss
 *   0x60000000-0x61FFFFFF  SDRAM (image, bss, RTOS pool)
 * Not the serial flash window 0x03000000: it is readable only while the flash controller is in
 * memory-mapped mode, and another task can switch it to command mode at any time.
 *
 * Task: the MIDI assign task, which runs the stock dispatcher (the caller at 0x60005048). No
 * flash access, no write to firmware memory, nothing stored. The reply goes out like the stock
 * Identity Reply (FUN_60006C5A), to the port of the request.
 *
 * Space: its own 4 KB at 0x60290988 (midimon.ld), above the 64 KB that the other patches share;
 * the RTOS pool start moves to 0x60291988. So "<build>-midimon" exists for every build.
 */
#include "tr8_v161.h"

#define MM_VERSION 1
#define MM_MAXREQ  16          /* longest request is 12 bytes */
#define MM_MAXREAD 32          /* reply = 12 + 2 * 32 = 76 bytes = 26 packets; the limit is 0x56 */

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

static void mm_send(uint8_t *out, unsigned len)
{
    TR8_FN_SYX_SEND(out, len, TR8_SYX_ARG, TR8_SYX_PORTS);
}

static void mm_error(uint8_t *out, unsigned cmd, unsigned code)
{
    out[4] = 0x7F; out[5] = cmd & 0x7F; out[6] = code; out[7] = 0xF7;
    mm_send(out, 8);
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

    uint8_t out[12 + 2 * MM_MAXREAD];
    out[0] = 0xF0; out[1] = 0x7D; out[2] = 0x54; out[3] = 0x38;
    unsigned cmd = len > 5 ? m[4] : 0;
    if (len < 6) {                      /* no F7 in time, or no command byte */
        mm_error(out, cmd, 1);
        return 1;
    }

    if (cmd == 0x01 && len == 6) {
        out[4] = 0x41; out[5] = MM_VERSION; out[6] = 0xF7;
        mm_send(out, 7);
    } else if (cmd == 0x02 && len == 12) {
        uint32_t a = 0;
        for (unsigned i = 5; i < 10; i++) {
            if (m[i] & 0x80) { mm_error(out, cmd, 1); return 1; }
            a = a << 7 | m[i];
        }
        unsigned n = m[10];
        if (m[5] > 0x0F || n == 0 || n > MM_MAXREAD) { mm_error(out, cmd, 1); return 1; }
        if (!mm_allowed(a, n)) { mm_error(out, cmd, 2); return 1; }
        out[4] = 0x42;
        for (unsigned i = 5; i < 11; i++)
            out[i] = m[i];
        unsigned o = 11;
        for (unsigned i = 0; i < n; i++) {
            uint8_t b = *(volatile const uint8_t *)(a + i);
            out[o++] = b >> 4;
            out[o++] = b & 0x0F;
        }
        out[o++] = 0xF7;
        mm_send(out, o);
    } else if (cmd == 0x01 || cmd == 0x02) {
        mm_error(out, cmd, 1);
    } else {
        mm_error(out, cmd, 3);
    }
    return 1;
}
