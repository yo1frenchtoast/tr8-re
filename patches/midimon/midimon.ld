/* MIDI monitor (midimon.c, docs/MIDIMON.md): its own 8 KB in the image, above the 64 KB that the
   other patches share (0x60280988-0x60290988) and the 64 KB add-on region (0x60290988-0x602A0988,
   FINDINGS section 12). The patcher grows the image to cover it and moves the RTOS pool start to
   0x602A2988, so the monitor combines with every build. Its data and bss (the trace and the reply
   buffer) are part of the image: the boot loads them with the image, so every boot starts from
   the values linked here. */
MEMORY {
  MIDIMON (rwx) : ORIGIN = 0x602A0988, LENGTH = 0x2000
}
SECTIONS {
  .midimon_text : { *(.text*) *(.rodata*) } > MIDIMON
  .midimon_data : ALIGN(4) { *(.data*) *(.bss*) *(COMMON) } > MIDIMON
  /DISCARD/ : { *(.ARM.*) *(.comment) }
}
