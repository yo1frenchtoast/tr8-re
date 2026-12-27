@ Main processor (appA): open the pads of the FM drums of the second processor when the cymbals are among them. docs/FMCY.md, "How it works".
@ The same sites as patches/fmhh/panel.s, with one tone for each instrument (table `last`) in the place of pad 6 for all.
@ Defines: WITH_RS_TONE, WITH_HH_TONE = 5 when the build has the clave and the hi-hats, else 255 (a tone number is at most 15).
.syntax unified
.thumb
.text
@ In FUN_6001AB08 (last tone that the panel can select), in the place of `ldr.w r0, [r0, r4, lsl #2]`:
@ r0 = limit table, r4 = instrument; the callers hold the tone that is asked for in r4, saved at sp+0x58.
.global fm_last
.thumb_func
fm_last:
    ldr.w   r0, [r0, r4, lsl #2]
    push    {r2}
    ldr     r1, [sp, #0x5C]
    adr     r2, last
    ldrb    r2, [r2, r4]
    cmp     r1, r2                  @ our tone ?
    it      eq
    moveq   r0, r1                  @ then the last tone is this one
    pop     {r2}
    bx      lr
@ In FUN_60051098 (after each kit load: tones above the limit go back to tone 1), in the place of the call that reads
@ a tone to sp+0xE8: r5 = instrument, r6 = its limit.
.global fm_read
.thumb_func
fm_read:
    push    {r4, lr}
    bl      stock_read
    ldr     r1, [sp, #0xF0]
    adr     r4, last
    ldrb    r4, [r4, r5]
    cmp     r1, r4
    it      eq
    moveq   r6, r1
    pop     {r4, pc}
    .balign 4
@ BD SD LT MT HT RS HC CH OH CC RC, and 11, which the stock check lets through: index of the tone that opens, 255 = none
last:
    .byte   255, 255, 255, 255, 255, WITH_RS_TONE, 255, WITH_HH_TONE, WITH_HH_TONE, 6, 8, 255
