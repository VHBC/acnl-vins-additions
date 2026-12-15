# item_bits — item flag bits 14/15, ID bit 15, and what outdoor code does with them

Static research only (USA Welcome amiibo addresses). Scratch scripts and Thumb listings:
`work/findings/scratch_item_bits/` (`t_10446c.txt` = classifier, `t_104b58.txt` = daily driver).

## 1. Summary

- The whole new-day town update is **Thumb** code at 0x103a1c–0x116c00 plus Thumb islands at
  0x2faf8c–0x2fdd60 / 0x2ffc8c / 0x3159xx. `tools/xr.py` (ARM only) does not see it; that is why it was
  never checked. I disassembled it with capstone in Thumb mode.
- It never reads flag bits 14/15 inline. Every test goes through the Item methods, and every ID
  predicate it uses masks ID bit 15 (`bic #0x8000`). The daily "clear watered" pass runs on EVERY town
  tile and goes through `0x3026f4 -> b 0x6bbbbc`, i.e. through the helper patch V already hooks.
  So with patch V the rotation of displayed furniture survives a day rollover; without V bit 14 would
  be cleared on every new day (rotation 1->0, 3->2).
- Displayed furniture and the 0x7FFC filler are never put in any of the update's tile bitmaps
  (not "empty", not an environment item), so nothing spawns on them, nothing grows/wilts/deletes them.
- **Real finding: Perfect Town.** The town evaluation `FUN_002faf8c` (Thumb) counts every un-buried
  "normal" item on the 5x4 acres as a dropped item. Marked furniture is counted (the ID is masked,
  category 5, patched isBuried returns 0). More than 10 such items in total drops the score below 100
  and the town cannot be Perfect. Fillers are not counted (a couch counts once).
- Second finding: a building/house/project placed over a displayed piece sends the anchor item to the
  Lost & Found **with the mark still in the ID**, clears its rotation, and silently deletes fillers.
  Partial coverage of a multi-tile piece leaves an inconsistent footprint.
- No load-time sanitiser of town-map item IDs was found; the user's save/reload tests already showed
  marked IDs and 0x7FFC persist.
- Customisation (low 14 flag bits) is applied by the static actor code from the actor's own item copy
  with no room gate, and the move commit preserves `flags & 0x3fff`.

## 2. How it works

### Item primitives (all ARM, 0x2fc8e8–0x2fd0xx)
| addr | meaning | ID bit 15 |
|---|---|---|
| 0x2fc8e8 / 0x2fc934 | copy item (id + flags) | preserved |
| 0x2fcbb0 | `Item(out, u16 id)`: `bic r0,r1,#0x8000; strh r2(0),[r4,#2]` | **stripped, flags zeroed** |
| 0x2fcaf4 | isEmpty: `bic #0x8000; sub #0x7f00; subs #0xfe` | masked |
| 0x2fcb10 | isNormalItem: `(id&0x7fff)-0x2000 < 0x172b` | masked |
| 0x2fcb84 | idEquals(item, id) | masked |
| 0x2fccc4 / 0x2fccdc / 0x2fd010 / 0x76939c / 0x2fe748 | isEnv (id<=0xfd) / env category / env record | masked |
| 0x2fcb34 -> 0x5361a8 -> 0x768da0 | Item.bin category (record +0xa); unknown id -> 0x9b | masked |
| 0x768174 | isWrappedPresent: `(id & 0x6000) == 0x4000` | ignores bit 15; false for marked furniture (bit 14 clear) and for 0x7FFC |
| 0x2fcb9c / 0x2fd000 / 0x2fe3fc / 0x6bbbbc / 0x2ff800 / 0x6b9b5c | isBuried / isWatered / set,clr watered / set,clr buried | patch V |
| 0x6b9924 | `flags &= 0x3fff` (inline, not patched) | — |
| 0x3117dc | copy item, `flags = (flags&0x3fff) | rot<<14` (inline) | preserved |

Global constants (static init 0x786d34): `0x95bfdc` = Item(0x7FFE), `0x95bfe0` = Item(0x7FFC).
`0x95bfe0` is referenced only from furniture-manager code (0x4e0cec, 0x4e2504, 0x4e424c, 0x4e4870,
0x4e5924). The literal 0x7FFC occurs once in the whole text (0x786d78). No outdoor code knows the
filler; outdoors it is simply "not empty, not normal, not env, category 0x9b".

Item.bin check: all 1773 IDs 0x29DF–0x30CB have category 5. Categories the update tests are
0x2b (0x202a), 0x39 (0x2283–0x228c), 0x3c, 0x3e, 0x3f, 0x41, 0x46, 0x3a, 0x3d, 0x33 — none is furniture.

### New-day processing
`FUN_00103a1c(…, days, date…)` (Thumb, top level) -> … -> `FUN_00106400(a, days, date, x, flag)`:
1. `FUN_002faedc(cb, arg)` / `FUN_002fea94` = "call cb(item*, arg, acre, x, y) for all 16x16 tiles of
   the 5x4 town acres" (resp. 2x2 island acres). Callbacks 0x105970, 0x10625c, 0x105c3c, 0x105bd0,
   0x105dec, 0x106140: each first tests a specific env id / category with the masked helpers.
2. `FUN_002ffc8c` (mushrooms, category 0x3c).
3. `FUN_00104b58` = driver: allocates 0x58ac bytes of per-tile bitmaps (0x284 bytes each), runs the
   classifier `FUN_00104560` on every tile, then applies callbacks to bitmap members
   (`FUN_002fba4c` = all set bits, `FUN_002fdcf0` / `FUN_00114e78` = N random set bits).
4. If days != 0: `FUN_002faedc(0x104b2d, 0)` — `FUN_00104b2c`: copy item, `blx 0x3026f4`
   (`b 0x6bbbbc`, clrWatered), write back. **Every tile, every item type.**

Classifier `FUN_00104560` decisive lines (Thumb):
```
0x104584 blx 0x2fca6c        ; terrain type in {2,3,4,0xf8,0xa2..0xa5} -> bitmap +0x54c, return
0x1045b6 blx 0x2fcaf4 isEmpty -> bitmap +0x4938 ("empty"), return
0x1045d2 blx 0x2fcb10 isNormalItem
0x1045ea blx 0x2fcb34 category ; 0x2b/0x41/0x46 + isBuried -> counters/bitmaps, 0x3e/0x3f counters,
                               ; id 0x200d + isBuried -> bamboo; anything else: return
0x1046ba blx 0x2fccc4 isEnv   ; not env -> return
```
Marked furniture: not empty, isNormal true, category 5 -> returns with no bit set. Filler 0x7FFC: not
empty, not normal, not env -> returns with no bit set. All spawns (weeds 0x115ae8, fossils/gyroids
0x11559c with setBuried, pitfall/gyroid 0x11615c, Jacob's ladder 0x115764, flowers, mushrooms,
bamboo, clover) pick tiles from bitmap +0x4938 or from +0x55cc which is a copy of +0x4938 or is
re-filtered with isEmpty (0x115c04: `blx 0x2feb00; blx 0x2fcaf4; … bics`).
The +0x54c callback (0x115840) only clears neighbour bits in the "empty" bitmap; it deletes nothing.
`FUN_002fb4d8` deletes category-0x39 items from town, rooms, pockets, storage — furniture is not 0x39.

Scans backing "no inline access": ARM `ldrh [r,#2]` followed by lsr 14/15, lsl 16–18, or
0x4000/0x8000/0xc000/0x3fff masks -> 71 functions, all Item-class accessors (0x2fcb9c–0x2ff800,
0x304f30–0x313124, 0x6b9858–0x6bbbe8, 0x767a44–0x76c648), none in fgobj/player/field code. The same
scan in Thumb (0x100000–0x11c000, 0x2fa000–0x316000) -> 0 hits. Inline `== 0x7ffe` on raw IDs: 135
literal users, all constructions through 0x2fcbb0 or unrelated tables; no raw compare on map tiles.
Not scanned: code that loads the item as one u32 and tests bit 30/31.

### Outdoor map write `FUN_00168868`
```
0x1688c8 bl 0x2feb00      ; OLD item on the tile
0x1688d4 bl 0x2fd000      ; isWatered(old)
0x1688dc add r0, sp, #4   ; NEW item
0x1688e4 bl 0x2fe3fc      ; watered tile -> setWatered(new)
0x168914 bl 0x6bbbbc      ; else clrWatered(new)
```
"Watered" belongs to the tile and is copied onto whatever is written. With V both are no-ops when the
new item is marked, and isWatered(old marked) is 0. Correct as patched.

### Customisation at spawn (indoors and outdoors)
- Actor item copy at actor+0x5e4 (getter `FUN_00751058`).
- `FUN_0056e24c` (actor model set-up, vtable slot; static exe) -> `FUN_0056f494(actor, model)`:
  copies +0x5e4, `FUN_0076c648` (`(flags & 0x3fff) != 0` and item is remakeable, `FUN_007684a4`),
  then `FUN_00768b6c` / `FUN_0076b5dc` (`(flags&0x3fff)>>10`: 1–7 colour, 8–9 "env_mtl", 10+ pattern
  -> material "m_b_j"), `FUN_0076bb90`, `FUN_0076bf68`. No room-flag test on this path
  (`FUN_0056e24c` tests 0x10000000 and 8 only later, lines 62/99 of the decompile, for other things).
- Move/rotate commit `FUN_00575824` -> `FUN_003117dc(out, actor+0x5e4, rot)`:
  `out = item; out.flags = (flags & 0x3fff) | rot<<14` — ID (with mark) and customisation kept.

## 3. Differences / risk list

| # | what | where | effect | confidence |
|---|---|---|---|---|
| 1 | Displayed furniture counts as litter in the Perfect Town check | `FUN_002faf8c` (Thumb). `0x2fafce blx isNormalItem; 0x2fafd8 blx category; cmp #0x3d / #0x3a -> garbage; 0x2fafe8 blx isBuried -> skip if buried; cmp #0x3c,#0x33,#0x3e,#0x3f -> skip; else [sp+0xc]++`. Then `0x2fb09a ldr r1,[sp,#0xc]; cmp r1,#0xa; ble; subs r0,r0,r1; adds r0,#0xa` and grade 0 only if score >= 100 (`0x2fb0c0 cmp r0,#0x64; blt`). Result byte at 0xa14b1c: 0 only if all three grades are 0 | More than 10 non-buried items on the ground in total (displayed pieces + ordinary drops) -> town is not Perfect: no Jacob's ladders (`0x104d6c ldr =0xa14b1c; ldrb; cmp #0; bne`), Isabelle complains about items lying around, golden-can progress stops. >15 lowers the grade further. Fillers do not count | high for the counting; medium for "state 0 = Perfect" (inferred from the Jacob's-ladder item 200 gate) |
| 2 | Building placed over a displayed piece | `FUN_00527c34` (structure placement, callers 0x24093c…0x242d90) -> `FUN_006fb50c(x,y,map)`: `isEmpty==0 -> FUN_001b2114(lostFound, item, 1); FUN_002fc994(map, 0x95bfdc, x, y)` -> `FUN_001b21f4`: `FUN_002fc8e8(slot, item)` (raw copy) + `FUN_006b9924` (`flags &= 0x3fff`) | Same as stock for a dropped item (goes to Lost & Found) but the stored ID keeps bit 15 (e.g. 0xACB7), rotation is cleared, remake kept. A filler under the building is just deleted (`FUN_00768174` false, `FUN_00768cc8` -> no Item.bin record). If only part of a multi-tile piece is covered: anchor gone + filler left (orphan; the mod's 60-frame clean-up removes it) or filler gone + anchor left (piece overlaps the building) | high for the code path; medium for when it triggers (villager move-in plot, public works) |
| 3 | Marked ID leaves the map | Lost & Found slot as in #2; any other raw copy (0x2fc8e8/0x2fc934) of a map item into pockets | A marked ID in pockets behaves as the same furniture everywhere I looked (all accessors mask), but "Put on Ground" would then write a marked ID without PLACE_MODE: leaf now, furniture after the next reload. Any path that rebuilds the item with 0x2fcbb0 strips it | medium (path read, consequences inferred) |
| 4 | Day rollover vs rotation | `FUN_00104b2c` via 0x3026f4 -> 0x6bbbbc on all tiles | Safe with V. With `ROTBITS=0` every new day clears bit 14 of every piece | high |
| 5 | Day rollover vs piece / filler | classifier `FUN_00104560` | Nothing spawns on, grows over or deletes a displayed piece or a filler; they also do not count as free tiles for spawn quotas | high |
| 6 | Buried bit (rotation 2/3) seen as "buried" | daily: 0x104610, 0x10464c, 0x10467a, 0x104690, 0x105aea, 0x105c5c, 0x1152ae, 0x2ffd46; rating 0x2fafe8; L&F 0x1b2314 — all call 0x2fcb9c | All through the patched helper; they also need category 0x2b/0x41/0x46/0x3c or id 0x200d, which furniture never has | high |
| 7 | Villagers vs furniture | NPC ground tests `FUN_0051ca50`, `FUN_006a748c` use `FUN_002fe748` (`(id&0x7fff) < 0xfe` then env record bit) | Item-based blocking only knows env items, so a displayed piece does not block villagers by its map item; whether the actor's collision stops them was not traced | low |
| 8 | Random NPC item placement | `FUN_005269e8`, `FUN_00527088` (callers 0x703xxx–0x706xxx) test both layers with 0x2fcaf4 | Will not drop/bury onto a piece or filler tile | high |
| 9 | Load-time sanitising | none found in the Thumb init/new-day code or among the 51 callers of raw set 0x2fc994 | Marked IDs and 0x7FFC persist (matches the user's save tests) | medium (absence) |
| 10 | Ground-object model/collision for 0x7FFC | `FUN_0058f948` / `FUN_0058fe4c`: need isEnv, isNormalItem or isWrappedPresent | Filler gets no model and no collision flag | medium |

Not examined: multiplayer town sync, the map screen, the island/tour maps (index 1) beyond noting they
use the same helpers.

## 4. What a fix would take

- **#1 Perfect Town.** The call site is Thumb (`0x2fafe8 blx 0x2fcb9c`) and is 5.2 MB from the text
  padding, out of Thumb BL range, so it cannot be redirected to a cave directly. Cheapest: extend the
  existing isBuried cave of patch V with a return-address test — for a marked item
  `ldr r1,=0x2fafed; cmp lr,r1; moveq r0,#1; movne r0,#0; bx lr`. About 4 instructions + 1 literal
  (20 bytes) more in that cave; no new hook. Effect: marked pieces are treated as buried by the
  evaluation only. Alternative with no code: document "keep displayed pieces + drops <= 10 for a
  Perfect Town".
- **#2/#3 mark in Lost & Found.** `FUN_006b9924` (`flags &= 0x3fff`) has exactly three
  callers, all in `FUN_001b21f4`: the `bl` at 0x1b226c, 0x1b22f4 and 0x1b2344. Redirect those three
  `bl` to a cave that also clears ID bit 15 (check r0 is the item pointer at each site before
  patching; the decompile shows one call without an explicit argument): `ldrh r1,[r0]; bic r1,#0x8000; strh r1,[r0]; b 0x6b9924` = 4 instructions (16 bytes).
- **#2 partial footprint.** Would need the building-placement loop to clear by actor footprint; not
  cheap. The existing orphan-filler clean-up covers one of the two cases. Suggest leaving it.
- #4–#6, #8: nothing to do.

Cave space is nearly exhausted (0x794 of 0x850 used per the notes); the two fixes above need about
36 bytes together.

## 5. Open questions (live tests)

1. Perfect Town: in a town that is currently Perfect, display 11 pieces, advance one day, ask Isabelle
   for citizen satisfaction (or read 0xa14b1c: byte 0 = state, +8 = tidiness score).
2. Day rollover with a rotated (rot 1 and rot 3) and a multi-tile piece: check the map values
   before/after with `tools/map.py` (expect unchanged, e.g. 0xC000AB85).
3. Lost & Found: place a public works project over a displayed piece and look at the police station
   item's ID (expect bit 15 set) and what "Put on Ground" does with it afterwards.
4. Whether villagers walk through displayed furniture.
5. Whether BsFtrMgr's start-up pass re-writes a missing filler for a multi-tile anchor.
