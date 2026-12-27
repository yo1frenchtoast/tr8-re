@ Second processor (appB): RS tone 6 (docs/FMRS.md, "How it works"). Linked at FMRS_B_IMAGE.
@ The method (a selector at the limit check of the tone change, called by the kit load too) is andrdobr666's, from tr8-samples (MIT).
.syntax unified
.thumb
.text
.equ TABLE, 0x60039E38              @ the program records of RS tones 1 to 5, in RAM
.equ LIKE, 2                        @ tone 3: its knob functions, its place in the table
@ In: r4 = tone index. Tone 6: our record goes into the place of tone 3, r4 = tone 3. Else: the stock record goes back,
@ and a tone out of range is tone 1, as in stock. Keeps all other registers.
.global rs_select
.thumb_func
rs_select:
    push    {r0, r1}
    ldr     r0, =TABLE + 4 * LIKE
    cmp     r4, #5
    bne     1f
    ldr     r1, =rs_record
    movs    r4, #LIKE
    b       2f
1:  ldr     r1, =0x6002BDE8         @ stock record of tone 3
    blo     2f
    movs    r4, #0
2:  str     r1, [r0]
    pop     {r0, r1}
    bx      lr
@ In the kit load, in the place of `ldr r0, [pc, #0x298]; subs r0, #0x40`: the tone of RS is at sp+0x18.
.global rs_kit
.thumb_func
rs_kit:
    push    {r4, lr}
    ldr     r4, [sp, #0x20]
    bl      rs_select
    str     r4, [sp, #0x20]
    ldr     r0, =0x601081E0
    pop     {r4, pc}
    .ltorg
    .balign 4
.global rs_record
rs_record:                          @ DSP address, length in bytes, program
    .word   0x2100, PROGRAM_BYTES, rs_program
rs_program:
    .incbin PROGRAM_FILE
