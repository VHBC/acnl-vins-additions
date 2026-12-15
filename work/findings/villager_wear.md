# villager_wear: "Wear this" - a villager changes into a given top on the spot (2026-11-06)

USA Welcome amiibo. Static research only (Ghidra MCP was down: used work/dc/*.c, tools/xr.py, raw code.bin).
**V** = read in code/data, **I** = inferred. Nothing run.

## 1. Recipe (blob C)

```c
#define npc_wear_req FN(0x6ea7ac, int, void *, int, const void *)  /* ctrl, prio, Item* -> 1 accepted / 0 */
#define item_kind    FN(0x2fcb34, int, const void *)               /* Item* -> Item.bin +0x0a (0x9b: no record) */

int wear_start(u8 *npc, u32 id) {                     /* npc = actor, held by hold_arm() */
    u8 *slot = *(u8 **)(npc + 0x1028);                /* its save slot */
    if (!slot) return 0;
    u32 it = id & 0xffff;                             /* Item = {u16 id, u16 flags}; plain top: flags 0 */
    if (item_kind(&it) != 6) return 0;                /* tops only (see 3) */
    if (!npc_wear_req(npc + 0x78, HOLD_PRIO, &it)) return 0;   /* action 0x11 at prio 2; item copied now */
    put32(slot + 0x249a, it);                         /* saved clothes (unaligned: byte writes, as villagers.c) */
    return 1;
}
/* done: npc[0xa8] == 0x11 && npc[0x78 + 0x4dc] != 0  (= actor+0x554). Then hold_tick re-arms the idle by itself. */
```
- Same frame, no waiting, the hold stays on. The game then: next NPC execute runs action 0x11, which plays anim 0x106
  `trans_change1` + smoke (effect 6) + sound; at anim frame 12 it puts the item on the model; the model loads the
  texture over the next frames on its own; at the end of the anim it goes back to the base anim and sets +0x4dc.
- Add a timeout (~90 frames, the anim is 33): if 0x4dc is still 0, call `npc_idle(npc+0x78, 2, 6.0f)` / let
  hold_tick take over. If anim 0x106 fails to start (enter 0x6e752c sets ctrl+0x553 = 0), the late update never
  ends the action (it only looks at anim 0x106) and the prio-2 action would stay forever (V for the code path).
- Clothes without the spin: write slot+0x249a and also `*(u32*)(npc + 0xb0c + 0x37c) = it` (model clothes;
  = actor+0xe88, 4-aligned). Changes a few frames later (async load, see 5). Writing only the slot also works,
  without the spin, at the villager's next action start (the pin, see 3).
- Taking the item from the player's pockets is separate (not covered here).

## 2. How the stock game does it (V)
- Action table 0x880744 entry 0x11 = {enter 0x6e752c, update -, late 0x6e772c, exit 0x6e6d7c}. The late slot is
  called every NPC execute from `FUN_0057a474` at 0x57adfc via `FUN_006ea318(ctrl)` (resolves the open question
  in title_doll_anim.md).
- Requester: **`FUN_006ea7ac(ctrl, prio, Item*)`**: `FUN_006e7204(ctrl, 0x11, prio, 0xae5658, [sp]=&0, [sp+4]=&0,
  [sp+8]=0, [sp+0xc]=0x8806bc; s0=0.75, s1=6.0)`, then on success `ctrl+0x4a0 = *item`. Its only BL caller:
  `FUN_002319a0` (entry `mov r2,#0`, falls into 0x2319a4), a PMF in table 0x9538ec entry 9 (start 0x95397c,
  poll 0x953984 = `FUN_002319ec`). The table is the talk-flow event helper `FUN_0023623c(helper, recept, ev)`:
  **MSBF flow events 0x1d and 0x1e -> handler 9** = "villager changes into helper+0x18" with
  `FUN_006ea7ac(*(recept+0xf0)+0x78, 0, helper+0x18)`. Poll: when actor+0xa8 (ctrl+0x30) == 0x11 and
  ctrl+0x4dc -> `FUN_006e9c2c(ctrl, 0, 6.0)` (idle), helper+0x33 = 1 -> helper+0x18 cleared to 0x7ffe.
- `FUN_006e8560` (the old note's "only requester") is the **online** packet decoder (called from 0x578c6c only
  when actor+0xaa0 != 0): it rebuilds the u32 item from the packet and does the same `ctrl+0x4a0 = item`.
- Request data path: ctrl+0x4a0 -> (executor `FUN_006e6dc4`) ctrl+0x4d4 -> **ctrl+0x508 = the item action 0x11
  applies**. `FUN_006e7204` zeroes 0x478..0x4a4, so the item must be written after the request (the wrapper does).
- Enter 0x6e752c: `m->vt[0](m, 0x106, 2, ...)`, face ctrl, sound `FUN_005c4534(item)` (per-item sound from
  Item.bin +0x1a high nibble) else 0x1000530, effect 6 at a joint, ctrl+0x4dc = 0. Online only: actor vt+0x154
  (0x6319a0, broadcast of slot clothes) + packet at actor+0xaa0.
- Late 0x6e772c: if the anim is 0x106 and not ended and frame 12.0 passed (`FUN_00745f8c`): `model = actor
  vt+0xfc` (0x631a00 = **actor+0xb0c, the NpcModel**); if `FUN_002fcb34(ctrl+0x508)` is **6 or 0x47**:
  `model+0x37c = item`, tail-call actor vt+0x140 (AcNpcNml 0x5782c0 = `bx lr`; the outdoor subclass may
  override: I). When the anim ended: base anim actor+0x830, ctrl+0x553 = 0, **ctrl+0x4dc = 1**.
- **No save write in action 0x11.** Stock writers of slot+0x249a: recept code `FUN_0063cb74` (writes the given item
  into slot+0x249a and recept+0x130, state 1 restores the old one: gift "I'll wear it", I) and `FUN_00635b04`
  (picks a random top `FUN_002fe9c8(..,6,10,0)`, writes slot+0x249a, sets actor+0x5a0). Online: `FUN_0033527c`.

## 3. The clothes "pin" (why the slot must be written) (V)
- At villager load (AcNpcNml vt+0x7C = Thumb 0x116f98): `actor+0x5a0 (= ctrl+0x528) = slot + 0x249a` (a pointer)
  and `FUN_00205f50(model, slot+0x249a)` -> model+0x37c = saved clothes. So after a reload it wears the slot value.
- Executor `FUN_006e6dc4`, on **every** action start except 0x11: if `*ctrl+0x528` differs from the displayed tops
  (`FUN_00766b90(model)` bank entry +0x2e + (bit0 of +0x24)*4, compare `FUN_0076aa04`) -> model+0x37c =
  *ctrl+0x528. If we only ran action 0x11 without the slot write, the next action (hold_tick's idle) would put the
  old clothes back at once. With the slot written first, the check matches and nothing reverts.

## 4. Which kinds (V unless marked)
- Kind getter: **`FUN_002fcb34(Item*)`** = `FUN_005361a8(item)` (Item.bin record) +0x0a, 0x9b without a record,
  0 if > 0x9a. Kinds (table 0x877770): 6 Tops 0x2495-0x2681, 7 OnePiece, 9 Bottoms, **0x47 MyDesignTexture
  (one id, 0x33a7)**.
- Action 0x11 swaps only kinds **6 and 0x47** (late update); `FUN_00335214` uses the same "wearable" test (6/0x47).
  A dress (7) or bottoms: the spin plays but nothing is put on.
- But the pin (3) and the model loader have no kind check: a dress written into slot+0x249a would be put on at the
  next action start, as a "cloth" texture of the dress on the villager's top mesh (dress layout: looks wrong, I).
  So test `item_kind == 6` before writing anything.
- Custom tops (blob/items.c): their Item.bin record is the template's copy with kind 6 (custom_clothing.md), so the
  test passes and the NPC tops bank loads them (custom villagers already wear custom tops via kit: tested
  2026-10-26). A removed custom folder turns saved custom tops into a stock top of the shape (items.c), fine.
- Designs (0x47) work in action 0x11, but need the design flags in the high u16 and are reverted on move/transfer
  (below): out of scope.

## 5. Texture loading (V)
- NpcModel vt+0x4c = `FUN_006ab978` (per-frame model update): if model+0x37c is 0x7ffe (`FUN_002fcaf4`) -> the
  model's own "cloth" texture (`FUN_0020407c`). Else, if it differs from the displayed one: NpcTopsBank (vtable
  0x8ebc1c, entries in `BankTable<NpcTopsBank,10>` at *(model+0x4cc)+0x1b0, 0x260 bytes each) frees the back
  buffer (vt+8 0x7c9e68), loads with vt+0x14 0x1cdb60 -> `FUN_005364c8` (Item/Model/<name>.bcres by the item's
  model name, or the design texture if `FUN_0076abd4`), polled each frame, then applies vt+0x18 0x1cda00 and flips
  bit0 of +0x24. Two buffers per villager: no extra VRAM over a normal shirt change (32x128 RGBA4, I).
- So nothing to wait for in our code; the swap shows a few frames after anim frame 12, under the smoke.

## 6. What could revert it
- Tops: nothing found in the daily path. `FUN_0031237c(slot)` (from move/transfer `FUN_00112d9c`/`FUN_00114088`,
  0x1add58) resets only design clothes (kind 0x47/0x48 or id 0x9d) to the Package default (holder 0xa8349c) or
  0x2580/0x2581 (personality 4..7 / others). Tops survive.
- Our own villagers.c `sync_items` rewrites slot+0x249a..+0x24ee (custom villagers only) when the Package record
  checksum changes (json edited) - by design.
- Persistence: the slot is in the save buffer; the stock writers above write it the same way in RAM and the game
  saves it on its next save (I: its save path recomputes the CRCs). No "favorite clothes" field exists besides
  the Package record +0 (default clothes, read only at move-in / the design reset).

## 7. Notes / risks
- Priority (V, `FUN_006e7204` / `FUN_006e6dc4`): a request is refused only if prio < the pending prio; it runs when
  the running prio <= its prio or the running action finished. Prio 2 over our prio-2 hold is accepted and runs
  next execute; hold_tick then sees `ours_pending` / `ours_running` (0x4dd = 2, 0x4dc = 0) and keeps quiet until
  0x4dc = 1. Do not use prio 0: the hold's own prio-2 idle would block it.
- Do it after the talk (as with kiss): during a TalkRcpt the talk's own prio-0 requests would be refused meanwhile.
- Live checks: u16 at *(npc+0x68)+0x70 = 0x106 during the spin; `npc[0xa8]` = 0x11; `*(u32*)(npc+0xe88)` = item
  after frame 12; slot+0x249a = item; reload the area -> still wearing it.
