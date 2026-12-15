# town_layer1_storage — a second item layer for the town (items on top of displayed furniture)

V = verified in disassembly/decompile (address quoted), I = inferred. Static research only.
Scratch: `work/findings/scratch_town_layer1_storage/` (`zeros.py` zero runs common to the 3 known saves,
`konst.py`/`q.py`/`base.py` index of every literal / add-chain constant in ARM text, `th.py` Thumb disassembler).

## 1. Summary
- Town acres get `layer0` = a pointer **straight into the live save buffer** (`*(0x95BF74)+0x80+0x53458+acre*0x400`,
  file 0x534D8+acre*0x400); `layer1` is hard-coded NULL at three link sites (0x6a64d8, 0x27cadc, 0x525f8c). (V)
- The **0x1428-byte "gap" after the town grid is NOT free** (0x1400 of it is a per-acre 16x16 byte grid reset every
  new day). (V)
- **Free save space found: rows 96..127 of the town's 128x128 grass-wear texture** (town struct +0x6480, 0x4000 bytes,
  file 0x59900..0x5D900). Every writer addresses it by tile coordinates of the 7x6-acre map (x<112, y<96), so the last
  4 KB, **file 0x5C900..0x5D900**, is never written; recommended slice **file 0x5CD00..0x5D500 (2 KB)** to keep a
  margin against texture filtering. It is inside the big town CRC block (file 0x53428..0x71900), which the stock writer
  recomputes on every save, and it is zero in all 3 save copies on disk. (V for writers in static code, I for CROs)
- Design: 20 x 0x400 layer-1 buffers in blob BSS, linked by replacing the three `bl 0x57bc20`; a compact side table
  (16-byte header + 8-byte entries, 254 entries) in the grass tail; unpack after a full read and whenever the town map is
  linked with a side table we did not write; pack at the single choke point of every save write `FUN_005ca688`.
- Things that start reacting to a town layer 1 are listed in §4 — two need care: `FUN_00168868` (outdoor item write)
  copies the layer-0 tile's watered state onto a layer-1 write (clears bit 14 = rotation of a furniture top item), and
  the layer-1 occupancy grid (64x80 needed, 16x16 exists) from item_layers.md §4.

## 2. Save addressing and checksums (V)
- `FUN_002fb328()` = `*(0x95BF74)` = file offset 0; `FUN_002fae84()` = `*(0x95BF74)+0x80` = "B". **file = B-off + 0x80.**
- Every write goes through `FUN_005ca688(src, size, fileOff)` (11 callers 0x1b83d8..0x1b9738, e.g. full write
  `FUN_001b96d0`, body write `FUN_001b8490` = B..B+0x89A60): memcpy live→staging `*(0x95BF78)` then
  `FUN_00757f08(staging+0x80)` + `FUN_0070ef54(staging+0x71900)` recompute **all** checksums on the staging copy:

| CRC'd block (B-rel) | file range | routine |
|---|---|---|
| B+4..+0x20 (crc at B+0) | 0x84..0xA0 | `FUN_00757cfc` |
| 4 players B+0x20 | 0xA0..0x292A0 | `FUN_0071a2b0` |
| B+0x29220 | 0x292A0.. | `FUN_00119858` |
| B+0x4BE00 | 0x4BE80.. | `FUN_00759298` |
| B+0x502BC | 0x5033C.. | `FUN_0071d9c4` |
| B+0x52BB0 | 0x52C30.. | `FUN_0071fe48` |
| **B+0x533A8 len 0x1E4D8, crc at B+0x533A4** | **0x53428..0x71900** (town struct, houses, …) | `FUN_003193e8` @0x757f60 |
| file 0x71900 block: +0x24, +0xC0C, +0x2058 len 0x16188 (crc +0x2054) | 0x71924..0x89AE0 | `FUN_0070ef54` |

  File 0x89AE0..0x89B00 is outside every CRC. Since checksums are always rebuilt from the live buffer at write time,
  bytes we put anywhere in the live buffer are saved with a valid CRC.
- Full read = save-task op `flags&0x3E == 2` only: `FUN_001d3d14` → `bl 0x1b96a0` @0x1d3d5c → `FUN_001b96a0`, which
  tail-calls `FUN_001b8b74(*(0x95BF70), 0, buf, 0x89B00)` with `b 0x1b8b74` @**0x1b96c4**; result 1 = ok. The other
  ops of `FUN_001d3d14` (4,6,8,10,0x10,…) read other files. (V)

## 3. Town struct and map (V)
Town struct = B+0x53400 = file 0x53480, size 0xA480 (class ctor `FUN_00613764` @0x5cb4e8, new-save init
`FUN_006137d8` from `FUN_005cb26c` and from town generation `FUN_0027c8f8` @0x27c990; dtor fragment 0x13293c):

| town-rel | file | size | content | evidence |
|---|---|---|---|---|
| +0 | 0x53480 | 3 | u8 2,3,3 | `FUN_006137d8` |
| +4 | 0x53484 | 0x54 | 7x6 acre ids (u16) | `FUN_0075db98` |
| +0x58 | 0x534D8 | 20x0x400 | item grid, acre (ax,ay) 0..4/0..3 | `FUN_002faea4`: `r0 + (ay*5+ax)*0x400 + 0x58` |
| +0x5058 | 0x584D8 | 20x0x100 | per-acre 16x16 byte grid, **cleared every new day** (`bl 0x30143c` per acre @0x1184be, Thumb) | `FUN_006136a8` |
| +0x6458 | 0x598D8 | 0x28 | not touched by either ctor; zero in all saves; not proven unused (only 40 bytes) | |
| +0x6480 | 0x59900 | 0x4000 | grass wear texture 128x128 x u8, zeroed by `FUN_00301444(p,0x4000)` @0x6138a8 | `FUN_00613758` |
| — | 0x5D900 | | next block (houses, B+0x5D880) | |

Map build: `FUN_006a6408` (called by every save-task fix-up `0x88f2c4[i]` = 0x5cc684/0x5ccdb0/0x5ccb60/0x5cd31c/
0x5cc844/0x5cccd4/0x5cd5b0/0x5cc5c4/0x5cc9a8 and by `FUN_005ca9e4`, the multiplayer-join path from `FUN_006091cc`):
```
0x6a6410 ldr r8,=0x9b4a24 ; ldr sb,[r8,#4]              ; sb = village map (map table [1])
0x6a641c r7 = FUN_002fae84() + 0x53400                   ; town
loop ax=r4 0..4, ay=r5 0..3:
0x6a64b4 bl 0x2faea4 ; mov r6,r0                         ; r6 = layer0 = town+0x58+(ay*5+ax)*0x400 (save buffer)
0x6a64c8 bl 0x317148 (sb, ax+1, ay+1)                    ; r0 = acre (12 bytes)
0x6a64d8 mov r2,#0 ; 0x6a64dc mov r1,r6 ; 0x6a64e0 bl 0x57bc20   ; acre+4 = l0, acre+8 = l1 (= NULL)
0x6a6500 bl 0x613758 ; str r1,[sb,#0x28]                 ; map+0x28 = grass texture pointer
```
Same pattern: town generation `FUN_0027c8f8` @0x27cadc/0x27cae4 (town pointer in r6 path, after zero-init of the whole
struct), `VillagePrologueBuilder` slot 0x18 `FUN_00525ea8` @0x525f8c/0x525f94 (r4 = l0). `FUN_0057bc20` other callers:
island 0x2e3d20, room buffers 0x581278 — leave alone. The map objects themselves persist; only the pointers are
(re)written, so "built" = every fix-up/join; there is no destroy step that frees layer buffers for the town (I: the
village map object is not freed between scenes; nothing in these paths frees acre pointers).
Consequence: layer 0 follows any reload of the save buffer automatically; our layer 1 (in RAM) does not → needs sync.

## 4. Who would start using a town layer 1 (all V by decompile line unless noted)
| reader/writer | what it does with layer 1 | in town once layer1 exists | risk |
|---|---|---|---|
| `FUN_0068fbf0` BsFtrMgr startup scan (`(code removed)` layer loop, `FUN_00752b44(map,ax,ay,…)`) | spawns furniture actors for layer-1 furniture items | top furniture gets actors on town load (wanted). Patch F (0x68ffa8) filters on PLACED_MARK → top items must carry the mark | ok |
| `FUN_00168868` (all outdoor item writes; patch K hook) | for flag-4 rooms reads the **layer-0** tile (`FUN_002feb00(map,x,y,0)`) and copies its watered state onto the item being written to *any* layer (`FUN_006bbbbc` clear / `FUN_002fe3fc` set) | a top item written through it gets flag bit 14 cleared/set from the base tile → **rotation bit 14 of a furniture top item is lost** (base is marked so isWatered=0 → clear) | must handle: write top items with raw `FUN_002fc994` (as `FUN_004e5924` does) or skip the watered copy when layer==1 |
| `FUN_00596958` (outdoor pickup, from `FUN_00660a4c`) | tests `FUN_002feb00(map,x,y,1)` and prefers a pickable layer-1 item | Y on a table would take the top item first (indoor-like, wanted) — but patch L picks the furniture first; L must refuse when `FUN_00750ed0(actor)` (any layer-1 item on the footprint) | coordinate with L |
| `FUN_004e36c0`, `FUN_005985c4` (drop onto furniture) | flag-8 gated (`FUN_002f74e0(8,room)`) | stay off until widened | none |
| `FUN_00692afc` / `FUN_00692504` placement validator, `FUN_00692160` target search, `FUN_00750ed0`, `FUN_0075127c`, `FUN_00576280`, `FUN_0056fa68`, `FUN_00576b10`, `FUN_00576ca8`, `FUN_004e6f74`, `FUN_004e6c70` (layer-1 clear @0x4e710c), `FUN_004e0cec`, `FUN_004e424c` | layer-aware furniture code | starts working for layer 1 in town; all of them also consult the layer-1 **occupancy grid** `FUN_007457e8`/`FUN_004e9a28(..,1)` which is disabled in the village (`FUN_005b41e8`=0) and only 16x16 | needs item_layers.md §4 item 3 (64x80 layer-1 grid, 0x1400 bytes, in blob BSS) |
| `FUN_0018c434` sit/lie (AcFtrChair) | checks layer 1 above the seat | a chair with something on it becomes unusable (indoor behaviour) | ok |
| `FUN_005269e8`, `FUN_00527088` (random NPC/event item placement) | refuse tiles whose layer 0 or 1 is non-empty | fewer candidate tiles | ok |
| `FUN_0062cae8` generic "visit every tile of current map, layers 0 and 1" iterator (vtable-called) | visitors (counts, searches) now see top items | e.g. evaluations may count top items as dropped items (same class of effect as marked base items, see v11 notes on `FUN_002faf8c`) | low |
| `FUN_002fb4d8` new-day deletion of category-0x39 items | town part uses layer 0 only; layer-1 loop is rooms only (maps 2..0x1d) | nothing | ok |
| new-day Thumb town passes (0x103a1c…, `FUN_002faedc`, `FUN_002faf8c`, `FUN_00314c74`) | iterate the save grid `FUN_002faea4` (layer 0) | never see layer 1 | ok |
| fgobj ground objects (`FUN_0058faa0` static objects, built from the item grid) | built from layer 0 (I: no layer-1 reads found in 0x58f000-0x5a2000 except `FUN_00596958`) | top items have no leaf object; they are furniture actors | I |
| `FUN_0017cec0`, `FUN_0017ff90` | room copies (rooms only) | — | ok |
| minimap | not found reading layer 1 (I) | — | I |

## 5. Free save space (question 2)
Zero runs common to all three saves on disk (`zeros.py`; `save_backup_2026-10-10`, `save_backup_before_rotation_test`,
live save) inside the town region: 0x584D6..0x58A58 (per-acre day grid — used), 0x5BF15..0x5D904 (grass texture tail).
Candidates checked:

| candidate | file | verdict |
|---|---|---|
| 0x584D8..0x598D8 | per-acre byte grids | **used**, cleared daily (V) |
| 0x598D8..0x59900 (0x28) | town +0x6458 | probably free (no ctor writes, zero), not proven; too small |
| **grass rows 96..127** | **0x5C900..0x5D900 (0x1000)** | **free (V for static code)** |
| file tail 0x8880C..0x89AE0 | | **used** (B+0x88D50 etc. referenced by 0x2b81c0.., 0x6153bc) |
| 0x50341..0x52C30, 0x52C34..0x53424 | other blocks | not analysed; arrays with live constant refs — do not use |

Proof for the grass tail:
- Texel address `FUN_00757aa0(tex{ptr,w=0x80,h=0x80}, x, y)` = `((y>>3)%16*16 + (x>>3)%16)*64 + swz[y&7][x&7]`
  (table 0x8574c8): 8x8 tiles, **block row by = y>>3 occupies bytes by*0x400..+0x3FF**. So y 96..127 = bytes
  0x3000..0x3FFF = file 0x5C900..0x5D900; y 104..119 = 0x3400..0x3BFF = **file 0x5CD00..0x5D4FF**.
- All static writers: `FUN_006a2c2c` (store) callers 0x6f91a0 (`FUN_006f8f18`), 0x6f9b84 (`FUN_006f9978`), 0x6fad2c
  (`FUN_006fac2c`), 0x118488 (daily regrowth via thunk 0x30ca20). Coordinates: `FUN_006a6e90` = acre*16 + tile with
  the acre from the map iterator (7x6) → y < 96; daily regrowth loops acres 5x4 (`cmp r5,#5`, `cmp r4,#4`) at
  (acre+1)*16+tile → y 16..79 (0x1183be..0x1184a8, Thumb). Readers: `FUN_00317eac` (0x6c88a4, 0x6f9140, 0x6f9b24,
  0x6facbc, 0x118424/0x118460).
- The 0x4000 block is reached only through `FUN_00613758` (callers 0x27cb04, 0x5817d0, 0x6a6500, thunk 0x30ca00 ←
  0x11839a) and map+0x28. Constant scan: no literal/add-chain constant in ARM text hits B-rel or file-rel
  0x59880..0x5D900 except the house-block base 0x5D880 (all 25 uses checked: `FUN_002fae84`-based = B+0x5D880).
  Whole-block writes: zero-init `FUN_006137d8` (new save, new town generation) only.
- Data evidence: in the live save, grass block rows 0..9 have data, rows 10..15 (bytes 0x2800..0x3FFF) are all zero.
- Not verifiable here: ModuleOutdoor/other CROs (not dumped) may read the texture (harmless, rows ≥96 are outside the
  world) or write it by player tile position (y<96, harmless). Using rows 104..119 keeps two 8-row margins against
  bilinear filtering / wrap at the texture edges (I).
- Capacity: 2048 bytes = 16-byte header + **254 entries x 8 bytes** (target was ~150). If more is ever needed, rows
  96..103 and 120..127 add 2 KB more (filtering risk only).

## 6. Sync points (question 3)
| what | where | displaced | registers | thread |
|---|---|---|---|---|
| link layer 1 | **0x6a64e0** `bl 0x57bc20` (eb… → `bl JT13`); also **0x27cae4** and **0x525f94** | none (the call itself) | r0 = acre, r1 = layer0, r2 = 0 | SvProc (fix-ups) / main |
| after full read | **0x1b96c4** `b 0x1b8b74` → `b JT15` (tail call, lr = 0x1d3d60, stack balanced) | the branch | r0 file, r1 0, r2 buf, r3 0x89B00; return r0 (1 = ok) | SvProc |
| before every write | **0x5ca688** `push {r4,r5,r6,lr}` (e92d4070) → `b JT14` asm stub that packs, replays the push and `b 0x5ca68c` | push | r0 src, r1 size, r2 file offset — must be preserved | SvProc |

In-game saves (Resetti, save menu, "save and continue"), the title "I'm ready" reload+save and the body write
`FUN_001b8490` all go through `FUN_005ca688` (V callers). Note title_persist: fix-ups (which call `FUN_006a6408`) run
BEFORE the write in the same task, so the link hook must not blindly unpack — hence the stamp below.

Pseudo-C (blob):
```c
#define SAVE      (*(u8**)0x95BF74)
#define TOWN_L0   (SAVE + 0x80 + 0x53458)            /* acre 0 layer 0, file 0x534D8 */
#define SIDE      ((L1Hdr*)(SAVE + 0x5CD00))          /* file 0x5CD00, 2048 bytes (grass rows 104..119) */
#define EMPTY     0x00007FFEu
typedef struct { u32 magic; u32 stamp; u16 count; u16 ver; u32 pad; } L1Hdr;   /* 16 bytes */
typedef struct { u8 x, y; u16 rsv; u32 item; } L1Ent;                         /* 8 bytes, 254 max */
static u32 L1[20][256];          /* blob BSS, 0x5000 bytes */
static u32 g_stamp;              /* stamp of the table our RAM corresponds to; 0 = none */

static void l1_clear(void){ for(int i=0;i<20*256;i++) ((u32*)L1)[i]=EMPTY; }
static void l1_unpack(void){
  L1Hdr *h=SIDE; l1_clear();
  if (h->magic!='L1TB' || h->count>254) { g_stamp=0xFFFFFFFF; return; }   /* stock / new town: empty */
  L1Ent *e=(L1Ent*)(h+1);
  for(int i=0;i<h->count;i++){ int x=e[i].x-16, y=e[i].y-16;
    if((unsigned)x<80 && (unsigned)y<64) L1[(y>>4)*5+(x>>4)][(y&15)*16+(x&15)] = e[i].item; }
  g_stamp=h->stamp;
}
static void l1_pack(void){                         /* JT14, before every write */
  L1Hdr *h=SIDE; L1Ent *e=(L1Ent*)(h+1); int n=0;
  for(int a=0;a<20;a++) for(int t=0;t<256;t++){ u32 v=L1[a][t];
    if((v&0x7FFF)!=0x7FFE && n<254){ e[n].x=(a%5)*16+16+(t&15); e[n].y=(a/5)*16+16+(t>>4); e[n].rsv=0; e[n].item=v; n++; } }
  for(int i=n;i<254;i++){ e[i].x=e[i].y=0; e[i].rsv=0; e[i].item=0; }    /* keep tail deterministic */
  if(n==0 && h->magic!='L1TB'){ return; }          /* nothing ever placed: leave the stock zeros alone */
  h->magic='L1TB'; h->ver=1; h->count=n; h->pad=0;
  h->stamp = g_stamp = (u32)svcGetSystemTick() | 1;
}
void l1_link(u32 *acre, u32 *l0, u32 *l1){        /* JT13, replaces bl 0x57bc20 at the 3 sites */
  u32 idx = ((u8*)l0 - TOWN_L0) >> 10;
  acre[1]=(u32)l0; acre[2]=0;
  if (((u8*)l0 - TOWN_L0) & 0x3FF || idx >= 20) return;
  if (idx==0) { L1Hdr *h=SIDE;                     /* once per build: did someone else replace the table? */
    u32 s = (h->magic=='L1TB') ? h->stamp : 0xFFFFFFFF;
    if (s != g_stamp) l1_unpack(); }
  acre[2]=(u32)L1[idx];
}
int l1_read_tail(void *f,u32 off,void *dst,u32 size){   /* JT15, replaces b 0x1b8b74 at 0x1b96c4 */
  int r = FUN_001b8b74(f,off,dst,size);
  if (r==1) l1_unpack();                           /* exact stock semantics: reload discards unsaved changes */
  return r;
}
```
```
@ JT14 stub (start.S)
l1_write_stub: push {r0-r3,ip,lr}; bl l1_pack; pop {r0-r3,ip,lr}; push {r4,r5,r6,lr}; ldr pc,=0x5ca68c
```
Why the stamp: a map link without a read (fix-up of a write-only task, join) must keep unsaved RAM changes; a link
after the buffer was replaced by something other than our own read (multiplayer join, dream, new town generation,
which zero-fills the block) must load what is in the buffer. Town generation `FUN_0027c8f8` zeroes the grass block
(`FUN_006137d8`) before its own link at 0x27cae4 → magic gone → layer 1 cleared. (V for the order in `FUN_0027c8f8`.)

Must-check: the blob is loaded at the Item.bin loader hook (0x3050e8). If any save read / town link can run before
that, `bl JT13` lands in zeroed BSS. Either confirm the order live (`*(u32*)0xAF9000=='VINS'` before the first save
task) or route the three sites through a 5-instruction static guard (`ldr ip,=0xAF9000; ldr ip,[ip]; ldr r3,='VINS';
cmp ip,r3; bne 0x57bc20 (tail) ; b JT13`).

## 7. Other copies/validators of the town map (question 4)
| path | what it does | risk |
|---|---|---|
| multiplayer join `FUN_006091cc` → `FUN_005ca9e4` → `FUN_006a6408` | relinks the town map after a join; inferred that the host's town is in the save buffer at that point (layer 0 is a save-buffer pointer and there is no other builder) | the stamp check unpacks the host's table (or clears for a stock host); the read after leaving restores ours. Item packets: a modded visitor's layer-1 pickup/place reaches a stock host as a layer-1 write that does nothing → desync. Medium, untested |
| multiplayer packet dispatcher `FUN_00628124` | per-type receive handlers (one subtracts 0xA480 = player blocks) | not traced; medium |
| Dream Suite upload/download | uploads the save body (I) — our table rides along inside the grass texture; stock dreamers ignore it; dreaming loads another town into the buffer → stamp check handles it | low/medium, untested |
| new day (`FUN_00103a1c` Thumb, `FUN_001182b0`) | grass regrowth (5x4 acres only), per-acre day grid clear, layer-0 town passes | no effect on rows ≥96 or on layer 1 (V) |
| title "I'm ready" (op 2 read + fix-ups + write) | read → JT15 unpack → fix-ups link → write → pack | consistent (V for order, title_persist.md) |
| Perfect-town / evaluation counters via `FUN_0062cae8` | may count top items | low |
| stock game loading a modded save | sees our bytes only as grass wear outside the world; layer-1 items simply vanish (they are only in the side table) — the base furniture stays as before | low |

## 8. Verified vs inferred
V: struct layout and accessors (§3), the three link sites and their registers, checksum table, write choke point and
its callers, full-read tail call 0x1b96c4, texel addressing, all static grass writers and their coordinate ranges,
layer-1 reader list in §4, `FUN_00168868` watered copy, BsFtrMgr scan over both layers, zero data in the saves.
I: no CRO writes grass rows ≥96 and nothing samples them visibly; visitor/dream flows put the other town into the
save buffer; blob load order vs the first save task; minimap and fgobj not reading layer 1.

## 9. Live checks that would settle the rest
1. After a normal session + save: `garden_plus.dat` 0x5C900..0x5D900 still all zero (stock never writes it).
2. Title → town: `*(u32*)0xAF9000 == 'VINS'` before the first `FUN_006a6408` (GDB break at 0x6a64e0 once).
3. Walk/run over the bottom beach for a while, save: rows 10..15 of the grass block stay zero.
4. With the mod: place a top item, save, relaunch; check the side table at file 0x5CD00 and the item back on layer 1.
