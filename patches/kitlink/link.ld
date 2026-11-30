/* Kit linked to the pattern: code and state in the application image at the top of the 64 KB
   that the RTOS pool move frees (0x60290988 - 0x988), above the conditional trigs (which end
   below 0x60290000), so it combines with every other build. The patcher grows the image. */
MEMORY {
  KITLINK (rwx) : ORIGIN = 0x60290000, LENGTH = 0x60290988 - 0x60290000
}
SECTIONS {
  .kitlink_text : { *(.text*) *(.rodata*) } > KITLINK
  .kitlink_data : { *(.data*) } > KITLINK
  .kitlink_bss  : { *(.bss*) *(COMMON) } > KITLINK
  /DISCARD/     : { *(.ARM.*) *(.comment) }
}
