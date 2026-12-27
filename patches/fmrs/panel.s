@ Main processor (appA): open RS pad 6 (docs/FMRS.md, "How it works"). Linked at FMRS_IMAGE.
.syntax unified
.thumb
.text
@ In FUN_6001AB08 (last tone that the panel can select), in the place of `ldr.w r0, [r0, r4, lsl #2]`:
@ r0 = limit table, r4 = instrument; the callers hold the tone that is asked for in r4, saved at sp+0x58.
.global rs_last
.thumb_func
rs_last:
    ldr.w   r0, [r0, r4, lsl #2]
    cmp     r4, #5                  @ RS ?
    bne     1f
    ldr     r1, [sp, #0x58]
    cmp     r1, #5                  @ tone 6 ?
    it      eq
    moveq   r0, #5                  @ then the last tone is this one
1:  bx      lr
@ In FUN_60051098 (after each kit load: tones above the limit go back to tone 1), in the place of the call that reads
@ a tone to sp+0xE8: r5 = instrument, r6 = its limit.
.global rs_read
.thumb_func
rs_read:
    push    {r4, lr}
    bl      stock_read
    cmp     r5, #5
    bne     1f
    ldr     r1, [sp, #0xF0]
    cmp     r1, #5
    it      eq
    moveq   r6, #5
1:  pop     {r4, pc}
