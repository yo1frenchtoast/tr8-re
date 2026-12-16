/*
 * Hidden delay types on step pads 9-16 (issue #8, idea by h7g8yf7n6t-alt). See docs/EFX.md.
 *
 * The delay has 17 types (0..16); the stock pads 1-8 give 0..7. In the delay type selection the
 * panel handler FUN_6004DDF0 ignores a pad above the range max of Efx id 0x8A, which is 7. The
 * patcher sets that max to 15 (the word at 0x6005DC90 in the parameter table), so pads 9-16
 * store the values 8..15 like the stock pads store 0..7, and the pad LEDs show them. This
 * callback, called through the parameter-change table word 0x6007F260 instead of FUN_600216E2,
 * gives the firmware the type of each value:
 *
 *    pad     1-8    9  10  11  12  13  14  15  16
 *    value   0-7    8   9  10  11  12  13  14  15
 *    type    0-7   efx_pick[0..7], by default 8  9  10  11  13  14  15  16
 *
 * efx_pick is the table of the types of pads 9-16. The default leaves type 12 out (the owner
 * heard nothing of use in it). The patcher (--efx-pick) and the web flasher write another
 * choice into these 8 bytes of the image; each byte is a delay type 0..16, checked there.
 * Any other value (-1, or above 15 from a value written elsewhere) goes on unchanged.

 *
 * Hidden reverb types (same issue and idea): no code here. The reverb has 15 presets (table
 * 0x60068BC0) and its stock callback 0x600210C8 uses the value as the index, without a clamp. The
 * patcher sets the range max of Efx id 0x89 to 14, so pads 9-15 give the presets 8..14.
 *
 * Stored data: the value is the stock Efx word of the kit, so nothing new is stored. A stock
 * reflash reads a value above 7 as out of range, and the stock getter then gives the default, 0
 * (pad 1). The value stays in the kit and comes back with this patch.
 * Tasks: the same as the stock callback (the panel task for the pads, the MIDI task for a
 * Program Change). No flash access.
 */
#include "tr8_v161.h"

/* The types of pads 9-16. Written by the patcher: keep it const, 8 bytes, in the image. */
__attribute__((used)) const uint8_t efx_pick[8] = { 8, 9, 10, 11, 13, 14, 15, 16 };

void efx_delay_type(int mode, unsigned type)
{
    if (type - 8 < 8)
        type = efx_pick[type - 8];
    TR8_FN_DELAY_TYPE(mode, type);
}
