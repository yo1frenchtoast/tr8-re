@ Second processor (appB): tone 6 of CH and OH, and of RS with WITH_RS defined (docs/FMHH.md, "How it works").
@ The method (a selector at the limit check of the tone change, called by the kit load too) is andrdobr666's, from tr8-samples (MIT).
.syntax unified
.thumb
.text
@ In: r4 = tone index. Tone 6: our record goes into the place of the tone whose knob functions it uses, r4 = that tone. Else: the stock
@ record goes back, and a tone out of range is tone 1, as in stock. Keeps all other registers.
.macro SELECT name, entry, like, stock, record
.global \name
.thumb_func
\name:
    push    {r0, r1}
    ldr     r0, =\entry
    cmp     r4, #5
    bne     1f
    ldr     r1, =\record
    movs    r4, #\like
    b       2f
1:  ldr     r1, =\stock
    blo     2f
    movs    r4, #0
2:  str     r1, [r0]
    pop     {r0, r1}
    bx      lr
.endm
    SELECT  ch_select, 0x60039E70, 4, 0x60038C24, ch_record
    SELECT  oh_select, 0x60039E98, 4, 0x600393C4, oh_record
#ifdef WITH_RS
    SELECT  rs_select, 0x60039E40, 2, 0x6002BDE8, rs_record
#endif
@ In the kit load, in the place of `ldr r0, [pc, #0x298]; subs r0, #0x40`: the tones are at sp+0x18 (RS), +0x1C (CH), +0x20 (OH).
.global pad6_kit
.thumb_func
pad6_kit:
    push    {r4, lr}
#ifdef WITH_RS
    ldr     r4, [sp, #0x20]
    bl      rs_select
    str     r4, [sp, #0x20]
#endif
    ldr     r4, [sp, #0x24]
    bl      ch_select
    str     r4, [sp, #0x24]
    ldr     r4, [sp, #0x28]
    bl      oh_select
    str     r4, [sp, #0x28]
    ldr     r0, =0x601081E0
    pop     {r4, pc}
    .ltorg
    .balign 4
@ DSP address, length in bytes, program
.macro RECORD name, dsp, bytes, file
\name:
    .word   \dsp, \bytes, 9f
    .pushsection .programs, "a"
    .balign 4
9:  .incbin "\file"
    .popsection
.endm
    RECORD  ch_record, 0x3D00, CH_BYTES, CH_FILE
    RECORD  oh_record, 0x5900, OH_BYTES, OH_FILE
#ifdef WITH_RS
    RECORD  rs_record, 0x2100, RS_BYTES, RS_FILE
#endif
