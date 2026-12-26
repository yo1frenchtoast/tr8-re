/* CPU probe (cpuprobe.c, docs/CPUPROBE.md): the developer-dump cave, like the effects probe. The gap
   0x60011464..0x60011488 holds live firmware data and is never written. */
MEMORY {
  CAVE  (rwx) : ORIGIN = 0x60011150, LENGTH = 0x60011464 - 0x60011150
  CAVE2 (rwx) : ORIGIN = 0x60011488, LENGTH = 0x60011BB6 - 0x60011488
}
SECTIONS {
  .text : { *(.text*) *(.rodata*) } > CAVE2
  .data : ALIGN(4) { *(.data*) } > CAVE
  .bss : ALIGN(4) { *(.bss*) *(COMMON) } > CAVE
  /DISCARD/ : { *(.ARM.*) *(.comment) }
}
