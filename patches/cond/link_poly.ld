/* As link.ld, with the per-instrument length in the developer-dump cave (patches/poly/link.ld). */
MEMORY {
  POLY   (rwx) : ORIGIN = 0x60011150, LENGTH = 0x60011464 - 0x60011150
  POLY_B (rwx) : ORIGIN = 0x60011488, LENGTH = 0x60011BB6 - 0x60011488
  CHAIN  (rwx) : ORIGIN = 0x60281200, LENGTH = 0x2000
  COND   (rwx) : ORIGIN = 0x60283200, LENGTH = 0x6028F800 - 0x60283200
}
SECTIONS {
  .poly_text_b : { poly.o(.text.poly_lsled) poly.o(.text.rec_inst) poly.o(.text.poly_cursor) } > POLY_B
  .poly_text   : { poly.o(.text* .rodata*) } > POLY
  .poly_data   : { poly.o(.data*) } > POLY_B
  .poly_bss    : { poly.o(.bss* COMMON) } > POLY_B
  .text        : { chain.o(.text* .rodata*) } > CHAIN
  .data        : { chain.o(.data*) } > CHAIN
  .bss         : { chain.o(.bss* COMMON) } > CHAIN
  .cond_text   : { *(.text*) *(.rodata*) } > COND
  .cond_data   : { *(.data*) } > COND
  .cond_bss    : { *(.bss*) *(COMMON) } > COND
  .ram_cond (NOLOAD) : ALIGN(4) { *(.ram_cond) } > COND
  /DISCARD/    : { *(.ARM.*) *(.comment) }
}
