/* Pattern memory: kit and controls kept per pattern (docs/KITLINK.md). Idea: Guntheriscariot
 * (issue #5).
 *
 *   hold PTN SELECT, press KIT -> memory on for the current pattern: it is linked to the kit in
 *                                 use ("L  2" for kit 2) and the values of the 48 controls (all
 *                                 but the master volume) are its snapshot. If it was on: off
 *                                 (" OFF"). Several patterns can share a kit.
 *   leave a pattern with memory, or leave its controls still for 2 s -> its snapshot = the
 *                                  values of the controls in use (written to flash if changed).
 *   change to a pattern with memory -> the kit in use is saved into its own memory if it was
 *                                  edited, the pattern's kit is loaded (the effect types too when
 *                                  the stock "effects with kit" option is on), then each control
 *                                  takes its value from the snapshot, through the firmware's own
 *                                  control path.
 *   change to a pattern without memory -> nothing changes (stock behaviour).
 *   double press on a pattern pad (PTN SELECT, the same pad twice within 0.3 s) -> the change
 *                                  is stock even if the pattern has memory: no kit load, no recall.
 *                                  The pattern's snapshot is kept until a control is moved on it.
 *   PTN SELECT pads -> the patterns with memory are green (the stock colour of other patterns
 *                                  otherwise; current, pending and chained pads stay stock).
 *   catch: after a recall, a knob or fader whose physical position differs from the recalled
 *          value does nothing until it reaches that value; then it acts as usual.
 *
 * The kit link is the kit number + 1 (1..16; 0 = no memory) in the unnamed Ptn2 id 0x127
 * (index 0): it is saved with the pattern by the firmware's own pattern save. The snapshots are
 * in a flash log of our own (store.c).
 *
 * Tasks (DEVELOPING.md section 3): every hook runs in the panel task.
 *   kitlink_kit  replaces "bl FUN_600186FA" at 0x600196FE, the KIT case of the global button
 *                handler FUN_6001961E (panel task, button press after the screen declined it).
 *   kitlink_tick replaces "bl FUN_6001B12E" at 0x60019F56, in the panel's screen tick
 *                FUN_60019F2A (every 50 ms). The kit and the controls change here, never in the
 *                sequencer task; the flash is written here.
 *   kitlink_ctl  replaces "bl FUN_6001A27C" (modal check) at 0x600138A0, the top of the HMI
 *                control handler 0x60013892 (panel task): drops the moves of a control that is
 *                not caught.
 *   kitlink_pad  replaces "bl FUN_600186FA" (Setup[3] = pad) at 0x6004CE08, a bare pad press in
 *                the PTN SELECT screen's press handler FUN_6004CCEC (panel task): times the press.
 *   kitlink_led  replaces "bl FUN_6001774E" at 0x60016554, the PTN SELECT pad loop of the step
 *                LED painter FUN_60016386 (panel task): the colour of a pattern with memory.
 * No flash access of our own outside store.c; the kit and effect commits are the firmware's own
 * (FUN_6001AA3C, FUN_6001BDD0), whose writes the system task's storage poll performs.
 */
#include "kitlink.h"

#define NKIT       16
#define LINK_IDX   0                /* Ptn2 index 0 = global id 0x127, no firmware code reads it */
#define NEAR       2                /* a control within this of the recalled value is caught */
#define FOREIGN    16               /* an event this far from the physical position is not a move */
#define FAIL_TICKS 20               /* "FAIL" stays one second */
#define QUIET_TICKS 40              /* controls still for 2 s: snapshot of the pattern in use */
#define DOUBLE_TICKS 6              /* a second press of the same pad within 0.3 s: double press */
#define COL_OTHER  0x0E             /* stock PTN SELECT colour of a pattern that is not in use */
#define COL_MEMORY TR8_COL_IN       /* green: a pattern with memory */

/* Panel task only. */
static uint8_t links[NPAT];      /* kit + 1 of each pattern, 0 = no memory (mirror of Ptn2 index 0) */
static int8_t last_pat = -1;     /* pattern seen at the previous tick; -1 = not started */
static uint8_t text_up;          /* our text is on the display */
static uint8_t fail_up;          /* ticks left with "FAIL" on the display */
static uint8_t target[NCTL];     /* recalled value of each control */
static uint8_t side[NCTL];       /* 0 caught; 1 the control must go up to target; 2 down */
static uint8_t echo[NCTL];       /* 1 while our own recall event for this control is on its way */
static uint8_t quiet;            /* ticks since the last control event; QUIET_TICKS + 1 = taken */
static uint8_t since_pad = 0xFF; /* ticks since the last PTN SELECT pad press (saturates) */
static int8_t last_press = -1;   /* pad of that press */
static int8_t skip_pad = -1;     /* pattern chosen by a double press: changed to without recall */
static uint8_t bare;             /* the pattern in use was entered by a double press and no control
                                    was moved since: the controls are not its own, keep its snapshot */

/* Physical position of control id (1..48), or -1 when the ADC has not sent it yet. */
static int phys(int id)
{
    uint32_t type = TR8_CTRL_TABLE[id * 2] & 0xFF, i = TR8_CTRL_TABLE[id * 2 + 1];
    unsigned v = type == 0 ? TR8_ADC_KNOB[i] : type == 1 ? TR8_ADC_FADER[i] :
                 type == 2 ? TR8_ADC_DETENT[i] : 0xFFFF;
    return v <= 255 ? (int)v : -1;
}

/* Whether the control is caught; with the physical position p (or -1). */
static int caught(int c, int p)
{
    if (!side[c])
        return 1;
    int t = target[c];
    if (p < 0 || (side[c] == 1 ? p >= t - NEAR : p <= t + NEAR)) {
        side[c] = 0;
        return 1;
    }
    return 0;
}

static int differs(volatile uint32_t *base, int count, int kit)
{
    volatile uint32_t *cur = base, *mem = base + count * (kit + 1);
    for (int i = 0; i < count; i++)
        if (cur[i] != mem[i])
            return 1;
    return 0;
}

/* Save the kit in use if it changed, then load kit n. */
static void use_kit(int n)
{
    int cur = TR8_SETUP_GET(TR8_HMI_SETUP, TR8_SETUP_KIT, 0);
    int efx = TR8_SYSTEM_GET(TR8_HMI_SYSTEM, TR8_SYSTEM_EFX_LINK, 0) == 1;
    if ((unsigned)cur < NKIT) {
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

/* Snapshot = the controls in use; written to flash if it changed. */
static void take(int pat)
{
    int changed = !(have >> pat & 1);
    for (int c = 0; c < NCTL; c++) {
        uint8_t v = (uint8_t)TR8_CTRL_VALUE(c + 1);
        changed |= snap[pat][c] != v;
        snap[pat][c] = v;
    }
    have |= (uint16_t)(1u << pat);
    if (changed)
        store_mark(pat);
}

/* Each control takes its value from the snapshot, through the firmware's own control path (the
 * same event as a move); those whose physical position differs wait to be caught. */
static void recall(int pat)
{
    for (int c = 0; c < NCTL; c++) {
        int v = snap[pat][c], p = phys(c + 1);
        target[c] = (uint8_t)v;
        side[c] = p < 0 || (p >= v - NEAR && p <= v + NEAR) ? 0 : p < v ? 1 : 2;
        if (TR8_CTRL_VALUE(c + 1) != v) {
            echo[c] = 1;
            TR8_POST_CTRL(c + 1, v);
        }
    }
}

static void poll(void)
{
    int pat = TR8_SETUP_GET(TR8_HMI_SETUP, TR8_SETUP_PATTERN, 0);
    if (last_pat < 0) {
        /* First ticks after power on: the patterns are loaded; the snapshots are read from flash
         * (store_tick, once the firmware's own store is idle). The kit and the controls are the
         * ones in use, so nothing is recalled now. A link outside 1..16 is not a link. */
        if (!store_ready())
            return;
        for (int n = 0; n < NPAT; n++) {
            uint32_t v = TR8_PTN2_VALUES[TR8_PTN2_COUNT * (n + 1) + LINK_IDX];
            links[n] = (uint8_t)(v >= 1 && v <= NKIT ? v : 0);
        }
        last_pat = (int8_t)((unsigned)pat < NPAT ? pat : 0);
        return;
    }
    if (text_up && TR8_BTN_HELD(TR8_BTN_PTN_SELECT) != 1 && !fail_up) {
        text_up = 0;
        *TR8_HMI_PANEL |= TR8_HMI_REPAINT;    /* the screen draws its own text again */
    }
    if (since_pad < 0xFF)
        since_pad++;
    if (quiet <= QUIET_TICKS && ++quiet == QUIET_TICKS && links[last_pat] && !bare)
        take(last_pat);                       /* kept over a power cut without a pattern change */
    if ((unsigned)pat >= NPAT || pat == last_pat) {
        if (skip_pad == last_pat && since_pad >= DOUBLE_TICKS)
            skip_pad = -1;                    /* double press on the pattern in use: nothing */
        return;
    }
    if (since_pad < DOUBLE_TICKS)
        return;                               /* a second press may follow: decide after it */
    int skip = skip_pad == pat;
    skip_pad = -1;
    if (links[last_pat] && !bare)
        take(last_pat);
    bare = 0;
    last_pat = (int8_t)pat;
    if (!links[pat])
        return;
    if (skip) {
        bare = 1;                             /* stock change: the kit and controls stay */
        return;
    }
    use_kit(links[pat] - 1);
    if (have >> pat & 1)
        recall(pat);
}

/* Replaces "bl FUN_6001B12E" at 0x60019F56 (Setup index 0x15, playing) in the screen tick. */
int kitlink_tick(void *db, int idx, int def)
{
    int r = TR8_SETUP_GET(db, idx, def);
    if (!store_tick()) {
        text_up = 1;
        fail_up = FAIL_TICKS;
        TR8_DISPLAY_TEXT(0, "FAIL");
    } else if (fail_up && !--fail_up) {
        text_up = 1;                           /* released below like the gesture's text */
    }
    poll();
    return r;
}

/* Control event {10, id, value}, before the firmware stores it: 1 drops it. */
int kitlink_ctl_c(int id, int value)
{
    if (last_pat < 0)
        return 0;
    quiet = 0;
    if (id < 1 || id > NCTL)
        return 0;
    int c = id - 1, p = phys(id);
    if (echo[c] && value == target[c]) {
        echo[c] = 0;                           /* our recall */
        return 0;
    }
    /* A move of this control carries its physical position; an event far from it comes from
     * elsewhere (motion playback, ...). */
    int d = value - p;
    int mine = p >= 0 && d >= -FOREIGN && d <= FOREIGN;
    if (caught(c, p)) {
        if (mine)
            bare = 0;                          /* moved by hand: the controls are now its own */
        return 0;
    }
    return mine;                               /* not caught: drop a move, pass the others */
}

/* "L  2" .. "L 16": the kit a pattern is linked to (1-based, as on the panel). */
static char txt[5];

static void show_kit(int kit)
{
    int n = kit + 1;
    txt[0] = 'L';
    txt[1] = ' ';
    txt[2] = n >= 10 ? '1' : ' ';
    txt[3] = (char)('0' + n % 10);
    TR8_DISPLAY_TEXT(0, txt);
}

/* KIT pressed: returns 1 when the press was PTN SELECT + KIT (taken), 0 for the stock KIT. */
int kitlink_kit_c(void)
{
    if (TR8_BTN_HELD(TR8_BTN_PTN_SELECT) != 1 || last_pat < 0)
        return 0;
    int pat = TR8_SETUP_GET(TR8_HMI_SETUP, TR8_SETUP_PATTERN, 0);
    int kit = TR8_SETUP_GET(TR8_HMI_SETUP, TR8_SETUP_KIT, 0);
    if ((unsigned)pat >= NPAT)
        return 1;
    text_up = 1;
    fail_up = 0;
    if (links[pat]) {
        links[pat] = 0;
        TR8_PTN2_SET(0, LINK_IDX, 0);    /* marks the pattern changed: saved with it */
        TR8_DISPLAY_TEXT(0, " OFF");
    } else if ((unsigned)kit < NKIT) {
        links[pat] = (uint8_t)(kit + 1);
        TR8_PTN2_SET(0, LINK_IDX, kit + 1);
        bare = 0;
        take(pat);                       /* the kit and the controls are already in use */
        show_kit(kit);
    } else {
        TR8_DISPLAY_TEXT(0, "----");     /* no valid kit in use: nothing linked */
    }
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

/* Replaces "bl FUN_6001A27C" (the modal check) at 0x600138A0 in the control handler 0x60013892,
 * where r6 = control id and r4 = value (s16, from the event). A dropped event returns 1, which
 * the handler treats like a modal state: it returns before storing the value. Otherwise the
 * original check runs with its argument (r0) and the handler's return address. */
__attribute__((naked)) void kitlink_ctl(void)
{
    __asm__ volatile(
        "push {r0, lr}\n"
        "mov r0, r6\n"
        "mov r1, r4\n"
        "bl kitlink_ctl_c\n"
        "cbnz r0, 1f\n"
        "pop {r0, lr}\n"
        "ldr r12, =0x6001A27D\n"
        "bx r12\n"
        "1:\n"
        "pop {r0, lr}\n"
        "movs r0, #1\n"
        "bx lr\n"
        ".ltorg\n");
}

/* Replaces "bl FUN_600186FA" at 0x6004CE08: the PTN SELECT screen sets Setup[3] (the pattern
 * chosen) to a bare pad. The same pad again within DOUBLE_TICKS is a double press: the change to
 * that pattern will be stock. Then the stock setter. */
void kitlink_pad(void *db, int idx, int pad, int arg)
{
    if (last_pat >= 0) {
        skip_pad = (int8_t)(pad == last_press && since_pad < DOUBLE_TICKS ? pad : -1);
        last_press = (int8_t)pad;
        since_pad = 0;
    }
    TR8_HMI_SET(db, idx, pad, arg);
}

/* Replaces "bl FUN_6001774E" at 0x60016554 (PTN SELECT pads, led = 0x1D + pattern): a pattern
 * with memory that has the stock "other pattern" colour gets its own. */
void kitlink_led(int led, unsigned colour)
{
    unsigned p = (unsigned)(led - TR8_LED_STEP(0));
    if (colour == COL_OTHER && last_pat >= 0 && p < NPAT && links[p])
        colour = COL_MEMORY;
    TR8_FN_STEP_LED(led, colour);
}
