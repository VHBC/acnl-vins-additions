/* The PC build's blob (tools/build_blob.py, the C code emptied out: the recomp runs it natively): the code and its
   read-only data where blob/blob.ld has them, the variables 1 MB up.

   Why (2026-11-14, the user's report: every debug menu was empty; found by experiment): with the variables right
   after the emptied code (sharing its last page, from 0xafa7xx) the mod's menu box showed no text at all, though its
   text boxes held their strings and fonts; with all the C code there again, or with the same emptied blob but its
   variables 1 MB up, everything worked. The complete build never had a variable within 0x26800 of the start. The
   mechanism is not known yet; this layout is the one that was tested. The file part therefore runs to past 1 MB
   (zeros between). */
MEMORY { B (rwx) : ORIGIN = 0xAF9000, LENGTH = 0x180000 }
ENTRY(blob_init)
SECTIONS {
  .header : { KEEP(*(.header)) } > B
  .text   : { *(.text .text.*) } > B
  .rodata : { *(.rodata .rodata.*) } > B
  .data 0xBF9000 : { *(.data .data.*) }
  __blob_file_end = .;
  .bss __blob_file_end (NOLOAD) : { __bss_start = .; *(.bss .bss.* COMMON) ; __bss_end = .; }
  /DISCARD/ : { *(.ARM.exidx*) *(.ARM.attributes) *(.comment) }
}
