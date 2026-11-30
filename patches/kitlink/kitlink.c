/* Kit linked to the pattern (docs/KITLINK.md). Idea: Guntheriscariot (issue #5).
 *
 *   hold PTN SELECT, press KIT -> the current pattern N is linked to kit N ("LInK"), or no longer
 *                                 linked (" OFF"). Linking loads kit N at once.
 *   change to a linked pattern  -> the kit in use is saved into its own memory if it was edited,
 *                                  then kit N is loaded, as KIT + pad N would do. The effect
 *                                  types follow when the stock "effects with kit" option is on.
 *   change to a pattern that is not linked -> the kit stays (stock behaviour).
 *
 * The link is one flag per pattern, in the unnamed Ptn2 id 0x127 (index 0): it is saved with
 * the pattern by the firmware's own pattern save, like the poly lengths and the chain lengths.
 *
 * Tasks (DEVELOPING.md section 3): both hooks run in the panel task.
 *   kitlink_kit  replaces "bl FUN_600186FA" at 0x600196FE, the KIT case of the global button
 *                handler FUN_6001961E (panel task, button press after the screen declined it).
 *   kitlink_tick replaces "bl FUN_6001B12E" at 0x60019F56, in the panel's screen tick
 *                FUN_60019F2A (every 50 ms). The kit changes here, never in the sequencer task.
 * No flash access of our own: the kit and effect commits are the firmware's own
 * (FUN_6001AA3C, FUN_6001BDD0), whose writes the system task's storage poll performs.
 */
#include "tr8_v161.h"

#define NPAT       16
#define LINK_IDX   0                /* Ptn2 index 0 = global id 0x127, no firmware code reads it */

/* Panel task only. */
static uint16_t links;           /* bit n: pattern n is linked (mirror of Ptn2 index 0) */
static int8_t last_pat = -1;     /* pattern seen at the previous tick; -1 = not started */
static uint8_t pending;          /* a toggle asks the next tick to load the kit now */
static uint8_t text_up;          /* our text is on the display */

static int differs(volatile uint32_t *base, int count, int kit)
{
    volatile uint32_t *cur = base, *mem = base + count * (kit + 1);
    for (int i = 0; i < count; i++)
        if (cur[i] != mem[i])
            return 1;
    return 0;
}

/* Kit n for pattern n: save the kit in use if it changed, then load kit n. */
static void use_kit(int n)
{
    int cur = TR8_SETUP_GET(TR8_HMI_SETUP, TR8_SETUP_KIT, 0);
    int efx = TR8_SYSTEM_GET(TR8_HMI_SYSTEM, TR8_SYSTEM_EFX_LINK, 0) == 1;
    if ((unsigned)cur < NPAT) {
        if (differs(TR8_KIT_VALUES, TR8_KIT_COUNT, cur))
            TR8_KIT_COMMIT(TR8_HMI_KIT, cur);
        if (efx && differs(TR8_EFX_VALUES, TR8_EFX_COUNT, cur))
            TR8_EFX_COMMIT(TR8_HMI_EFX, cur);
    }
    if (cur == n)
        return;
    TR8_HMI_SET(TR8_HMI_SETUP, TR8_SETUP_KIT, n, 0);
    TR8_HMI_SET(TR8_HMI_SYSTEM, TR8_SYSTEM_KIT, n, 0);
    TR8_KIT_LOAD(TR8_HMI_KIT, n);
    if (efx)
        TR8_EFX_LOAD(TR8_HMI_EFX, n);
    *TR8_HMI_PANEL |= TR8_HMI_REPAINT_PADS | TR8_HMI_REPAINT;
}

static void poll(void)
{
    int pat = TR8_SETUP_GET(TR8_HMI_SETUP, TR8_SETUP_PATTERN, 0);
    if (last_pat < 0) {
        /* First tick after power on: the patterns are loaded. The kit is the one the TR-8
         * kept, so nothing is loaded now. */
        for (int n = 0; n < NPAT; n++)
            if (TR8_PTN2_VALUES[TR8_PTN2_COUNT * (n + 1) + LINK_IDX] == 1)
                links |= (uint16_t)(1u << n);
        last_pat = (int8_t)((unsigned)pat < NPAT ? pat : 0);
        return;
    }
    if (text_up && TR8_BTN_HELD(TR8_BTN_PTN_SELECT) != 1) {
        text_up = 0;
        *TR8_HMI_PANEL |= TR8_HMI_REPAINT;    /* the screen draws its own text again */
    }
    if ((unsigned)pat >= NPAT)
        return;
    if (pat != last_pat || pending) {
        last_pat = (int8_t)pat;
        pending = 0;
        if (links >> pat & 1)
            use_kit(pat);
    }
}

/* Replaces "bl FUN_6001B12E" at 0x60019F56 (Setup index 0x15, playing) in the screen tick. */
int kitlink_tick(void *db, int idx, int def)
{
    int r = TR8_SETUP_GET(db, idx, def);
    poll();
    return r;
}

/* KIT pressed: returns 1 when the press was PTN SELECT + KIT (taken), 0 for the stock KIT. */
int kitlink_kit_c(void)
{
    if (TR8_BTN_HELD(TR8_BTN_PTN_SELECT) != 1 || last_pat < 0)
        return 0;
    int pat = TR8_SETUP_GET(TR8_HMI_SETUP, TR8_SETUP_PATTERN, 0);
    if ((unsigned)pat >= NPAT)
        return 1;
    int on = !(links >> pat & 1);
    links ^= (uint16_t)(1u << pat);
    TR8_PTN2_SET(0, LINK_IDX, on);       /* marks the pattern changed: saved with it */
    pending = (uint8_t)on;
    text_up = 1;
    TR8_DISPLAY_TEXT(0, on ? "LInK" : " OFF");
    return 1;
}

/* Replaces "bl FUN_600186FA" at 0x600196FE with "b.w kitlink_kit": the KIT case of
 * FUN_6001961E, entered with its frame (push {r3-r7, lr}) on the stack and the setter's
 * arguments (Setup, 0, 4, 0) in r0-r3. Stock KIT: call the setter and return to 0x60019702.
 * PTN SELECT + KIT: leave FUN_6001961E as its other cases do (0x60019A2A: return 1). */
__attribute__((naked)) void kitlink_kit(void)
{
    __asm__ volatile(
        "push {r0-r3}\n"
        "bl kitlink_kit_c\n"
        "mov r12, r0\n"
        "pop {r0-r3}\n"
        "cmp r12, #0\n"
        "bne 1f\n"
        "ldr lr, =0x60019703\n"
        "ldr r12, =0x600186FB\n"
        "bx r12\n"
        "1:\n"
        "movs r0, #1\n"
        "pop {r3, r4, r5, r6, r7, pc}\n"
        ".ltorg\n");
}
