/*
 * Hardware probe for issue #8 (idea by h7g8yf7n6t-alt): listen to the delay types that the
 * pads do not reach. See docs/EFX.md.
 *
 * The delay type callback FUN_600216E2 has 17 types (0..16), each with its own DSP program,
 * setup code and knob handler; the pads 1..8 give the types 0..7 only (docs/FINDINGS.md,
 * "Effects"). This build changes the word of the parameter-change table that points to the
 * callback (0x6007F260), so that the firmware calls efx_delay_type instead. It moves each pad
 * to a hidden type and shows that type on the display:
 *
 *    pad    1   2   3   4   5   6   7   8
 *    type   8   9  10  11  12  13  16  15
 *    shown d08 d09 d10 d11 d12 d13 d16 d15
 *
 * Type 15 has the same DSP program and setup as type 16, in the other variant (the stock pairs
 * 0/1, 2/3 and 4/5 differ in the same way). Type 14 (an LFO filter, heard on 2026-12-06 with the
 * first map) gave its pad to 16, so that pad 8 can play 15. Type 9 is the other variant of the
 * stock flanger (type 6).
 *
 * Nothing is stored: the Efx value stays the pad number 0..7, so the pad LEDs, the kit and a
 * stock reflash are not affected. Tasks: the same as the stock callback (panel task for the
 * pads, MIDI task for a Program Change with effects per kit); no flash access.
 */
#include "tr8_v161.h"

static const uint8_t efx_map[8] = { 8, 9, 10, 11, 12, 13, 16, 15 };

void efx_delay_type(int mode, unsigned type)
{
    if (type < 8) {
        unsigned t = efx_map[type];
        static char txt[5];
        txt[0] = 'd';
        txt[1] = (char)('0' + t / 10);
        txt[2] = (char)('0' + t % 10);
        txt[3] = 0;
        TR8_FN_DELAY_TYPE(mode, t);
        if (mode == 0)
            TR8_DISPLAY_TEXT(0, txt);
        return;
    }
    TR8_FN_DELAY_TYPE(mode, type);         /* -1 or anything else: stock behaviour */
}
