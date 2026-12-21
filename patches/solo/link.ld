/* Solo (solo.c): 1 KB of the add-on region (0x6029FF88-0x602A0388, FINDINGS section 12), in
   the image; the 1.5 KB above it is left for fxfocus (beta/fxfocus). The patcher grows the image and moves the RTOS pool start to
   0x602A0988. The solo state is .bss in the image: the boot loads it as zeros. */
MEMORY {
  SOLO (rwx) : ORIGIN = 0x6029FF88, LENGTH = 0x400
}
SECTIONS {
  .solo_text : { *(.text*) *(.rodata*) } > SOLO
  .solo_data : ALIGN(4) { *(.data*) *(.bss*) *(COMMON) } > SOLO
  /DISCARD/ : { *(.ARM.*) *(.comment) }
}
