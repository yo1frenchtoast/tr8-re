/* Pattern memory: code and state in the application image at the top of the 64 KB that the
   RTOS pool move frees (up to 0x60290988), above the conditional trigs (whose RAM ends at
   0x6028F74C), so it combines with every other build. The patcher grows the image. */
MEMORY {
  KITLINK (rwx) : ORIGIN = 0x6028F750, LENGTH = 0x60290988 - 0x6028F750
}
SECTIONS {
  .kitlink_text : { *(.text*) *(.rodata*) } > KITLINK
  .kitlink_data : { *(.data*) } > KITLINK
  .kitlink_bss  : { *(.bss*) *(COMMON) } > KITLINK
  /DISCARD/     : { *(.ARM.*) *(.comment) }
}
