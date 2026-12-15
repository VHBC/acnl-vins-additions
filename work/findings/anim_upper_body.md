# anim_upper_body — keep the arms down while the player plays `npc_aprB1` (0x1a8)

USA Welcome amiibo. **V** = read in raw disassembly / decompile / data file, **I** = inferred.
Static research only; nothing was run. Scratch: `work/findings/scratch_anim_upper_body/`
(`sklt_Common.bcres` = player skeleton from the ROM, `boy00a.bcres` face textures, `canm.py`/`skel.py`/`fk.py`
= CGFX animation parser + forward kinematics, `scan.py` -> `scan_out.txt` = every human animation scored for
"leans forward with arms down", `texpat.py` = eye/mouth key decoder, `mouths.png` = decoded eye/mouth textures).

## 1. Summary
- The PlayerModel (player+0x1B4) has **4 animation layers ("slots") 0..3** in one `GroupSkeletalAnim` at
  model+0xCC (string "GroupSkeletalAnim::build", builder 0x4eefe0). Every bone has ONE owner byte = slot
  number; a bone is sampled only from its owner slot (with a cross-fade weight while a slot fades in/out). (V)
- Stock use of the slots (V):
  slot 0 = whole body (FUN_001ce548); slot 1 = upper body, mask **"chest"** (chest + both arms + head) for the
  "upper body only while sitting" anims; **slot 2 = arms, mask "Rarm1" and/or "Larm1"** (held-item / tool
  pose); slot 3 = head, mask "head" (room 0x46 only).
- Arm masks are arms only: the skeleton is 18 bones, `Larm1 > Larm2 > Lhand` and `Rarm1 > Rarm2 > Rhand` are
  children of `chest`; the spine/head are not in them. So **slot 2 with Larm1+Rarm1 keeps the lean of 0x1a8 and
  replaces only the arms** (the arms keep their idle angle relative to the leaning chest). (V)
- Recommended recipe: `player_anim(pl, 0x1a8)` then put `nml_wait1` (0xC) on slot 2 with masks Rarm1 + Larm1,
  exactly the way the stock held-item code at 0x1cfc38..0x1cfca8 does it (~8 calls). The next body animation
  started by the game removes it by itself (model+0x1BC != 0). (V for each call; I that it looks right.)
- 0x1a8 `npc_aprB1` = **9 frames, one-shot**; FK of the data: lean grows 0 -> 15.7 deg, arms go from 49 to
  ~85 deg from vertical **in frames 6..9** (that is the "arms raised"). It holds its last frame while nothing
  else starts a body anim (idle state 6 does not touch the skeleton, V). The Love emotion (pl_emotion 4)
  replaces it (mr_love = lean BACK -11 deg, hands up at the chest) — so do not call pl_emotion while leaning.
- Face: eyes and mouth are separate texture-pattern tracks on the face object (`FUN_00271d60(model)`),
  started with `FUN_0031d7f4` (eyes) / `FUN_0031d950` (mouth) using ANY anim id's eye/mouth column.
  Closed eyes = texture e.2 (`mr_sleep1` 0x196, `bed_sleep_wait1` 0xBB), happy-closed "^ ^" = e.5
  (`npc_aprB2` 0x1a9, `npc_happy_wait1` 0x1A0). Looping eye tracks never blink. There is **no pursed-lip
  texture**: mouths are m.0 small closed smile, m.1/m.2 open smiles, m.3 closed frown arc, m.4/m.5 open frowns.

## 2. The layer system (all V)
Model = player+0x1B4 (`PlayerModel`, vtable 0x8ebc68).
| offset | meaning |
|---|---|
| m+0x70+2n (u16) | current anim id of slot n (0x276 = none). Slot 2 = m+0x74, slot 3 = m+0x76 |
| m+0x68+2n (u16) | previous id of slot n |
| m+0xC8 (u8) | per-slot "playing backwards" bits |
| m+0xCC | GroupSkeletalAnim ("eval"); eval+4 = blender, blender+0x20 = u8 owner[bone], +0x24 bone count, +0x28 active-slot bits, +0x10.. slot anim objects |
| m+0xE0+n*0x18 | slot n anim object (= eval+0x14+n*0x18); its frame controller via vt+8: +0x38 frame, +0x40 speed, +0x4C loop policy |
| m+0x1BC (u8) | arm-layer mask in use (bit1 Rarm1, bit0 Larm1); 0 = slot 2 off |
| m+0x1BD (u8) | head layer (slot 3) on |
| m+0x1C8 bit3 | slot 1 (upper body) on |

Functions (register order for hard-float calls):
- `FUN_004eedec(r0 eval, r1 slot, r2 res, r3 0; s0 fade)` — bind an animation to a slot, mark it active; with
  fade 0 old fading bones of that slot are released at once. Does NOT set a mask or frame/speed/loop.
- `FUN_004eee9c(r0 eval, r1 slot, r2 const char *bone)` — dictionary lookup of the bone by name (any string),
  then `FUN_004eef60` writes `owner[bone.index] = slot` for the bone and its whole subtree (child +0x14, siblings
  +0x1C of the children only). Two calls = two subtrees.
- `FUN_001aae00(r0 model, r1 slot; s0 fade)` — stop slot: ids := 0x276, `FUN_004f0124` marks owned bones
  `slot|0x80` (fade back to slot 0) or releases them at once when fade <= 0.
- `FUN_0076f954(r0 0xa14b5c, r1 id)` -> `&entry`; `*entry` = the animation resource (pack check by AnimParam
  +0xF>>4; returns a dummy entry at +0xF40 if the pack is not loaded).
- Slot frame control: `FUN_001ab824(r0 model, r1 loopMode, r2 slot)` (-> `FUN_004ee904`),
  `FUN_001aad68(r0 model, r1 slot; s0 speed)` (-> `FUN_004ee9a8` + backwards bit),
  `FUN_004ee9cc(r0 slotobj; s0 frame)` (set frame), `FUN_0070acac(model, slot)` frame, `FUN_0070ab24` finished.
- Per bone sampling: blender GetResult `0x7462e8`: `own = owner[bone]; obj = slots[own & 3]; w = obj+0x80;
  if (own & 0x80) obj = slots[0]` -> `0x74632c(obj, target, bone; s0 w)` (w > 0 blends, else plain sample).

Stock slot users:
```
slot 1 "chest": FUN_001cf6d4 (inside FUN_001ce548): if AnimParam[new]+0x10 bit0 && AnimParam[slot0 id]+0x11 bit7
               -> FUN_001abd24(..slot 1..) ; FUN_004eee9c(m+0xcc, 1, "chest") ; m[0x1c8] |= 8
               (also FUN_00205de0). Covers chest, Larm*, Rarm*, head, feel  -> would also cancel the lean.
slot 2 arms  : FUN_001cf9c4 (called by FUN_001ce548 after every body anim, and by walk/run/tool states):
   0x1cfc38  strh [m+0x6c] = [m+0x74] ; strh [m+0x74] = id
   0x1cfc50  bl 0x76f954 (0xa14b5c, id) ; ldr r2,[r0] ; r3 = 0 ; r1 = 2 ; r0 = m+0xcc ; s0 = fade ; bl 0x4eedec
   0x1cfc88  bl 0x4eee9c (m+0xcc, 2, *(0x952d3c) = "Rarm1")   if mask bit1
   0x1cfca4  bl 0x4eee9c (m+0xcc, 2, *(0x952d38) = "Larm1")   if mask bit0
   0x1cfca8  strb mask -> [m+0x1bc]
   mask = AnimParam[itemPose]+0xF & 0xF & AnimParam[body]+0xE.  With no held item and body +0x10 bit6 clear:
   "if (m[0x1bc]) FUN_001aae00(fade, m, 2); m[0x1bc] = 0"  -> our layer is removed by the next body anim.
   Same pattern on other models: 0x2bae14 (net pose 3 on slot 2, "Rarm1"), 0x6ab5dc.
slot 3 "head": FUN_001cff80 / FUN_001d03f4, room 0x46 only.
```
Re-application triggers (V): FUN_0065de40 (per-frame from 0x674368) calls FUN_001cf9c4 only when the body id
changed; idle update FUN_00652c34 never touches skeletal slots.

### Player skeleton (V, `Player/sklt_mdl/Common.bcres`, bind pose = T-pose, bones along local +X)
```
 0 root  1 base(+14 up)  2 chest  3 Larm1 4 Larm2 5 Lhand  6 Rarm1 7 Rarm2 8 Rhand  9 head 10 feel
11 waist 12-14 Lfoot1-3 15-17 Rfoot1-3          chest children: Larm1, Rarm1, head ; base children: chest, waist
```
Bone-name pointer table at 0x952d18: root, base, head, chest, waist, Lhand, Rhand, Larm1, Rarm1, Lfoot3,
Rfoot3, feel. Owner bytes can also be written directly: `own = *(u8**)(*(u8**)(m+0xcc+4)+0x20); own[3..8] = 2`.

## 3. Recipes for "lean of 0x1a8, arms down"
FK numbers are from the data (I for the exact angles: euler order Rz*Ry*Rx assumed; it reproduces the user's
observation, B1 end arms ~85 deg).
| option | how | result (FK) |
|---|---|---|
| **A (recommended)** | body 0x1a8 + slot 2 (Larm1+Rarm1) = 0xC `nml_wait1` (loop) | lean 15.7, head 8.4, arms 43/42 deg from down |
| A' | same, arms = 0x24 `pickup_wait1` | arms 49/50 (slightly forward) |
| B (no layer) | play 0x1a8 normally, freeze slot 0 at frame 6: when `FUN_0070acac(m,0) >= 6` -> `FUN_001aad68(m, 0; s0 = 0)` | lean 10.4, arms 56/51 (frame 5: 8.7 / 49/43) |
| C (other anim, bow) | 0x1A7 `npc_gre_friendly2` (45 f, Common): symmetric bow; freeze at f15..17 | f15: lean 19, head 12, arms 31; f25 max: 32 / 26 / 35 |
| D (other anim) | 0x196 `mr_sleep1` (loop 48 f): lean 10, head 16 (droops), arms 39, eyes closed e.2, mouth m.0 | no layer needed; sleepy look |
| (b) post-eval override | not needed — the arm slot does exactly that; per-bone dispatch is 0x7462e8 if ever wanted | — |

Other Common-pack anims whose END pose leans >= 8 deg with arms <= 55 deg (`scan_out.txt` has all):
0x169/0x16A mr_situren1/2 (27, heartbroken slump), 0x1A2 npc_sad_wait1 (25, sad), 0x14F/0x150 mr_muka (23.5,
annoyed), 0x17C/0x17D mr_cheer (23, arms 50), 0x151/0x152 mr_pun (18, arms 12, huffy face), 0x172 mr_tame2 (14,
sigh), 0x24 pickup_wait1 (15, head 28 = looks at the ground), 0x167/0x168 mr_ochi (13, depressed),
0x17A/0x17B mr_sneeze (11), 0x144/0x145 mr_happy (9.6, eyes ^^), 0x1A0 npc_happy_wait1 (9.5, bounces).
0x1A9 npc_aprB2 (48 f loop) is B1's held pose (same 15.7 lean, arms 85) — usable as the "breathing" hold
after B1 if the arm layer is re-applied after starting it.

## 4. Duration, hold, face (item 3)
- 0x1a8: CANM `npc_aprB1` frameSize 9, loop 0; AnimParam +0x10 = 0 (no loop, no no-blink). Eye track
  `npc_aprB1_e1`: 0:e.0 3:e.1 5:e.2 6:e.5 (happy-closed from frame 6), mouth `_m1`: 0:m.0 1.5:m.1 3:m.2
  7.5:m.1 9:m.0. (V, decoded keys)
- Skeleton holds frame 9 until another body anim starts (I: one-shot frame controller clamps; stock code polls
  `FUN_0070ab24` and only then switches). Eye track: when its one-shot ends the blink code
  (`FUN_0031da8c`: if eye loop byte face+0x3C == 0 && no-blink face+0x5C == 0 && finished -> default eye
  anim face+0x26 / 0xF7 `nml_wink_e1` every 20..79 frames) reopens the eyes. (V)
- Face object `face = FUN_00271d60(model)` (= PlayerModel vt+0x18, word 0x8ebc80). Tracks: eyes face+0x2C
  (id u16 +0x30, frame ctrl +0x38, loop byte +0x3C, blink timer +0x58, no-blink +0x5C), mouth face+0x60 (id +0x64).
  - `FUN_0031d7f4(r0 face, r1 id, r2 loop(2=AnimParam), r3 rawSpeed; s0 start, s1 speed)` — eye column of id;
    r3 = 0 normalises speed to +-1. Sets face+0x5C = AnimParam[id]+0x10 bit4. If id has no eye column ->
    default blink anim. (V)
  - `FUN_0031d950(same)` — mouth column. If id has no mouth column and face+0x2A == 0 -> default mouth
    (face+0x28 or 0xFA), face+0x2A = 1. (V)
  - Idle state update (FUN_00652c34) calls `FUN_0031d950(face, 0xC, 1, 0)` EVERY frame: a custom mouth survives
    only while face+0x2A == 1 (normally already 1; set it after starting your mouth). Eyes are not touched. (V)
  - Textures (`Player/face_tex/*.bcres`, decoded, `mouths.png`): e.0 open, e.1 half, e.2 closed (lashes down),
    e.3/e.4 angry/sad, e.5 happy-closed "^^", e.6 shocked, e.7 squeezed; m.0 small closed smile, m.1 small open,
    m.2 big open, m.3 closed frown arc, m.4/m.5 open frown. (V data, I naming)
  - Constant-texture eye/mouth columns (loop): e.2 = 0x196 mr_sleep1 (+m.0), 0xBB bed_sleep_wait1 (eye only),
    0x126/0x127 (sleep_wait1_e1); e.5 = 0x1A9 npc_aprB2 (+m.0), 0x1A0 npc_happy_wait1 (+m.0), 0x145 mr_happy2;
    m.1 = 0x166 mr_love2 (+e.1). All Common pack.

## 5. Pseudo-C for the blob (blob/kiss.c style; hard-float: floats go to s0.. whatever their position)
```c
#define ANIM_MGR     ((void *)0xa14b5c)
#define anim_res     FN(0x76f954, void **, void *, u32)                     /* *ret = resource of id */
#define layer_bind   FN(0x4eedec, void, void *, u32, void *, int, float)    /* (m+0xcc, slot, res, 0; fade) */
#define layer_mask   FN(0x4eee9c, void, void *, u32, const char *)          /* (m+0xcc, slot, bone) subtree */
#define layer_loop   FN(0x1ab824, void, void *, int, u32)                   /* (m, loopMode, slot) */
#define layer_speed  FN(0x1aad68, void, void *, u32, float)                 /* (m, slot; speed) */
#define layer_stop   FN(0x1aae00, void, void *, u32, float)                 /* (m, slot; fade) */
#define fc_frame     FN(0x4ee9cc, void, void *, float)                      /* (m+0xe0+slot*0x18; frame) */
#define anim_frame   FN(0x70acac, float, void *, u32)
#define anim_done    FN(0x70ab24, int, void *, u32)
#define model_face   FN(0x271d60, u8 *, void *)
#define face_eyes    FN(0x31d7f4, void, void *, u32, u32, int, float, float) /* (face, id, loop, rawSpeed; start, speed) */
#define face_mouth   FN(0x31d950, void, void *, u32, u32, int, float, float)
#define pl_sound     FN(0x68dc14, void, void *, u32, int)                   /* (player, 0x100058E Love SE, 0) */

/* Arms only (Larm1/Rarm1 subtrees) play `id`; body slot 0 untouched. Copy of stock 0x1cfc38..0x1cfca8. */
static void arms_layer(u8 *pl, u16 id, float fade) {
    u8 *m = pl + 0x1b4;
    *(u16 *)(m + 0x6c) = *(u16 *)(m + 0x74);
    *(u16 *)(m + 0x74) = id;
    layer_bind(m + 0xcc, 2, *anim_res(ANIM_MGR, id), 0, fade);
    layer_loop(m, 1, 2); layer_speed(m, 2, 1.0f); fc_frame(m + 0xe0 + 2 * 0x18, 0.0f);
    layer_mask(m + 0xcc, 2, "Rarm1");
    layer_mask(m + 0xcc, 2, "Larm1");
    m[0x1bc] = 3;                 /* the game's next body anim (FUN_001cf9c4) stops slot 2 by itself */
}
static void kiss_lean(u8 *pl) {   /* player in idle (pl[0x1a9] == 6), already facing the villager */
    u8 *m = pl + 0x1b4, *face = model_face(m);
    player_anim(pl, 0x1a8);       /* FUN_001ce548(m,0x1a8,0,0xF,0; 0,1,6,6,6): body + B1 eyes/mouth */
    arms_layer(pl, 0x0c, 6.0f);   /* AFTER player_anim: it clears slot 2 */
    if (face) {
        face_eyes(face, 0x196, 1, 1, 0.0f, 1.0f);   /* e.2 closed, looping -> no blink (0x1a9 = "^^") */
        face_mouth(face, 0x1a9, 1, 1, 0.0f, 1.0f);  /* m.0 small closed smile */
        face[0x2a] = 1;                             /* idle's per-frame mouth reset leaves it alone */
    }
}
/* per frame while leaning: if the game replaced the arms but not the body, put them back */
static void kiss_lean_tick(u8 *pl) {
    u8 *m = pl + 0x1b4;
    if (*(u16 *)(m + 0x70) == 0x1a8 && *(u16 *)(m + 0x74) != 0x0c) arms_layer(pl, 0x0c, 0.0f);
}
static void kiss_lean_end(u8 *pl) {  /* idle loop; resets eyes/mouth to default and removes the arm layer */
    model_anim(pl + 0x1b4, 0x0c, 1, 0xF, 0, 0.0f, 1.0f, 8.0f, 8.0f, 8.0f);
}
```
Heart moment while leaning: keep the body, call `ptcl_at(...)` as now and `pl_sound(pl, 0x100058E, 0)`
(SE_MR_04_LOVE, villager_kiss.md) instead of `pl_emotion(pl, EMO_LOVE, ...)`, which would start mr_love1
(lean back, hands up). Turning: keep the existing pl_emotion step BEFORE the lean (wait for pl[0x1a9] == 6), or
snap the yaw (pl+0x2E, I).
Option B in code: `if (anim_frame(m,0) >= 6.0f) layer_speed(m, 0, 0.0f);` (no arm layer).

## 6. Open questions / live tests
| # | question | check |
|---|---|---|
| 1 | arms really down with A | visual; `u16 m+0x74` = 0x0C, `u8 m+0x1BC` = 3 while leaning |
| 2 | slot 2 fade-in with fade 6 looks smooth (FUN_004ef77c fade path not followed past the jump table) | visual; use 0.0 if it pops oddly |
| 3 | something re-runs FUN_001cf9c4 while leaning (would drop the layer) | `m+0x1BC` goes 0 -> the tick re-applies |
| 4 | holding a tool: slot 2 holds the tool pose; our layer replaces it until the next body anim | put the tool away first or accept |
| 5 | face+0x2A trick keeps the mouth in idle | visual (mouth stays m.0 instead of the default) |
| 6 | exact angles (euler-order assumption in fk.py) | visual only; relative ranking is reliable |
