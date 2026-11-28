/* Conditional trigs live in the application image above the firmware bss, like the bar chain
   (patches/chain/link.ld), and start where the chain's region ends (0x60283200) so that the two
   can be combined later. The patcher grows the image to cover the region and moves the RTOS pool
   start from 0x60280988 to 0x60290988 (literal 0x600104A8). */
MEMORY {
  IMAGE (rwx) : ORIGIN = 0x60283200, LENGTH = 0x3000
}
SECTIONS {
  .text : { *(.text*) *(.rodata*) } > IMAGE
  .data : { *(.data*) } > IMAGE
  .bss  : { *(.bss*) *(COMMON) } > IMAGE
  /DISCARD/ : { *(.ARM.*) *(.comment) }
}
