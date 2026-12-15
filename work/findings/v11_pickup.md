# v11_pickup — replacing the outdoor pickup hook with the indoor pickup (player state 0x43)

Static only. "V" = verified in raw disassembly (tools/xr.py on code.bin, capstone on
work/mods/Indoor_00b08000.bin, static.crs import table). "I" = inferred.
Scratch: `work/findings/scratch_v11_pickup/` (`pickhook_v11.s` = the assembly of section E, `md.py` = module disassembler).

## 1. Summary

- State 0x43 has no room test at all and uses nothing indoor-only; with patches A, S (and T for rug/wall
  animations) it should run in town. Floor pieces use animation 0x25, the same one the outdoor pickup uses.
- The record at player+0xba4 can be filled by hand from the actor in 13 instructions; it is simpler and more
  correct outdoors to ALWAYS fill it by hand (the game's own fill goes through the patched matrix builder for
  rug/wall types and would store a drum-space position).
- `FUN_006ba118` keeps flags & 0x3fff and never clears ID bit 15: the mark must be cleared at player+0xbb4.
  Clear it at +0xbb0 too (free, and the display item is passed to the held-item drawing code).
- The actor path (state 6 -> self delete -> destructor -> `FUN_00576b10(actor,1,0)`) clears anchor, fillers and
  occupancy in town. It does NOT reach 0x4e7118 (clearLayer1 argument is 0) and does NOT call `FUN_0059e65c`;
  the frame sweep is what removes the stale leaf object.
- 0x4e7118 matters for push/pull (the only caller with clearLayer1 = 1). `beq 0x4e7138` is register-safe.
- Pockets full: `FUN_0067f0c8(player, 0x18, 0, pos)` is static, room-independent code; "SYS_Player" is also
  used by other static player states. Stock outdoor "full" handling is the hold/swap flow and needs the
  item to be a plain map item, so it cannot be reused without the old tile rewrite.
- Existing patch L has a latent stack overflow (harmless today, see A.4).
- Proposed hook: 103 instructions + 1 literal = 416 bytes (current L = 312). Cave use today is 0x6ec of 0x850.

## A. The target record and `FUN_00691210`

### A.1 Call chain and prototypes (V)

- `int FUN_00691210(Rec* r0, int flag r1)`: `p = FUN_005c33cc(4,0)` (local player; 0 -> return -1), then tail-calls
  `FUN_00690fb8(rec, &p->pos (p+0x14), u16 yaw (p+0x2e), flag)`.
- `FUN_00690fb8`: gate `FUN_004e24e4() != 0 -> -1` (s8 at 0x9529d5). Loop candidate c = 0..4, inside it
  layer = 1 then 0 (c == 4 only layer 1). Player tile = `FUN_003171b4(&x,&y,pos)`; c == 1 is the own tile; otherwise
  `dir = ((yaw>>12) + tbl846cb0[c]) & 0xf` with tbl = {0, -, +2, -2, 0}; offset = table 0x846cbc[dir] (8 neighbours,
  45 degree sectors; c == 4 uses 0x846d3c = two tiles away). Calls
  `FUN_00692160(rec, tx, ty, layer, [sp]=Vec3* playerPos, [sp+4]=u16 yaw, [sp+8]=c, [sp+0xc]=flag)`; a result != -1 is returned.
  After both layers of c == 0: if the tile at the player's front point (`FUN_005c2730`) has no furniture actor but a
  non-empty item (`FUN_002fcb10` or `FUN_00768174`), it fills the record with that item and returns **-3 at once**
  (candidates 1..3 are never tried).
- Returns: >= 0 actor slot index; -1 nothing; -2 plain item on layer 1; -3 plain item on the floor.

### A.2 What `FUN_00692160` writes on success (V, 0x692368-0x692414)

| rec off | player off | type | value |
|---|---|---|---|
| +0x00 | 0xba4 | Vec3 | first tile centre `FUN_006a5f0c` = (tx*32+16, 0, tz*32+16), then overwritten by `FUN_00751410(actor,&pos,0)`: normal pieces = actor +0x554, +0x564, +0x574 (world position); rug/wall types (`FUN_00748534`) = translation of the matrix built by `FUN_00750a48` (in town: patch H -> drum space, i.e. wrong) |
| +0x0c | 0xbb0 | u16 id, u16 flags | copy of actor+0x5e4 (`FUN_00751058` returns actor+0x5e4; `FUN_002fc8e8` copies two u16) |
| +0x10 | 0xbb4 | u16,u16 | `FUN_006ba614(buf, actor)`: copy of actor+0x5e4, then falls through into `FUN_006ba62c(buf)` (variant -> base; it preserves ID bit 15) |
| +0x14 | 0xbb8 | float | 0.0; 20.0 (0x41a00000) when layer == 0 |
| +0x18 | 0xbbc | u8 | layer |
| +0x19 | 0xbbd | u8 | kind: 2 if c == 4; else 1 if `FUN_00751d34(actor) == 4` (item record byte 0x19 >> 4 == 4) or layer == 1; else 0 |
| return | 0xba0 (stored by the Y handler) | int | `FUN_007455cc(FUN_004ea048(), actor)` |

On failure (-1) nothing is written.

### A.3 Recipe to fill it from an actor pointer (V for every source; the hook in E uses exactly this)

```
rec = player + 0xba4                       ; add r7,r4,#0xb00 ; add r7,r7,#0xa4
rec[0x00] = *(u32*)(actor+0x554) ; rec[0x04] = *(actor+0x564) ; rec[0x08] = *(actor+0x574)
item      = *(u32*)(actor+0x5e4) & ~0x8000 ; rec[0x0c] = item ; rec[0x10] = item
FUN_006ba62c(rec+0x10)                     ; in place, r0 = Item*, returns 1
rec[0x14] = 0x41a00000 ; *(u16*)(rec+0x18) = 0          ; layer 0, kind 0
*(int*)(player+0xba0) = FUN_007455cc(FUN_004ea048(), actor)   ; -1 if the actor is not in the slot array
```
- `FUN_004ea048()`: `ldr r0,[pc]; bx lr` -> constant slot array (touches r0 only).
- `int FUN_007455cc(Actor** arr r0, Actor* r1)`: push {r4-r6,lr}; ordinary AAPCS clobbers.
- `FUN_006ba62c(Item* r0)`: push {r4,lr}; calls `FUN_005361a8`, `FUN_006b9858`; AAPCS clobbers.
- All of the above may clobber r0-r3, ip, lr only (no VFP callee-saved use seen).
- Optional fidelity (5 instr): `mov r0,r6; bl 0x751d34; cmp r0,#4; moveq r0,#1; strbeq r0,[r7,#0x19]`
  (type 4 = wall-hung pieces; kind 1 picks animation 0xa9 instead of 0xaa).

### A.4 Every gate that can give < 0 in town (V unless marked)

1. `FUN_005c33cc(4,0)` == 0 (no local player, or player state byte +0x1a9 == 0).
2. `FUN_004e24e4()` != 0 (s8 0x9529d5; writers not traced — I: a furniture-manager lock).
3. Distance (XZ) from the player to the **candidate tile centre** > limit: `0x94f330[layer]`, set by static init
   0x785624: layer 0 = 32*1.5 = **48.0**, layer 1 = 49.6 (+32 for c == 4).
4. Occupancy `FUN_004e9a28(grid,x,y,layer)`: `FUN_007457e8` -> `FUN_005b41e8(room)` = 0 for flag-0x20 rooms, so layer 1
   always yields none in town; layer 0 uses the village mapping. Layer-1 item lookups return NULL (`FUN_0075281c`:
   layer pointer 0 -> 0), so no -2 and no "items on top" refusal in town.
5. Layer 0 only: line of sight `FUN_00691b7c(playerTile, candTile)`. |dx|+|dy| <= 1 -> pass. Diagonal: two collision
   sweeps (`FUN_00614a64`, 15.0, mask 0xf via `FUN_0075dc00`) from the player tile centre to (candX, playerY) and to
   (playerX, candY); fails only if **both** are blocked.
6. Rug/wall types only (`FUN_007500b4` -> `FUN_00748534`: record byte 0x19 >> 4 is 4 or 5): the player must face the
   piece's front quadrant and stand in front of it (0x692254-0x6922ec). Item.bin: couch 0x2B93 is type 0, size 1; daruma
   and pot type 2 — not affected. 119 of the 1773 furniture items are type 4/5.
7. Actor not idle (vtable+0x90 = `FUN_007513fc`, +0x5f8 != 2) -> -1. (`orrs r0,r0,sl; beq fail` at 0x692334.)
8. `FUN_00750ed0(actor)` != 0 (items on top). **Correction to pickup_and_grab.md: this test IS applied with flag 0.**
   In town it always returns 0 (gate 4).
9. -3 short cut described in A.1.

No gate depends on room flags 8/4/0x20 except through 4. I found **no static reason** why a type-0 1x2 couch would be
refused from one side when the occupancy fallback succeeds: both use the same grid, and candidates 0/2/3 cover the
three tiles a point 12.0 ahead can fall in. Remaining suspects need a live look: gate 3 (48.0) and gate 5.

Latent bug in current patch L (V): it passes `sp+8` as the record with only 0x14 bytes below the saved registers.
`FUN_00692160` / the -3 path write rec+0x14 and rec+0x18/0x19 = the stacked r4 and low half of r5. Harmless only
because `FUN_00677fd8` does not use r4/r5 after 0x67824c. The new hook passes player+0xba4.

## B. State 0x43 in town

Table entry 0x843d88 (static.crs imports, V): enter seg0+0x52d88 = 0xb5af08, update seg0+0x5188c = 0xb59a0c,
exit seg0+0x51d60 = 0xb59ee0 = `bx lr`. Import thunks resolved from the dump (V).

Enter 0xb5af08 (V): only gate is player+0x171 bit 5 (locally controlled).
- `FUN_002fc934(tmp, player+0xbb0)`; `r = FUN_00303acc(tmp)`: `FUN_005361a8` -> `FUN_00768da0` (`bic #0x8000`, id-0x2000
  < 0x172b), `FUN_007486dc` (kind 1..0x55), then `FUN_00748534` -> **0 or 1 only**. A marked ID gives the same result.
- anim = u16 table 0xb69ee6[r*6 + kind*2] = {0x25,0xa6,0xa7 / 0xaa,0xa9,0xa9} -> `FUN_0068db1c`. kind is 0..2, so the
  index is always valid. 0x25 = the stock outdoor pickup animation; 0xaa/0xa9 need the Indoor pack (patch T) (I).
- player+0x99c..0x9a4 = rec pos. Facing +0x9a8: kind 0 and r 0 and (`FUN_0030b654(item)` == 0 or `FUN_00768d60(item)`
  != 0) -> current yaw; else `FUN_0057ba08(player+0x14, player+0x99c)` (angle to rec pos). So rec pos must be a
  real world position.
- `FUN_00651874(player)`.

Update 0xb59a0c (V): `FUN_006547e4` (turn to +0x9a8), frame = `FUN_0070acac(player+0x1b4,0)`, key table 0xb69ef2
(5 bytes per row: kind 0 = 00 06 0d 07 10, kind != 0 = 03 09 0f 0c 16), `FUN_00653258(player, player+0x99c, &item(+0xbb0),
row+1, FUN_00681214(), 0xae5658, 1, frame)` (held-item motion, shared with outdoor states 0x93 etc.). When
`FUN_0070acd0(anim, 0, row[0])`: copy +0xbb4 -> tmp; if +0xba0 >= 0 `FUN_004e19d4(idx,0,0)`; `FUN_006ba118(tmp)`;
if != 0 `FUN_0064f314(player,tmp)`. Sound 0x1000557 at frame 22 (20 for anims 0x25/0xa9); anim end ->
`FUN_0067c674(FUN_0067a478(), player, 0)` (idle).
Fields read: +0xba0, +0xba4..0xbac (enter only), +0xbb0, +0xbb4, +0xbbd. No room id / room flag / +0x174 test in
enter, update, `FUN_00653258`, `FUN_0068db1c`, `FUN_006547e4`, `FUN_00651874`, `FUN_0064f314`, `FUN_002bf814`,
`FUN_006ba118` (grep + disassembly). No indoor-only object is touched.

Item values:
- `FUN_006ba118` (V, 0x6ba118): `flags &= ~0xc000` (keeps & 0x3fff); every `bic #0x8000` is on a temporary; the
  ID is rewritten only for ID <= 0xfd, category 0x3f, ID 0x2000 or the `FUN_006ba62c` variants (which keep bit 15).
  Returns 1 only if `(id & 0x6000) == 0x4000` or `FUN_00536214` flag byte1 bit 4 (same test as `FUN_00769840`).
- `FUN_0064f314` (V): `FUN_002fe8a8(player[0x1ac]) + 0x6bd0` -> `FUN_002bf814(inv, &item, 0, flag)`: adds exactly the 4 bytes.
- So **player+0xbb4 must hold ID without bit 15** (flags may keep rotation bits; they are stripped).
- player+0xbb0 may keep the mark for `FUN_00303acc`, `FUN_0030b654`, `FUN_00768d60` (all mask). It is also handed to
  `FUN_00653258` -> `FUN_006507e8` (held item); not traced, so clear it there too (I: safer; costs nothing).

Verdict: works in town (V for the code path; I for animation data being present for 0xa6/0xa7/0xa9/0xaa).

## C. Actor side

1. `FUN_004e19d4(idx, 0, 0)` (V): `0 <= idx < FUN_005b42fc(room)` (<= 0x30), actor = 0x9c7a14[idx]; `FUN_0057456c`
   (sound handle vt+0x1c); `room == 0x2b` at 0x4e1a2c -> `FUN_0061402c` (not town); `FUN_005708e8(actor)` ->
   enter table 0x83e604[6] = `FUN_0057278c` (vt+0xf4 = `bx lr` for base AcFtr; sound 0x1000951 / 0x1000953 on +0x300)
   -> +0x5f8 = 6. No room-flag gate.
2. State update is dispatched unconditionally in `FUN_00575d4c` (table 0x83e66c, [6] = `FUN_00571ee8`).
   `FUN_00571ee8`: scale +0x2ec -> 0 by 1/7 per frame; effect 0xd4 once (bit 0x100 of +0x764) at `FUN_00751410` pos;
   gates 0x571f58 (room 0x2b), 0x571f6c (flag 0x10000000), 0x571fb4 (room 0x2b) only shift the effect position;
   when scale ~ 0 -> `FUN_005204b0(self)`. Whether effect 0xd4 is drawn at the right place in drum space: I/unknown.
3. `FUN_00570f10` = vtable slot 0x84 (V). For state 6: 0x570ff8 flag 8 -> `blne 0x14fc2c` (ModuleFtr clean-up,
   **skipped in town**, known open point); 0x571018 state 6/7; mode != 2; map != 0; 0x5710f0 flag 0x40 (no);
   record byte 0xa == 0x48 (special category -> `FUN_00576b10(self,0,0)`); 0x57112c flag 0x1000 (town 0x26: no) ->
   **0x571394 `FUN_00576b10(self, 1, 0)`**.
4. `FUN_00576b10(actor, r1 = net, r2 = clearLayer1)` (V): skips if +0x764 bit 13 or mode 2; tile list from
   `FUN_007500c8`; per tile: if mode != 3 and `FUN_0076a028(tileItem)` (**true for ID 0x7ffc and for furniture**)
   -> `FUN_004e6f74(room, x, y, layer, s8 +0x7a3, Item*, clearLayer1, net)`; then always `FUN_004e9894` (occupancy
   off; gate `FUN_005b41e8(room) < 2`, fine in town); layer-1 occupancy only if clearLayer1.
5. `FUN_004e6f74`: 0x4e6f94 flag 8 (**patch S**); 0x4e6fb4 room == current -> current map; size `FUN_00305570`,
   rotation `FUN_0076936c` (flags >> 14) of the tile's item; for each footprint entry (tables 0x9529fc[size][rot],
   entry 0 is always (0,0)): raw set of the empty item 0x95bfdc (`FUN_002fc994`), `FUN_00319aa4`.
   No other flag-8 / room gate on the path.

Result for pickup (clearLayer1 = 0): `ldr r0,[sp,#0x60]; cmp r0,#0; beq 0x4e7148` skips the whole layer-1 block, so
**0x4e7118 is never reached**; all footprint entries are set to the empty item (anchor and 0x7ffc fillers; fillers are
additionally handled by their own `FUN_004e6f74` call), occupancy is cleared for every footprint tile. The empty item
constant 0x95bfdc is runtime-initialised (I: 0x7ffe — live-confirmed earlier for moves, which use the same code).
**`FUN_0059e65c` is not called** on this path, so nothing refreshes fgobj; the frame hook's sweep ("tile u32 differs
from the object's item -> `FUN_0059e65c(x,y,0)`") is what removes the leaf object. Hook K is not involved (raw setter).
End of function: net != 0 and `FUN_00300904()` -> packet 0x50 (`FUN_006249b0`); offline nothing.

### 0x4e70e0-0x4e7160 (r4 = entry index, r5 = size|rot<<8, r6 = layer, r7/r8 = x/y of the call, sb/sl = entry tile x/y, fp = 0x9529fc)

```
4e70b4 bl 0x2fc994            ; layer-r6 tile (sb,sl) := empty        (r0 == 0 -> 0x4e71ec exit)
4e70dc bl 0x319aa4            ; (sb, sl, r6, s8 arg, room) bitmap bit
4e70e0 ldr r0,[sp,#0x60]      ; clearLayer1 (r2 of FUN_00576b10)
4e70e4 cmp r0,#0
4e70e8 beq 0x4e7148           ; pickup/destructor (0): skip layer-1 block
4e70ec cmp r6,#0
4e70f0 bne 0x4e7148           ; only when clearing layer 0
4e70f4 mov r0,#1
4e70f8 str r0,[sp]            ; layer 1
4e70fc ldr r1,=0x95bfdc       ; empty item
4e7100 ldr r0,[sp,#0x18]      ; map
4e7104 mov r3,sl
4e7108 mov r2,sb
4e710c bl 0x2fc994            ; layer-1 tile := empty -> returns 0 in town (layer 1 = NULL)
4e7110 cmp r0,#0
4e7118 beq 0x4e71ec           ; EXIT: skips everything below AND the rest of the loop AND the net packet
4e711c ldr r0,[sp,#0x24]      ; room
4e7120 ldr r3,[sp,#0x58]
4e7124 mov r2,#1
4e7128 str r0,[sp]
4e712c mov r1,sl
4e7130 mov r0,sb
4e7134 bl 0x319aa4            ; layer-1 bitmap bit
4e7138 mov r2,#1              ; <- proposed target; needs only sb, sl (callee-saved, set at 0x4e706c / 0x4e70a8)
4e713c mov r1,sl
4e7140 mov r0,sb
4e7144 bl 0x59e65c            ; fgobj: drop the tile's objects (incl. moving) and rebuild
4e7148 and r0,r5,#0xff        ; loop tail: uses r4, r5, fp only
4e7150 ldrlo r0,[fp,r0,lsl #2]
4e7154 add r4,r4,#1
4e7158 ldrblo r0,[r0,#0x10]   ; entry count
4e7160 cmp r0,r4 ; bhi 0x4e7034
```
- Who reaches it: only `FUN_00575fc4` (0x57606c, `FUN_00576b10(actor,1,1)`), called from actor state enters 3, 4, 5
  = every push/pull commit. Callers 0x56fbc4, 0x57652c, 0x571144/64 pass 0; 0x571394 passes (1,0).
- What the exit skips in town: for the current tile the layer-1 `FUN_00319aa4` (irrelevant) and **`FUN_0059e65c(x,y,1)`**;
  for the remaining footprint entries their layer-0 clear (still done by the per-tile calls from `FUN_00576b10`,
  because entry 0 = self and fillers pass `FUN_0076a028`); the net packet 0x50. So today: no orphan, but no fgobj
  refresh on a move = the stale leaf the sweep cleans up.
- `0x4e7118: beq 0x4e7138` (0x0A000006) is correct: the code at 0x4e7138 reads no r0-r3/flags/stack state, all loop
  registers are intact. Effect: fgobj refresh of every vacated tile at move time, remaining entries cleared in the
  same call, packet sent when online. It does nothing for pickup.

## D. Pockets full

Indoor sequence as ARM (V, 0x677ff8-0x678020, 0x6780a0-0x6780b4, 0x678114-0x678124):
```
ldrb r0,[player,#0x1ac]     ; u8 player index
bl   0x2fe8a8               ; -> player data*, 0 if none
cmp  r0,#0
addne  r0,r0,#0x6000
addsne r0,r0,#0xbd0         ; pockets: 16 x Item(u32)
beq  notfull
bl   0x7241b0               ; r0 = first free slot, -1 if none (full = r0 < 0)
...
add  r0,player,#0x800 ; add r0,r0,#0x3b4 ; bl 0x769840   ; r0 = Item* (+0xbb4); 0 -> pick up anyway (item is not stored)
...
mov r0,player ; mov r1,#0x18 ; mov r2,#0 ; add r3,sp,#8 ; bl 0x67f0c8
```
- `FUN_0067f0c8(player r0, u8 msg r1, u8 file r2, Vec3* r3 or 0)`: writes the state-argument block
  (`FUN_00656c20`): +0xe = file, +0xf = msg, +0x10.. = pos*4 as 3 x s16; tail-calls `FUN_0064d0b8(player, 0x29, block, 0)`.
  r3 == 0 uses the static vector 0xae5658. The game passes {rec.x, rec.y + rec[0x14], rec.z}; state 0x29's update
  only uses it as a look-at point (`FUN_001ac668(player+0x1b8, &v, 2, 8, 0xc)` when non-zero). Passing the record
  itself (r3 = player+0xba4) is valid.
- State 0x29 (all static): enter 0x6869d4 = `FUN_002faa58(player+0x68, 1, 0x94df94[file], msg, ...)` with
  0x94df94 = {"SYS_Player", "SYS_Error", "SYS_Get_Badge"}; update 0x67fdf0 waits for `FUN_00723ad4`; exit empty.
  `FUN_002faa58` only stores the file name string and id (refuses if a message is already pending); **no room test**
  in any of them (V).
- Archive global or per room: not visible in this code (lookup is by name later). "SYS_Player" is used through the
  same call by static player states 0x1b, 0x41, 0x50, 0x54, 0x7a, 0x93, 0xa5, 0xe0 (ids 0x0a, 0x15, 0x1e, 0x21,
  0x23-0x25, 0x30, 0x51-0x54) — I: global, so 0x18 shows in town. Needs one live test.
- Stock outdoor behaviour when full (from pickup_and_grab.md, not re-read): `FUN_00596958` turns request type 1 into 2 and
  state 0x3d ends in state 0x3f (hold item / swap). It acts on a plain map item, so it is only reachable through the
  old "rewrite the tile first" approach. Not recommended.

## E. Replacement for PICKHOOK

File: `work/findings/scratch_v11_pickup/pickhook_v11.s` (assembles with keystone at a cave address: 103 instructions
+ 1 literal word = 416 bytes; current L = 312 bytes). Entry: `bl` from 0x67824c, r0 = player, [sp,#4] = queryOnly.

```
    push {r4-r7, lr}            @ caller's stack args now at [sp,#20] (0) and [sp,#24] (queryOnly)
    mov r4, r0                  @ r4 = player
    ldr r5, [sp, #24]           @ r5 = queryOnly
    sub sp, sp, #0x14           @ [sp],[sp,#4] = stack args for 0x660a4c; [sp,#8..0x13] = vec3 / tile x,y
    add r7, r4, #0xb00
    add r7, r7, #0xa4           @ r7 = target record = player+0xba4 (the game's own 0x1c-byte buffer)
    mov r0, r7
    mov r1, #0
    bl 0x691210                 @ furniture index in front (<0: none / plain item); may fill the record
    cmp r0, #0
    blt tryfront
    mov r6, r0
    bl 0x4ea048                 @ r0 = actor slot array
    mov r1, r6
    bl 0x4e958c                 @ actor for that index (0 if out of range)
    cmp r0, #0
    bne have
tryfront:
    mov r0, r4
    add r1, sp, #8
    bl 0x7635c4                 @ point 12.0 in front of the player
    add r0, sp, #8
    add r1, sp, #12
    mov r2, r0
    bl 0x3171b4                 @ pos -> tile; x -> [sp,#8], y -> [sp,#12] (in place is safe: both floats are read first)
    bl 0x4e0cb0                 @ r0 = occupancy grid
    ldr r1, [sp, #8]
    ldr r2, [sp, #12]
    mov r3, #0
    bl 0x4e9a28                 @ furniture actor covering that tile, or 0
    cmp r0, #0
    beq normal
have:
    mov r6, r0                  @ r6 = actor
    add r3, r0, #0x500
    ldrb r2, [r3, #0xec]
    cmp r2, #3                  @ the game's own mode-3 actors: stock behaviour
    beq normal
    ldrh r2, [r3, #0xe4]
    tst r2, #0x8000             @ only furniture carrying PLACED_MARK
    beq normal
    ldrb r2, [r3, #0xf8]
    cmp r2, #2                  @ actor must be idle (indoor rule, vtable+0x90)
    bne no
    cmp r5, #0
    bne yes                     @ query only
    ldr r0, [r3, #0x54]         @ --- fill the record (A.3); r3 is still actor+0x500, no call since ---
    str r0, [r7]
    ldr r0, [r3, #0x64]
    str r0, [r7, #4]
    ldr r0, [r3, #0x74]
    str r0, [r7, #8]
    ldr r0, [r3, #0xe4]
    bic r0, r0, #0x8000         @ drop PLACED_MARK
    str r0, [r7, #0xc]          @ display item (player+0xbb0)
    str r0, [r7, #0x10]         @ pocket item  (player+0xbb4)
    ldr r0, =0x41a00000
    str r0, [r7, #0x14]         @ 20.0
    mov r0, #0
    strh r0, [r7, #0x18]        @ layer 0, kind 0
    add r0, r7, #0x10
    bl 0x6ba62c                 @ variant -> base, in place
    bl 0x4ea048
    mov r1, r6
    bl 0x7455cc                 @ actor -> slot index
    cmp r0, #0
    blt no
    str r0, [r4, #0xba0]
    ldrb r0, [r4, #0x1ac]       @ --- pockets full? ---
    bl 0x2fe8a8
    cmp r0, #0
    addne r0, r0, #0x6000
    addsne r0, r0, #0xbd0
    blne 0x7241b0               @ first free slot, -1 = none (r0 stays 0 = "not full" if there is no player data)
    cmp r0, #0
    bge go
    add r0, r7, #0x10
    bl 0x769840                 @ item needs a pocket slot?
    cmp r0, #0
    beq go
    mov r0, r4
    mov r1, #0x18
    mov r2, #0                  @ "SYS_Player"
    mov r3, r7                  @ look-at point
    bl 0x67f0c8                 @ state 0x29
yes:
    mov r0, #1
    b out
go:
    mov r0, r4
    mov r1, #0x43
    mov r2, #0
    mov r3, #0
    bl 0x64d0b8                 @ result = handler result, as at 0x67814c
    b out
no:
    mov r0, #0
    b out
normal:
    mov r0, #0
    str r0, [sp]
    str r5, [sp, #4]
    mov r0, r4
    mvn r1, #0
    mvn r2, #0
    mov r3, #0
    bl 0x660a4c                 @ stock outdoor pickup
out:
    add sp, sp, #0x14
    pop {r4-r7, pc}
```
Notes:
- Stack: 20 (push) + 20 = 40 bytes, 8-aligned at every call.
- "no" (marked piece found but busy / not in the slot array) returns 0 instead of falling to the stock pickup, which
  could otherwise take the marked item as a leaf.
- The record is filled before the pockets test; it is scratch (the indoor handler overwrites it on every Y press).
- Possible trims: `FUN_00769840` test (4), idle test (3), `FUN_006ba62c` (2), index < 0 guard (2).
- With this hook, hook K's despawn and the "clear flags 0xc000 on the tile" logic are no longer used by pickup.

Verified: every callee address, argument register and offset above against disassembly; assembly builds.
Inferred: behaviour at run time (not executed); message 0x18 availability; effect 0xd4 placement.

## Open questions (live)

1. Y on a displayed piece with free pockets: state log should show 6 -> 0x43 -> 6; map tile(s) 0x7ffe afterwards;
   leaf object gone within a frame or two (sweep).
2. Full pockets: 6 -> 0x29 -> 6 with the "pockets full" text; tile and actor unchanged.
3. Poof effect 0xd4 and sounds 0x1000951 / 0x1000557 present and at the right place.
4. A rug (type 5) and a 2x2 piece: animation 0xaa plays (needs patch T), all four tiles cleared.
5. Where `FUN_00691210` returns -1 next to the couch: log player pos/yaw and compare with gates 3 and 5.
6. ModuleFtr clean-up `0x14fc2c` (flag-8 only at 0x571004) is still skipped in town after a state-6 delete.
