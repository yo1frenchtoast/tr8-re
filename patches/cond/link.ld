/* Conditional trigs, alone or with the bar chain, linked as one image (build.sh).
   CHAIN: the bar chain's region (patches/chain/link.ld); empty without chain.o.
   COND:  above it, up to 0x6028F800 (the pattern memory has the rest, up to the moved pool
          start 0x60290988). Code and small state are in the
   application image (the patcher grows it); the condition table (.ram_cond, 45 KB) is patch RAM
   outside the image, filled from flash at the first screen tick. */
MEMORY {
  CHAIN (rwx) : ORIGIN = 0x60281200, LENGTH = 0x2000
  COND  (rwx) : ORIGIN = 0x60283200, LENGTH = 0x6028F800 - 0x60283200
}
SECTIONS {
  .text      : { chain.o(.text* .rodata*) } > CHAIN
  .data      : { chain.o(.data*) } > CHAIN
  .bss       : { chain.o(.bss* COMMON) } > CHAIN
  .cond_text : { *(.text*) *(.rodata*) } > COND
  .cond_data : { *(.data*) } > COND
  .cond_bss  : { *(.bss*) *(COMMON) } > COND
  .ram_cond (NOLOAD) : ALIGN(4) { *(.ram_cond) } > COND
  /DISCARD/  : { *(.ARM.*) *(.comment) }
}
