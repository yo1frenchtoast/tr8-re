/* Solo (solo.c): the last 512 bytes of the add-on region (0x602A0788-0x602A0988, FINDINGS
   section 12), in the image. The patcher grows the image and moves the RTOS pool start to
   0x602A0988. The solo state is .bss in the image: the boot loads it as zeros. */
MEMORY {
  SOLO (rwx) : ORIGIN = 0x602A0788, LENGTH = 0x200
}
SECTIONS {
  .solo_text : { *(.text*) *(.rodata*) } > SOLO
  .solo_data : ALIGN(4) { *(.data*) *(.bss*) *(COMMON) } > SOLO
  /DISCARD/ : { *(.ARM.*) *(.comment) }
}
