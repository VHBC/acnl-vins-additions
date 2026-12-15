# town_layer1_interaction — items on top of displayed furniture in the town

Static research only (no emulator). Legend: **DIS** = checked in raw disassembly (`tools/xr.py`),
**DC** = read in the decompile only, **INF** = inferred. Module addresses are not needed: everything
below is in the static executable.
Assumption (given): the parallel agent provides town layer-1 tile storage, i.e. `FUN_002feb00(map,x,y,1)`
returns a valid `u32*` for every town tile and `FUN_002fc994(map,item,x,y,1)` writes it. **Empty layer-1
words must be 0x00007FFE** (`FUN_002fcaf4` = `(id & 0x7fff) == 0x7ffe`), not 0.

## 1. Summary

- Indoors "Place" (command 0 with room flag 8) runs `0x19fb24` -> `FUN_00691754` -> `FUN_00692504`, which
  tries the facing tile on **layer 1 first**, then layer 0; on success the actor is spawned with
  `FUN_006904b4(placement)` and the actor itself writes the map (`FUN_00575824` -> `FUN_004e5924` ->
  raw `FUN_002fc994(...,layer)`) and the occupancy grid. Nothing in that chain is indoor-only except the
  one flag-8 branch test at **0x19a8cc** and the occupancy grid's layer-1 size.
- The parent/child link is made **at the child's creation** (`FUN_0056e24c` -> `FUN_00571d28` sets child
  +0x60c..+0x618, `FUN_0056fd94` adds the child to parent +0x61c[4]/+0x62c), from the layer-0 occupancy
  under the child. Room-independent. Moves re-write children at the new tiles in `FUN_00575fc4`.
- Cheapest route: keep today's Display (drop + hook K) for the floor; add a hook at 0x19a8cc that, in
  the village with PLACE_MODE set, asks `FUN_00691754` and takes the stock indoor branch only when the
  result is layer 1; mark the item at the `bl 0x6904b4` in 0x19fb24. No new spawn code is needed.
- Hard blockers in town: (a) layer-1 map storage (parallel agent); (b) the occupancy grid's layer 1 is
  16x16 and disabled for the village — replace it with a 64x80 grid in blob BSS via entry hooks on the
  three accessors and three resets; (c) **ItemIndoor.bin is not loaded in town**, so the top height is
  0.0 (item underground) — load it (1 instruction at 0x611488).
- Rendering: patch H draws from the logical matrix translation (+0x554/+0x564/+0x574 — correct for a
  linked child) but uses the child's own yaw +0x2e, which never changes while it rides a rotating base.
  Use parent yaw + child +0x60e for linked children.
- Pickup (hook L) must: write layer 1 / kind 1 / 0.0 into the record for a top item, and **refuse**
  (return 0, never fall to the stock leaf pickup) a base that carries items (`FUN_00750ed0`).
- fgobj never builds ground objects for layer 1 in town (layer-1 pass only when flag 8), so top furniture
  needs no leaf hiding. Keep the drop-onto-furniture gates closed (plain items on a table would be
  invisible outdoors).

## 2. Indoor mechanism (verified)

### 2.1 Command 0 -> place (DIS, 0x19a808..0x19a8fc)
```
0x19a838 mov r5, r0              ; r5 = Item* (pocket item, FUN_00724400(menu+0x1ec0, slot))
0x19a8c8 mov r0, #8
0x19a8cc bl  0x2f74e0            ; room flag 8?   <-- THE indoor/outdoor switch
0x19a8d8 beq 0x19a900            ; no -> drop (FUN_00596c64)
0x19a8e0 bl  0x30b654            ; item has a furniture kind?
0x19a8ec beq 0x19a900
0x19a8fc b   0x19fb24            ; indoor place
```
`0x19fb24` (DIS): `FUN_00691754(sp+4 = Placement out, Item* copy, 1)`; jump table on the result:
0 -> `bl 0x68f114` (button-state reset, no room test, DC), `bl 0x4e82b4(item)` (special items only),
**`0x19fbd4 bl 0x6904b4` with r0 = sp+4 (the placement)**, `FUN_002bf9cc(pockets, slot, 0x95bfdc empty)`,
sound 0x1000402, menu close; 1/2/3/4/5 -> menu messages 0xe/7/0xf/0x2d/0x2f in `[menu+0xdc]`.

### 2.2 Where to place (DIS/DC)
`FUN_00691754(out, item, arg)` = `FUN_00692504(out, item, &localPlayer.pos(+0x14), player.yaw(+0x2e), arg)`.
`FUN_00692504`: gates `FUN_004e7208` (patch M site 0x4e7220 already passes in the village) else
`FUN_005b4358(room,1)`; wall items -> `FUN_005b46a4` (wall items never reach here: patch I filters them).
Candidates c = 0..4 (0 = facing tile, 1 = own tile, 2/3 = +-45 degrees, 4 = wall), **inner loop layer 1
then 0** (`(code removed)`), 4 rotations each (`table 0x846e24 + (q+2)&3`).
Line of sight `FUN_00691b7c` is only applied on layer 0 (`(code removed)`).
So "on top" is chosen exactly when the facing tile has a free surface; otherwise the floor.

### 2.3 Validator, layer-1 rules (DIS 0x6931c0..0x693294)
For every footprint tile: tile exists (`FUN_002feb00(map,tx,ty,1)`), empty (`FUN_002fcaf4`),
terrain `FUN_00300298(tx,ty,0)` (the base's ground — passes), then:
```
0x6931f8 bl 0x4e9a28 (grid, tx, ty, 0)   ; base actor under the tile (layer-0 occupancy)   -> none: 4
0x693208 ldr r1,[sp,#0x6c] ; cmp #2 ; cmpne #3      ; placed item category (Item.bin +0x19>>4) 2/3
0x69321c ldr r1,[r1,#0x90] ; blx r1                  ; base idle (actor+0x5f8 == 2)
0x693230 bl 0x751d34 ; cmp r0,#1                     ; base category 1 (has a surface)
0x693248 ldr r1,[sb,#0x304] ...                      ; every tile on the same base (slot index)
```
On success `out` = {u16 id (mark kept), u16 flags&0x3fff, x, y, rot, **layer=1**, mode=1}.

### 2.4 Spawn of a top item (DC; DIS for the layer copy)
`FUN_0056ea04`: copies placement to +0x5e4..+0x5ec, **+0x7b4 = layer** (`(code removed)`),
+0x5f0 = Item.bin rec, **+0x5f4 = ItemIndoor rec (`FUN_00535a1c`)**. Position `FUN_005741e0`:
`if (+0x7b4 == 1) y = FUN_004e9fe8(x, y)`, which is
```
base = FUN_004e9a28(grid, x, y, 0);  if (!base) return terrain;  if (flat(base)) return terrain;
return FUN_00751d00(base) = base->+0x5f4 ? base.y(+0x18) + (s8)ItemIndoor[base][3] : 0.0f;  // DAT_00751d30 = 0.0
```
Then `FUN_00575824(actor, net, 0, 0, 0)` writes the footprint: for layer 1 the stored rotation is derived
from the actor's **logical** matrix (`FUN_007500c8` -> `FUN_00751a64`, not the render builder 0x750a48),
`(0,0,1)` transformed, `FUN_00565cc0` atan2, `FUN_00691598` (DIS 0x5759cc..0x575a50) — patch H does not
affect it. Map write `FUN_004e5924(room,x,y,layer,...)` (patch S makes it run in the village), occupancy
`FUN_004e9738(grid, actor, x, y, layer)`.

### 2.5 Parent/child link (DC)
- `FUN_0056e24c` (actor setup, vtable) calls `FUN_00571d28(child)`: if +0x7b4 == 1: base =
  `FUN_004e9a28(grid, childTile, 0)`, point = (child.x, base.y + ItemIndoor[base][3] (0.0 if none),
  child.z) in the base's inverse logical matrix -> child **+0x60c = base slot, +0x60e = child.yaw -
  base.yaw, +0x610/+0x614/+0x618 = local offset**. Then `FUN_0056fd94(child)`: base **+0x61c[4] = child
  slot (first free -1 entry), +0x62c += 1** (max 4 children).
- Logical matrix every frame (`FUN_00570950`): `FUN_00751a64(actor, actor+0x548)`; for a linked child =
  base matrix x local translation x yaw(+0x60e) (recursive). The child's own +0x14/+0x2e are never updated
  while it rides along (`FUN_005713c8` move end only resets children's cached tile +0x75c/+0x760).
- Unlink: destructor `FUN_00570f10` -> `0x571010 bl 0x56fee8` (unconditional, DIS) removes the child from
  the base list; `FUN_00572530` (vtable) clears the child side.

### 2.6 Move/rotate a base with items (DC)
- Can-move `FUN_00576280`: every footprint tile's layer-1 occupant must be idle
  (`0x5763e4 bl 0x4e9a28 (grid,x,y,1)`, `ldrb [r0,#0x5f8]`, DIS).
- Commit `FUN_00575fc4`: `FUN_00576b10(base,1,1)` — for each layer-0 tile `FUN_004e6f74(...,layer 0,
  clearLayer1=1)` also clears the **layer-1 tile at the same spot** (0x4e70f4..0x4e710c) and unregisters
  the layer-1 occupancy (`FUN_00576b10`, which unregisters it through
  `FUN_004e9894`); then `FUN_00575824(base,...)` and, for each of the 4 child slots,
  `FUN_00575824(child,1,delta,rot,1)` (new layer-1 tile + occupancy). With real layer-1 storage the
  `0x4e7118` exit (patched by W) no longer triggers anyway.
- Links persist after the move.

### 2.7 Pickup order (DIS 0x692314..0x692364)
Target search `FUN_00690fb8` tries layer 1 before layer 0 per candidate; in `FUN_00692160` an actor is
accepted only if `(idle || flag) && FUN_00750ed0(actor) == 0` (`FUN_00750ed0` = "a layer-1 tile of my
footprint is non-empty"). So: Y on a table with a lamp takes the lamp; the table itself is never a pickup
target while it carries something (silently -1 indoors). Record for a layer-1 hit: +0x14 = 0.0
(`vldr s16 =0.0` at 0x692318), +0x18 layer 1, **+0x19 kind 1** (state 0x43 then uses anim 0xa6).
The top actor's destructor (state 6) calls `FUN_00576b10(self,1,0)` with its own layer 1 -> clears the
layer-1 tile and its layer-1 occupancy only.

## 3. Every gate that blocks layer 1 in the town

| # | gate | address | town effect | fix | conf. |
|---|---|---|---|---|---|
| G1 | layer-1 map storage | `FUN_006a6408` 0x6a64d8 `mov r2,#0 ; bl 0x57bc20` | `FUN_002feb00(...,1)` = NULL | parallel agent | high |
| G2 | occupancy grid layer 1 = 16x16 at grid+0x1400, grid is full (0x9c7ad4..0x9c8fd4, the grab record follows at 0x9c8fd4) | `FUN_007457e8` (read), `FUN_004e9738` (register), `FUN_004e9894` (unregister); resets `FUN_004e9dc8`, `FUN_004e1204`, `FUN_004e74d8`; mapping `FUN_004e960c` (village row=y-16, col=x-16, layer-1 bound <0x10) | every layer-1 lookup -1 | entry hooks into blob, 64x80 = 0x1400-byte grid in blob BSS (section 4.2) | high (grep of all decompiles for `+0x1400`) |
| G3 | max layer `FUN_005b41e8` = 0 for flag-0x20 rooms | called only from 0x745804, 0x4e9760, 0x4e98bc (DIS `callers`) | the 3 accessors refuse layer 1 | none needed if the hooks of G2 handle village layer 1 before the stock code | high |
| G4 | ItemIndoor.bin not loaded | 0x611488 `bl 0x2f74e0` (flag 8) -> r6 -> 0x6114c4 `orrs r2,r6,r4` | top height 0.0 (`FUN_00751d00`, and `FUN_00571d28` reads base+0x5f4 directly) -> lamp spawns/rides at y=0 | 0x611488 -> FLAG8OR4 cave (village). 29,664 bytes from StageHeap | high (code); side effects medium (4.3) |
| G5 | place branch | 0x19a8cc `bl 0x2f74e0` (flag 8) | town always drops | hook (4.1) | high |
| G6 | drop onto furniture | `FUN_004e36c0` 0x4e36d8; `FUN_005985c4` 0x598664, 0x5987b8 (all mask 8) | plain items never land on tables | **leave closed** (fgobj draws no layer-1 objects in town: `FUN_0059a420` runs the layer-1 pass only when byte `0x94ee4c+2` = room flag 8, set at 0x59d57c; and hook K is layer-blind) | high |
| G7 | target search layer 1 first | `FUN_00690fb8`/`FUN_00692160` | layer 1 always empty | fixed by G1+G2, no patch | high |
| G8 | move test layer-1 occupants | `FUN_00576280` 0x5763e4 | always "no child" | fixed by G2 | high |
| G9 | load scan | `FUN_0068fbf0`: layer loop outermost (`(code removed)`, layer passed as 6th arg via `strd r6,r7` at 0x68ff94), so all bases spawn before any child; filter F at 0x68ffa8 | layer-1 items need mark+ISFTR to pass F | none if top items carry PLACED_MARK (recommended) | high (DIS for F site, DC for loop order) |
| G10 | hook L | cave PICKHOOK (0x67824c) | writes layer 0/kind 0 for any actor; fallback via layer-0 occupancy would pick a base that carries items and run 0x43 on it | 4.5 | high |
| G11 | hook K delete loop | SETHOOK (0x168868) | deletes every non-mode-3 actor whose position tile == written tile, ignoring layer: a stock write on a base tile also kills its top items (their layer-1 words then outlive them) | compare actor +0x7b4 with the layer argument | high |
| G12 | patch H yaw | MTXHOOK (0x750a48) | linked child keeps its own +0x2e while the base rotates | 4.4 | high (DC) |

## 4. Implementation (pseudo-C for the blob; hooks are 1-word `b`/`bl` patches in build_mod.py)

Helpers: `village()` = `FUN_002f74e0(0x20, FUN_002f74c8())`; `MAILBOX 0x944e00`, PLACE_MODE = +0x40;
`slots = (Actor**)0x9c7a14`; `isftr(id)` = `(id & 0x7fff) - 0x29df <= 0x6ec`.

### 4.1 Place on top (G5) — two hooks, no new spawn code
```c
/* 0x19a8cc: bl 0x2f74e0 -> bl shim; shim: mov r2, r5 ; b c_place_gate   (r5 = Item*) */
int c_place_gate(u32 mask, u32 room, u16 *item) {
    int r = FUN_002f74e0(mask, room);              /* stock flag-8 test */
    if (r || !village() || !U32(MAILBOX+0x40) || !isftr(item[0])) return r;
    u8 out[12];
    if (FUN_00691754(out, item, 1) != 0 || out[7] != 1) return 0;   /* floor -> today's drop route */
    U32(MAILBOX+0x40) = 0;                          /* PLACE_MODE consumed: K must not spawn */
    return 1;                                       /* -> 0x30b654 -> b 0x19fb24 (stock indoor place) */
}
/* 0x19fbd4: bl 0x6904b4 -> bl c_place_spawn  (r0 = placement) */
int c_place_spawn(u8 *pl) {
    if (village()) *(u16 *)pl |= 0x8000;            /* PLACED_MARK on top items too: F, L, V work unchanged */
    return FUN_006904b4(pl);
}
```
0x19fb24 calls `FUN_00691754` again in the same frame with the same inputs -> same layer-1 result (INF:
nothing between the two calls changes map/actors). Stock code then removes the pocket item, plays
0x1000402 and closes the menu, exactly as indoors. Optional later: drop the `out[7] != 1` test to route the
floor case through the indoor placement too (removes the drop and the leaf flash, faces the player,
tries 4 rotations) — but that skips the drop's extra checks (`FUN_006140b8` line/height, locked tiles,
other players), so only after a test on slopes/cliffs.

### 4.2 Town layer-1 occupancy grid (G2/G3)
```c
static u8 L1[64*80];                                 /* blob BSS, 0x1400 bytes */
static int l1_idx(int x, int y) { unsigned c = x-16, r = y-16; return (c < 80 && r < 64) ? r*80+c : -1; }
static int slot_of(void *a) { int n = FUN_005b42fc(FUN_002f74c8()); for (int i=0;i<n && i<0x30;i++) if (slots[i]==a) return i; return -1; }

/* entry 0x7457e8 (push {r4-r7,lr}): shim -> if (r3==1 && village()) b c_l1_get; else displaced + b 0x7457ec */
int c_l1_get(u8 *grid, int x, int y, u32 layer) {
    int i = l1_idx(x, y); if (i < 0 || L1[i] == 0xff) return -1;
    void *a = slots[L1[i]];                          /* defensive: stale cell -> empty */
    if (!a || *(u8 *)(a+0x7b4) != 1) { L1[i] = 0xff; return -1; }
    return L1[i];
}
/* entry 0x4e9738 (push {r4-r8,sb,lr}); layer = 5th arg [sp] at entry */
int c_l1_set(u8 *grid, void *a, int x, int y, u32 layer) {
    void *map = FUN_006a5e34(); int i = l1_idx(x, y), s = slot_of(a);
    if (!map || i < 0 || s < 0 || !FUN_007529d8(map, x, y)) return 0;
    L1[i] = s; return 1;
}
/* entry 0x4e9894 (push {r4-r8,sb,sl,lr}) */
int c_l1_clr(u8 *grid, void *a, int x, int y, u32 layer) { /* same tests */ L1[i] = 0xff; return 1; }

/* resets: entry 0x4e9dc8 (push {r4-r8,lr}), 0x4e74d8 (push {r4-fp,lr}),
   0x4e1204 (ldr r0,[pc,#0x98] = 0x9529d4 -> shim must do `ldr r0,=0x9529d4 ; b 0x4e1208`) */
void c_l1_reset(void) { memset(L1, 0xff, sizeof L1); }   /* shim: push {r0-r3,lr}; bl; pop; displaced; b entry+4 */
```
Note the stock village mapping really is row = y-16, col = x-16 with 80 columns (`FUN_004e960c`, DIS
`FUN_00613718`: `sub r1,#0x10; cmp #0x40; sub r0,#0x10; cmp #0x50`). The stock 16x16 layer-1 bytes stay
unused in the village (no change to the BSS layout).

### 4.3 ItemIndoor.bin in town (G4)
`put(0x611488, bl FLAG8OR4)` (village via the existing cave). Side effects (all = indoor behaviour, so
desired, but each needs a look in the test): flat pieces (ItemIndoor byte 4 bit 2: rugs) skip collision
registration (`FUN_005761c8`) and become walk-over; `FUN_004e9fe8` flat-base -> terrain;
`FUN_00750eb4` (byte 4 bit 3) on/off behaviour; mode-2 held preview scale; other `FUN_00535a1c` callers
0x4e4944, 0x76ab08, 0x768cfc, 0x768d84 not read (INF: harmless). Alternative without loading: hook
`FUN_00751d00` AND patch the direct read in `FUN_00571d28` with a blob height table — more work.

### 4.4 Render matrix for linked children (G12)
```c
/* MTXHOOK body, now in C: */
s16 yaw = *(s16 *)(a+0x2e);
s16 ps = *(s16 *)(a+0x60c);
if (ps >= 0 && ps < 0x30 && slots[ps]) yaw = *(s16 *)(slots[ps]+0x2e) + *(s16 *)(a+0x60e);   /* one level is enough: bases are never children */
FUN_0052e294(out, &(Vec3){a[0x554], a[0x564], a[0x574]}, yaw);
```
+0x554/+0x564/+0x574 (row-major translation of the logical matrix at +0x548) are already parent x local
for a child (DC `FUN_00751a64`), so position and height follow the base; only the yaw is wrong today.

### 4.5 Pickup (G10)
```c
/* in hook L after the actor is known: */
if (*(u8 *)(a+0x7b4) == 0 && FUN_00750ed0(a)) return 0;   /* base carries items: refuse, NEVER fall to FUN_00660a4c */
if (*(u8 *)(a+0x7b4) == 1) { rec[0x14] = 0.0f; rec[0x18] = 1; rec[0x19] = 1; }   /* else 20.0f, 0, 0 as today */
```
The `FUN_00691210` path never returns a base with items (2.7); the occupancy fallback does, hence the
test. Better fallback: query layer 1 first at the front tile (`FUN_004e9a28(grid,x,y,1)`), then layer 0.
The rest of L (mark cleared at +0xbb0/+0xbb4, pockets-full message, state 0x43) is unchanged; the
destructor clears the layer-1 tile (patch S path) and the hook-4.2 grid cell.

### 4.6 Hook K (G11)
In the delete loop skip actors with `+0x7b4 != layer` (layer = r2 at entry, `[sp,#8]` after K's push).
If a layer-0 write does hit a base with children (+0x62c > 0), also delete the children (their slots in
+0x61c[4]) so no child keeps a dangling +0x60c (slot reuse would make it follow another actor).

## 5. Ordered plan (smallest working slice first)

1. **Lamp on a table, RAM only** — needs: parallel agent's layer-1 RAM buffer (no save yet), 4.2 grid,
   4.3 ItemIndoor, 4.1 two hooks. Test: Display a table, face it, Display a lamp (category 2/3, e.g. any
   lamp). Expect: no drop animation, lamp pops on the table top at the right height; map layer 1 word
   `id|0x8000` at the table tile; `L1[(y-16)*80+x-16]` = lamp slot; lamp +0x60c = table slot, table
   +0x62c = 1.
2. **Persistence** — parallel agent's save of layer 1; reload: scan spawns layer 0 then layer 1 (G9), the
   lamp relinks via `FUN_00571d28`. Check height and +0x60c after reload.
3. **Pickup** — 4.5. Y facing the table: lamp first (anim 0xa6, state 0x43), then the table. Y on a table
   with items from a side tile: nothing happens (indoor behaviour).
4. **Move the base** — 4.4 + verify push/pull/rotate: lamp rides along, after commit the layer-1 word is
   at the new tile and the old one is 0x7FFE, lamp re-registered in L1; refused while the lamp is not idle.
5. **Hardening** — 4.6, stale-cell guard in `c_l1_get`, orphan layer-1 words with no base at load (they
   spawn at terrain height via `FUN_004e9fe8` no-base branch — decide: keep or clean in the 60-frame sweep).

## 6. Verified vs inferred

DIS: 0x19a808 branch and 0x19fb24 flow incl. result table; validator layer-1 block 0x6931c0..0x693294;
grid address 0x9c7ad4 and slot array 0x9c7a14 (literal pools 0x4e0cb8, 0x4e9a74); `FUN_00613718`;
callers of `FUN_005b41e8`; entry instructions of all hook sites; ItemIndoor loader 0x611470..0x611508;
`DAT_00751d30` = 0.0f; layer-1 rotation code 0x5759cc..0x575a50; target-search accept test
0x692314..0x692364; destructor 0x570f10..0x571020; fgobj mode byte 0x94ee4c+2 = flag 8 (0x59d57c) and
the layer-1 pass in `FUN_0059a420` (0x59a498 `mov r3,#1`); drop gate sites 0x4e36d8/0x598664/0x5987b8;
move-test layer-1 read 0x5763e4.
DC only: `FUN_0056ea04`, `FUN_005741e0`, `FUN_00571d28`, `FUN_0056fd94`, `FUN_00751a64`, `FUN_00575824`,
`FUN_00575fc4`, `FUN_00576b10`, `FUN_00750ed0`, `FUN_0068fbf0` loop order, `FUN_00570950`.
INF: the second `FUN_00691754` call in 0x19fb24 returns the same layer-1 placement; process creation
order guarantees the base exists/registered before a child's setup on load (same as indoors);
side effects of loading ItemIndoor.bin in town; menu messages 1..5 exist in town (only reached on
failure, which 4.1 never routes).

## 7. Open questions (live)

1. Step 1 test above; also read lamp actor +0x18 vs table +0x18 (difference = ItemIndoor[table][3]).
2. With ItemIndoor loaded: does a rug (flat) become walk-over in town and does anything else change?
3. Rotate a table carrying a lamp with 4.4 off, then on: lamp yaw during and after.
4. Display a 2-tile item category 2/3 onto a 2-tile table (both tiles same base) — layer-1 filler
   0x7FFC handling in the parallel agent's save.
