/* Vins Additions code blob: loaded at boot from romfs:/Vins/debug.bin into the BSS extension at 0xAF9000. */
MEMORY { B (rwx) : ORIGIN = 0xAF9000, LENGTH = 0x180000 }
ENTRY(blob_init)
SECTIONS {
  .header : { KEEP(*(.header)) } > B
  .text   : { *(.text .text.*) } > B
  .rodata : { *(.rodata .rodata.*) } > B
  .data   : { *(.data .data.*) } > B
  __blob_file_end = .;
  .bss (NOLOAD) : { __bss_start = .; *(.bss .bss.* COMMON) ; __bss_end = .; } > B
  /DISCARD/ : { *(.ARM.exidx*) *(.ARM.attributes) *(.comment) }
}
