# Custom furniture: research (step 1, read-only, 2026-10-20)

## Item IDs and the item table
- Item IDs are u16; lookup masks bit 15 (`FUN_00768da0`: index = (id & ~0x8000) - 0x2000, valid if < 0x172B).
- 0x172B = 5931 items, IDs 0x2000..0x372A. Hard-coded as a literal at ~45 sites (0x172B) plus 14 (0x372A);
  57 functions in all (list: run the scan in this file's history, or search code.bin words 0x172b/0x372a/0x372b).
- `romfs/Item/Param/Item.bin`: 30-byte records, one per index (5931 x 30 + 22 trailing bytes).
  Loaded by `FUN_0053579c` (also Kind/Outfit/Series/NpcMessage.bin) into holder 0xa1838c (data ptr at +4).
  Accessor `FUN_005361a8(id*)` -> record or 0 (41 callers).
  Known fields: +2 u16 price? (bed 0x9ec), +6 u16 furniture index (0..607), +10 kind byte (0x47 tested by
  `FUN_0076abd4`), +0x11 sub-kind (0x22 tested by `FUN_004ea054`), +0x19 low nibble and +0x1b bit0 used by the
  shop stock filter `FUN_006f0900`.
- `ItemIndoor.bin` (29664 bytes) loaded by `FUN_006113f4` into an object (+0xba4); layout not decoded yet.

## Models
- Per-item model-name pointer table at 0x871ac4 (0x172B entries, char* or 0), used by `FUN_00536060`
  (name for id; invalid id -> fallback record 0x953238+0x2c = "none", and there is NO Item/Model/none.bcres),
  `FUN_00537058` / `FUN_005364c8` (load "Item/Model/%s.bcres" via format at 0x879188), `FUN_004ea054`
  (also _mtl/_jwl variants). All furniture IDs 0x29DF..0x30CB have a model name; no stock dummy furniture model.
- Item names: `Script/Str/STR_Item_name.umsbt`, message index = item index (5931 msgs). 106 empty names, all non-furniture
  except a handful (0x30a3-0x30a7, 0x30b2 are real dream-suite items with models).

## Kinds and shops
- Kind range table 0x877770: 0x9B entries x 12 bytes {u16 first, u16 last, u32 count, char* name};
  `FUN_005359fc(kind)`. Kind 5 = furniture 0x29DF..0x30CB (0x6ED items).
- Shop stock pickers (`FUN_006f0900`, 0x6f0xxx-0x6f3xxx family) walk a kind's ID range and filter on Item.bin fields.
  New IDs outside 0x29DF..0x30CB are invisible to them unless hooked.

## Save bitfields (catalog etc.)
- Per-item bitfields are 0xBA u32 = 5952 bits (e.g. player +0x6c20, used by `FUN_006f0578`): room for only
  21 IDs past 0x372A (0x372B..0x373F). More custom items need the mod's own "seen/owned" storage.

## Design consequences
- New custom IDs go at 0x372B+ (appended), not reused stock IDs (only a handful of truly unused ones).
- Needs: raise the count (literal patches), extend Item.bin (romfs), relocate the model-name table (blob memory),
  names via the c_gettext hook, treat custom IDs as kind 5 where the game asks "is furniture", hook shop stock,
  mod-side catalog bits.
- Missing model with the mod installed: blob substitutes a stock model (dummy). Mod removed entirely: ids >= 0x372B
  fail lookup -> accessors return 0 / name "none" (no file) -> behaviour unknown, must be tested.

## Bug-hunt fix pass (2026-10-25)
- Export refuses models over 900 vertices as written (after the UV fix-up and the shape split; bcres_writer.counts).
  (Raised 2026-10-28 to 4000 vertices / 250 KB files: see the next section.)
- Game side: a folder without model.bcres is skipped; one chance roll per pick (a random eligible piece, then its
  chance), one-item picks only from lists with >= 40 furniture pieces (themed lists stay stock); a pin can't take a
  slot the .dat gives another folder (the piece is numbered as if unpinned); no .dat -> the save scan doesn't reserve
  slots; the .dat header's 4th word = town key (FNV-1a of save +0x10c..+0x11e: player 1's town ID u16 + town name),
  another town's shadow bits are dropped (the folder -> slot list stays); catalog: custom pieces in mode 0 only;
  catalog sort FUN_001af914 replaced (JT 64; keys *(0xa18690+0xd0)[id-0x2000], custom last).
- Save +0xf6 player 1 ID, +0xf8 name (8 UTF-16), +0x10c town ID, +0x10e town name (8 UTF-16).
- Low pass (2026-10-25): the save task FUN_001d3720 calls the commit FUN_001b9400 only for flags & 0x401f800 and
  not 0x8000000; both task-end calls (bl 0x1d3588 at 0x1d3c80 / 0x1d3ce0, JT 65 c_save_done) now write the .dat
  and vins_villagers.dat when the commit hook didn't run (not after loads). .dat version 3: header words 4-7 =
  NATIVE_COUNT, SHADOW_FIELDS, SHADOW_BYTES, NSLOT; dat_read() reads v1-v3 and other sizes. Save-resident item
  bit lists through the bit ops: only player +0x6c20 (x4) in the main exe and Indoor (others are stack temps);
  shadow_full counts refusals. Item.bin +6 = Cyrus remake index (0x22-byte table, 1..0x25f remakeable): zeroed
  for custom pieces (all built-in templates already 0).

## Bigger models (2026-10-28)
- The old freezes (2904-index shape, 957-vertex piece) were the per-bank VRAM heaps (VramA 0x5014 vertices,
  VramB 0x157c indices) running out: the buffer got address 0 and the GPU hung. blob/ftrvram.c now spills a failed
  graphic::MemoryMgr alloc into rootVramA/B and frees it back there (vtable 0x90abc8/0x90abcc, guarded until the
  blob is loaded: graphics allocate from boot; unguarded, boot ran into the empty jump table and crawled).
- Verified live: test_big (2186 vertices, 3648 triangles, 256x256 texture, 146 KB file) works outdoors, in the
  catalog and indoors; 28 spills, 0 failures, 7 live (freed ones go back). Bank model heap is 0x40000.
- Limits now: bcres_writer.MAX_TOTAL_VERTS 4000 (per-shape split kept as stock: 800 tris / 700 verts), add-on
  SIZE_LIMIT 250 KB, textures still up to 256 (512x512 alone would fill the bank). Untested: a room full of
  max-size pieces (shared VRAM ~1.4 MB free in town; a failed spill would hang like before).
- README (next release): replace "under about 900 vertices" with the new limits.

## One-entry dictionaries: the reference bit (2026-11-28)
A CGFX DICT with one entry (a model file's model and texture lists) stores a reference bit for its name: bits are
counted from the START of the name, so it is `8 * (len - 1) + top bit of the LAST character` (cgfx_anim.dict_tree
gives it for any list; all 2262 one-entry dictionaries of the stock romfs follow it). The tools used the first
character's top bit: the same for names that start and end with letters or '_', one too high for a name that ends in a
digit or '-' ("cchair2": 54 instead of 53). The game then does not find the texture by name and the piece draws black.
This is very likely what the cave's landing texture "cavelnd0" ran into (build_cave_tex.py pre-fills the resolved
pointer as a workaround, which still holds). Fixed in bcres_writer.py (and the Blender add-on's copy), build_items.py
and build_cave_tex.py.
