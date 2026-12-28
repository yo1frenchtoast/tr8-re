@ Main processor (appA): the FM shaker on HC pad 8, with the pads of BD and SD. docs/FMHC.md, "How it works".
@ The same two functions and the same call sites as patches/fmbd/tonepad.py, with one limit for each instrument (table `last`).
@ Defines: BD_LAST, SD_LAST = index of their last FM tone, 0 = none in this build. HC_BYTES, HC_FILE = the DSP program.
.syntax unified
.thumb
.text
@ In the place of the four calls of FUN_6001AB08(object, instrument), the last tone that the panel can select: r4 = the tone that is asked for.
.global tone_last
.thumb_func
tone_last:
    cmp     r4, #7                  @ tones 1 to 7: the stock limit
    blo     1f
    cmp     r1, #10
    bhi     1f
    adr     r2, last
    ldrb    r2, [r2, r1]
    cmp     r4, r2
    bhi     1f
    mov     r0, r4                  @ ours: the last tone is this one
    bx      lr
1:  b.w     stock_last
@ In the place of the call of FUN_6000FA2C(object, id, value) that puts a tone above the limit back to tone 1 after a kit load.
@ The tone read is at sp+0xE8 of the caller.
.global tone_keep
.thumb_func
tone_keep:
    ldr.w   r12, [sp, #0xE8]
    cmp.w   r12, #7
    blo     2f
    sub.w   r3, r1, #0x8C           @ parameter id of the tone -> instrument
    cmp     r3, #10
    bhi     2f
    push    {r4}
    adr     r4, last
    ldrb    r3, [r4, r3]
    pop     {r4}
    cmp     r12, r3
    bhi     2f
    bx      lr                      @ ours: keep it
2:  b.w     stock_set
    .balign 4
@ BD SD LT MT HT RS HC CH OH CC RC: index of the last tone that opens, from 7 up
last:
    .byte   BD_LAST, SD_LAST, 0, 0, 0, 0, 7, 0, 0, 0, 0, 0
@ The program record: DSP address, length in bytes, code
.global hc_record
hc_record:
    .word   0x3D00, HC_BYTES, hc_code
    .balign 4
hc_code:
    .incbin HC_FILE
