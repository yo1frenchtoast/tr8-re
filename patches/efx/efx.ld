/* Hidden delay types (efx.c) and effects by MIDI CC (../fxcc/fxcc.c): the first 256 bytes of the
   add-on region (0x60290988-0x602A0988, FINDINGS section 12), in the image above the 64 KB that
   the other patches share. The patcher grows the image and moves the RTOS pool start to
   0x602A0988, so these combine with every other build. No data, no patch RAM. */
MEMORY {
  EFX (rwx) : ORIGIN = 0x60290988, LENGTH = 0x100
}
SECTIONS {
  .efx_text : { *(.text*) *(.rodata*) } > EFX
  /DISCARD/ : { *(.ARM.*) *(.comment) }
}
