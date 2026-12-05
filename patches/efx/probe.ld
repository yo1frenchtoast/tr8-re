/* Hardware probe (probe.c): the developer-dump cave, like the motion and chain probes
   (docs/MOTION.md). The gap 0x60011464..0x60011488 holds live firmware data and is never
   written. No patch RAM, so the pool start stays stock. */
MEMORY {
  CAVE  (rwx) : ORIGIN = 0x60011150, LENGTH = 0x60011464 - 0x60011150
  CAVE2 (rwx) : ORIGIN = 0x60011488, LENGTH = 0x60011BB6 - 0x60011488
}
SECTIONS {
  .text : { *(.text*) *(.rodata*) } > CAVE
  .data : { *(.data*) } > CAVE2
  .bss : { *(.bss*) *(COMMON) } > CAVE2
  /DISCARD/ : { *(.ARM.*) *(.comment) }
}
