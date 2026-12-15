# Memory: heaps, modes, budgets (2026-10-28)

- Startup heaps are created next to their names at 0x100000.. (Thumb; each name follows its literal pool):
  DLLHeap, NetHeap, UgcHeap, FontHeap, SaveHeap, WorkHeap, FaderHeap, FieldHeap, PhotoHeap, SoundHeap, StageHeap
  (size literal 0x100318 = 0xeb8000), ScriptHeap, NetGameHeap, WeatherHeap, RealEstateHeap, ModelEffect*,
  SeadParticleHeap, HumanAnimBankHeap, ParticleHandleHeap. Others: graphicHeap (FUN_0011d670, 0x6af000 at 0x11d798),
  SystemHeap ("SystemHeap" 0x1b6ca0; 0xb893b0 live), 2D_UI_Heap (FUN_00569dd4, size from 0x616ec4).
- sead ExpHeap (vtable 0x905adc): +4 parent, +0x14 name, +0x1c start, +0x20 size, +0x28 children list {head, tail,
  count, node offset 0x38}, +0x78 free list {head, tail, count}, +0x88 used list; a block's header is 0x10 before its
  list node, size at node+0xc. (No "FR"/"UD" magic in this build.)
- Patch G (memory): device (linear) heap 0x31b8000 + DEV_EXTRA (literals 0x11cc50 / 0x11ca98), regular heap = avail -
  (0x3000000 + DEV_EXTRA) - 0x1b8000 (0x11cbd4 / 0x11cbfc), StageHeap + STAGE_EXTRA. 2026-10-28: DEV_EXTRA 32 MB,
  STAGE_EXTRA 24 MB; exheader ACI flag2 (0x20d, and the access descriptor copy 0x60d): New 3DS memory mode 1 (124 MB)
  -> 2 (178 MB). Whether Azahar honours mode 2: check live (regular heap size / svcGetSystemInfo).
- Furniture model banks: BsFtrMgr setup (0x6907fc ldr = literal 0x690a78, 96000) -> FUN_0031758c(bank + 4, size,
  StageHeap, ...) per bank (0x889308[room] banks; town 38). Patch D2: 0x40000.
- 2D_UI_Heap 0x3b0000 -> 0x4b0000 (letters: custom_ui.md).
- Verified live 2026-10-28 (town): kernel config APPMEMTYPE 7, APPMEMALLOC 0xb200000 = 178 MB (Azahar honours mode 2).
  sead tree: RootHeap (device, 0x30000000) 81.72 MB -> StageHeap 38.72 MB (12.5 free with 38 banks of 0x40000),
  SystemHeap 16.54 MB (8.96 free; it takes what the TaskMgr is left), 2D_UI_Heap 4.69 (1.37 free), graphicHeap 6.68
  (1.04 free), SoundHeap 5.5, HumanAnimBankHeap 2.22, SeadParticleHeap 2.25, ScriptHeap 1.64, PhotoHeap 1.5. The RPC
  read of unmapped memory does not fail (probing by reads is useless); use 0x1FF80040.
- Furniture geometry limit (2026-10-28): each bank also gets VRAM heaps "<bank>VramA" 0x5014 and "<bank>VramB" 0x157c
  (FUN_00566b68(size, name, parent, 0x3e8, bookkeeping heap)), parents from the getter table 0x982358 (literal
  0x690a90; only user) = rootVramA / B (ssys::ma::VramExpHeap, *0x952b8c +0xc / +0x10; 3 MB each at 0x1f000000 /
  0x1f300000; created by FUN_0011e8cc(base, size, name, 0x7800, graphicHeap) in FUN_0011d670). Town: 719 / 304 KB
  free. VramExpHeap object: +0x2c end, +0x30 base, block nodes {vt 0x906108, prev, next, size, ?, addr}, used list
  head +0x40, free list head +0x4c (count +0x54). The old ~900-vertex / 2658-index freezes = these heaps
  overflowing. Patch D3 (blob/ftrvram.c): root over 12 MB of SystemHeap (DEV_EXTRA 48 MB), banks' heaps 0x20000
  each. Status vars ftr_vram_base / ftr_vram_failed.
- Tried and dropped: (1) the banks' VRAM heaps over main memory (patch D3): hung at the title, the GL driver turns a
  buffer into a GPU address by the area it asked for; (2) location flag 0x10000 in the model file: the loader writes
  0x2020000 / 0x2030000 (VRAM A / B) over it; live, test_big had three of five vertex buffers at address 0 (its bank's
  20 KB heap full) -> GPU hang. Texture placement is FUN_004b44f0 (location from a texture byte, table 0x4b47f8).
- Now: graphic::MemoryMgr (vtable 0x90abc0: slot 2 alloc FUN_00616fd8(m, area, type, ?, size), slot 3 free
  FUN_00616f40(m, area, ?, ?, ptr); area 0x10000 heap m+0x14 (graphicHeap), 0x20000 m+0x18, 0x30000 m+0x1c) hooked
  (JT83 / JT84, blob/ftrvram.c): a failed VRAM allocation is retried in rootVramA / B and remembered, its free goes back
  there. Counters ftr_vram_spills / ftr_vram_spill_fail. graphicHeap +8 MB (literal 0x11d798) kept.

## More video memory in our own emulator build (2026-11-10, patch D4)
- Using the computer's memory: yes for video memory: D:/acnl-recomp azaharplus
  src/core/memory.h VRAM_SIZE 0x600000 -> 0xF00000 (virtual 0x1F600000..0x1FF00000 and physical 0x18600000.. are
  unused; every user goes through the constant). The build says so at config page 0x1FF80080
  (ConfigMemDef::ext_vram_size; 0 on a console and in plain AzaharPlus).
- Game: the GL driver's VRAM area getters are FUN_00121860(area) = start (A 0x1f000000, B 0x1f300000; +0x180000 /
  +0x80000 when the byte 0x97d8a1 is set) and FUN_00121824(area) = last byte (A 0x1f2fffff, B 0x1f5fffff). rootVramA /
  B are made from them (FUN_0011d670), and the driver's other users classify addresses with them. FUN_00121824 is
  rewritten in place (15 words): B ends at 0x1fefffff (12 MB) when the config page says 0xF00000.
- Two hard-coded range tests `addr - 0x1F000000 < 0x600000`: 0x135f4c and 0x140604 (FUN_001405e8, virtual ->
  physical: VRAM -0x7000000; also `addr == 0x1F600000` at 0x140610). Both take 0xF00000 / 0x1FF00000 now.
- blob/ftrvram.c: an area 0x20000 (first half) request that fails, in a bank heap and in rootVramA, is answered from
  rootVramB when the build has the extra; freed there by address (>= 0x1F300000). Counter ftr_vram_b.
- TOWN_FTR 38 -> 48 (house rooms have 48 in the stock table 0x889308; six rooms even have 50).
- Past 48: the actor slot array 0x9c7a14 (0x30 entries, the occupancy grid starts right after it) has to move.
