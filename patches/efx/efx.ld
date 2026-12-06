/* Hidden delay types (efx.c): the developer-dump cave, like the probe. No data, no patch RAM,
   so the pool start stays stock. */
MEMORY {
  CAVE  (rwx) : ORIGIN = 0x60011150, LENGTH = 0x60011464 - 0x60011150
}
SECTIONS {
  .text : { *(.text*) *(.rodata*) } > CAVE
  /DISCARD/ : { *(.ARM.*) *(.comment) }
}
