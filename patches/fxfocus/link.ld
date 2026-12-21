/* FX focus (fxfocus.c): 1 KB of the add-on region, 0x602A0388-0x602A0788 (FINDINGS section 12),
   in the image, after solo; the 512 bytes above it are free. The patcher grows the image and
   moves the RTOS pool start to 0x602A0988. The state is .bss in the image: the boot loads it as
   zeros. */
MEMORY {
  FXFOCUS (rwx) : ORIGIN = 0x602A0388, LENGTH = 0x400
}
SECTIONS {
  .fxfocus_text : { *(.text*) *(.rodata*) } > FXFOCUS
  .fxfocus_data : ALIGN(4) { *(.data*) *(.bss*) *(COMMON) } > FXFOCUS
  /DISCARD/ : { *(.ARM.*) *(.comment) }
}
