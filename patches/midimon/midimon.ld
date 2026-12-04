/* MIDI monitor (midimon.c, docs/MIDIMON.md): its own 4 KB in the image, above the 64 KB that the
   other patches share (0x60280988-0x60290988, FINDINGS section 12). The patcher grows the image
   to cover it and moves the RTOS pool start to 0x60291988, so the monitor combines with every
   build. Code and constants only: no data or bss, so nothing needs zeroing at boot. */
MEMORY {
  MIDIMON (rx) : ORIGIN = 0x60290988, LENGTH = 0x1000
}
SECTIONS {
  .midimon_text : { *(.text*) *(.rodata*) } > MIDIMON
  /DISCARD/ : { *(.ARM.*) *(.comment) }
  .data : { *(.data*) *(.bss*) *(COMMON) } > MIDIMON
  ASSERT(SIZEOF(.data) == 0, "midimon must have no data or bss: nothing zeroes it")
}
