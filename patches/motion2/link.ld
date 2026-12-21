/* Motion v2 (motion2.c, store.c): 36 KB of the add-on region after efx and fxcc
   (0x60290A88-0x60299A88, FINDINGS section 12), in the image. Free space for new add-ons follows. The patcher grows the image and moves the RTOS pool start
   to 0x602A0988. The motion tables are .bss in the image: the boot loads them as zeros, then the
   first tick reads the flash. */
MEMORY {
  MOTION2 (rwx) : ORIGIN = 0x60290A88, LENGTH = 0x9000
}
SECTIONS {
  .motion2_text : { *(.text*) *(.rodata*) } > MOTION2
  .motion2_data : ALIGN(4) { *(.data*) *(.bss*) *(COMMON) } > MOTION2
  /DISCARD/ : { *(.ARM.*) *(.comment) }
}
