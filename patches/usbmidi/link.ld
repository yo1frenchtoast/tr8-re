/* USB MIDI timing (usbmidi.c): 256 bytes of the add-on region (0x6029FE88-0x6029FF88, FINDINGS
   section 12), in the image; solo is above it. The patcher grows the image and moves the RTOS pool start
   to 0x602A0988. The state is .bss in the image: the boot loads it as zeros. */
MEMORY {
  USBMIDI (rwx) : ORIGIN = 0x6029FE88, LENGTH = 0x100
}
SECTIONS {
  .um_text : { *(.text*) *(.rodata*) } > USBMIDI
  .um_data : ALIGN(4) { *(.data*) *(.bss*) *(COMMON) } > USBMIDI
  /DISCARD/ : { *(.ARM.*) *(.comment) }
}
