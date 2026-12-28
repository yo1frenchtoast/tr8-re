@ Main processor (appA): open the pads of the FM drums of the second processor when the toms are among them. docs/FMTOM.md, "How it works".
@ The same sites as patches/fmcy/panel.s, with a set of tones for each instrument (table `open`), because a tom has four.
@ Defines: WITH_RS, WITH_HH, WITH_CY = 1 when the build has the clave, the hi-hats, the cymbals, else 0.
.syntax unified
.thumb
.text
@ In FUN_6001AB08 (last tone that the panel can select), in the place of `ldr.w r0, [r0, r4, lsl #2]`:
@ r0 = limit table, r4 = instrument; the callers hold the tone that is asked for in r4, saved at sp+0x58.
.global tom_last
.thumb_func
tom_last:
    ldr.w   r0, [r0, r4, lsl #2]
    push    {r2, r3}
    ldr     r1, [sp, #0x60]
    adr     r2, open
    ldrh.w  r2, [r2, r4, lsl #1]
    cmp     r1, #15                 @ -1 or more than a tone number: not ours
    bhi     1f
    lsrs    r2, r1
    lsls    r2, r2, #31
    it      mi
    movmi   r0, r1                  @ our tone: then the last tone is this one
1:  pop     {r2, r3}
    bx      lr
@ In FUN_60051098 (after each kit load: tones above the limit go back to tone 1), in the place of the call that reads
@ a tone to sp+0xE8: r5 = instrument, r6 = its limit.
.global tom_read
.thumb_func
tom_read:
    push    {r4, lr}
    bl      stock_read
    ldr     r1, [sp, #0xF0]
    adr     r4, open
    ldrh.w  r4, [r4, r5, lsl #1]
    cmp     r1, #15
    bhi     1f
    lsrs    r4, r1
    lsls    r4, r4, #31
    it      mi
    movmi   r6, r1
1:  pop     {r4, pc}
    .balign 4
@ BD SD LT MT HT RS HC CH OH CC RC, and 11, which the stock check lets through: bit n = tone n + 1 opens
open:
    .short  0, 0, 15 << 9, 15 << 9, 15 << 9, WITH_RS << 5, 0, WITH_HH << 5, WITH_HH << 5, WITH_CY << 6, WITH_CY << 8, 0
