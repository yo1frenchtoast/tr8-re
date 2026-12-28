@ Second processor (appB): one more tone for RS (WITH_RS: tone 6), CH and OH (WITH_HH: tone 6), CC and RC (WITH_CY: tones 7 and 9), four for LT, MT and HT (WITH_TM: tones
@ 10 to 13). docs/FMHH.md, docs/FMCY.md and docs/FMTOM.md, "How it works".
@ The method (a selector at the limit check of the tone change, called by the kit load too) is andrdobr666's, from tr8-samples (MIT).
.syntax unified
.thumb
.text
@ In: r4 = tone index. new = the index of our tone: our record goes into the place of the tone whose knob functions it uses, r4 = that tone. Else: the stock
@ record goes back, and a tone out of range is tone 1, as in stock. Keeps all other registers.
.macro SELECT name, entry, new, like, stock, record
.global \name
.thumb_func
\name:
    push    {r0, r1}
    ldr     r0, =\entry
    cmp     r4, #\new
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
#ifdef WITH_TM
@ The same for four tones, new to new + 3, whose records follow each other (12 bytes each) from `first`.
.macro SELECT4 name, entry, new, like, stock, first
.global \name
.thumb_func
\name:
    push    {r0, r1}
    ldr     r0, =\entry
    ldr     r1, =\stock
    cmp     r4, #\new
    blo     3f
    subs    r4, #\new
    cmp     r4, #3
    bhi     2f
    ldr     r1, =\first
    add.w   r4, r4, r4, lsl #1
    add.w   r1, r1, r4, lsl #2
    movs    r4, #\like
    b       3f
2:  movs    r4, #0
3:  str     r1, [r0]
    pop     {r0, r1}
    bx      lr
.endm
    SELECT4 lt_select, 0x60039D80, 9, 8, 0x60037C40, lt_a
    SELECT4 mt_select, 0x60039DC8, 9, 8, 0x60038190, mt_a
    SELECT4 ht_select, 0x60039E10, 9, 8, 0x600386E0, ht_a
#endif
#ifdef WITH_HH
    SELECT  ch_select, 0x60039E70, 5, 4, 0x60038C24, ch_record
    SELECT  oh_select, 0x60039E98, 5, 4, 0x600393C4, oh_record
#endif
#ifdef WITH_RS
    SELECT  rs_select, 0x60039E40, 5, 2, 0x6002BDE8, rs_record
#endif
#ifdef WITH_CY
    SELECT  cc_select, 0x60039EC4, 6, 5, 0x60039CE8, cc_record
    SELECT  rc_select, 0x60039EE0, 8, 0, 0x6002C278, rc_record
#endif
@ In the kit load, in the place of `ldr r0, [pc, #0x298]; subs r0, #0x40`: the tones are at sp+0x0C (LT), +0x10 (MT), +0x14 (HT), +0x18 (RS), +0x1C (CH), +0x20 (OH), +0x24 (CC), +0x28 (RC).
@ Keeps r2 and r3.
.global pad6_kit
.thumb_func
pad6_kit:
    push    {r4, lr}
#ifdef WITH_TM
    ldr     r4, [sp, #0x14]
    bl      lt_select
    str     r4, [sp, #0x14]
    ldr     r4, [sp, #0x18]
    bl      mt_select
    str     r4, [sp, #0x18]
    ldr     r4, [sp, #0x1C]
    bl      ht_select
    str     r4, [sp, #0x1C]
#endif
#ifdef WITH_RS
    ldr     r4, [sp, #0x20]
    bl      rs_select
    str     r4, [sp, #0x20]
#endif
#ifdef WITH_HH
    ldr     r4, [sp, #0x24]
    bl      ch_select
    str     r4, [sp, #0x24]
    ldr     r4, [sp, #0x28]
    bl      oh_select
    str     r4, [sp, #0x28]
#endif
#ifdef WITH_CY
    ldr     r4, [sp, #0x2C]
    bl      cc_select
    str     r4, [sp, #0x2C]
    ldr     r4, [sp, #0x30]
    bl      rc_select
    str     r4, [sp, #0x30]
#endif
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
#ifdef WITH_HH
    RECORD  ch_record, 0x3D00, CH_BYTES, CH_FILE
    RECORD  oh_record, 0x5900, OH_BYTES, OH_FILE
#endif
#ifdef WITH_RS
    RECORD  rs_record, 0x2100, RS_BYTES, RS_FILE
#endif
#ifdef WITH_CY
    RECORD  cc_record, 0x3D00, CC_BYTES, CC_FILE
    RECORD  rc_record, 0x5900, RC_BYTES, RC_FILE
#endif
#ifdef WITH_TM
    RECORD  lt_a, 0x0500, LTA_BYTES, LTA_FILE
    RECORD  lt_b, 0x0500, LTB_BYTES, LTB_FILE
    RECORD  lt_c, 0x0500, LTC_BYTES, LTC_FILE
    RECORD  lt_d, 0x0500, LTD_BYTES, LTD_FILE
    RECORD  mt_a, 0x2100, MTA_BYTES, MTA_FILE
    RECORD  mt_b, 0x2100, MTB_BYTES, MTB_FILE
    RECORD  mt_c, 0x2100, MTC_BYTES, MTC_FILE
    RECORD  mt_d, 0x2100, MTD_BYTES, MTD_FILE
    RECORD  ht_a, 0x0500, HTA_BYTES, HTA_FILE
    RECORD  ht_b, 0x0500, HTB_BYTES, HTB_FILE
    RECORD  ht_c, 0x0500, HTC_BYTES, HTC_FILE
    RECORD  ht_d, 0x0500, HTD_BYTES, HTD_FILE
#endif
