@ Main processor (appA): open pad 6 of the instruments in PADS (bit = instrument: RS 5, CH 7, OH 8). docs/FMHH.md, "How it works".
@ The same sites as patches/fmrs/panel.s, for more than one instrument.
.syntax unified
.thumb
.text
@ In FUN_6001AB08 (last tone that the panel can select), in the place of `ldr.w r0, [r0, r4, lsl #2]`:
@ r0 = limit table, r4 = instrument; the callers hold the tone that is asked for in r4, saved at sp+0x58.
.global pad6_last
.thumb_func
pad6_last:
    ldr.w   r0, [r0, r4, lsl #2]
    ldr     r1, [sp, #0x58]
    cmp     r1, #5                  @ tone 6 ?
    bne     1f
    movw    r1, #PADS
    lsrs    r1, r4
    lsls    r1, r1, #31
    it      mi
    movmi   r0, #5                  @ then the last tone is this one
1:  bx      lr
@ In FUN_60051098 (after each kit load: tones above the limit go back to tone 1), in the place of the call that reads
@ a tone to sp+0xE8: r5 = instrument, r6 = its limit.
.global pad6_read
.thumb_func
pad6_read:
    push    {r4, lr}
    bl      stock_read
    ldr     r1, [sp, #0xF0]
    cmp     r1, #5
    bne     1f
    movw    r1, #PADS
    lsrs    r1, r5
    lsls    r1, r1, #31
    it      mi
    movmi   r6, #5
1:  pop     {r4, pc}
