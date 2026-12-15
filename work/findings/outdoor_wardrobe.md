# outdoor_wardrobe — why A on a displayed wardrobe/dresser softlocks in the town, and the fix

USA Welcome amiibo. Static research only. **V** = read in raw disassembly (`tools/xr.py`, or capstone on
`work/mods/Ftr_00b99000.bin` / `Indoor_00b08000.bin` with the thunk-resolving helpers in
`scratch_outdoor_wardrobe/md.py` / `mdi.py`), **I** = inferred. Module addresses are at the OLD dump bases
(Ftr 0xb99000, Indoor 0xb08000); at runtime ModuleFtr base = `*(u32*)0x14fc18 - 0x1d0c4` (V: 0x14fc18 is the
static import of Ftr text offset 0x1cf44+0x180 = 0x1d0c4, `tools/crs_imports.py`).

## 1. Summary

* **Cause (V): the chest never answers the "interaction begins" event, so the player's interaction mode never
  ends.** A on a storage piece (profile 0xC7, AcFtrChest) creates player **mode 2** ("check object",
  `FUN_0052c4d8`). Mode 2 freezes the player (player state 0xf) and sends events 3 and 4 to the chest, then waits
  for the chest to release it (`FUN_0052c790`, which only the chest's own close sub-state calls). The chest's
  event handler (Ftr `FUN_00b9adf4`, vt+0x50) ignores event 4 unless room flag 8 (`bl` at Ftr **0xb9ae48**).
  In the town the mode waits forever at mode+0x1a = 5 → **softlock = candidate (b)**.
* **Candidate (a) comes next (V for the code, I for the outcome).** Once the gate is passed, the chest asks for
  the locker menu 0x3D itself (`FUN_006d24bc` → `FUN_006d1ffc(0x3D,0)`). Then it waits until the menu has
  come and gone (`FUN_006d465c`). BsMenuMgr only spawns a menu while MENU_FLAGS bit 4 is set. In the town the
  map panel is up, so the request would stay at G+2 = 2, the chest would sit in sub-state 4, and the game would
  softlock again. There is also a second module gate (I checked it): even with flag 8, the town is not
  "own house" (`FUN_005b6a10`), so the stock handler would choose the "this is someone's dresser" message path
  (sub-state 6), not the open path.
* **Recommended fix (make it work):** hook the single place where modes 1/2 send event 4 (main exe **0x165308**
  `blx r3`). After the stock handler returns, if the room is the village, the actor is a 0xC7 chest and it did
  not react (actor+0x835 still 0), do what the stock handler does indoors: **actor+0x835 = 1** (sub-state 1
  "open"). Its init is `mov r0,#1; bx lr`, so this one write equals Ftr `FUN_00bae97c(actor,1)`, and no module
  address is needed. In the same place, take the bottom screen down the way stock BsMenuMain does: **G+8 = 0**
  (tab bar → tabs out) and **G+9 = 0** (BsMenuMgr removes the town map → bit 4). After the closet closes, put it
  back with **G+9 = 1, G+8 = 2** (tabs in with map sync). The rest is stock: the player's open/close animations
  (states 0x95/0x97), the door animation through `FUN_004e7e38` (gate already widened by patch X at 0x4e7e98),
  the 0x3D request, the closet with the dresser data at player+0x92F0, and the release.
* **Minimal fix (only stops the softlock):** in the same hook, call `FUN_0052c790(actor)` instead → mode ends,
  the player is idle again, the wardrobe does nothing (as it did before this mod's grab work). An IPS-only
  variant: 0x572868 `b 0x5c56dc` → cave that returns 0 in village rooms (no mode is created at all).

## 2. How it works indoors (end to end)

### 2.1 A press → mode 2 (main exe, V)
1. A handler `FUN_0067bec0` → `FUN_0066a554` (patch R also calls it from the outdoor branch) → state 0x62
   (`FUN_0065795c`). On a short press, its update calls `FUN_00762e5c` → `FUN_004e13d0(0x9c8fd4)`.
   That gives profile 0xC7/0xC8 priority (`FUN_007519d8`/`FUN_00751990`) and calls `FUN_00573aac(chest)`:
   `if (+0x7a4 == 0) { if (+0x7a5) +0x7a3 = ~+0x7a3 & 1; return 1; }` (toggle request).
2. Chest class update vt+0xb8 = Ftr `FUN_00b9a088`: it runs the sub-state exec (table 0xbbc274, index +0x835),
   then the main-state exec (table 0xbbc1f4, index +0x834). Main state 1 ("closed", exec Ftr 0xb9a1c8):
   `if (FUN_00751224(actor) /*+0x7a2 != +0x7a3*/ && touch record ok)`. For kind 0x17 (bureau) it first checks
   the tiles in front of the doors (occupancy `FUN_004e9a28`, heights `FUN_006c602c`/`FUN_004e9fe8`,
   `FUN_006c8560`, `FUN_006c8928`). Blocked → `FUN_00577410(actor,1,0)` (refuse). Otherwise, at 0xb9a434:
   `b thunk → FUN_0057282c(actor, 0)`.
3. `FUN_0057282c` (0x57282c): `if (FUN_0069335c(room)) return;` (town: 0). Then
   `if (*(u16*)(actor+0xc) == *(u16*)0x88709e /*0xC7*/) b FUN_005c56dc` (at **0x572868**). That calls
   `FUN_0052c4d8(actor)` (mode object: +0x10 player id, +0x14 actor id (+0x54), +0x18 = 1, **+0x19 = 2**,
   +0xc = 3, +0x1b = 0) and sets `*(u8*)0xaadad4 |= 1` (DAT_005c5704).

### 2.2 Mode 2 life cycle (V)
Mode manager `0x9516a0` (+0xc = current mode). Handler table 0x85e248, 0x10 bytes per mode: +0 init,
+4 exec, +8 wait, +0xc end. Mode 2 = 0x85e268: `{0x165cf8, 0x165194→0x165198, 0x18973c, 0x189648}`.
Per frame `FUN_0052d4fc`: `FUN_0052bedc` (init until it returns ≠0, then +0x18 = 2), `FUN_0052bdec` (+0x18==2:
exec, ≠0 → 3), `FUN_0052da4c` (+0x18==3: wait, ≠0 → 4), `FUN_0052d950` (+0x18==4: end, then free).
* init `FUN_00165cf8`: +0x1c = 4. Then `FUN_005c48c8(0x21,0)` → `FUN_006548ac(player,0xf,..)` = **player state
  0xf** (frozen, waiting). +0x1a = 4 (or 0xb, then 4).
* exec `FUN_00165198`, +0x1a == 4: **event 3** `vt+0x50(actor, 3, 4)` (blx at 0x165278). Then, depending on
  `FUN_0076f7e8`/vt+0x6c, it goes through +0x1a 6 or 7 or straight on, sets **+0x1a = 5** and sends **event 4**:
  `0x1652f4: ldr r0,[r5]; mov r2,#4; mov r1,r4 (=+0x1c=4); ldr r3,[r0,#0x50]; mov r0,r5; 0x165308: blx r3`.
  All paths reach this one `blx` (0x1652c8 / 0x165350 / 0x165380 → 0x1652f4; 0x1653ac → 0x1652f4).
* wait `FUN_0018973c`: `+0x1a == 1 || 2 → return 1`; `+0x1a == 5 → return 0` (**waits here**).
* end `FUN_00189648`: waits for `FUN_005c0a68()` (player back to idle). Then it sends event 0xe to the actor,
  +0x1a = 0xc, and the mode is freed.
* Release = `FUN_0052c790(actor)` (0x52c790): `if (!flag 0x10 && !flag 0x8000000 && (mode 1 || mode 2) &&
  actor+0x54 == mode+0x14) mode+0x1a = 1;`.

### 2.3 The chest's reaction (ModuleFtr, V)
Event handler vt+0x50 (vtable 0xbbd478 word +0x50 = 0xb9adf4):
```
0xb9ae04 ldr r3,[r0,#0xf0]; blx r3; cmp r0,#0; bne out      ; vt+0xf0 = 0x5723a0 (busy test, ends in FUN_0069335c)
0xb9ae18 cmp r4,#4; beq ev4 ; cmp r4,#0xe; bne out; b FUN_00bae97c(actor,0)   ; 0xe -> sub-state 0
ev4: 0xb9ae3c bl ->0x2f74c8 ; mov r0,#8 ; 0xb9ae48 bl ->0x2f74e0 ; beq out   <-- GATE (module +0x1e48, lr +0x1e4c)
     0xb9ae80 bl ->0x5b6a10 (own-house room?) ; bne open                       (module +0x1e80, lr +0x1e84)
     item == 0x2082 -> open ; item == 0x2081 && FUN_00305f2c() != 3 -> open ; else -> msg
open: FUN_00bae97c(actor,1)   msg: FUN_00bae97c(actor,6)
```
`FUN_00bae97c(actor, n)` (Ftr +0x1597c) = `if (init_table[n]()) actor+0x835 = n` (init table 0xbbc214).

Sub-states (init / exec, all V):
| n | init | exec |
|---|---|---|
| 0 | 0xb99f20 `return 1` | 0xb99f1c nothing (idle) |
| 1 | **0xb9a8ac `mov r0,#1; bx lr`** | 0xb9a89c → 2 |
| 2 | 0xb9ab20: kind 0x17/18/19 → `FUN_005c1520(0/1/2)` = **player state 0x95** (open-dresser anim, `FUN_0065e140`) | 0xb9a9a8 → 3 |
| 3 | 0xb9a9d0: timer +0x844 = 0x28; `FUN_004e7e38(actor,2,-1,-1,1)` (door opens; flag-8 gate 0x4e7e98 already FLAG8OR4, patch X) | 0xb9a8f4: `if (+0x834 == 3) { if (FUN_006d24bc()) →4; else if (timer done) →5 }` |
| 4 | 0xb9a950 `return 1` | 0xb9a8b4: `if (FUN_006d465c()) → 5` (menu closed) |
| 5 | 0xb9aac8: `FUN_005c1c3c(idx)` = **player state 0x97** (close anim, `FUN_00660d4c`); `FUN_004e7e38(actor,0,..)` door closes | 0xb9a994: `if (+0x834 == 1) FUN_0052c790(actor)` → **mode released** |
| 6-9 | someone else's dresser: player 0x95 anim, door, message `NPC_Obj_Chest` #`FUN_00baeb70` (flag-8 gate 0xbaeb9c inside) | |
| 10/11 | message done → close, release (as 5) | |

`FUN_006d24bc` (0x6d24bc, V): `if (FUN_006d1ffc(0x3D, 0)) G+0x50 = -1;` → **BsMenuChest, locker 0x3D**
(ChangeStockItem `FUN_00297724`, dressers at player+0x92F0, see debug_items_money.md). Player states 0x95/0x97 are
ModuleIndoor routines (static table 0x843634 entries are CRS imports from ModuleIndoor). The 0x95 update
(Indoor 0xb59958) and the 0x97 enter/update (0xb5b2d0 / 0xb59e74, the latter → `FUN_0067c674` idle) have no
room tests (V for those three).

### 2.4 Why the menu spawns indoors (V for the code, I for the room state)
Spawner `FUN_006d1d78`: `G+2 == 2 && !FUN_005ce6dc() && ((MENU_FLAGS & 4) || room == 0xA4) && id < 0x8c`.
BsMenuMgr create (0x6d3fc8) sets `flags = flags & ~2 | 4`. In flag-8 rooms the panel logic `FUN_006d20f4` only
writes G+9 = 2 and never builds the town map (0x6d2174–0x6d21a8). So in a house nothing replaces bit 4, and the
chest's 0x3D request spawns at once.

## 3. Differences outdoors (what hangs)

| what | where | effect | confidence |
|---|---|---|---|
| Chest ignores event 4 | Ftr 0xb9ae48 `bl ->0x2f74e0(8,room)`; `beq out` | mode 2 stays at +0x1a = 5 (wait handler `FUN_0018973c` returns 0 for 5). Player stays in state 0xf → **the softlock seen** | high (path read end to end; not live-measured) |
| Not "own house" | Ftr 0xb9ae80 `bl ->0x5b6a10(room)` (6-byte list of the current player's house rooms, `FUN_002ff8b0(4)*6 + 0x5b6a78 table`) | even with flag 8 the town would take the message path (sub 6), not the closet | high |
| Locker menu never spawns | spawner 0x6d1dac `tst r0,#4`; town map up (bits 2), only G+9 = 0 takes it down (BsMenuMgr 0x6d2254 → `FUN_006d1820`, map destroy 0x6d1b90 sets bit 4) | after fixing the gate: request accepted (G+2 = 2), never spawned, chest in sub 4 forever → softlock again | high for the code; the same pattern was live-confirmed in debug_tab_close attempt 2 |
| Door anim / class state | `FUN_004e7e38` 0x4e7e98, `FUN_004e8d5c` 0x4e8d98 | already FLAG8OR4 (patch X, build_mod.py line ~531) | high |

Writers of G+9 (0x94fd15) = 0 in all of code.bin (literal-pool scan, plus a G-base `[rX,#9]` scan, plus a movw
scan): BsMenuMain 0x1a0778 / 0x1a0a90, tab bar state 4 0x6d5a34 and states 9/25 (chat / photo). ModuleIndoor
(0xb326bc, 0xb32a74) and ModuleVillage (title flow) write only G+9 = 1 or 2. ModuleOutdoor does not import
G+8, G+9 or G at all (`scratch_outdoor_wardrobe/outdoor_imports.txt`).

## 4. How stock opens a bottom-screen menu from the field (the recipe to copy)

**Tab-bar command byte G+8 = 0x94fd14** (V): BsMenuTab's per-frame `FUN_006d4be8` reads it, resets it to 0xb
and dispatches (table 0x6d4c0c):
* 0 = **tabs out**: unless already in tab-out / list+0x10, `tab[0x191b] = -1`, state "タブＯＵＴ" (init 0x6d78b8
  locks buttons, all tabs out; exec 0x6d596c → state 0 "待機", which does nothing).
* 1 = **tabs in** (state "タブＩＮ", exec 0x6d52f4: anim done → release mode 7/0xd → state 3).
* 2 = **tabs in with map sync** (unless room flag 0x4000/0x20000000): state 18 "地図同期タブ入場"
  (init 0x6d7d00: outdoors & not campground → G+9 = 1; exec waits bit 1) → state 7 (tabs in, waits bit 2) → state 3.

**BsMenuMain** (the in-house panel / pockets coordinator, state table 0x84b068) wraps every field-opened menu with:
* take-down init (0x1a0a70, also 0x1a03e8/0x1a074c):
  `if (mgr+0x1e4) G+9 = 0; else flags = flags&~2|4;  if (mgr+0x1e8) G+0xd = 0;`
  `if (mgr+0x1f0 || mgr+0x1ec) { flags |= 0x20; tab[0x191b] = 10; FUN_00694918(*0x94f708, 10); }  G+8 = 0;`
* exec 0x1a0a10: `if (!mgr+0x1e4 && !mgr+0x1e8 && FUN_006d1d40() && request()) next;` (waits for the panel to go)
* exec 0x1a0988: `if (FUN_006d465c()) next;` (menu closed)
* return init 0x1a0854: `G+9 = 1; G+0xd = 1; G+8 = (mgr+0x1e4 && *(u8*)0x94fc20) ? 1 : 2;`

In the town, `FUN_006d20f4` then does the work. G+9 == 0 with the map ready gives `FUN_006d1820` (map exit
animation) and G+9 = 2. The map wrapper deletes itself when its child is gone, and its destroy 0x6d1afc sets
flags `&~2|4` and mgr+0x1e4 = 0. G+9 == 1 with no map and no room panel (not the campground) gives
`FUN_00529c80(0x219)` (new BsMenuMap) and G+9 = 2. The auto-recreate block (0x6d21c8) runs only while **no**
mode object exists, and only once per scene (+0x3c), so it does not interfere.

Not found: how the stock **town mailbox** gets its menu. ModuleOutdoor's mailbox object (cro.py fake base
0xc089fc) uses the same pattern as the chest: anim → `FUN_006d2918` (= request 0x41) → `FUN_006d465c` →
`FUN_0052c790`, with no G+8/G+9 write that I could find. Either a mechanism I missed frees the bottom screen
during town interactions, or the mailbox relies on something else. See §6 test 2. The fix below works either way
(the restore step checks the map's state before acting).

## 5. The fix

### 5.1 Recommended: wardrobes work in the town (blob C + one guarded hook)

IPS (build_mod.py), next to BGMGUARD in dead block D (assert end ≤ 0x14eabc; `put()` rejects overlaps):
```python
CHESTGUARD = BGMGUARD + 0x20            # 6 words incl. literal
src = f"""
    ldr ip, ={BLOB:#x}
    ldrb ip, [ip]
    cmp ip, #0x56                @ 'V': blob loaded
    bxne r3                      @ stock: what the replaced blx r3 did (lr = 0x16530c from our bl)
    b {JT(28):#x}
"""
enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, CHESTGUARD); put(CHESTGUARD, bytes(enc))
put(0x165308, w(br(0x165308, CHESTGUARD, link=True)), expect=w(0xE12FFF33))   # mode 1/2 exec: event send blx r3
```
0x165308 is not branched to and not patched yet (V). The next instruction (0x16530c `mov r0,#0`) does not use
r0–r3, so they are free after the call. r4–r11 are callee-saved.

start.S (slot 28 = 0xAF9078):
```
    b      chest_ev_stub                @ +120 slot 28: mode 1/2 "send event" call (0x165308)
chest_ev_stub:                          @ r0 = actor, r1 = event, r2 = 4, r3 = actor->vt[0x50]; lr = 0x16530c
    push   {r0, r1, r4, lr}
    blx    r3                           @ the stock event handler
    pop    {r0, r1}
    bl     c_chest_event
    pop    {r4, pc}
```
C (main.c; `village()` is in layer1.c):
```c
#define G_TABCMD   0x94fd14   /* G+8: tab bar command (0 out, 1 in, 2 in + map sync) */
#define G_PANEL    0x94fd15   /* G+9: town map (0 take down, 1 create) */
#define MAP_READY  0x94fc20
#define chest_release FN(0x52c790, int, void *)          /* mode 1/2 for this actor: mode+0x1a = 1 */
enum { W_IDLE, W_WAIT_MENU, W_MENU };
static struct { s32 state, timer; } ward;

void c_chest_event(u8 *actor, int ev) {
    if (ev != 4 || !actor || *(volatile u16 *)(actor + 0xc) != 0xC7 || !village()) return;
    if (actor[0x835] != 0) return;                       /* the stock handler reacted */
    u8 *mgr = (u8 *)U32(MENU_MGR);
    int busy = ((int (*)(void *))((u32 *)*(u32 *)actor)[0xf0 / 4])(actor);   /* stock handler's first test */
    if (busy || !mgr || !menu_can_open() || ward.state != W_IDLE) { chest_release(actor); return; }
    actor[0x835] = 1;              /* = Ftr FUN_00bae97c(actor, 1): open path (its init is "return 1") */
    U8(G_TABCMD) = 0;              /* as BsMenuMain 0x1a0a70: tabs out ... */
    if (U32(mgr + 0x1e4)) U8(G_PANEL) = 0;                                /* ... town map down -> bit 4 */
    else U32(MENU_FLAGS) = (U32(MENU_FLAGS) & ~2u) | 4;
    ward.state = W_WAIT_MENU; ward.timer = 0;
}

static void wardrobe_restore(void) {
    u8 *mgr = (u8 *)U32(MENU_MGR), *tab = mgr ? (u8 *)U32(mgr + 0x1e0) : 0;
    if (mgr && U32(mgr + 0x1e4) == 0) { U8(G_PANEL) = 1; U8(G_TABCMD) = 2; }        /* map + tabs back */
    else if (tab && U32(tab + 0x20) == 0x6d5128) U8(G_TABCMD) = 1;                   /* map is up, tabs still out */
    ward.state = W_IDLE;
}

static void wardrobe_tick(void) {              /* call every frame from hook_player_exec (local player) */
    switch (ward.state) {
    case W_WAIT_MENU:                          /* chest sub 1->2->3 (door ~1 s), then it requests 0x3D */
        if (U8(MENU_REQ + 2) == 3 || U32(0x98c500)) { ward.state = W_MENU; break; }   /* spawned */
        if (!mode_active(2, 0) || ++ward.timer > 600) {     /* chest gave up (sub 3 timeout) or never spawned */
            if (U8(MENU_REQ + 2) == 2) U8(MENU_REQ + 2) = 1;   /* cancel, as 0x6d1d9c does: chest sub 4 -> 5 */
            wardrobe_restore();
        }
        break;
    case W_MENU:
        if (menu_can_open()) wardrobe_restore();             /* closet closed: G+2 == 1, no menu */
        break;
    }
}
```
Expected sequence (all stock after our writes): A → mode 2 → events 3 and 4. Our hook sets sub 1, tabs out,
map exit. Then: player state 0x95 (open anim); `FUN_004e7e38(.,2)` (door opens) → main state 3; sub 3
requests 0x3D (accepted, G+2 = 2); bit 4 → BsMenuChest 0x3D (closet) → close; G+2 = 1 → our restore (G+9 = 1,
G+8 = 2: map rebuilt, tabs in); sub 5: player state 0x97, door closes → main state 1 → `FUN_0052c790` → mode
end → player idle, event 0xe → sub 0.

Size: guard 6 words; stub 5 instructions; C about 60 instructions. No module address is needed. If one is ever
wanted: Ftr base B = `*(u32*)0x14fc18 - 0x1d0c4`; `FUN_00bae97c` = B+0x1597c (first word 0xE92D4070);
lr of the flag-8 call = B+0x1e4c; lr of the own-house call = B+0x1e84. An lr check in a hook on the very hot
`FUN_002f74e0` would also work, but the hook above avoids touching that function.

### 5.2 Minimal: stop the softlock only
Same guard, stub and slot, with
```c
void c_chest_event(u8 *actor, int ev) {
    if (ev == 4 && actor && *(volatile u16 *)(actor + 0xc) == 0xC7 && village() && actor[0x835] == 0)
        chest_release(actor);      /* mode 2 -> +0x1a = 1: wait handler returns 1, end handler idles the player */
}
```
IPS-only alternative (no blob): `0x572868: b 0x5c56dc` (EA014B9B) → `b CHESTGATE`, with CHESTGATE =
`push {r0,lr}; bl VILLAGE; cmp r0,#0; pop {r0,lr}; movne r0,#0; bxne lr; b 0x5c56dc` (7 instructions, needs cave
space). No mode is created. The toggle request is consumed by the execute every frame (`+0x7a2 = +0x7a3`), so
nothing repeats. A press then does a short grab-start and nothing else.

## 6. Open questions / live tests
1. Before patching, while the game is stuck on a wardrobe in town, read over RPC: mode object `*(0x9516a0+0xc)`
   (+0x19 should be 2, +0x1a should be 5), player state byte +0x1a9 (expected 0xf), chest +0x835 (expected 0),
   +0x834 (expected 1). This confirms §3 row 1.
2. Stock town mailbox: with RPC, read MENU_FLAGS 0x94fd58, G+8/G+9 (0x94fd14/15) and `*(*0x94fd3c+0x1e4)` while
   the letter list is open. If bit 4 is set there without G+9 = 0, a stock mechanism exists that I did not find.
   The fix still works, because the restore step checks the map first.
3. After 5.1: open/close the closet 3 times in a row. Then check that the tabs and the map come back, that the
   player walks, and that the pockets tab opens and closes normally. Also try a kind 0x1a/0x1b storage item
   (no player animation in sub 2 for those kinds, V).
4. Bureau (kind 0x17) placed with its front against another piece: expect a bump (`FUN_00577410`) and no mode.
5. `FUN_005c56dc` also sets bit 0 of `*(u8*)0xaadad4` (DAT_005c5704); its meaning is not known. It is stock behaviour
   in both variants except the IPS-only one.

Scratch: `work/findings/scratch_outdoor_wardrobe/` (md.py / mdi.py module disassemblers with thunk names,
thunks.txt, thunks_ind.txt, outdoor_imports.txt).
