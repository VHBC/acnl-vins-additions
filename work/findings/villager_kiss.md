# villager_kiss — friendship gate + "kiss" presentation building blocks

USA Welcome amiibo, main executable. **V** = read in raw disassembly / decompile / data file, **I** = inferred.
Static only; nothing was run. Scratch: `work/findings/scratch_villager_kiss/` (`seadPtcl.ptcl` extracted from the
ROM at 0x115a3710, `emitter_sets.txt` = all 583 particle effect ids with names).

## 1. Summary
- Friendship is a **0..255** value per (villager, player), stored in the villager's per-player "memory" record.
  Read: `mem = FUN_00309eb8(villager, playerBlock + 0x55A6)`, `f = (mem[0xB9] >> 1) | ((mem[0xBA] & 1) << 7)`.
  The game's own level table is {200,150,100,60,30,0} (level 0 = best). Max raw value = 255. (V)
- Villager of the current talk partner: `npc = FUN_0052c878()` (talk partner actor), `villager = *(u32*)(npc + 0x1028)`
  (AcNpcNml field = pointer to the villager's save slot). Current player block = `*(u32*)0xAAF14C`. (V)
- The game has a **friendship add** function: `FUN_00112f9c(villager, delta, 0, 0)` (THUMB), clamps to 0..255.
  Stock talk code calls it with e.g. delta 4. (V)
- There is no kiss, but every building block exists: player and villager share one **emotion system** (65 ids;
  4 = "Love" = mr_love anim + heart icon + SE_MR_04_LOVE, 0x1A = "Bashfulness" = mr_tere + blush icon). Player:
  `FUN_006739b8` (state 0xAF), with an optional **yaw** argument that makes the player turn to face a point while
  reacting. Villager: NPC action 0xC via `FUN_006eb990`; turning: NPC action 4 via `FUN_006e9be8`. (V)
- Particles: effect id = index in `Particle/seadPtcl.ptcl`; **0x1EC = `cgu_fob_smoke_heart`** (heart puff),
  0x121 `cg_mp_tere_a` (blush), 0x113 `cg_mp_happy`, 0x006 `cg_chg_kira` (sparkle). (V for the mapping; I for
  how 0x1EC looks — no stock call site found.)
- NPC emotions during a conversation are stock (TalkRecept vt+0xB4 requests them). Player reactions are stock
  only outside a conversation (the reaction menu path). So: **villager blush/heart while the talk is open;
  player "Love" + heart puff + turn right after the talk closes** (or both after it closes).

## 2. Friendship (all V)
### 2.1 Storage
- Save buffer `*(u32*)0x95BF74`; villager slots at `+0x292A4 + k*0x2518`, k = 0..9 (talk_button.md, stride
  literal 0x119304). Slot valid: `FUN_00301e20(slot)`. VID u16 at slot+0x2C. `slot+0x2516` (s8) = own index 0..9
  (`FUN_005bdc34`: `(code removed)`).
- Player memories: 16 records x 0xF2 at `slot + 0x8EE` (literal `0x309eec = 0x8ee`). Record +0x00 = the
  player's PersonalID; match with `FUN_00311a34(rec, pid)`.
  ```
  int FUN_00309eb8(int villager, pid)   /* THUMB; identical twin FUN_00309f84 */
    for (i = 0; i < 16; i++) if (FUN_00311a34(villager + 0x8ee + i*0xf2, pid)) return villager + 0x8ee + i*0xf2;
    return 0;
  ```
  PID of the current player = `*(u32*)0xAAF14C + 0x55A6` (talk handlers: `*(int*)(DAT_0xaaef18 + 0x234) + 0x55a6`).
- **Friendship** = 8 bits at bit 9..16 of the LE u32 at rec+0xB8:
  `(uint)(*(byte *)(rec + 0xb9) >> 1) + (*(byte *)(rec + 0xba) & 1) * 0x80` (FUN_0010f1e8, FUN_001119ac,
  FUN_005baa00 ...). Writer `FUN_001df598(rec + 0xb6, delta)`:
  ```
  v = (p[3] >> 1) + (p[4] & 1) * 0x80 + delta;  if (0xff < v) v = (delta < 1) ? 0 : 0xff;
  p[3] = p[3] & 1 | v << 1;   p[4] = p[4] & 0xfe | (v & 0x80) >> 7;          /* p = rec + 0xb6 */
  ```
- Other record bits: rec+0xBC bit7 = "registered/met" (checked by most talk conditions); rec+0xB7 bits 1-4 and
  bits 5-8 are 0..14 counters reduced on day change (FUN_0030cc40) — vapecord's "daily talk total".
### 2.2 Levels / "max"
- Table `0x88EC60` = {200, 150, 100, 60, 30, 0}. Level = first i with table[i] <= f (0..5).
  `FUN_0011b3d4(rec)` (THUMB) -> level of a record; `FUN_001141a4(f)` (THUMB) -> level of a value.
- Stock uses: villager photo gift needs level <= 1 (f >= 150) (`FUN_005baa00` case 0:
  `(code removed)`); level 0 (f >= 200) is the top tier in
  dialogue/mail (FUN_0010edd4, FUN_001119ac: present mail if `rand(400) < f`).
- Suggested gate: **f == 255** for "maximum" (strict) or **level 0 (f >= 200)** for "best friends" tier.
### 2.3 Friendship add (V)
```
void FUN_00112f9c(int villager, int delta, int playerBlock /*0 = current*/, int rules)   /* THUMB: call 0x112f9c|1 */
  if (!playerBlock) { FUN_003091e0(); playerBlock = FUN_003091ec(); }
  n = FUN_00311f7c(villager, delta, playerBlock + 0x55a6, rules);   /* -> FUN_001df598(rec + 0xb6, delta) */
  if (0 < n) FUN_00312434(playerBlock, n, 1);
```
`rules != 0` applies gender/mode adjustments (`FUN_002fc224()` 2..5 vs `FUN_0030e228(villager)` and pid+0x14
bit0) that can change or cancel the delta; `rules = 0` adds `delta` plainly. Returns silently if the villager
never met the player (record 0). Stock: `0x638834: r0 = *(npc+0x1028), r1 = 4, r2 = 0, r3 = 1; blx 0x112f9c`.
### 2.4 Which villager / which player (V)
- Talk partner: **`FUN_0052c878()`** -> actor while talk mode 1 or 2 is active (`FUN_003170f8(1,0)` /
  `FUN_003170f8(2,0)`), else 0 (talk_button.md).
- `*(u32*)(npc + 0x1028)` = villager save slot: AcNpcNml vtable slot 0x6316b0 -> `FUN_0076054c(npc)` reads
  `(code removed)` and passes it to `FUN_00309eb8`; talk handlers read `*(recept->actor + 0x1028)`.
  Special NPCs (Isabelle, shop keepers) are other classes: check profile `*(u16*)(npc+0xC)` is 0x191/0x192/0x194
  and that the pointer lies in the slot array before using it.
- Local player actor `FUN_005c33cc(4,0)` (= player_get_local; `FUN_005c33d0(4,0)` same). Player index is not
  needed (memory lookup is by PersonalID); if wanted: `(blk - (save + 0xA0)) / 0xA480`.

## 3. Emotions ("reactions"), shared by player and villager (V)
Table `0x951CBC`: 0x41 x {ptr, count, frames}; each of `count` records = {u16 anim, u8 icon, ..., u32 sound@+8}.
Name = `STR_Emoticon[id - 1]` (Script/Str/STR_Emoticon.umsbt; the name/anim pairing matches throughout).
| id | name | anims (Common pack) | icon | sound |
|---|---|---|---|---|
| 0x01 | Happiness | mr_niko1 (22 f) | - | 0x100058B SE_MR_01_NIKO |
| 0x02 | Laughter | mr_smile1/2 | 3 | 0x100058C |
| 0x03 | Joy | mr_happy1/2 (66 f) | 13 | 0x100058D |
| **0x04** | **Love** | mr_love1/2 (45 f) | **5 = heart (ModelEffect cg_mp_love)** | **0x100058E SE_MR_04_LOVE** |
| 0x05 | Glee | mr_uki1/2 | 22 | 0x100058F |
| 0x18 | Heartbreak | mr_situren1/2 | 17 | 0x10005A1 |
| **0x1A** | **Bashfulness** | mr_tere1/2 (60 f) | 20 (blush) | 0x10005A3 SE_MR_26_TERE_LV |
| 0x1D | Delight | mr_clap1 | - | 0x10005A6 |
| 0x20 | Greetings | mr_greeting1/2 | - | 0x10005A9 |
| 0x26 | Sunniness | mr_bigsmile1/2 | 28 | 0x10005AE |
| 0x27 | Shyness | mr_hesitate1/2 | - | 0x10005AF |
Others: 6 Anger, 7 Aggravation, 8 Outrage, 9 Worry, 0xA Sighing, 0xB Thought, 0xC Sadness, 0xD Distress,
0xE Sorrow, 0x10 Surprise, 0x11 Disbelief, 0x12 Shocked, 0x13 Cold Chill, 0x14 Fearful, 0x15 Agreement,
0x16 Inspiration, 0x17 Curiosity, 0x19 Sleepy, 0x1B Resignation, 0x1C Mischief, 0x1E Sneezing, 0x21 Pride,
0x24 Sheepishness, 0x29 Mistaken, 0x2A Flourish, 0x2B Daydreaming, 0x2C Showmanship, 0x2E Shrunk Funk Shuffle;
0x2F+ are special-NPC/minigame ones (some need other packs). All mr_* anims are in pack 0 Common (always loaded).
The player-side emotion does NOT check the learned list (only the menu does, list at playerBlock+0x89D0).

### 3.1 Player reaction (V)
```
int FUN_006739b8(u8* player, u32 emo /*1..0x40*/, u8 mode, u8 delay, u8 hold, u8 b15bit0,
                 s16* yaw /*0 = keep*/, u8 b14, u8 b15bit2)
  if (player[0x68+0x79] & 1) return 0;               /* FUN_00723af8(player+0x68) */
  a = FUN_00656c20(player);   a[0xe]=emo; a[0xf]=mode; a[0x10]=delay; a[0x11]=hold; a[0x14]=b14;
  a[0x12] = yaw ? *yaw : player.yaw, a[0x15] bit1 = (yaw != 0); ...;   return FUN_0064d0b8(player, 0xaf, a, 0);
```
State 0xAF (enter 0x681320, update 0x674368): enter calls `FUN_00654170(player, emo)` -> `FUN_00268db4`
(anim + icon) and arms the record's sound; update turns the player toward a[0x12] with
`FUN_006547e4(player, yaw, 5, 0x3000, 0x200)` when bit1 is set; `delay` frames before the anim starts, `hold`
frames after it; mode 1 = back to idle (`FUN_0065141c`) when done.
Stock call patterns: reaction menu `FUN_005c3560(emo, 1, 0, 0, 0)` -> `FUN_006739b8(pl, emo, 1, 0,0,0, 0, 1, 0)`
(gate `FUN_005c3e84()` = "reactions allowed now"); **face-a-point** `FUN_005c5714(Vec3* target)`:
`yaw = FUN_0057ba08(pl+0x14, target); FUN_006739b8(pl, 0x12, 1, 6, 5, 0, &yaw, 2, 0)`.
Yaw helper: `s16 FUN_0057ba08(Vec3* from, Vec3* to)` = atan2(dx, dz); `s16 FUN_007521a4(actor, other)` same on
actor+0x14.
Town: works anywhere the reaction menu works (room 0x5C special-cases mode). (I: in a talk it is not used by
stock code; FUN_005c3e84 rejects player states 0x21-0x23, 0x26-0x28, 0x5F-0x61, 0xBF, 0xC1.)

### 3.2 Villager reaction (V)
```
bool FUN_006eb990(u8* ctrl /* npc+0x78 */, u8 prio, u8 emo; float s0 /* stock: *(float*)0x88069c = 6.0 */)
   -> FUN_006e7204(ctrl, action 0xC, prio, 0xae5658, ...)  ; ctrl[0x49d] = emo
```
Action 0xC enter 0x6e955c: `FUN_00268db4(ctrl+0x38, emo, base anim npc+0x830)` (same table, anim, icon), holds
yaw (`ctrl+0x20 = npc+0x2e`); update 0x6e961c sets `ctrl+0x4dc` (= npc+0x554) = 1 when done.
Running test (stock, 0x57a840): `npc[0xa8] == 0xC && npc[0x554] == 0`.
Stock during conversation: NpcTalkRecept vt+0xB4 (`FUN_00230aa0`, `0x230ba4: r0 = recept->actor(+0xf0)+0x78,
r1 = 0, r2 = emo, s0 = 6.0; bl 0x6eb990`). NPC sound: `FUN_001c0c54(npc+0x9b4, id)`.

### 3.3 Villager turn (V)
```
FUN_006e9be8(u8* ctrl, u8 prio, s16* targetYaw, s16* zero /* 0x9537c2 */, u8 [stack] 0; float s0 = 6.0)
   -> FUN_006e7204(ctrl, action 4, ...)
```
Stock "face the player" (0x232070..0x2320f4): `d = FUN_007521a4(npc, player) - npc.yaw; if (|d| > 0x100)
{ y = npc.yaw + d; FUN_006e9be8(npc+0x78, 0, &y, 0x9537c2, 0; s0 = *(float*)0x88069c); }`. Done when
`npc[0xa8] != 4 || npc[0x554] == 1` (I for the exact done test of action 4).
**One pending request slot** (ctrl+0x474): a second `FUN_006e7204` in the same frame replaces the first unless
it has lower priority -> request turn, wait for it to finish, then the emotion.

### 3.4 Positions / yaw (V)
Actor position Vec3 at +0x14 (player and NPC), yaw s16 at +0x2E. A teleport as the game does it
(FUN_00674368): write +0x14/+0x18/+0x1C **and** +0x20/+0x24/+0x28, yaw +0x2E and +0x34.

## 4. Sounds and particles
- Sounds (names from GardenSound.bcsar STRG, V): SE_MR_04_LOVE 0x100058E (auto-played by emotion 4),
  SE_MR_26_TERE_LV 0x10005A3, SE_ACT_FEEL_HAPPY 0x1000565, SE_ACT_FRIENDLY_1/2 0x1000563/0x1000564,
  SE_ACT_PRESENT_OPEN 0x1000549, SE_SYS_ITEM_PRESENT_OPEN 0x1000407. No "kiss"/"chu" sound exists.
  Player: `FUN_0068dc14(player, id, 0)`; NPC: `FUN_001c0c54(npc+0x9b4, id)`. SE_MR_* live in seq file 602
  and must be loaded in town because reactions make sound there (I); FEEL/FRIENDLY in file 601 (I loaded).
- Particles: `FUN_0020758c(id, Mtx34*, 0)` / `FUN_002075d4(id, Vec3* pos, s16 rot[4], Vec3* scale (0xae5664 =
  unit), [sp] noCurve 0, [sp+4] kind 0)`. id = emitter-set index in seadPtcl.ptcl — verified against stock ids:
  6 cg_chg_kira (clothes change), 0xD4 cg_fni_open (furniture open, FUN_00571ee8), 0xE9/0xEB cg_fsh_float*
  (fishing), 0xF3 cg_itm_presentopen, 0x144 cg_ply_risebubble, 0x168 cg_scp_sparkstar.
  Candidates: **0x1EC cgu_fob_smoke_heart**, 0x121 cg_mp_tere_a (3 emitters), 0x113 cg_mp_happy,
  0x0F3 cg_itm_presentopen, 0x006 cg_chg_kira. Use noCurve 0 outdoors so the drum curve is applied.

## 5. Recipe ("Kiss")
Allowed: debug mode, or `f == 255` (or level 0 if a softer gate is wanted).
1. In the talk (choice handler, talk still open): remember `npc`, `villager`; request the villager's
   **Bashfulness 0x1A** (blush icon + SE_MR_26) — stock-supported mid-conversation. Close the talk.
2. After talk mode ends (`!mode_active(1,0) && !mode_active(2,0)`) and `FUN_005c3e84()`:
   - frame 0: villager turn to the player (3.3) [player already faces it after a talk].
   - when the turn is done (or after ~10 frames): player **Love 0x04** with yaw to the villager
     (`FUN_006739b8(pl, 4, 1, 0, 8, 0, &yaw, 2, 0)`), villager **Love 0x04** (`FUN_006eb990`), heart puff
     `FUN_002075d4(0x1EC, midpoint+(0,30,0), rot0, 0xae5664, 0, 0)`.
   - ~20 frames later: optional second puff / `SE_ACT_FEEL_HAPPY` on the NPC; when the player is back in state 6,
     `FUN_00112f9c(villager, 2, 0, 0)` (small friendship gain, skip if already 255).
Optional closeness: move the player to `npcPos + 20 * normalize(plPos - npcPos)` (3.4) right before step 2
(I: ignores collision; talk distance may already be close enough).

### 5.1 Pseudo-C for the blob
```c
#define talk_partner   FN(0x52c878, u8 *, void)
#define rec_of         FN(0x309eb8 | 1, u8 *, void *, void *)            /* THUMB */
#define friend_add     FN(0x112f9c | 1, void, void *, int, void *, int)  /* THUMB */
#define pl_emotion     FN(0x6739b8, int, u8 *, int, int, int, int, int, s16 *, int, int)
#define react_ok       FN(0x5c3e84, int, void)
#define npc_emotion    FN(0x6eb990, int, void *, int, int, float)
#define npc_turn       FN(0x6e9be8, int, void *, int, s16 *, s16 *, int, float)
#define yaw_to         FN(0x7521a4, s16, void *, void *)
#define ptcl_at        FN(0x2075d4, int, u32, float *, s16 *, void *, int, int)
#define pl_sound       FN(0x68dc14, void, void *, u32, int)
#define npc_sound      FN(0x1c0c54, void, void *, u32)
#define BLEND          (*(float *)0x88069c)          /* 6.0 */

static int friendship(u8 *villager) {               /* -1 = never met */
    u8 *r = rec_of(villager, (u8 *)U32(0xAAF14C) + 0x55A6);
    return r ? ((r[0xB9] >> 1) | ((r[0xBA] & 1) << 7)) : -1;
}
static u8 *partner_villager(u8 **npc_out) {
    u8 *npc = talk_partner(); if (!npc) return 0;
    u16 prof = *(u16 *)(npc + 0xC);
    if (prof != 0x191 && prof != 0x192 && prof != 0x194) return 0;
    u8 *v = *(u8 **)(npc + 0x1028), *base = (u8 *)U32(0x95BF74) + 0x292A4;
    if (v < base || (u32)(v - base) % 0x2518 || (u32)(v - base) / 0x2518 >= 10) return 0;
    *npc_out = npc; return v;
}
int kiss_allowed(void) { u8 *n, *v = partner_villager(&n); return v && (debug_on || friendship(v) == 255); }

static u8 *k_npc; static u8 *k_vil; static int k_phase, k_t;
void kiss_begin(void) {                              /* from the interactions-menu choice, talk still open */
    if (!(k_vil = partner_villager(&k_npc))) return;
    npc_emotion(k_npc + 0x78, 0, 0x1A, BLEND);      /* blush now */
    k_phase = 1; k_t = 0;                           /* stock talk then ends normally */
}
void kiss_tick(u8 *pl) {                             /* per frame, local player */
    if (!k_phase) return;
    if (k_phase == 1) {                              /* wait for the talk to close */
        if (mode_active(1, 0) || mode_active(2, 0) || !react_ok()) { if (++k_t > 600) k_phase = 0; return; }
        if (*(u8 **)(k_npc + 0x1028) != k_vil) { k_phase = 0; return; }   /* actor gone/reused */
        s16 y = yaw_to(k_npc, pl); static const s16 zero = 0;
        npc_turn(k_npc + 0x78, 0, &y, (s16 *)&zero, 0, BLEND);
        k_phase = 2; k_t = 0; return;
    }
    if (k_phase == 2 && ++k_t >= 12) {               /* turn had time; one request per frame */
        s16 y = yaw_to(pl, k_npc);
        pl_emotion(pl, 4, 1, 0, 8, 0, &y, 2, 0);     /* Love + heart icon + SE_MR_04_LOVE */
        k_phase = 3; k_t = 0; return;
    }
    if (k_phase == 3) {
        npc_emotion(k_npc + 0x78, 0, 4, BLEND);
        float *a = (float *)(pl + 0x14), *b = (float *)(k_npc + 0x14);
        float m[3] = { (a[0]+b[0])*0.5f, (a[1]+b[1])*0.5f + 30.0f, (a[2]+b[2])*0.5f };
        s16 rot[4] = { 0 };
        ptcl_at(0x1EC, m, rot, (void *)0xae5664, 0, 0);
        k_phase = 4; k_t = 0; return;
    }
    if (k_phase == 4 && ++k_t >= 50) {
        if (friendship(k_vil) >= 0 && friendship(k_vil) < 255) friend_add(k_vil, 2, 0, 0);
        k_phase = 0;
    }
}
```

## 6. What can run when
| step | talk open | after talk |
|---|---|---|
| read friendship / partner (`FUN_0052c878` needs talk mode 1/2) | yes (V) | partner = 0; keep the pointer you saved |
| NPC emotion (`FUN_006eb990`) | yes, stock does it (V) | yes (stock NPC execute does it) |
| NPC turn | talk already turns the NPC to the player (V 0x231f54) | yes (I: AI may queue walking; use prio >= its) |
| player emotion (`FUN_006739b8`) | not stock; would replace the player's talk state (I) — avoid | yes, stock reaction menu path (V) |
| particles / sounds | yes (I) | yes |
| `FUN_00112f9c` friendship add | yes (stock talk code calls it) (V) | yes |

## 7. Risks / live checks
| # | risk | check |
|---|---|---|
| 1 | Villager walks off right after the talk before the kiss | watch `npc[0xa8]` (action) — if not 4/0xC, re-request with prio 1..2 |
| 2 | Emotion request lost because another request came the same frame | `npc[0xa8]==0xC` next frame; else retry |
| 3 | `FUN_005c3e84()` stays 0 (player busy) | timeout already in tick |
| 4 | Heart puff 0x1EC looks wrong / too big / underground | visual; alternatives 0x121, 0x113, 0xF3, 6 |
| 5 | Talk partner actor deleted (scene change) between phases | the `+0x1028` re-check; also clear on room change |
| 6 | f == 255 is rare in play | consider level 0 (f >= 200) |
| 7 | Player emotion in a talk (if ever tried) | not recommended; untested |
