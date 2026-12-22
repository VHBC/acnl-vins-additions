# ground_items_fg — how dropped (ground) items are loaded, built and drawn; adding a custom ground model

All addresses USA Welcome amiibo. "Read" = I read the decompile/disassembly. "Seen" = confirmed at run time (log or
the user's eyes). "Inferred" is marked. Work of 2026-11-16/17 (the pattern roller's own dropped toolbox).
Code: D:/acnl-recomp/ACNLRecomp/src/core/arm/recomp/native/port_dpages.cpp (`vfg_*`, `c_fg_*`), hooks in
D:/acnl-recomp/recomp/hooks.txt ("The dropped pattern roller's own toolbox"). File builder:
tools/build_vins_fg.py (modes: `layout`, build, `preview`). Work files: work/vins_fg/.

## 1. Summary

- Every item lying on the ground outdoors is drawn from ONE file, `Fg/Bcres/FgItemOutside.bcres` (indoors
  `FgItemInside.bcres`, campground `FgItemAutoCamp.bcres`), by a model index byte in Item.bin (+0x0b).
- The game's own ground-item renderer (`FUN_00590298`) does NOT use an item's own material for items of the
  two shared texture sheets. It uses one of two **template models** the fg keeps (fg+0x45a8 / +0x45ac), and it
  **skips state setup while a draw key repeats**: if the key matches the previous item's, it reuses the
  previous material and even the previous model's vertex setup.
- So a custom model on a custom texture needs two things: its own model + texture somewhere (a separate file
  works), and the item must count as **"no shared sheet"** (`FUN_0074862c` -> 0), which makes the renderer use
  the item's own material and gives it a draw key of its own. (Seen: the roller's green toolbox, also right
  next to a watering can, 2026-11-17.)
- Indoors (§8) every item has its own model and texture in FgItemInside.bcres (a tool is the tool itself, not a
  toolbox) and its own material, but the draw key still carries the model index, so a custom model there needs an
  index byte of its own.

## 2. The fg manager and its file loading (read; seen)

- Global `0x94ee4c` (literal in `FUN_0058f558` at 0x58f714): `+3` = outdoors flag (byte, nonzero outdoors),
  `+0x14` = the fg object. **`+0x14` is zeroed at the start of every fg tick** (`FUN_0059d554`, 0x59d568) and set
  again at 0x59d790, before ground items are made; so read it only from inside fg code (seen: a frame hook
  that read it never saw the fg).
- The fg object's vtable is around 0x907ccc: tick `FUN_0059d554` (0x907ccc), `FUN_0059dfbc` (0x907ce4),
  `FUN_0059d4dc` (0x907cf0, builds the draw lists), `FUN_0059e458` (0x907cd8).
- Load state byte `fg+0x45b8`: 4 = loading; `FUN_0059a644` (called from the tick at 0x59d5d0) loads the item
  file and sets 7 (outdoors) or 5 -> 6 -> 7 (indoors); then the tick loads a SECOND file into the holder at
  fg+0x23c while in 7 (-> 8), 8 -> 9, and 9 -> 10 (0xa, final). **7 lasts only a frame or two**; test `>= 7`.
- `FUN_0059a644` (state 4), in order, for holder = fg+0x134 (a g3d ResourceLoader, 0x108 bytes):
  1. `FUN_00317a50(holder, &{0x9047f8 (SafeString vtable), "Fg/Bcres/FgItemOutside.bcres"}, *(fg+0x20) heap,
     0x80 align)` — polled every frame; nonzero = done. Inside: `FUN_0056a974(holder+0x1c, ...)` then
     holder+4 = holder+8 = holder+0xec (the file). **With a missing file it still returns "done" but
     holder+8 stays 0** (seen in the test copy: the next step crashed).
  2. `FUN_004eada4(holder, 0x10000, 0x10000, 0x10000)` outdoors (r1 = r2 = r3 = 0x10000), indoors
     `(0x30000, 0x30000, 0x20000)`: memory location flags for vertex buffers / textures (outdoors main memory,
     indoors video memory; inferred from the indoor-only `FUN_00178d78`).
  3. `FUN_00317a88(holder, fg+0x14, 0, 1)` and `FUN_00317a88(holder, fg+0x14, FUN_00594d8c(), 1)`: nw4c
     ResGraphicsFile setup (`FUN_004a670c(holder+8, allocator = fg+0x14, file to link against)`; first against
     itself, then against the common file `FUN_00594d8c()` returns: shaders / LUTs). Result flags at holder+0xc
     (0 = all references found; bit 2 = shader missing -> the game links DefaultShader).
- `FUN_00178d78(holder, heap)` (indoors, state 6; and for fg+0x23c in state 9): shrinks the file's heap block
  to drop the IMAG section (textures already copied to video memory). Not used outdoors (textures are read
  from the file in main memory, so IMAG must stay).
- ResourceLoader constructor `FUN_004ee594(obj)` — **entry 0x4ee594, not 0x4ee598** (0x4ee598 skips
  `mov r2,#0`). The fg constructor `FUN_0059e810` builds three of them (fg+0x134, +0x23c, +0x344).
- Release: `FUN_002f73b8(holder)` (frees the file, resets the loader; safe to load again). The fg releases
  fg+0x23c and fg+0x134 at 0x59e5c4 / 0x59e5d0 (fg teardown and room changes; seen: going inside and back out
  releases and reloads).
- The title screen's demo town counts as outdoors: the fg loads FgItemOutside there too (seen at ~4 s), but the
  demo makes **no** ground items (seen), so it cannot be used to test ground-item drawing.

## 3. Building a ground item's model: `FUN_0058f558(item, ...)` (read; seen)

r4 = the field item object; the item's u16 at item+0x64.

1. 0x58f574 `FUN_005361a8(item+0x64)` -> the Item.bin record (hooked by the mod's `c_item_rec` for custom
   items). `+0x0b` = **model index** (>= 0xaa -> 0), stored at sp+0x10. Special cases overwrite it (0xa3 for
   bit 0x40000 items, 8/9 for others).
2. 0x58f624 `FUN_005360e0(&index, outdoors)` -> the model NAME from the table at **0x878198** (its pointer is the
   literal at 0x53610c; 0xaa 12-byte entries by model index: `{char* out_name, char* in_name, u8 out_sheet,
   u8 in_sheet, 0, 0}`; read 2026-11-17 from code.bin). The tools are 0x0e-0x20: scoop, axe, net, pole, can
   (jyoro), sling, then the golden six (0x15-0x1a), then the silver six (0x1b-0x20). Outdoors every tool is a
   toolbox (`fg_toolbox_D/E/A/B/C/F_out`, `fg_G_...`, `fg_S_...`); indoors it is the tool itself (`fg_scoop`,
   `fg_jyoro`, `fg_G_jyoro`, ...). The silver can's index 0x1f (the roller's record) = `fg_S_toolbox_C_out` /
   `fg_S_jyoro`. Note: r0 is the address of the index byte on FUN_0058f558's stack, which is later passed to
   FUN_0058fde0 as the draw key's model index (§8).
3. 0x58f640 `FUN_004a6bb8(&file (= fg+0x13c = holder+8), name)` -> the model resource (nw4c ResModel; looks the
   name up in the CGFX models dict, file+0x20).
4. 0x58f64c `FUN_001e8364()` -> a light set index (from the scene / weather state `FUN_005b3f88`); if nonzero,
   0x58f658 `FUN_00317d00(res, idx)` = SetLightSetIndex on every material (writes ResMaterial +0x298 and zeroes
   the three fragment-lighting hashes +0x2bc / +0x2c0 / +0x2c4).
5. 0x58f678 `FUN_0058faa0(item, res, x, y, ...)` builds the instance: `FUN_004f11c0(item+0x58, res, item+0x20,
   item+0x20, 0, 0, 1)` (nw4c Model builder; no shared-material model), item+0x108 = Model (dynamic cast
   `FUN_004f1328`), item+0x10c = SkeletalModel (`FUN_004ed570`), position, `FUN_00590c14` world matrix.
   Other callers of `FUN_0058faa0`: 0x595a28 / 0x593598 (bushes, names from `FUN_005a2b58`), 0x590804 (fixed
   names looked up by `FUN_00599eb4` in the file at fg+0x34).
6. 0x58f688 **`FUN_0074862c(record, outdoors)`** = the sheet byte of the 0x878194 entry (+8 outdoors, +9 indoors):
   **1 = the first shared sheet (t_fg_outside), 2 = the second (t_fg_outside_2), 0 = none.** (Only caller.)
   Then: 1 -> item[0x123] = 0; 2 -> item[0x123] = 1 (and index 0xa3 forces 2); 0 -> key part = model index.
7. 0x58f6fc **`FUN_0058fde0(item, a, model_index, sheet_or_index, ...)`** writes the draw key item+0x74:
   `a | model_index << 8 | (sheet or index) << 16`, | 0x1000000 / 0x2000000 / 0x4000000 (always here) /
   0x8000000 (part 3 == -1) / **0x10000000 when the sheet is 1 or 2** (use the template material).

## 4. Drawing: `FUN_00590298(item, ctx, view, cmd)` (read; seen)

The game's own ground-item renderer (not nw4c's scene renderer). Per visible item (lists fg+0x35ac / +0x35b8,
filled by `FUN_0059b3d0` from `FUN_0059d4dc` through the node at item+0xc):

- `hi = (key & 0x0fffffff) >> 16`, `lo = (key >> 8) & 0xff` (the model index). Statics: last hi
  (`DAT_005904ac[-1]`), last lo (`[-2]`), last mesh (`[0]`).
- If `hi == last hi` (and bit 0x8000000 clear): **material setup skipped**; if also `lo == last lo`: **shape
  setup skipped too** (goto 0x590444: only the matrix and the draw). Different lo: unbind the last shape
  (`FUN_0048dfb0`), bind this one (`FUN_00496454`).
- Else: material setup `FUN_004957b4(ctx, mesh, model)`. With key flag 0x10000000 the material comes from the fg's
  **template model** `*(fg + 0x45a8 + item[0x123]*4)` (one per shared sheet), not from the item's model.
- Then `item+0x78` callback, `FUN_0048e174(ctx, mesh, model)` draws.
- Consequences (seen with the roller, which copied the watering can's Item.bin record, index 0x1f, sheet 1):
  alone, its mesh was drawn with the template material (the stock 64x1024 atlas: garbled stripes); next to a
  watering can's toolbox (same key) it was drawn entirely as the can's box.
- nw4c's material activators (`FUN_0049cd5c`, vtable slot 0x901698; `FUN_004a2450`, slot 0x9017d8) never saw
  the ground items' materials (seen with logging wrappers), so this renderer sets materials its own way
  (`FUN_004957b4`; not read further).

## 5. CGFX / nw4c details that mattered (read; seen)

- **TXOB** (image texture, flags 0x20000011): +0xc name, +0x18 height, +0x1c width, +0x20 GL format 0x675b,
  +0x28 **mipmap levels**, +0x34 format id (13 = ETC1A4), +0x38 -> image `{h, w, size, data offset, ...}`. The
  data must hold **every level** the count says, largest first, back to back (FgItemOutside: 3 levels; 64x1024
  ETC1A4 = 0x10000 + 0x4000 + 0x1000 = 0x15000). Seen: with only level 0 written, the GPU read garbage for the
  smaller levels (the toolbox is small on screen, so mostly levels 1-2).
- **Texture reference** (flags 0x20000004) in a material's texture mapper: +0xc empty name, +0x18 the texture's
  name (what linking uses), +0x1c the link target (an offset, filled by setup).
- **Texture mapper GPU commands** are in the file with DIM and ADDR = 0; setup fills them from the linked texture
  (seen in memory: format 0xd, DIM `height | width << 16`, LOD max level, ADDR = physical address >> 3). The
  activators send `mapper+0x10`, length `mapper+0x48`.
- **ResMaterial tail** (nw4c layout, matches what the code does): +0x298 LightSetIndex, +0x29c FogIndex, then 14
  hash words from +0x2a0: shading parameters, shader parameters, texture coordinators, texture samplers,
  **texture mappers (+0x2b0, 0 in every FgItemOutside material)**, material colour, rasterization, fragment
  lighting, fragment lighting table, fragment lighting table parameters (+0x2bc..+0x2c4: zeroed by
  SetLightSetIndex), texture combiners, alpha test, fragment operation, material id. The activators re-send a
  part when its hash differs from the last material's **or is 0** (so texture mappers are always re-sent).
  Changing these did NOT fix the roller (the cause was §4); a copied material can keep the stock hashes.
- Texture coordinator of the fg materials: identity (scale 1, no rotation/translation).
- Toolbox block in FgItemOutside.bcres: CMDL 0x44d44 .. next model 0x455bc; mesh SOBJ 0x44e60; MTOB 0x44ee4
  (m_fg_outside); texture mapper ~0x451bc; texture reference 0x45208; SHDR 0x45248; shape SOBJ 0x453ac; vertex
  buffer 0x68344 (62 vertices, stride 24: pos f32x3, uv f32x2 at +12, normal s8x3 at +20), u8 index buffer
  0x682c0 (132 bytes). The file: DATA at 0x14, IMAG at 0x4b6f8, 140 models, 2 textures.
- The two sheets: t_fg_outside 64x1024 (119 materials use it), t_fg_outside_2 64x256 (18).

## 6. Recipe: a custom ground model in a file of the mod's own (seen working)

1. Build the file (tools/build_vins_fg.py): copy a stock model's block verbatim (and everything up to the last
   thing it points at, so its self-relative offsets stay valid), put a new CGFX header + DATA dicts in front
   (models dict -> the copied CMDL, textures dict -> one TXOB), padded so the shift is a multiple of 0x80 (keeps
   the GPU alignment of everything copied), rename the model (CMDL +0xc), point the material's texture
   reference (+0x18) and the TXOB name at the new texture, append the new texture data (all mip levels), fix
   the TXOB/image sizes and the DATA/IMAG/file sizes, write the new UVs into the copied vertex buffer.
2. Load it next to the game's (native): from the fg's own tick (bl `FUN_0059a644` at 0x59d5d0 -> `c_fg_load`),
   once fg+0x45b8 >= 7 outdoors, with the same calls as §2 (the fg's heap, outdoor flags); return 0 from the
   hook while it is still loading so the fg waits (then items already on the ground get it too). Check
   holder+8 != 0 after "done". Release with the game's (bl `FUN_002f73b8` at 0x59e5d0 -> `c_fg_release`).
3. Per item (`FUN_0058f558`): note the item (bl 0x58f574 -> `c_fg_rec`), return the custom model's name (bl
   0x58f624 -> `c_fg_name`), look that name up in the mod's file (bl 0x58f640 -> `c_fg_model`, `FUN_004a6bb8` on
   holder+8; fall back to the stock model), and **return 0 from the sheet lookup (bl 0x58f688 ->
   `c_fg_group`)** so the renderer uses the item's own material and key.
4. Indoors: §8.

## 7. Traps and debugging methods

- `cgfx_model.meshes()` (tools/cgfx_model.py) orders a part's vertices by **first use by the triangles**, not by
  the vertex buffer: match buffer vertices by position + original UV before writing UVs back.
- In the mod's native code `U32(p)` **reads** `*p` (port.h `#define U32(addr) (*P<u32>(addr))`); a pointer's
  address is `p.a`.
- The recomp's own GSP `FlushDataCache` does nothing (as Citra's); not the cause here (the GPU log showed the
  wrong texture address, not stale data).
- **GPU watch** (debug tool kept in the build): set `VINS_GPU_WATCH=1` before starting the game; after the
  mod's file loads, video_core `PicaCore::DrawArrays` logs `vins watch: OUR draw idx ... tex0 ...` /
  `STOCK toolbox draw ...` whenever the bound texture changes for draws whose index data lies in the mod's
  file or in the stock toolbox's index buffer. This is what showed the stock atlas bound for our mesh.
- Runtime dumps after setup (log the file's bytes from native code): the test copy loads the fg at the title
  screen, so file setup can be checked there without any input; drawing cannot (no ground items there).
- A preview of the mod's UVs on the stock atlas (build_vins_fg.py `preview` with the atlas swapped in) matched
  the user's screenshot exactly: a quick way to recognise "drawn with the wrong texture".

## 8. Indoors: FgItemInside.bcres, the item itself on the floor (read; USER-CONFIRMED in game 2026-11-17)

Asked by the user 2026-11-17: indoors a dropped tool is the tool itself (the watering can lies there as a can), so
the roller should be the roller there. Code: port_dpages.cpp (`VFG_*_IN`, `vfg_indoors`, `c_fg_name`), file builder
tools/build_vins_fg_in.py, mod file Fg/Bcres/Vins/vins_fg_in.bcres.

- `FUN_0058f558` is the same indoors; `FG_MGR+3` (outdoors) = 0 picks the table's **indoor name** and indoor sheet
  byte. The indoor sheet byte is **0 in every entry**: indoors every ground item is drawn with its own material
  (no template materials). Outdoors only a few entries have sheet 0 (coconut, banana, the sold-out sign, the wall
  furniture models).
- The draw key still carries the model index (`FUN_0058fde0`: bits 8-15, and bits 16-23 when there is no sheet), and
  the renderer (§4) reuses the previous item's material **and its vertex/index setup** while the key repeats. So a
  custom model that keeps a stock item's index must change the index byte too, or it is drawn as that stock model
  whenever it comes right after one. The mod writes 0xfe (no stock entry; they are < 0xaa) through the pointer
  FUN_005360e0 gets (the byte on FUN_0058f558's stack), which FUN_0058f558 then passes to FUN_0058fde0. Only
  comparisons read the key (the renderer, read; `FUN_0059b3d0` only links the item into a draw list).
- `Fg/Bcres/FgItemInside.bcres` (USA): 1035264 bytes; DATA at 0x14, IMAG at 0x5c278 (0xa0988 bytes); 162 models, 198
  textures. Each item has its own small texture (`t_fg_<name>`, mostly 32x32 or 32x64 ETC1A4, one mip level; one is
  RGB565, one ETC1), not shared sheets as outdoors. The game loads it with video memory flags and drops IMAG (§2).
- `fg_S_jyoro` (the silver can): CMDL 0x69d8 .. 0x7218 (next model), flags 0x40000012 (**no skeleton**), mesh 0x6af0,
  material `m_fg_S_jyoro` 0x6b74 (mesh-to-material 0x84, as the furniture template), shape 0x703c, vertex buffer
  description 0x712c: 101 vertices, stride 24 (position f32x3, uv f32x2, normal s8x3 + pad), u8 indices (252 =
  84 triangles). Stands on the floor: x -11.4..12.2, y 0.35..16.0, z -10.9..8.8 (Y up; a tile is 32). The golden and
  plain cans have the same size. Texture `t_fg_S_jyoro` TXOB 0x56248 (32x32 ETC1A4, image struct at TXOB+0x3c:
  h, w, size 0x400, data pointer).
- Floor models are bigger than the held ones: the held can (Item/Model/jyoro.bcres) is 9.4 x 9.5 x 19.3, the floor
  can 23.6 x 15.7 x 19.7 (a different mesh; rms size about 1.37 x). The mod scales the held roller by 1.45.
- **What leaves a model's block** (scanned and sorted out by hand, 2026-11-17): only pointers to the shared string
  pool (after the last texture object, up to IMAG) and three into IMAG: the index stream (face descriptor +0xc),
  the vertex data (vertex buffer +0x18), and the texture's image data (image struct +0xc). The strings:
  the model's and material's names, an empty name, `polySurface1`, the texture reference's target name,
  `DefaultShader` (shader reference), `Lut_fg` + `lu_fg_spc1` / `lu_flower_spc1` (lighting tables, in the common
  file `FUN_00594d8c` returns, not in FgItemInside). Other words that "point" into the file are not pointers
  (dictionary left/right pairs such as 0x10000, float data, GPU command words, the vertex buffer size).
- So **one indoor model can be cut out into a small file**: the block and its texture object, copied, behind a new
  CGFX header, two one-entry dictionaries and the strings, with those pointers re-aimed (build_vins_fg_in.py
  `template`: 6400 bytes, checked to read back to the same mesh and texture). The mod's bcres_writer then swaps in
  any mesh and texture. Loaded with the outdoor flags (main memory) next to the indoor file, it links with nothing
  unresolved (holder+0xc = 0) and `FUN_004a6bb8` finds the model by name (boot test, via the title screen with
  `VINS_FG_TEST_IN=1`). Seen drawn indoors by the user 2026-11-17, also next to a watering can.
- Inferred, not yet seen: the fg object loads the indoor file through the same tick (state 4 -> 5 -> 6 -> 7, §2), so
  the mod's load from the fg's tick (§6) runs indoors too, and the game's release on room changes frees ours.

## Which picture a tree uses (2026-12-19)
- Each tree is one mesh with one material and one picture (trunk and leaves together).
- The season files hold the same picture twice, as `treeA` and `treeA2` (128 x 256, 3 sizes). After loading, 0x59a070
  calls 0x59ceb4 for each and keeps their addresses in a table at 0x94ee94.
- 0x58faa0 sets item +0x11e from the item record's flag 4: 1 for plain trees, 0 for fruit trees. The draw callback
  0x590518 writes texture unit 0's address (GPU register 0x085) from the table.
- The order in the table: 0 = `treeA`, 1 = `treeA2`; so fruit trees are drawn with `treeA` and plain trees with `treeA2`.
