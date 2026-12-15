# debug_items_money — native in-game item giver + Bells (static research)

All addresses USA Welcome amiibo (code.bin). **V** = verified in raw disassembly / decompile, **I** = inferred,
**VC** = taken from Vapecord source (second address column), not re-proved here.
Scratch scripts: `work/findings/scratch_debug_items_money/` — `vc.py` (Vapecord column-0 → USA-WA),
`menuprof.py` (rebuilds the menuId → profile table), `rd.py` (read words from code.bin).
"player" below = the current player's save block = `*(u32*)0xAAF14C` = `FUN_002fb94c()` (title_events.md §4);
its offsets equal Vapecord's `ACNL_Player` comments minus 0xA0 (Vapecord comments are file offsets of player 0).

## 0. Summary

- Every grid UI is a "menu" process requested with `FUN_006d1ffc(menuId, arg)` and spawned by BsMenuMgr from a
  menuId → profile table. The **house storage (menu 0x89) and the locker (menu 0x3D) are both `BsMenuChest`**,
  a 2-pane grid (16 pockets ↔ 10-slot pages × tabs) whose right pane is a polymorphic data source
  (`Cabinet` subclass). For 0x89 that source is `ChangeStockWarehouse`; **all its item access goes through three
  vtable slots in rodata (`0x8f4740` get, `0x8f4744` set, `0x8f474c` find-empty) plus `0x8f472c` (page count)**.
  Redirecting those four words to a small cave turns the storage screen into an item giver that shows the game's
  own icons, names, tabs, pages, cursor, drag-and-drop and "move to pockets" — with no layout or text work.
- Item data: `Item.bin` (0x172B records × 0x1E, index = id − 0x2000), category byte +0x0A, icon index +0x00.
  Categories are contiguous ID ranges described by the game's own table `0x877770` (`FUN_006b9b30(cat, i)` = i-th
  ID of a category). Icons are per item (`icn_NNN.bclim`), but **all furniture uses the leaf icon** (icn_000).
- Give: `FUN_002bf814(pockets, Item*, lockByte, markCollected)` (first free pocket; returns 0 when full).
  Set a slot: `FUN_002bf9cc(pockets, slot, Item*, lock, markCollected)`. Pockets = player+0x6BD0.
- Money is an 8-byte `EncInt`. Wallet player+0x6F08, bank +0x6B8C, loan +0x6B94, medals +0x6B9C,
  Meow coupons +0x8D1C. Game helpers: wallet add `FUN_002bfadc(pockets, n)` (99,999 cap, overflow becomes
  99,000-Bell bags), bank add `FUN_00305a40(player, n)` (cap 999,999,999). A dialogue can also give Bells natively:
  flow EVENT id 0 with u32 param = amount.
- The catalog has 3D previews but only for the 15 catalog categories (furniture, clothes, wall/floor, songs,
  gyroids, fossils, stationery); it cannot show tools/fish/bugs/fruit without new preview code (I).
- **Recommendation (§5)**: storage-screen item giver (menu 0x89 with a virtual list, 4 tabs), opened from the new
  button with the same call the stock in-house storage button uses; Bells via 99,000-Bell bag items in that list
  and/or a direct `FUN_002bfadc`/`FUN_00305a40` call. Optional phase 2: catalog "order for free" for 3D previews of
  furniture/clothing.

## 1. Menu system and item-grid UIs

### 1.1 Opening / closing (V)
- `FUN_006d1ffc(u8 menuId, u8 arg)` (Vapecord OPEN_MENU) fills the request block `MenuReq = 0x94fd0c`:
  `+2` state (1 idle, 2 requested, 3 creating), `+3` menuId, `+4` arg, `+0x50` extra word (wrappers store −1 or a
  value), `+0x30` = BsMenuMgr instance. Returns 0 (refused) unless `MenuReq+2 == 1`, `*(0x98c500) == 0` (no menu
  open; 0x98c500 = Vapecord INVMENU = current menu process) and `*(mgr+0x1fe) == 0`. Room 0x46 / menu 5 skip the
  sound; otherwise it plays SE 0x21 (`FUN_0058c514(FUN_00584134(), 0x21)`).
- Precondition helper `FUN_006d1d40()` = `MenuReq+2 == 1 && *(0x98c500) == 0` (identical body to `FUN_006d465c`,
  which flows poll as "menu closed again").
- Wrappers: `FUN_006d2ff4()` = `FUN_006d1ffc(0x89,0)` + `MenuReq+0x50 = -1` (**storage**);
  `FUN_006d3584()` = menu 0x40; `FUN_006d1cc0(id, extra)` / `FUN_006d343c(id, extra, 0)` (Vapecord OPENMENU) =
  request + `MenuReq+0x50 = extra`.
- Creation (BsMenuMgr state `FUN_006d1d78`): when `MenuReq+2 == 2`, `(*(u32*)0x94fd58 & 4) || room == 0xA4`
  (0x94fd58 = Vapecord MENU_FLAGS) and `menuId < 0x8C`: state := 3,
  `FUN_00529c80(profileTable[menuId], parent, menuId, 0)`. `profileTable` = BSS u16[0x8C] at `0x98c3e4`, filled by
  static init `0x7877d4` from rodata u16 constants (recovered by `menuprof.py`).
- **Stock precedent for a bottom-screen button**: the in-house bottom panel `BsMenuRoomLightSwitch`
  (profile 0x251, layout `Layout/room/room.arc`, instance pointer stored at `*0x950020`) sets a "pressed" flag;
  `BsMenuMain` (state table `0x84b068`, PMF pairs) sees it in `FUN_001a0480` and enters state `0x1a0a10`:
  ```
  FUN_001a0a10: mgr = *(0x94fd3c); if (mgr+0x1e4 == 0 && mgr+0x1e8 == 0 && FUN_006d1d40() && FUN_006d2ff4())
                    FUN_008166f0(this+0x14, *(0x84b0e8), *(0x84b0ec));   // next BsMenuMain state
  ```
  Other BsMenuMain states open their menus the same way, e.g. `FUN_001a06f4`: `FUN_006d1ffc(0, 1)` (pockets),
  `FUN_001a0350`: `FUN_006d1ffc(0x46, 1)` (save). Vapecord's menu changer opens any id from that context
  (works in town; Vapecord blocks rooms 0xA1/0xA2/0x92–0x97) — **VC**.

### 1.2 menuId → class (V, from the table at 0x98c3e4)
| menuId | profile | class | meaning (Vapecord `MenuType`) |
|---|---|---|---|
| 0x00 | 0x220 | BsMenuItem | pockets |
| 0x08–0x2D | 0x22b | BsMenuItemSelect | "give / sell / donate / show / wrap / throw away which item" pickers; source = pockets |
| 0x37–0x3C | 0x22e | BsMenuAtm | deposit / withdraw / pay loan / donate / coupons (number pad) |
| 0x3D | 0x230 | **BsMenuChest** | LockerItem (train station / museum locker → dressers) |
| 0x3E / 0x3F | 0x231 | BsMenuCoolbox | island box (town / island) |
| 0x40 | 0x232 | BsMenuRentalHaniwa | Lloid tool rental (8 fixed slots) |
| 0x41 | 0x235 | BsMenuMailbox | mailbox |
| 0x42 / 0x43 | 0x233 / 0x234 | BsMenuSendMailLand / Me | write letter (attach item) |
| 0x49–0x4C | 0x22a | BsMenuItemChange | swap-with-pocket |
| 0x7C | 0x258 | BsMenuCatalog | catalog |
| **0x89** | 0x230 | **BsMenuChest** | SecretStorageLocker = house storage (bottom-screen storage button) |

### 1.3 BsMenuChest = storage / locker (V unless marked)
- Create `FUN_001c36b4` (vtable 0x8eb8a4 +0xC). Data source `chest+0x4c` (a `Cabinet`, allocated with
  `FUN_001391d8`): menuId 0x3D → `FUN_00297724()` = **ChangeStockItem** (vtable 0x8f0828, layout `cng_itm`);
  menuId 0x89 → `FUN_0031cd1c()` = **ChangeStockWarehouse** (vtable 0x8f470c, layout `cng_strg_itm`).
  Pocket pane = `chest+0x50` (Vapecord "AddData 0x50"). Then `cab->vt[0x24](cab, 0x10, chest+0x554)` builds the
  10 slot nodes (`B_itm` 0..9) and sets the **first cabinet index = 0x10 + 6 = 0x16** (`cab+0x3ca4`).
  Indices 0..15 = pockets, 0x16..0x1F = the 10 cabinet slots of the current page.
- Cabinet state: `cab+0x185c` current tab, `cab+0x1860 + 4*tab` current page (1-based), `cab+0x1870` page
  count (wrap), tab buttons = `idx − cab+0x1874` in 0..3 (`FUN_0026767c`, 4 tabs), page arrows 4/5
  (`FUN_00267578`). Page labels: `FUN_00267188` formats current page and `cab+0x1870` as numbers
  (`FUN_00312c4c(buf, n, 10, 10, 4)`).
- ChangeStockWarehouse virtuals (vtable words in rodata, patchable by code.ips):

| slot | word addr | fn | meaning |
|---|---|---|---|
| +0x20 | 0x8f472c | 0x31ccd0 | init pages: `cab+0x1870 = 9` (`mov r1,#9` @0x31cce0), then `vt+0x30` for the 10 slots |
| +0x24 | 0x8f4730 | 0x31cad0 | load(first=0x10, parent): slot nodes, then `vt+0x20`, then `FUN_00267188` (labels) |
| +0x28 | 0x8f4734 | 0x723c30 | idx → slot 0..9 (−1 if not cabinet) |
| +0x2C | 0x8f4738 | 0x723c04 | isCabinetIndex(idx): `first <= idx < first+10` |
| +0x30 | 0x8f473c | 0x31ca2c | refresh icon: `FUN_002b89ec(node[slot], vt[0x34](idx), 0)` |
| **+0x34** | **0x8f4740** | **0x723c68** | **get `Item*` for idx**: `FUN_0076f018(base, tab, page−1, slot)` = `base + ((tab*9+page)*10+slot)*4` |
| **+0x38** | **0x8f4744** | **0x31cc54** | **set item at idx** via `FUN_006ccf70(out, base, tab, page−1, slot, Item*)` |
| +0x3C | 0x8f4748 | 0x31ca8c | per-slot node virtual |
| **+0x40** | **0x8f474c** | **0x31c9c4** | **find empty slot in current page** (`FUN_0076efc8`) → idx or −1 |

  `base` = `*(0x95BF74) + 0x7A778 + saveIdx*0x5A0` (`FUN_0070eeec` / identical `FUN_001df350`, saveIdx =
  `FUN_002ff8b0(4)`), i.e. 360 items = 4 tabs × 9 pages × 10 (matches Vapecord `PlayerSecretStorages[4]` @0x7A778).
  Only three code sites compute it inside the menu: 0x723ca0, 0x31c9e8, 0x31cc8c (plus unrelated 0x696b28,
  0x2fb5bc, 0x6bdef4, 0x5cd154).
- ChangeStockItem (locker 0x3D) is the same with `base = player+0x92F0` (Dressers[180]) and
  `FUN_0076eec4(base, tab, page−1, slot) = base + ((tab*6+page)*10+slot)*4` (3 dressers × 6 pages × 10).
- How the chest touches items (all through the virtuals, never through a cached pointer):
  `FUN_0070d894(chest, idx)` → `vt+0x34` or pocket `FUN_00724400(list, slot)` (= `player+0x6BD0 + slot*4`);
  `FUN_001c3d20(chest, idx, Item*)` → `vt+0x38` + `vt+0x30`, or pocket write
  `FUN_0026fa8c` → `FUN_002bf9cc(player+0x6BD0, slot, Item*, lock, markCollected=1)`.
  Drag/drop and A-button logic `FUN_001c2ddc`; option popup `FUN_001c2ae0` (name via `FUN_002fe7f4`);
  stack split `FUN_001c34dc` uses `vt+0x40` and aborts on −1. Name tooltip `FUN_0031e510(chest+0x9234, name, ...)`.
- Moving from the grid into the pockets therefore also sets the item's "collected" bits (catalog/encyclopedia)
  via `FUN_002bf9cc` → `FUN_006ef754(player+0x6C20, item, 0)`.

### 1.4 Other grids (brief)
- **Pockets (0x00, BsMenuItem)**: 16 slots `player+0x6BD0`, lock bytes `+0x6C10`. Getter `FUN_00724400` is shared
  by ~30 sites — not a safe redirect target. **I**
- **Item pickers 0x08–0x2D (BsMenuItemSelect)**: give-to-villager, Re-Tail sell (0x2C), wrap (0x2B), museum
  donate (0x0F), etc. All list the *pockets*; no own item array. Not usable for a catalogue. **I** (from Vapecord
  names + shared profile; not read further).
- **Island box 0x3E/0x3F (BsMenuCoolbox / ChangeStockCooler : ChangeListBase)**: IslandBox[40] at player+0x6F10
  (Vapecord 0x6FB0), only ChangeListBase virtuals (+0x20/+0x24) — less hookable than Cabinet. **I**
- **Lloid rental 0x40 (ChangeStockRental)**: exactly 8 slots, item i = `FUN_0076e62c(*global, i)` or
  `FUN_002d5770(i)` (`FUN_0071edb8`), one page — too small. **V**
- **Mailbox / letters (0x41–0x44, ChangeStockLetter)**: letters, not item grids. **I**
- **Catalog (0x7C, BsMenuCatalog, CatalogList : InstCatalog<8>)**: 3D model preview (BsStrcCatalog /
  CameraCatalog / BsLight*Catalog). Lists = the player's collected bits (`player+0x6C20`, u32[0xBA], bit =
  id−0x2000) for the catalog categories; Vapecord's "fill catalog" sets exactly 15 categories (Wallpaper 3,
  Carpets 4, Furniture 5, Shirts 6, Dresses 7, Trousers 9, Socks 0xA, Shoes 0xB, Hats 0xC, Accessories 0xD,
  Umbrellas 0x19, Stationery 0x29, Songs 0x2F, Gyroids 0x2E, Fossils 0x2C) — **VC**. Current catalog item:
  `*(0x94f328)+4` (`FUN_006924f8`); Vapecord's "catalog to pockets" hooks the order state change at
  `0x21aef4` (`bl 0x81715c`) and calls give-item; price/orderable gates `0x21a5a4`, `0x21adf0` patched to
  `mov r0,#0` — **VC**. The catalog list builder itself was not located; injecting tools/fish/bugs would need new
  tabs and a preview path for non-model items — **I, not recommended**.
- `FUN_001b0070(?, u16* out, cat, mode)` (V) is the *select-list* builder used by ClothesList (dresser "change
  clothes"), FtrList, MusicList, ExcavateList: collected bits ∩ category, filtered by Item.bin +0x1C bit4.

## 2. Item metadata (V)
- Item = `{u16 id; u16 flags}`; empty = id 0x7FFE (`FUN_002fcaf4`: `(id & 0x7fff) == 0x7ffe`). IDs < 0x2000
  are outdoor-only objects (flowers 0..0xFD etc.).
- `Item.bin` (romfs `Item/Param/Item.bin`, also loaded at runtime: records at `*(0xa1838c+4)`), 0x172B records of
  0x1E bytes, record = `FUN_005361a8(Item*)` (`FUN_00768da0`: index = (id & 0x7fff) − 0x2000 if < 0x172B).
  Layout: +0x00 u16 icon index; +0x02 u32 price (big prices scaled, +0x0E byte = ×100 multiplier for the
  99,000-Bell bag — I); **+0x0A u8 category** (`FUN_002fcb34(Item*)`, 0x9B = invalid; Vapecord GETCATEGORIE);
  +0x11 furniture kind; +0x1C bit4 = listable in select lists (`FUN_00769650`).
- **Category table** `0x877770` (rodata, 0x9B × 12 bytes: u16 firstId, u16 ?, u32 count, u32 ?):
  `FUN_005359fc(cat)` → entry; **`FUN_006b9b30(cat, i)` → firstId+i, or 0x7FFE when i ≥ count**. Categories
  equal Vapecord's `Item_Category` enum. Main ranges: 0x02 Bells bags 0x20AC+108 (0x2117 = 99,000 Bells);
  0x03 wallpaper 0x234C+159; 0x04 carpet 0x23EB+168; 0x05 furniture 0x29DF+1773; 0x06 shirts 0x2495+493;
  0x07 dresses +107; 0x09 trousers +127; 0x0A socks +40; 0x0B shoes +71; 0x0C hats 0x280B+234;
  0x0D accessories +58; 0x19 umbrellas 0x27E6+37; 0x0E–0x23 tools & toys (0x334C…0x339F, ~120);
  0x24 bugs 0x228E+72; 0x27 fish 0x22E1+72; 0x28 sea creatures 0x232D+30; 0x29 stationery 0x223F+67;
  0x2C fossils 0x3130+67; 0x2D fossil models +20; 0x2E gyroids 0x295C+131; 0x2F songs 0x212B+91;
  0x33–0x35 fruit 0x2001+13/+5/+5; 0x36 flower bags; 0x37/0x38 saplings/shoots; 0x3C shells; 0x3E mushrooms;
  0x40 flower accessories; 0x54–0x59 art; 0x84 photos 0x3187+453; 0x93/0x94 "wall" clothes duplicates.
  Full dump: `scratch_debug_items_money/categories.txt`.
- Safe-to-give ID ranges (Vapecord `Item::isValid`, **VC**): 0x2001–0x2060, 0x2089–0x2185, 0x21E4–0x22DF,
  0x22E1–0x30CB, 0x30D2–0x3108, 0x3130–0x33B4, 0x33BC–0x34CD, 0x3726–0x372A. The game's pocket write also
  rejects invalid items (`FUN_006ba118` in `FUN_00322e98`).
- Icon: `FUN_00536130(Item*)` → name from `char* icons[0x1FB]` at `0x878990` ("icn_000"…"icn_522"), loaded as
  `"%s.bclim"` into pane `P_itemIcon` by `FUN_002b89ec(node, Item*, mode)` (Vapecord SETITEMICON neighbourhood;
  falls back to icn_000). **Furniture (cat 5) all use icon 0 = leaf**; bugs/fish/sea creatures have one icon per
  species; clothes use a per-category icon; Bells bags/turnips/fruit baskets show a count overlay.
- Name for UI: `FUN_002fe7f4(void* strBuf, const Item* item, int mode)` → returns a script string object with the
  display name (used by the storage tooltip and option popup).

## 3. Giving items (V)
```
int FUN_002bf814(Item* pockets, const Item* item, u8 lockByte, int markCollected);  // 1 = ok, 0 = pockets full/invalid
    // first slot whose id is 0x7FFE → FUN_00322e98(pockets, slot, item, lockByte, &out);
    // markCollected → FUN_006ef754(pockets+0x50 /*= player+0x6C20*/, item, 0)
int FUN_002bf9cc(Item* pockets, u32 slot, const Item* item, u8 lockByte, int markCollected);  // set one slot
int FUN_0064f314(PlayerActor* pl, const Item* item);   // Vapecord WRITEITEM: pockets of pl's save block
    // = FUN_002bf814(FUN_002fe8a8(pl[0x1ac]) + 0x6BD0, item, 0, !(island-room && FUN_001b76ec()))
```
- Pockets = `player+0x6BD0` (16 × Item), lock bytes `player+0x6C10` (`FUN_00322e98` writes 2 if record+2 bit7,
  else lockByte), wallet `player+0x6F08`. `FUN_002fe8a8(i)` = save block of player slot i (4 = current).
- Pockets-full message: the game shows SYS_Player msg 0x18 through player state 0x29
  (`FUN_0067f0c8(player, 0x18, 0, rec)`, see memory notes) — not needed when giving through the storage UI,
  which only moves into a free/selected pocket slot.
- Into storage directly: `FUN_006ccf70(out, base, tab, page, slot, Item*)` with `base` as in §1.3 (V).
- Drop at the player's feet: Vapecord `PLACEITEMOFFSET 0x59F194` (`PlaceItem(id, replace, place, show, x, y, …)`)
  and `DROPM 0x59F1BC` — **VC**; or the map write path `FUN_00168868(x, y, layer, room, Item*)` (memory notes).

## 4. Money (V)
`EncInt` (8 bytes): +0 u32 enc, +4 u16 adjust, +6 u8 shift, +7 u8 check.
- Decode `FUN_00303660(EncInt*)` (Vapecord MONEYGET): if `check == (enc + enc>>8 + enc>>16 + enc>>24 + 0xBA) & 0xFF`
  → `rot(enc, 0x1C − shift) − (adjust + K)` (`FUN_002faa30`, K = `*(0x3036bc)`), else 0.
- Encode `FUN_00303534(EncInt*, u32 v)` (MONEYSET): adjust = rand(0x10000), shift = rand(0x1A),
  enc = rot(adjust + K + v, shift + 4), check = byte-sum(enc) − 0x46.
- Add with cap `FUN_00613c8c(EncInt*, u32 n, u32 cap)`; subtract (floors at 0) `FUN_00613d38(EncInt*, u32 n)`.

| value | location | game helper |
|---|---|---|
| wallet | player+0x6F08 (= pockets+0x338) | **add `FUN_002bfadc(pockets, n)`**: n is first limited by `FUN_0071db38(pockets,0)` (wallet room + free pockets × 99,000); if wallet+n ≤ 99,999 → add, else money bags in pockets are merged and re-issued as 99,000-Bell bags (0x2117) into free pockets, remainder to the wallet (≤ 99,999). **spend `FUN_002bfcfc(pockets, n)`** (uses bags if needed) |
| bank | player+0x6B8C | add `FUN_00305a40(player, n)` (= `FUN_00613c8c(+0x6B8C, n, 999,999,999)`); subtract `FUN_00613d2c(player, n)` |
| loan | player+0x6B94 | pay `FUN_006bdd98(player, n)` |
| medals | player+0x6B9C | add `FUN_006bddd8(player, n)` (cap 99,999) |
| Meow coupons | player+0x8D1C | `FUN_00613c8c(player+0x8D1C, n, 99,999)` (as `FUN_006bcff8`) |

- ATM (BsMenuAtm, menus 0x37 deposit / 0x38 withdraw): result handler `0x6cd058` (jump on menuId−0x37):
  withdraw = `FUN_00613d2c(player, amt); FUN_002bfadc(player+0x6BD0, amt)`; deposit =
  `FUN_002bfcfc(pockets, amt); FUN_00305a40(player, amt)`.
- **Dialogue route**: base flow EVENT id 0/1 handler `FUN_005da4a4` (table 0x892664): needs recept+8 ≠ 0 and a
  valid player; reads the u32 param (`FUN_00755ab4`); **event id 0 → `FUN_002bfadc(pockets, param)` (give Bells)**,
  id 1 → `FUN_002bfcfc` + stats (take Bells). So an MSBF EVENT node with e = 0 and param = amount gives Bells
  with the game's own cap/bag logic (fits the title_events.md tooling).

## 5. Recommendation — storage screen as the item giver

Why: BsMenuChest is the only stock grid that (a) shows any item with its real icon + name tooltip, (b) moves items
into the pockets with the game's own drag/drop, A-button, sounds and pocket-full handling, (c) has 4 tabs and
paging, and (d) reaches its data exclusively through 4 rodata vtable words of one class. No layout, text or
icon work. The catalog's 3D preview is limited to catalog categories (§1.4); keep it as an optional phase 2.

### Recipe
Data (writable, same region the mod already uses for its mailbox/PV block): `DBG_FLAG` (u8),
`SCRATCH[10]` (Item, 40 B), `MAXP` const, per-tab category lists (bytes, 0xFF-terminated), e.g.
- tab 0 "Tools & goods": 0x0E–0x23, 0x02 (Bells bags), 0x39/0x3A (turnips), 0x41–0x4A, 0x50–0x53 …
- tab 1 "Nature": 0x33–0x38, 0x3C–0x3E, 0x40, 0x42–0x46, 0x75/0x76 (fruit, shells, flowers, saplings, ore …)
- tab 2 "Creatures & fossils": 0x24–0x28, 0x2B–0x2D
- tab 3 "Furniture & clothes": 0x05, 0x06–0x0D, 0x19, 0x03, 0x04, 0x2E, 0x2F, 0x29, 0x54–0x59 (very long — or
  leave these to the catalog and use tab 3 for songs/stationery/art)

Patches (4 rodata words + one cave, ~45 ARM instructions; fits the free dead block 0x14e148–0x14e314).
Pseudo-code (offsets ≥ 0x1000 need an `add` first):
```
0x8f472c (+0x20) -> PAGES:  if (!DBG_FLAG) b 0x31ccd0;
                            push{r4,lr}; mov r4,r0; bl 0x31ccd0; str MAXP,[r4,#0x1870]; pop{r4,pc}
0x8f4740 (+0x34) -> GET:    if (!DBG_FLAG) b 0x723c68;          // r0=cab, r1=idx
                            slot = idx - [cab+0x3ca4]; tab = [cab+0x185c]; page = [cab+0x1860+4*tab]-1;
                            k = page*10 + slot; id = 0x7FFE;
                            for cat in TABCATS[tab]: n = count(cat) (u32 at 0x877770+12*cat+4);
                                                     if k < n: id = FUN_006b9b30(cat, k); break; k -= n
                            SCRATCH[slot] = id (flags 0); return &SCRATCH[slot]
0x8f4744 (+0x38) -> SET:    if (!DBG_FLAG) b 0x31cc54; bx lr    // writes into the list are discarded
0x8f474c (+0x40) -> EMPTY:  if (!DBG_FLAG) b 0x31c9c4; mvn r0,#0; bx lr
```
Open (from the new button's handler, in the BsMenuMain-like context the stock storage button uses):
```
if (FUN_006d1d40()) { DBG_FLAG = 1; if (!FUN_006d2ff4()) DBG_FLAG = 0; }
```
Close: clear `DBG_FLAG` when the menu is gone (`FUN_006d465c()` returns 1 / `*(0x98c500) == 0`) — e.g. in the
existing frame hook, or hook BsMenuChest vt+0x18 (`0x8eb8bc` → `FUN_001c3c90`, the destroy). The stock storage
button opens the same menu with the flag clear, so normal storage is untouched.

Behaviour this gives: infinite supply (taking an item leaves it in the list); items the player drops *onto* the
list are discarded (debug "trash"); quick-store/split into the list is refused (−1). Taking registers the item as
collected (catalog/encyclopedia) like a normal pickup.

Bells: put category 0x02 in a tab (99,000-Bell bags 0x2117 etc.) — zero extra code; bags count as money when
spending (`FUN_002bfcfc`). For a direct top-up call `FUN_002bfadc(*(0xAAF14C)+0x6BD0, n)` (wallet) or
`FUN_00305a40(*(0xAAF14C), n)` (bank), or a dialogue EVENT 0.

Optional phase 2 (3D previews for furniture/clothes): catalog (menu 0x7C via `FUN_006d1ffc(0x7C,0)` or Vapecord
CFUNCTION `FUN_006d2888`) + free ordering into pockets (hook `0x21aef4`, give `*(0x94f328)+4` with
`FUN_002bf814`, price gates 0x21a5a4/0x21adf0) + listing everything requires either setting the collected bits
(permanent save change) or overriding them in the (not yet located) catalog list builder.

## 6. Open questions / live tests
1. Opening 0x89 outside the house (town) from our button: menu creation needs MENU_FLAGS (0x94fd58) bit 2; Vapecord
   does it from BsMenuMain context (VC). Test: open from the button in town, in a house, in a shop.
2. Page label with MAXP ≥ 10 / 100 (text box width) and arrow wrap; tab button labels/icons of `cng_strg_*`.
3. That no other path writes storage while DBG_FLAG is set (`FUN_002fb4d8` → `FUN_006ccf70` "send to storage"
   is outside the menu; only matters if it runs while our list is open).
4. Behaviour when dragging a list item onto an occupied pocket slot (expected: swap → player's item discarded).
5. Whether the catalog list builder can be overridden for "all items" without touching the save (not found).
