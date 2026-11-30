/* As link.ld, with motion + per-instrument length laid out as in patches/combo/link.ld: code in
   the developer-dump cave, their zeroed data in patch RAM below the chain's region. */
MEMORY {
  CAVE_A (rwx) : ORIGIN = 0x60011150, LENGTH = 0x60011464 - 0x60011150
  CAVE_B (rwx) : ORIGIN = 0x60011488, LENGTH = 0x60011BB6 - 0x60011488
  RAM    (rw)  : ORIGIN = 0x60280A00, LENGTH = 0x60281200 - 0x60280A00
  CHAIN  (rwx) : ORIGIN = 0x60281200, LENGTH = 0x2000
  COND   (rwx) : ORIGIN = 0x60283200, LENGTH = 0x60290000 - 0x60283200
}
SECTIONS {
  .motion_text : { motion.o(.text* .rodata*) } > CAVE_A
  .motion_data : { motion.o(.data*) } > CAVE_A
  .text_b      : { poly.o(.text* .rodata*) ram.o(.text* .rodata*) } > CAVE_B
  .data_b      : { poly.o(.data*) ram.o(.data*) } > CAVE_B
  .ram (NOLOAD) : ALIGN(4) {
    __ram_start = .;
    motion.o(.cave_b .bss* COMMON) poly.o(.cave_b .bss* COMMON) ram.o(.bss* COMMON)
    . = ALIGN(4);
    __ram_end = .;
  } > RAM
  .text        : { chain.o(.text* .rodata*) } > CHAIN
  .data        : { chain.o(.data*) } > CHAIN
  .bss         : { chain.o(.bss* COMMON) } > CHAIN
  .cond_text   : { *(.text*) *(.rodata*) } > COND
  .cond_data   : { *(.data*) } > COND
  .cond_bss    : { *(.bss*) *(COMMON) } > COND
  .ram_cond (NOLOAD) : ALIGN(4) { *(.ram_cond) } > COND
  /DISCARD/    : { *(.ARM.*) *(.comment) }
}
