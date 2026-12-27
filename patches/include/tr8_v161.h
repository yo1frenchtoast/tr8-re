/*
 * Roland TR-8 system v1.61: firmware addresses and functions for patch payloads.
 *
 * Every address is a runtime address of the main application (loaded at 0x60000000).
 * Function pointers have the Thumb bit set. See docs/FINDINGS.md for the evidence
 * behind each entry and docs/DEVELOPING.md for how to use them.
 *
 * Confidence tags:
 *   [unit]  confirmed on a real TR-8
 *   [code]  read from the code, consistent, not tested on a unit
 *   [hyp]   hypothesis
 */
#ifndef TR8_V161_H
#define TR8_V161_H

#include <stdint.h>

/* ---------------------------------------------------------------- sequencer */

/* Sequencer state struct at 0x6007E100. */
#define TR8_SEQ_RUNNING   (*(volatile uint8_t  *)0x6007E102)  /* [unit] 1 while playing      */
/* The counter counts steps (0..LAST), in all four SCALE settings; SCALE changes the ticks per
 * step only (24 per quarter note: 6, 3, 8, 4 for the 1st..4th setting). [unit, 2026-12-04] */
#define TR8_SEQ_COUNTER   (*(volatile uint32_t *)0x6007E118)  /* [unit] current step          */
#define TR8_SEQ_LAST      (*(volatile uint32_t *)0x6007E11C)  /* [unit] last step (15 for 16 steps) */
#define TR8_SEQ_TICK      (*(volatile uint32_t *)0x6007E120)  /* [unit] tick inside the step  */
#define TR8_SEQ_TICKS     (*(volatile uint32_t *)0x6007E130)  /* [unit] ticks per step        */
#define TR8_SEQ_VARIATION (*(volatile uint32_t *)0x6012FA74)  /* [unit] 0 = A, other = B      */

/* Player struct 0x6012FA64 (what FUN_600095F0 and FUN_6000E404 take):
 *   +0x0c VARI: 0 = A, 1 = B, 2 = A+B (the panel setting)
 *   +0x10 effective variation, i.e. TR8_SEQ_VARIATION
 *   +0x14 / +0x18 LAST_A / LAST_B (FUN_600525F8 picks by the effective variation)
 * FUN_600095F0 restarts the pattern: load the panel parameters, apply the variation, read the
 * last step, run the player. It is called at sequencer start (0x600091A2, 0x600098E4) and at
 * every pattern wrap (0x600098CA). */
#define TR8_SEQ_VARI (*(volatile uint32_t *)0x6012FA70)        /* [code] panel VARI            */
typedef void (*tr8_obj_fn)(void *obj);
#define TR8_FN_VARIATION ((tr8_obj_fn)0x6000E405)              /* [code] FUN_6000E404: VARI -> effective, masks -> sound */
#define TR8_FN_APPLY     ((tr8_obj_fn)0x6000E153)              /* [code] FUN_6000E152          */
#define TR8_FN_RESTART   ((tr8_obj_fn)0x600095F1)              /* [code] FUN_600095F0          */

/* Per-step function: called (usually twice) for every step from the clock tick.
 * Hook its call sites 0x60009862 and 0x60009808 to run code once per step. */
typedef uint64_t (*tr8_step_fn)(void *p, int step);
#define TR8_FN_STEP ((tr8_step_fn)0x6000978F)                 /* [unit] FUN_6000978E          */

/* ---------------------------------------------------------------- step player */

/* Step player object (FINDINGS section 7, "Step trigger"). Word indexes into uint32_t *P. */
#define TR8_PLAYER     ((volatile uint32_t *)0x6014A164)      /* [unit] DAT_6000991C          */
#define TR8_PL_RUN     1      /* [unit] != 0: a trigger with step -1 advances the position   */
#define TR8_PL_LAST    3      /* [unit] last step index (FUN_600268F4)                       */
#define TR8_PL_ACCENT  0x20   /* [unit] global accent mask (AC row)                          */
#define TR8_PL_INST    0x21   /* [unit] + i: step mask of instrument i (BD SD LT MT HT HC RS CH OH CC RC: TR8_BTN_INST) */
#define TR8_PL_ACC     0x42   /* [unit] + i: accent mask of instrument i                     */
#define TR8_PL_FLAM    0x67   /* [code] + i: flam mask of instrument i                       */
#define TR8_PL_POS     0x66   /* [unit] current step (0..LAST)                               */
#define TR8_PL_HELD_IDX 0x1DA /* [code] BYTE offset of an s16: held-step list index, -1 = off */

/* Trigger one step: step -1 = advance and play the next step, else play `step` (flam != 0:
 * delayed flam hit, tests the flam masks). Tests bit (1 << step) of every mask.
 * Returns bit i = instrument i fired. Called by the sequencer at 0x60009800, 0x6000985A,
 * 0x60009884 (advance) and 0x60009A50 (flam). */
typedef uint32_t (*tr8_trigger_fn)(volatile uint32_t *p, int step, int flam);
#define TR8_FN_TRIGGER ((tr8_trigger_fn)0x600262F3)            /* [unit] FUN_600262F2          */

/* Set the player run state: run != 0 at start (0x6000966E), 0 at stop (0x600096AE, which
 * also sets the position to LAST so the next advance plays step 0). */
typedef void (*tr8_player_run_fn)(void *p, int unused, int run);
#define TR8_FN_PLAYER_RUN ((tr8_player_run_fn)0x60026895)      /* [unit] FUN_60026894          */

/* ---------------------------------------------------------------- panel controls */

#define TR8_NCTRL 49  /* control ids 0..48, see TR8_CTRL_* and docs/FINDINGS.md "Control ids" */

/* Post a control change exactly like the ADC scan does: event {0x0B, id, value}
 * into the panel FIFO (critical section inside, safe from the sequencer task).
 * The panel task then runs the normal knob path: screen, parameter, sound, display. */
typedef void (*tr8_post_ctrl_fn)(int id, int value /* 0..255 */);
#define TR8_POST_CTRL ((tr8_post_ctrl_fn)0x60000CC1)           /* [unit] ADC change callback   */

/* HMI knob event handler (case 10 of the HMI dispatcher), at 0x60013892:
 *   if (modal) return; store value; if (FUN_60013242(screen, ev) == 0) FUN_60013F6A(id, value);
 * Hook the "bl FUN_60013242" at 0x600138C8 to see every knob event before the firmware. */
typedef int (*tr8_screen_fn)(int screen, const int16_t *ev /* {10, id, value} */);
#define TR8_FN_SCREEN_EVENT ((tr8_screen_fn)0x60013243)         /* [unit] FUN_60013242          */
#define TR8_HOOK_KNOB_EVENT 0x600138C8                          /* [unit] bl site               */

/* Value in use of each control: the HMI control handler 0x60013892 stores each event's value at
 * 0x60148924 + 0x28 + id * 8 (s16) before the screen sees it, unless its modal check
 * (bl FUN_6001A27C at 0x600138A0) returns non-zero: then it returns at once. */
#define TR8_CTRL_VALUE(id) (*(volatile int16_t *)(0x6014894C + (id) * 8))   /* [code]           */
#define TR8_HOOK_CTRL_MODAL 0x600138A0                          /* [code] bl FUN_6001A27C site  */

/* Physical position of each control: the last value the ADC driver sent (0..255; 0xFFFF before
 * the first scan [hyp]). Control table 0x600544D0: 8 bytes per id, byte 0 = type, word 1 =
 * index. Type 0 knob, 1 fader, 2 knob with a centre detent: each handler keeps its values in its
 * own array (0x60000F72, 0x60001076, FUN_60001242). */
#define TR8_CTRL_TABLE   ((const volatile uint32_t *)0x600544D0)          /* [code]             */
#define TR8_ADC_KNOB     ((volatile uint16_t *)0x60126588)      /* [code] 0x60126540 + 0x48      */
#define TR8_ADC_FADER    ((volatile uint16_t *)0x601269D6)      /* [code] 0x601269C0 + 0x16      */
#define TR8_ADC_DETENT   ((volatile uint16_t *)0x6007DC1C)      /* [code] 0x6007DC18 + 4         */

/* Global control -> parameter table (used when the screen does not take the event). */
typedef void (*tr8_ctrl_apply_fn)(int id, int value);
#define TR8_FN_CTRL_APPLY ((tr8_ctrl_apply_fn)0x60013F6B)       /* [code] FUN_60013F6A          */

/* ---------------------------------------------------------------- buttons */

/* 1 while the button is held. FUN_60013168 returns exactly 0 or 1 (bit `id` of the bitmap at
 * 0x6014893C), so a caller may use the result as a boolean or a side index. */
typedef int (*tr8_held_fn)(unsigned id);
#define TR8_BTN_HELD ((tr8_held_fn)0x60013169)                  /* [unit] FUN_60013168          */

/* The switch driver's callback: (button id, 1 = press, 0 = release). It posts {u8 2 or 1, u8 id} to the panel FIFO,
 * whose push has a critical section, so any task can call it; the panel task then does the press. When the FIFO is
 * full, the caller waits. */
typedef void (*tr8_btn_event_fn)(uint32_t id, uint32_t pressed);
#define TR8_BTN_EVENT ((tr8_btn_event_fn)0x60001361)           /* [code] FUN_60001360          */
#define TR8_BTN_STEP(n)   ((n) - 1)   /* [code] step buttons 1..16 = ids 0x00..0x0F            */
#define TR8_BTN_TR_REC    0x11        /* [unit]                                                */
#define TR8_BTN_VARI_A    0x17        /* [code] writes the panel setting VARI (+0x0C)          */
#define TR8_BTN_VARI_B    0x18        /* [code]                                                */
#define TR8_BTN_CLEAR     0x1C        /* [unit]                                                */
#define TR8_BTN_INST_FIRST 0x1D       /* [code] row buttons 0x1D..0x2B: AC RV EC SC, then 11 instruments */
/* Button of instrument i of the poly player, whose order is BD SD LT MT HT HC RS CH OH CC RC. The buttons are
 * 0x21..0x2B in the panel order, with RS before HC: 0x26 = RS, 0x27 = HC [unit, 2026-12-27]. */
#define TR8_BTN_INST(i)   (0x21 + ((i) == 5 ? 6 : (i) == 6 ? 5 : (i)))
#define TR8_BTN_PTN_SELECT 0x12       /* [code] held + pad selects a pattern (FUN_6004CCEC)    */
#define TR8_BTN_TAP       0x2E        /* [unit] TAP (tap tempo; modifier of START/STOP)         */
/* Tap tempo state FUN_6001A340(0x60149F28): halfword +0 = taps counted (0 = idle, 1 = armed by
 * one tap, the tempo changes from the third tap within the window). Writing 0 forgets the taps. */
#define TR8_TAP_STATE ((volatile int16_t *)0x60149F28)          /* [code]                       */
#define TR8_BTN_LAST_STEP 0x1A        /* [unit] held + step pad -> FUN_6001B8D6 sets LAST_A/B  */

/* Set the pattern's last step (Ptn index 2 + variation) to pad 0..15. Called only from the
 * button handler FUN_6001961E at 0x60019A10, when a step pad is pressed with LAST STEP held. */
typedef void (*tr8_set_last_fn)(void *obj, int pad);
#define TR8_FN_SET_LAST ((tr8_set_last_fn)0x6001B8D7)            /* [code] FUN_6001B8D6          */

/* Button press and release dispatch. The type 5 (press) event handler FUN_600137DE sets the
 * held bit, then calls FUN_60013B34(id) (bl at 0x60013842): the active screen is offered the
 * press first and the global button handler FUN_6001961E only runs if the screen declines it
 * (that is why LAST STEP + pad reaches FUN_6001961E but a bare pad press does not). The type 6
 * (release) handler FUN_6001377C calls FUN_60013B56(id) (bl at 0x600137D2) the same way.
 * A patch that must see every press, before the screen, hooks these two calls. */
typedef int (*tr8_btn_fn)(int id);
#define TR8_FN_BTN_PRESS   ((tr8_btn_fn)0x60013B35)              /* [code] FUN_60013B34          */
#define TR8_FN_BTN_RELEASE ((tr8_btn_fn)0x60013B57)              /* [code] FUN_60013B56          */

#define TR8_BTN_TAP       0x2E        /* [unit] held + START/STOP restarts the pattern           */

/* Rotary encoder handler FUN_60013FB0(encoder, delta), reached from the HMI event when the
 * active screen declines it (bl at 0x6001363A). Encoder 0 is the SCATTER dial. */
typedef int (*tr8_dial_fn)(int enc, int delta);
#define TR8_FN_DIAL ((tr8_dial_fn)0x60013FB1)                    /* [unit] FUN_60013FB0, COND.md */

/* FUN_60018D7A: the variation (0 = A, 1 = B) whose steps TR-REC shows and edits. */
typedef int (*tr8_side_fn)(void);
#define TR8_FN_EDIT_SIDE ((tr8_side_fn)0x60018D7B)               /* [code] FUN_60018D7A          */

/* ---------------------------------------------------------------- screen tick and flash */

/* The panel's periodic screen tick: counts down the display timers, then serves the repaint
 * bits. Called at 0x60019F38 from an HMI event (panel task). */
typedef void (*tr8_tick_fn)(void *obj, int elapsed);
#define TR8_FN_TICK ((tr8_tick_fn)0x60016D01)                    /* [code] FUN_60016D00          */

/* Raw flash (FINDINGS section 6), offsets from 0x03000000. Program and erase need a write
 * session (BEGIN: unprotect; END: protect). Program <= 0x100 bytes inside one page; reads go in
 * words. No lock: see TR8_STORE_BUSY. */
typedef void (*tr8_fl_prog_fn)(uint32_t off, int len, const void *src);
typedef void (*tr8_fl_read_fn)(uint32_t off, int len, void *dst);
typedef void (*tr8_fl_erase_fn)(uint32_t off);
typedef void (*tr8_fl_sess_fn)(void);
#define TR8_FL_BEGIN ((tr8_fl_sess_fn)0x600108AB)                /* [code] FUN_600108AA          */
#define TR8_FL_END   ((tr8_fl_sess_fn)0x600108BB)                /* [code] FUN_600108BA          */
#define TR8_FL_PROG  ((tr8_fl_prog_fn)0x60003E55)                /* [code] FUN_60003E54          */
#define TR8_FL_READ  ((tr8_fl_read_fn)0x60003EA3)                /* [code] FUN_60003EA2          */
#define TR8_FL_ERASE ((tr8_fl_erase_fn)0x60003EDB)               /* [code] FUN_60003EDA          */
/* Set by the storage manager (FUN_60010F6C, system task) before the firmware's own store writes
 * the flash, and cleared at a later poll that finds nothing to write. */
#define TR8_STORE_BUSY (*(volatile uint8_t *)0x6027F558)         /* [code]                       */
/* uITRON dly_tsk(ticks), through its wrapper in the image. Does nothing (E_CTX) outside a task.
 * The firmware polls with it ("sleep 1, check again", 500 times at most: FUN_60012352). */
typedef int (*tr8_dly_fn)(int ticks);
#define TR8_FN_DLY ((tr8_dly_fn)0x6004B855)                      /* [code] kernel 0x0100129C     */

/* System database (area 0): index = global id. 0x27 is the Pattern Lock (FINDINGS section 6). */
#define TR8_HMI_SYSTEM  ((void *)0x6007ED20)                     /* [code]                       */
#define TR8_SYSTEM_LOCK 0x27                                     /* [code]                       */

/* ---------------------------------------------------------------- parameters */

/* Parameter storage (FINDINGS section 6). Every area is a table of 32-bit values, one per
 * global id, stored in "slots": slot 0 is the working copy that the panel edits and the
 * sequencer plays, slot n+1 is pattern n. A slot context is 12 bytes:
 *   +0  pointer to the first value word of that slot
 *   +4  area byte (0..7)
 *   +5  0x25, the type byte the getter/setter check
 *   +8  first global id of the area
 * Read and write a value word directly through the pointer; the getter/setter add range
 * checks and change notifications on top. */
typedef void (*tr8_pctx_fn)(void *ctx, int area, int slot);
#define TR8_FN_PCTX ((tr8_pctx_fn)0x6000F80F)                   /* [code] FUN_6000F80E */
#define TR8_AREA_SETUP   1      /* Setup: word n = Setup[n], global id 0x2A + n            */
#define TR8_AREA_PATTERN 4      /* Ptn: word 0 VARI, 1 scale, 2 LAST_A, 3 LAST_B,          */
                                /*      4..55 = 26 pairs (A mask, B mask) per step row     */
#define TR8_AREA_PTN2    6      /* Ptn2: weak accent, flams, spare ids (POLY.md)           */
#define TR8_SETUP_PATTERN 2     /* [code] Setup[2]: pattern that slot 0 belongs to         */
/* The same word read directly (area 1 slot 0), for code that must not call the HMI getter. */
#define TR8_SETUP_CUR_PATTERN (*(volatile uint32_t *)0x60143DC4)  /* [code]                      */
#define TR8_SETUP_PENDING 3     /* [code] Setup[3]: pattern to load (-1 = none)            */
#define TR8_SETUP_DISPLAY 0xF   /* [code] Setup[0xF]: pattern number shown by the panel    */

/* Copy one slot of an area into another: FUN_6000F3C2 fills a 12-byte descriptor for the
 * destination slot, then FUN_6000F3EC(ctx, area, src_slot, 0) copies (area, src_slot) into
 * the destination and notifies when the destination is slot 0. This is how the firmware
 * loads a pattern: it copies area 4 slot n+1 into slot 0 (FUN_6001B842). RAM only, no flash
 * write. The descriptor is {byte area, pad, word slot, byte 0xFF, ...}: a *storage* address,
 * not the getter context of TR8_FN_PCTX below (which holds a value pointer). */
typedef void (*tr8_copy_ctx_fn)(void *ctx, int area, int dst_slot);
typedef void (*tr8_copy_fn)(void *ctx, int area, int src_slot, int unused);
#define TR8_FN_COPY_CTX ((tr8_copy_ctx_fn)0x6000F3C3)            /* [code] FUN_6000F3C2 */
#define TR8_FN_COPY ((tr8_copy_fn)0x6000F3ED)                   /* [code] FUN_6000F3EC */

/* The slot copy (FUN_6000F3C2, FUN_6000F3EC) and the observer notification (FUN_60050F70,
 * FUN_60010148) are described in FINDINGS.md section 6. They are not offered here: the
 * notification, sent from a payload hook, froze the unit. Use TR8_HMI_PANEL repaint bits. */

/* Copy area slot 0 into `slot` and write that slot to the user flash. FUN_6001B7D8(_, n)
 * does this for area 4 and area 6 with slot = n + 1 when the panel changes pattern. The
 * first and last arguments are unused (the firmware passes a database object and 0). */
typedef void (*tr8_commit_fn)(int unused, int area, int slot, int unused2);
#define TR8_FN_COMMIT ((tr8_commit_fn)0x6000FC79)               /* [code] FUN_6000FC78 */

/* FUN_6000E0E0(struct, scale) maps the pattern scale word (0..3) to the step grouping
 * written to the player struct at +0x1C: 8, 4, 6, 3. */
typedef void (*tr8_scale_fn)(void *obj, int scale);
#define TR8_FN_SCALE ((tr8_scale_fn)0x6000E0E1)                 /* [code] FUN_6000E0E0 */

/* Player struct 0x6012FA64 (the object that FUN_600095F0 fills and FUN_6000E152 applies):
 *   +0x0C VARI, +0x10 effective variation, +0x14/+0x18 LAST_A/LAST_B, +0x1C scale,
 *   +0x20..+0xAE the 26 A/B mask pairs that FUN_6000E080 writes and FUN_6000E152 reads.
 * FUN_6000E0FE fills the scalars from area 4 slot 0; FUN_6000E4A6 loads the pattern named
 * by +0x08 into slot 0 and fills everything. */
#define TR8_PTN_STRUCT ((volatile uint8_t *)0x6012FA64)         /* [code] DAT_6000991C     */
#define TR8_PTN_VARI   0x0C
#define TR8_PTN_EFF    0x10
#define TR8_PTN_LAST_A 0x14
#define TR8_PTN_LAST_B 0x18
#define TR8_PTN_SCALE  0x1C

/* HMI parameter databases. All take the object pointer as first argument. */
typedef int (*tr8_get_fn)(void *db, int idx, int def);
#define TR8_HMI_SETUP ((void *)0x60149F38)                      /* [code] Setup database object:
                                                                   a handle, never a screen object */
/* The panel's screen object. Its low halfword holds the repaint requests: the dispatcher
   FUN_60016C08 serves 0x01..0x40 in order and clears each bit, so setting a bit asks the panel
   task to repaint on its next pass (safe from inside a button handler). 0x04 repaints the view-0
   step pads (FUN_60016386); 0x40 redraws the default numeric text (FUN_60015986).
   This is NOT the Setup database above: the two objects are 0x3AC apart and writing the Setup
   database's first byte corrupts the database and hangs the panel. The firmware's own "repaint
   pads and text" helper FUN_60051E20 ORs 0x44 into this object. */
#define TR8_HMI_PANEL ((volatile uint16_t *)0x60149B8C)          /* [code] DAT_60051E2C          */
#define TR8_HMI_REPAINT_PADS 0x04                                /* [code] step pads, view 0     */
/* FUN_60016386(obj): paints the view-0 step pads from area 4 slot 0. The dispatcher calls it at
 * 0x60016C44 when bit 0x04 is set; a patch that hooks that call runs in the panel task, right
 * before the paint. */
typedef void (*tr8_paint_fn)(void *obj);
#define TR8_FN_STEPVIEW ((tr8_paint_fn)0x60016387)              /* [code] FUN_60016386          */
#define TR8_HMI_REPAINT 0x40                                    /* [code] default numeric text  */
typedef void (*tr8_repaint_fn)(void);
#define TR8_FN_REPAINT ((tr8_repaint_fn)0x60051E21)              /* [code] FUN_60051E20 (0x44)   */
#define TR8_SETUP_GET ((tr8_get_fn)0x6001B12F)                  /* [code] Setup idx n = global 0x2A+n */
#define TR8_SYSTEM_GET ((tr8_get_fn)0x6001B433)                 /* [code] FUN_6001B432          */
#define TR8_PTN_GET   ((tr8_get_fn)0x6001B737)                  /* [code] FUN_6001B736          */
#define TR8_PTN2_GET  ((tr8_get_fn)0x6001D3FB)                  /* [code] FUN_6001D3FA          */

/* Generic HMI setter: clamps to the range and writes only on change. */
typedef void (*tr8_set_fn)(void *db, int idx, int value, int sub);
#define TR8_HMI_SET ((tr8_set_fn)0x600186FB)                    /* [code] FUN_600186FA          */
/* Ptn database (area 4, the working copy of the pattern). Index n is word n of area 4 slot 0:
 * 0 VARI, 1 scale, 2 + v LAST of variation v, 4 + 2i + v the step mask of row i. The firmware
 * writes steps (FUN_600192BA), rows (FUN_600193E0, several calls in a row from the button
 * handler) and LAST (FUN_6001B8D6) with TR8_HMI_SET on it, which marks the pattern changed. */
#define TR8_HMI_PTN ((void *)0x6007ED24)                        /* [code] DAT_60019588          */

/* Ptn2 database (area 6, global ids 0x127..0x14E, FINDINGS section 6): weak accent, flams,
 * and 16 unnamed ids that no code reads (0x127, 0x128, 0x12B..0x138; 0 in all factory
 * patterns). Each pattern stores the whole area in the user flash, so these ids are saved
 * with the pattern. Index n = global id 0x127 + n.
 * Values of the current pattern (RAM, bank 0 slot 0; the firmware copies a pattern in and
 * out of this slot when it changes patterns): */
#define TR8_PTN2_CUR   ((volatile uint32_t *)0x60146930)        /* [code] table 0x6005D2A4      */
/* Set Ptn2 index idx of the current pattern like a panel edit: range check, then the
 * pattern is marked changed and saved by the firmware. Asserts (hangs) if out of range
 * (0..65535 for the unnamed ids). db is not used. */
typedef void (*tr8_ptn2_set_fn)(void *db, int idx, int value);
#define TR8_PTN2_SET   ((tr8_ptn2_set_fn)0x6001D433)            /* [code] FUN_6001D432          */
#define TR8_PTN2_SPARE 4      /* [code] first unnamed index after WEAK_ACC1/2: ids 0x12B..0x138 */

/* Kits (FINDINGS section 6, "Kits"). Area 3 (Patch database, ids 0x8C..0xC2) holds the kit:
 * slot 0 is the kit in use, slot n + 1 is kit n. Area 2 (Efx, ids 0x89..0x8B) holds the three
 * effect types, kept per kit when System 0x16 = 1. Setup[1] is the current kit; the firmware
 * writes System 0xE with it. The kit select of the KIT screen (0x6004CABC..0x6004CB2A) and of
 * MIDI Program Change (FUN_60005148): COMMIT(old) when the kit was edited, then Setup[1] = n,
 * System 0xE = n, LOAD(n), the Efx pair when System 0x16 = 1, and the repaint bit 0x04. COMMIT
 * copies slot 0 into slot kit + 1 and asks the storage manager to write it; LOAD copies slot
 * kit + 1 into slot 0 and notifies the observers. */
#define TR8_KIT_VALUES  ((volatile uint32_t *)0x60144004)       /* [code] area 3 bank 0          */
#define TR8_KIT_COUNT   0x37
#define TR8_EFX_VALUES  ((volatile uint32_t *)0x60143F38)       /* [code] area 2 bank 0          */
#define TR8_EFX_COUNT   3
#define TR8_PTN2_VALUES ((volatile uint32_t *)0x60146930)       /* [code] area 6 bank 0, = TR8_PTN2_CUR */
#define TR8_PTN2_COUNT  0x28
#define TR8_HMI_KIT     ((void *)0x6007ED14)                    /* [code] Patch database         */
#define TR8_HMI_EFX     ((void *)0x6007ED28)                    /* [code] Efx database           */
#define TR8_SETUP_KIT   1                                       /* [code] Setup[1]: current kit  */
#define TR8_SYSTEM_KIT  0xE                                     /* [code]                        */
#define TR8_SYSTEM_EFX_LINK 0x16                                /* [code] 1 = effects with the kit */
typedef void (*tr8_kit_fn)(void *db, int kit);
#define TR8_KIT_COMMIT ((tr8_kit_fn)0x6001AA3D)                 /* [code] FUN_6001AA3C          */
#define TR8_KIT_LOAD   ((tr8_kit_fn)0x6001AA9D)                 /* [code] FUN_6001AA9C          */
#define TR8_EFX_COMMIT ((tr8_kit_fn)0x6001BDD1)                 /* [code] FUN_6001BDD0          */
#define TR8_EFX_LOAD   ((tr8_kit_fn)0x6001BE23)                 /* [code] FUN_6001BE22          */

/* Setup[0] = panel mode: 0 TR-REC, 3 INST REC (others not identified). */
#define TR8_SETUP_MODE 0                                        /* [code]                       */
/* Setup[7] = selected row: row button - 0x1D (0..3 AC RV EC SC, 4.. the instruments in button
 * order, see TR8_BTN_INST). Written by FUN_6001961E with Setup[8] = 1 on every row press. */
#define TR8_SETUP_ROW  7                                        /* [code]                       */
#define TR8_SETUP_ROWSHOWN 8   /* [code] 1 = the step pads show the selected row               */

/* Sound parameters travel as internal MIDI control changes {0x0B, 0xB0, cc, value}.
 * The cc numbers are the TR-8 MIDI implementation numbers (BD tune = 20, ...). */
typedef void (*tr8_cc_fn)(void *unused, int cc, int value);
#define TR8_SEND_CC ((tr8_cc_fn)0x60015907)                     /* [code] FUN_60015906          */

/* ---------------------------------------------------------------- display and LEDs */

/* Show a short string on the display (the factory test mode shows the 4-letter knob
 * names with it). The active screen redraws the display later. */
typedef void (*tr8_text_fn)(void *unused, const char *s);
#define TR8_DISPLAY_TEXT ((tr8_text_fn)0x60015981)              /* [code] FUN_60015980          */

/* Step LED colour: led = 0x1D + step (0..15). Colours seen in the step LED function
 * FUN_60016386: 0 = play position, 0x2A = inside the pattern length (LAST STEP view),
 * 0x2D = off, 1/2/3/4 = steps 1-4/5-8/9-12/13-16 in the normal view (red/orange/yellow/white
 * groups of the panel) [code]. */
typedef void (*tr8_step_led_fn)(int led, unsigned colour);
#define TR8_FN_STEP_LED ((tr8_step_led_fn)0x6001774F)            /* [code] FUN_6001774E          */
#define TR8_LED_STEP(n) (0x1D + (n))
#define TR8_COL_PLAY  0x00   /* [unit] blinks while playing */
#define TR8_COL_RED   0x01   /* [unit] red, POLY.md test 3 */
#define TR8_COL_YELLOW 0x03  /* [unit] steps 9-12 group, the panel's yellow */
#define TR8_COL_IN    0x2A   /* [unit] green */
#define TR8_COL_OFF   0x2D

/* Raw LED setter behind everything: both wrappers below end in "bl FUN_6004BB4C", a veneer to
 * the fast-code function 0x01000537: FUN_6004BB4C(obj, led, a, b, c) with the LED object
 * 0x601488D0. FUN_6001773A / FUN_60017E08 pass raw levels, FUN_6001774E / FUN_60017E1E look a
 * palette colour up first. [code] */
typedef void (*tr8_led_set_fn)(void *obj, int led, int a, int b, int c);
#define TR8_FN_LED_SET ((tr8_led_set_fn)0x6004BB4D)              /* [code] FUN_6004BB4C veneer   */
#define TR8_LED_OBJ    ((void *)0x601488D0)                      /* [code] LED object            */

/* Button LED setter FUN_60017722(id, a, b) = FUN_6004BB4C(LED object, id, a, b, 0). The panel
 * repaint FUN_600169A4 lights LAST STEP (id 9) with a = 1, b = 9 when the pattern is shorter
 * than 16 steps [code]. b = 0 is the blink flag on the step pads [unit, CHAIN.md] and on the
 * LAST STEP button [unit, POLY.md hardware test 5]. */
typedef void (*tr8_led3_fn)(int id, int a, int b);
#define TR8_FN_LED3    ((tr8_led3_fn)0x60017723)                 /* [code] FUN_60017722          */
#define TR8_LED_LASTSTEP 9                                       /* [code]                       */

/* LED control, arguments not decoded: FUN_6001A7EC(id, a, b, c). */
typedef void (*tr8_led_fn)(int id, int a, int b, int c);
#define TR8_LED ((tr8_led_fn)0x6001A7ED)                        /* [hyp]                        */

/* ---------------------------------------------------------------- MIDI SysEx */

/* Received SysEx (FINDINGS section 10, "SysEx"). The MIDI assign task collects a message in a
 * ring of 4-byte USB-MIDI packets (0x60129C64) and calls the dispatcher FUN_60007FE6(ring, 3,
 * ports). The dispatcher stores its two arguments at 0x6007E05C (byte) and 0x6007E068, then
 * calls FUN_60007F62 (the "00 20 7F" handler) first: hook that call (0x60007FF8) to see every
 * SysEx before the stock handlers. [unit]: the MIDI monitor (patches/midimon) works this way. */
typedef unsigned (*tr8_syx_byte_fn)(const void *ring, unsigned index);
#define TR8_FN_SYX_BYTE ((tr8_syx_byte_fn)0x60007E1B)          /* [unit] FUN_60007E1A: byte `index` (0 = F0) */
typedef int (*tr8_syx_handler_fn)(const void *ring);
#define TR8_FN_SYX_207F ((tr8_syx_handler_fn)0x60007F63)       /* [code] FUN_60007F62: 1 = handled */
#define TR8_SYX_ARG     (*(volatile uint8_t  *)0x6007E05C)      /* [unit] dispatcher argument 2 (3) */
#define TR8_SYX_PORTS   (*(volatile uint32_t *)0x6007E068)      /* [unit] dispatcher argument 3: port bits */
/* Send `len` bytes (a whole SysEx, F0..F7) to the ports of the received message, as the stock
 * Identity Reply does (FUN_60006C5A(reply, 15, arg, ports)). FUN_60006D14 turns the bytes into
 * USB-MIDI packets (3 SysEx bytes each); more than 0x56 packets (about 258 bytes) hangs the
 * unit (assert in midi_tx.cpp). */
typedef void (*tr8_syx_send_fn)(const uint8_t *bytes, unsigned len, unsigned arg, uint32_t ports);
#define TR8_FN_SYX_SEND ((tr8_syx_send_fn)0x60006C5B)          /* [unit] FUN_60006C5A          */

/* Trace sites of the MIDI monitor (patches/midimon, docs/MIDIMON.md "Trace"). Each is the
 * place where one call carries the arguments that the trace records. [code]
 * - Sound engine: every call into the fast-code routine 0x01007752 (77 calls: DSP parameter
 *   writes, FINDINGS section 10, "Notes") goes through the thunk at 0x6004BCBE:
 *   movw r12, #0x7753; movt r12, #0x0100; bx r12. Change its target to see them all.
 * - Parameter write: FUN_6000F920(ctx, id, value) (reached by tail branches from FUN_6000FA2C
 *   and one more caller) calls FUN_6000F694 at 0x6000F930 with r4 = ctx, r5 = value,
 *   r6 = id, and the caller of FUN_6000F920 in the word at sp + 28. FUN_6000F694(ctx, id, value)
 *   is the range check (r1 and r2 still hold id and value there).
 * - Debug text: FUN_60049F84(fmt, ...) (Roland's printf: asserts, DSP errors) calls
 *   FUN_6004AC2C(fmt, sink, va_list) at 0x60049F8E. */
#define TR8_TRACE_DSP_THUNK 0x6004BCBE   /* [code] movw/movt r12 at +0 and +4               */
#define TR8_FN_DSP_WRITE    0x01007753   /* [code] fast code, through the thunk above       */
#define TR8_TRACE_PRM_SITE  0x6000F930   /* [code] bl FUN_6000F694 in FUN_6000F920          */
#define TR8_FN_PRM_CHECK    0x6000F695   /* [code] FUN_6000F694(ctx, id, value), range check */
#define TR8_TRACE_TXT_SITE  0x60049F8E   /* [code] bl FUN_6004AC2C in FUN_60049F84          */
typedef int (*tr8_vprint_fn)(const char *fmt, void *sink, const uint32_t *va);
#define TR8_FN_VPRINT ((tr8_vprint_fn)0x6004AC2D)              /* [code] FUN_6004AC2C          */

/* ---------------------------------------------------------------- effects */

/* Delay type callback FUN_600216E2(mode, type) (docs/FINDINGS.md "Effects", docs/EFX.md).
 * The parameter-change table calls it through the word at 0x6007F260 when Efx id 0x8A (delay
 * type, pads 1..8 = 0..7) changes. mode 0 loads the DSP program of the type and re-sends the
 * knob values; mode 1 only stores the type and re-sends the knobs. type > 16 becomes 0. The
 * code has 17 types (0..16): the pads reach 0..7 only [code]. */
typedef void (*tr8_efx_type_fn)(int mode, unsigned type);
#define TR8_FN_DELAY_TYPE ((tr8_efx_type_fn)0x600216E3)         /* [code] FUN_600216E2          */
#define TR8_DELAY_TYPE_SLOT 0x6007F260                          /* [code] table word -> it      */
#define TR8_DELAY_TYPES   17                                    /* [code] bound 0x10 in it      */

/* Writing a parameter the way the firmware's own MIDI CC receive does (FUN_60004966, docs/
 * FXCC.md): FUN_6000F9E0(ctx, area, slot) prepares a write context (the CC path gives it
 * 0x148 bytes of stack), FUN_6000FA2C(ctx, id, value) writes through the range check
 * FUN_6000F694 (returns 0 and writes nothing when the value is out of range), and
 * FUN_6000FA20(ctx) commits: change groups, notification, parameter-change callbacks. */
typedef void (*tr8_pw_init_fn)(void *ctx, int area, int slot);
typedef int  (*tr8_pw_write_fn)(void *ctx, int id, int value);
typedef void (*tr8_pw_commit_fn)(void *ctx);
#define TR8_FN_PW_INIT   ((tr8_pw_init_fn)0x6000F9E1)            /* [code] FUN_6000F9E0          */
#define TR8_FN_PW_WRITE  ((tr8_pw_write_fn)0x6000FA2D)           /* [code] FUN_6000FA2C          */
#define TR8_FN_PW_COMMIT ((tr8_pw_commit_fn)0x6000FA21)          /* [code] FUN_6000FA20          */
#define TR8_PW_CTX_BYTES 0x148                                   /* [code] the CC path's frame   */
/* MIDI CC receive: FUN_60004966(msg) with msg[2] = CC number, msg[3] = value; its only caller,
 * the MIDI receive dispatcher, has already checked the channel (bl at 0x600050CA). */
typedef void (*tr8_cc_rx_fn)(const uint8_t *msg);
#define TR8_FN_CC_RECEIVE ((tr8_cc_rx_fn)0x60004967)                /* [code] FUN_60004966          */
#define TR8_CC_RECEIVE_SITE 0x600050CA                           /* [code] its bl                */
#define TR8_AREA_EFX     2      /* Efx: ids 0x89 reverb, 0x8A delay, 0x8B side chain type   */
#define TR8_AREA_KIT     3      /* Kit (Patch): ids 0x8C-0xC2; _GR 0xAD-0xB7, _SE 0xB8-0xC2 */

/* Per-instrument effect sends in the sound engine (FINDINGS "Sends per instrument"). The
 * set function of kit id _GR (reverb, 0xAD + i) or _SE (delay, 0xB8 + i), instrument i in kit
 * order (BD SD LT MT HT RS HC CH OH CC RC), is set(any, value): value 1 sends 1.0 to the
 * engine, anything else 0.0; the first argument is not read. The kit is not written. [code] */
typedef void (*tr8_send_set_fn)(int unused, int value);
#define TR8_FN_SEND_SET(fx, i) \
    ((tr8_send_set_fn)((fx) ? 0x60023337u + 10u * (i) : 0x600232BFu + 10u * (i)))  /* [code] */
#define TR8_ID_SEND(fx, i) ((fx) ? 0xB8 + (i) : 0xAD + (i))      /* [code] kit ids _SE, _GR      */

/* Effect step rows (FINDINGS section 10, "Notes"). FUN_6005263E(struct, row) returns the mask
 * of row 0..3 (AC RV EC SC) of the variation that plays (0 when the struct is not loaded);
 * FUN_60026B6E / FUN_60026B90(player, 0, mask) send the RV / EC row to the engine, as
 * FUN_6000E152 does at each pattern wrap and MIDI notes 14 / 16 do while held. */
typedef uint32_t (*tr8_row_get_fn)(volatile void *ptn_struct, int row);
typedef void (*tr8_row_send_fn)(volatile void *player, int unused, uint32_t mask);
#define TR8_FN_ROW_GET ((tr8_row_get_fn)0x6005263F)              /* [code] FUN_6005263E          */
#define TR8_FN_ROW_SEND_RV ((tr8_row_send_fn)0x60026B6F)         /* [unit] FUN_60026B6E (note 14) */
#define TR8_FN_ROW_SEND_EC ((tr8_row_send_fn)0x60026B91)         /* [code] FUN_60026B90 (note 16) */
#define TR8_ROW_RV 1
#define TR8_ROW_EC 2

/* The sequencer task's clock tick: its message loop (0x60009084-0x600090D6) calls
 * FUN_6000989C(seq) for each MIDI clock byte 0xF8 at 0x600090D0 [code]. The other caller,
 * FUN_600099B6 (TAP + START/STOP restart), is the panel task, so that site is the sequencer
 * task only. */
#define TR8_FN_CLOCK_TICK ((tr8_obj_fn)0x6000989D)               /* [code] FUN_6000989C          */

/* ---------------------------------------------------------------- TR-REC screen */

/* Screen 5 (TR-REC) vtable 0x6007B700: word +0x18 is its press handler, +0x1C its release
 * handler, both (screen, button id) -> 1 taken / 0 declined (FINDINGS "The TR-REC screen"). A step
 * pad press toggles the step at once; the release ignores step pads. */
typedef int (*tr8_screen_btn_fn)(void *screen, int id);
#define TR8_TRREC_PRESS_SLOT   0x6007B718                        /* [code] vtable word +0x18     */
#define TR8_TRREC_RELEASE_SLOT 0x6007B71C                        /* [code] vtable word +0x1C     */
#define TR8_FN_TRREC_PRESS   ((tr8_screen_btn_fn)0x6004C2D1)     /* [code] FUN_6004C2D0 */
#define TR8_FN_TRREC_RELEASE ((tr8_screen_btn_fn)0x6004C21D)     /* [code] FUN_6004C21C */
/* ---------------------------------------------------------------- INST PLAY and INST REC screens */

/* Screens 7 (INST PLAY, Setup[0] = 2) and 8 (INST REC, mode 3) of the screen table 0x6006022C
 * (factories FUN_600148D0, FUN_60014968). Same vtable layout as TR-REC: +0x14 = leave the screen
 * [hyp: it clears the roll bits], +0x18 = press, +0x1C = release (FINDINGS "INST PLAY and INST
 * REC screens"). Step 16 toggles the MUTE mode (Setup[0xD]); in that mode pads 1-11 and the
 * instrument buttons toggle the instrument's mute. */
typedef void (*tr8_screen_fn1)(void *screen);
#define TR8_INSTPLAY_VTABLE       0x6007C6CC                     /* [code] screen object word 0  */
#define TR8_INSTPLAY_EXIT_SLOT    0x6007C6E0                     /* [code] vtable 0x6007C6CC +0x14 */
#define TR8_INSTPLAY_PRESS_SLOT   0x6007C6E4                     /* [code] +0x18                 */
#define TR8_INSTPLAY_RELEASE_SLOT 0x6007C6E8                     /* [code] +0x1C                 */
#define TR8_FN_INSTPLAY_EXIT    ((tr8_screen_fn1)0x6004F471)     /* [code] FUN_6004F470          */
#define TR8_FN_INSTPLAY_PRESS   ((tr8_screen_btn_fn)0x6004F21D)  /* [code] FUN_6004F21C          */
#define TR8_FN_INSTPLAY_RELEASE ((tr8_screen_btn_fn)0x6004F055)  /* [code] FUN_6004F054          */
#define TR8_INSTREC_EXIT_SLOT     0x6007BEC4                     /* [code] vtable 0x6007BEB0 +0x14 */
#define TR8_INSTREC_PRESS_SLOT    0x6007BEC8                     /* [code] +0x18                 */
#define TR8_INSTREC_RELEASE_SLOT  0x6007BECC                     /* [code] +0x1C                 */
#define TR8_FN_INSTREC_EXIT     ((tr8_screen_fn1)0x6004DC2D)     /* [code] FUN_6004DC2C          */
#define TR8_FN_INSTREC_PRESS    ((tr8_screen_btn_fn)0x6004D94D)  /* [code] FUN_6004D94C          */
#define TR8_FN_INSTREC_RELEASE  ((tr8_screen_btn_fn)0x6004D8A1)  /* [code] FUN_6004D8A0          */
/* The Setup index of the mute (0 / 1) of instrument i, i = the pad index 0..10. */
typedef int (*tr8_mute_idx_fn)(void *db, int i);
#define TR8_FN_MUTE_IDX ((tr8_mute_idx_fn)0x6001B239)            /* [code] FUN_6001B238          */
#define TR8_HMI_REPAINT_MUTE 0x1C     /* [code] what the stock sets after a mute change */
#define TR8_SETUP_MUTE_MODE 0x0D      /* [unit] Setup index 0xD = global id 0x37: MUTE mode on  */
/* Pad colours of these modes (FUN_60016386 cases 2 and 3): in MUTE mode 0x14 = an instrument that
 * plays (mauve) and 0x15 = a muted one (white) [unit: the owner, 2026-12-21]. */
#define TR8_COL_MUTE_ON  0x14
#define TR8_COL_MUTE_OFF 0x15
/* Row button LEDs: FUN_60015EFA (repaint bit 0x10, called at 0x60016C70) sets LEDs 0x0B..0x19 off
 * (FUN_60017722(id, 0, 9)), then in MUTE mode lights LED 0x0F + i for each instrument i that is
 * not muted (i = the pad index, FUN_6001B238) [code]. */
typedef void (*tr8_row_leds_fn)(void);
#define TR8_FN_ROW_LEDS ((tr8_row_leds_fn)0x60015EFB)                /* [code] FUN_60015EFA          */
#define TR8_LED_INST(i) (0x0F + (i))                             /* [code] instrument button LED */
#define TR8_HMI_REPAINT_ROW 0x10                                 /* [code] FUN_60015EFA          */

/* Mute gain: FUN_6000DF2A(ctx, mask) sends gain 0.0 (bit i set: muted) or 1.0 to the sound
 * engine for each of the 11 instruments, bit i = panel order (BD SD LT MT HT RS HC CH OH CC RC,
 * as the step pads in INST PLAY). The mask is the halfword +0x38 of 0x6012FB60, which the mute
 * change handlers write. Reached only by the two tail calls b.w at 0x6004C658 and 0x6004C684,
 * from FUN_60009746 (sequencer task, about 500 times a second, also when stopped). */
typedef void (*tr8_mute_gain_fn)(void *ctx, unsigned mask);
#define TR8_FN_MUTE_GAIN ((tr8_mute_gain_fn)0x6000DF2B)          /* [code] FUN_6000DF2A          */

/* A free call in the screen tick FUN_60019F2A: bl FUN_60008C98() at 0x60019F64, result used. */
typedef int (*tr8_void_int_fn)(void);
#define TR8_FN_TICK_POLL ((tr8_void_int_fn)0x60008C99)           /* [code] FUN_60008C98          */

/* ---------------------------------------------------------------- USB MIDI send */

/* The send side of USB MIDI: a ring of 32 packets that the USB interrupt empties. The two send
 * functions (FUN_600087C6 one packet, FUN_600087E0 several) first ask FUN_600087A4, at 0x600087CA and
 * 0x600087E6; 0 = do not send. FINDINGS section 10, "USB-MIDI send". */
typedef struct {
    uint8_t  open;           /* 0 after a timeout; the USB interrupt sets it */
    uint8_t  pad0[3];
    uint32_t wr, rd;         /* addresses in the ring; equal = empty */
    uint8_t  waiting;        /* 1 while a task waits because the ring is full */
} tr8_usbmidi_ring;
#define TR8_USBMIDI_RING ((volatile tr8_usbmidi_ring *)0x60129A34)   /* [code] */
#define TR8_USBMIDI_RING_START 0x20004514u                           /* [code] */
#define TR8_USBMIDI_RING_BYTES 0x80u                                 /* [code] */
#define TR8_FN_USB_READY ((tr8_void_int_fn)0x600087A5)           /* [code] FUN_600087A4          */
/* uITRON get_tim through its wrapper in the image: word 1 = the time in ms. */
typedef int (*tr8_get_tim_fn)(uint32_t *systim);
#define TR8_FN_GET_TIM ((tr8_get_tim_fn)0x6004BA2B)              /* [code]                       */

/* ---------------------------------------------------------------- control ids */

enum {
    TR8_CTRL_VOLM = 0,  TR8_CTRL_ACLV = 1,  TR8_CTRL_GRGT = 2,  TR8_CTRL_GRLV = 3,
    TR8_CTRL_GRTM = 4,  TR8_CTRL_SETM = 5,  TR8_CTRL_SEFB = 6,  TR8_CTRL_SELV = 7,
    TR8_CTRL_BDTU = 8,  TR8_CTRL_BDAT = 9,  TR8_CTRL_BDCO = 10, TR8_CTRL_BDDC = 11,
    TR8_CTRL_BDLV = 12, TR8_CTRL_SDTU = 13, TR8_CTRL_SDSN = 14, TR8_CTRL_SDCO = 15,
    TR8_CTRL_SDDC = 16, TR8_CTRL_SDLV = 17, TR8_CTRL_LTTU = 18, TR8_CTRL_LTDC = 19,
    TR8_CTRL_LTLV = 20, TR8_CTRL_MTTU = 21, TR8_CTRL_MTDC = 22, TR8_CTRL_MTLV = 23,
    TR8_CTRL_HTTU = 24, TR8_CTRL_HTDC = 25, TR8_CTRL_HTLV = 26, TR8_CTRL_RSTU = 27,
    TR8_CTRL_RSDC = 28, TR8_CTRL_RSLV = 29, TR8_CTRL_HCTU = 30, TR8_CTRL_HCDC = 31,
    TR8_CTRL_HCLV = 32, TR8_CTRL_CHTU = 33, TR8_CTRL_CHDC = 34, TR8_CTRL_CHLV = 35,
    TR8_CTRL_OHTU = 36, TR8_CTRL_OHDC = 37, TR8_CTRL_OHLV = 38, TR8_CTRL_CCTU = 39,
    TR8_CTRL_CCDC = 40, TR8_CTRL_CCLV = 41, TR8_CTRL_RCTU = 42, TR8_CTRL_RCDC = 43,
    TR8_CTRL_RCLV = 44, TR8_CTRL_SHFL = 45, TR8_CTRL_FINE = 46, TR8_CTRL_EXLV = 47,
    TR8_CTRL_EXSC = 48,
};

#endif
