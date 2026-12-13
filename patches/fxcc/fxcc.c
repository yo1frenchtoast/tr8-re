/*
 * Effect types and sends by MIDI CC (docs/FXCC.md). The stock TR-8 receives the effect knobs
 * by CC (16-18, 89-91, ...) but not the effect types nor the per-instrument sends, which only
 * the panel sets. This hook takes the place of the MIDI CC receive FUN_60004966 at its only
 * call (0x600050CA, after the channel check): it handles the CCs below and passes every other
 * message on unchanged.
 *
 *    CC 102, 103, 104   reverb, delay, side chain type = the CC value (pad number - 1)
 *    CC 105-115         delay send of BD SD LT MT HT RS HC CH OH CC RC  (value >= 64 = on)
 *    CC 116-119, 72-78  reverb send of BD SD LT MT, HT RS HC CH OH CC RC (value >= 64 = on)
 *
 * The value goes through the firmware's own parameter write, as for a knob CC: the range check
 * refuses a value out of range (a type above 7, or above 14 for the reverb and 15 for the delay with the efx patch),
 * then the commit marks the kit as changed and calls the parameter-change callbacks (the
 * effect type callback loads the DSP program). A value equal to the current one writes
 * nothing, as with the panel (FUN_600186FA), so a sequencer that sends the same CC again does
 * not reload the effect.
 *
 * Tasks: the MIDI receive task, the same as the stock CC receive and Program Change. No flash
 * access: the stock store saves the kit later, as for a panel change. Writes only parameters,
 * through the firmware's own functions; no variable of its own.
 */
#include "tr8_v161.h"

#define ID_REVERB_TYPE 0x89
#define ID_GR          0xAD     /* <inst>_GR, 11 instruments: reverb send [hyp: names] */
#define ID_SE          0xB8     /* <inst>_SE, 11 instruments: delay send [hyp: names] */

static void fx_set(int area, int id, int value)
{
    uint32_t g[3];
    TR8_FN_PCTX(g, area, 0);
    if (((volatile int32_t *)g[0])[id - (int)(g[2] & 0xFFFF)] == value)
        return;
    uint32_t ctx[TR8_PW_CTX_BYTES / 4];
    TR8_FN_PW_INIT(ctx, area, 0);
    TR8_FN_PW_WRITE(ctx, id, value);
    TR8_FN_PW_COMMIT(ctx);
}

void fxcc_receive(const uint8_t *msg)
{
    unsigned cc = msg[2], v = msg[3];
    int on = v >= 64;
    if (cc >= 102 && cc <= 104)
        fx_set(TR8_AREA_EFX, ID_REVERB_TYPE + (int)(cc - 102), (int)v);
    else if (cc >= 105 && cc <= 115)
        fx_set(TR8_AREA_KIT, ID_SE + (int)(cc - 105), on);
    else if (cc >= 116 && cc <= 119)
        fx_set(TR8_AREA_KIT, ID_GR + (int)(cc - 116), on);
    else if (cc >= 72 && cc <= 78)
        fx_set(TR8_AREA_KIT, ID_GR + 4 + (int)(cc - 72), on);
    else
        TR8_FN_CC_RECEIVE(msg);
}
