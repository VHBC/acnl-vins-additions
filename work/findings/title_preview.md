# title_preview — showing the selected player's character during the title Isabelle dialogue

All addresses USA Welcome amiibo. **V** = verified in raw disassembly / decompile / emulated static-init,
**I** = inferred. Static research only; nothing here was run in the emulator.
Scratch: `work/findings/scratch_title_preview/` (`emu.py` = static-init emulation -> `emu_mem.bin`,
`th.py` = Thumb disassembler, `robj_player_select.bcres`). Module code read with the previous agent's
`scratch_title_events/cro.py` (`CRO=ModuleXxx python cro.py dis|imports ...`, fake base 0xC00000).

## 1. Summary
- **The Isabelle dialogue does not run in room 0x5e.** 0x5e "Title" is only the town demo behind the
  logo. The dialogue runs in **room 0x63 "PlayerSelect"** (flags 0x18 = indoor 8 + 0x10), a tiny indoor
  stage with no map, no player and three special NPCs. (V, room records)
- Nothing in the title / player-select flow renders the player: room 0x5e and 0x63 have no player-start
  record, `BsPlayerMgr` allocates no player resources at all in 0x5e, and ModulePlSelect imports no
  player-model function. Save slots are shown as names in a text choice only. (V / I)
- The game has a ready-made "player lookalike" NPC that is **entirely in the static executable**:
  **`AcNpcDemoDollPlayer`, profile 0x189** (size 0x1028, vtable 0x8f3b4c, embedded `PlayerModel` at
  +0xB24). Its spawn argument is `{u8 2; u8 0; u16 pad; u32 playerSaveBlock*}` and it builds the full
  model (face, eyes, hair, tan, hat, clothes, shoes) **straight from a player save block pointer** —
  exactly what `FUN_002fb94c()` returns. (V)
- Stock users (ModuleEventDemo, ModuleCafe, ModuleTour, ModuleMiniGame1) spawn it for the player in
  ceremony/demo rooms. EventDemo's rooms **0x2d/0x2f have the same configuration as room 0x63** (flags
  0x18, managers `[BsNpcMgr 0x186, 0x59]`, no player record), so the environment is proven. (V)
- Resources: in room 0x63 `BsPlayerMgr` already reserves a **"PlayerBankHeap" of 0x1EB280 bytes
  (1.92 MB) for 4 complete player models**, all unused at the title. The doll costs no extra StageHeap
  beyond its 0x1028-byte actor. (V)
- There is **no "reload appearance" entry** on a live model. Tan, face and hair colour are consumed
  only in the one-time model build. Refresh = **delete the doll and spawn a new one** (one call each).
- Recommended position: the stage's second spot **(352, 0, 448)** (where Resetti / Tortimer stand,
  96 units to screen-right of Isabelle at (256, 0, 448)), rotation 0 (facing the camera). Whether that
  spot is inside the frame while Isabelle talks alone needs one live look.

## 2. The title scene (room 0x63)

### 2.1 Room records (V — `emu.py` runs static-init `FUN_0078ae84`, then decodes `0x957344[room]`)
Record = `{u32 n; entry* list; ...; +0x10 module-name list}`; entry = `{u16 type; u16 count; ptr}`,
dispatched by `FUN_005b3ef4(record, handlerTable, &any)`:
| type | handler | meaning | element |
|---|---|---|---|
| 0 | 0x5b3e68 | manager list | 8 bytes, u16 profile |
| 1 | 0x5b6aa0 | plain actors, `FUN_0057b9dc(profile, scene, arg, pos, rot)` | 0x1C: u16 profile, +4 Vec3 pos, +0x10 s16 rot[3], +0x18 u32 arg |
| 2 | 0x5b6b4c (table 0x889c70, run for BsPlayerMgr) | **player start** -> `FUN_005c1790(4, pos, rot, f, 0)` | 0x18: Vec3 pos, s16 rot[3], f32 |
| 3 | 0x5b6a7c -> `FUN_00695ce4` | NPCs, parent = BsNpcMgr | 0x20: u16 profile, +4 pos, +0x10 rot, +0x18 u8 kind, +0x1C char name[4] |

| room | flags | content |
|---|---|---|
| 0x5e Title (town demo) | 0x36 | managers `212 57 6c 186 112 11b 11c 11e 11d 26f 11f 121 68 203 58`; **no type 1/2/3** |
| **0x63 PlayerSelect** | **0x18** | actor **0xBA** `AcRobjPlayerSelect` @ (352,0,448); managers **`59 186`**; NPCs **0x1C2 "sza" @ (256,0,448)**, 0x1A9 "mol" @ (352,0,448), 0x1B1 "ttl" @ (352,0,448), all kind 1, rot 0; modules `Kotobuki`, `PlSelect` (+ `Indoor`, `Ftr` because flag 8) |
| 0x2d / 0x2f (EventDemo) | 0x18 | managers `186 59`, module `EventDemo`, nothing else |
| 0x9a / 0x9c (WA variants) | 0x18 | same robj; NPC pairs at (256,0,448) and (352,0,448) |
- 0x186 = `BsNpcMgr` (size 0xF134, ctor 0x6a1d18, global `*(0x950148)`); 0x59 = the indoor set
  (ModuleIndoor class); `profiles.txt` index is id-1.
- `BsPlayerMgr` (profile 0x6A, size 0x12CE0, vtable 0x8eb924, global `*(0x950368)`) is **not** in any
  list: `FUN_005b4b18` (scene setup, called from ScStage 0x611310) spawns it unconditionally in every
  stage scene: `(code removed)`. (V)
- The real player actor is `AcPlayer`, profile 0x69 (size 0x1564, ctor 0x68e180), created only through
  a type-2 record: `FUN_005c1790` -> `FUN_00653724(slot, pos, rot, f, flag)` ->
  `FUN_0057b9dc(0x69, *(0x950368), ...)`. Rooms 0x5e and 0x63 have no type-2 record -> **no player
  actor exists at the title or during the dialogue**; `*(0xa84790+0x29204+4*slot)` is null there. (V
  for the records, I for the pointer value)

### 2.2 What is on the stage
- `AcRobjPlayerSelect` (class in ModulePlSelect) loads `Robj/robj_player_select/robj_player_select.bcres`
  (+ `Robj/Lut_robj/Lut_robj.bcres`). Names inside the model: meshes `L_floor`, `R_floor`, `light2`,
  `etc_floor`, `main`; materials `m_floor`, `m_light`, `m_door`; textures `tex_floor`, `tex_light`,
  `tex_light_mask`, `tex_mol_door`; skeletal + visibility + material animations. (V) -> a dark stage
  with two spot-lit floor discs, left = Isabelle (x 256), right = second character (x 352) with
  Resetti's hatch (I).
- Isabelle = profile 0x1C2, class `AcNpcSpPlSelect` (module), talk recept `AcNpcSpPlSelect::TalkRecept`.
  **`*(recept + 0xF0)` is her actor** (V: module events 9/0xC call
  `FUN_006e9be8(*(recept+0xF0)+0x78, 0, &s16 0x2000, 0x9537c2, 0, s0=*(f32*)0x88069c)` and poll
  `(*(recept+0xF0)+0x78)[0x4DC]` — that is "turn the NPC 45 degrees and wait", not a camera move as the
  previous report guessed). Actor position is at actor+0x14 (Vec3), yaw at actor+0x2E.
- She turns by +0x2000 towards +X, i.e. towards (352,0,448): the second character stands on her left,
  screen-right. NPCs are placed with rot 0 = facing +Z; the indoor camera looks from +Z towards -Z (I,
  standard indoor convention: player starts at z 464, NPCs at z 300-400 with rot 0).
- Camera: no room-0x63 camera data was found statically (the module contains no camera floats). The
  camera object is `*(0x950874)` (target Vec3 at +0xB4, known from the furniture work). Live read needed.
- Player-select itself: slots are offered as dialogue choices (names through text inserts). No model,
  icon or TPC photo: ModulePlSelect has 450 static imports and none of `0x1ceb78/0x1cebc0/0x1d333c`
  (PlayerModel) or any `HumanModel` function. (V for the imports; I for "names only")

## 3. Candidates

| | candidate | verdict |
|---|---|---|
| **b1** | **`AcNpcDemoDollPlayer` (0x189)** | **recommended** — static code, takes a save-block pointer, resources pre-reserved in room 0x63 |
| a | real `AcPlayer` (0x69) | possible in principle, much riskier, no advantage |
| b2 | `AcNpcBoardingDemoDollPlayer` (0x18D, `PlayerBoardingModel`) | same family, seated/vehicle variant (Station, EventDemo); no reason to prefer |
| b3 | `AcNpcPlayerGhost` (ModulePlayerGhost), `NpcAmbCamModelBase<PlayerModel>` (ModuleAmiiboCamera), profile 0x1F7 doll (ModuleIncSave) | classes live in modules that are not loaded in room 0x63; ghost takes StreetPass/dream data, not a save block |
| b4 | title-demo player | does not exist (room 0x5e has no player; `FUN_001c3f74` returns 0 for room 0x5e, so there are not even player resource banks) |
| c | 2D face icon | nothing found: no class builds a face icon from Face/Eye/Hair/Tan; passports use the stored TPC JPEG (player+0x57D8) or a 3D model (`BsMenuPassportForPhoto/ForGhost`). Not pursued further (I) |

### 3.1 Why not the real player (a)
`AcPlayer` create (`FUN_0064d258`) immediately does terrain lookup `FUN_006c6640(pos)`, registers itself
as the controllable player (`FUN_005c167c(slot, this)`), takes the camera (`FUN_005c6760`), runs the
player state machine (states live partly in ModuleIndoor), reads input, and needs `FUN_00305f44()` (current
slot) to be set. Room 0x63 has no map/collision and the dialogue expects no player. And it would still
not solve refresh: `FUN_0068a80c(player)` (the look-reload used after Shampoodle) only re-reads hair
style, hair colour, eye colour and clothes — not face or tan. High crash risk, no gain.

## 4. AcNpcDemoDollPlayer in detail (all V unless noted)

### 4.1 Class
- Factory 0x7f0490: `alloc(0x1028)`; `FUN_002c4c60(this, this+0xB24, this+0xD94)` (DemoDoll base ->
  NPC base ctor `FUN_0057b498`); vtable 0x8f3b4c; `PlayerModel` ctor `FUN_001d333c(this+0xB24)`;
  `NpcDemoDollTalkRecept` ctor `FUN_0032a174(this+0xD94, this+0xB24)` (vtable 0x8f532c).
- All 91 vtable slots point into the static executable (no 0x7b1b88 module placeholders).
- Spawn argument (8 bytes, copied to this+0x9A8 by NPC init `FUN_00306978`:
  `FUN_0010c720(*(this+8), this+0x9a8)`): byte0 = kind (0 villager, 1 special NPC, **2 = player**),
  +4 = key (for kind 2 the player save block pointer; `FUN_00695c34` compares it as a pointer).
- In rooms with flag 0x10 (0x63 has it) `FUN_00306978` skips all schedule/position-table work.
- vt+0x164 `FUN_002ec744` (model request, polled by Thumb vt+0x7C 0x10b8dc until it returns 1):
(decompiled excerpt removed)
- `FUN_001ceb78(PlayerModel*, PlayerSave*, a, b, c, d)` -> `FUN_001cebc0(model, save+4, isMale =
  !(save[0x55BA] & 1), a, b, c, d)`: flag byte model+0x1C8 bit1 = requested, bit2 = built. First call
  runs `FUN_001cef5c(model, save+4, ...)`, which reads tan (`FUN_00712c48` -> model+0x1C0), hair style /
  hair colour / eye colour (-> model+0x224/+0x228/+0x22C), the eight equipment items at save+0xA.. (->
  model+0x200..0x21C) and takes slots in the BsPlayerMgr banks; later calls load the face texture by
  face id (`FUN_00270ce8` -> `FUN_00712c08`) and finally build the model (`FUN_001d05d4`, which is where
  model+0x1C0 tan and +0x228 hair colour are consumed).
- vt+0x168 `FUN_001d2bac` = "all bank resources loaded" (bank base `FUN_001c4384()` = `*(0x950368)+0x18`).
- Side effect on the save: `FUN_00582d40(save+0x5498)` may change one state byte (save+0x5540: 2 -> 1,
  design-data cache). The same call happens whenever the real player model is built, so it is benign (I).

### 4.2 Stock spawn (ModuleCafe, file offset 0x659c..0x65f4; EventDemo 0xf24..0xf6c)
```
arg  = { u8 2, u8 0, -, u32 playerSave }          ; EventDemo: playerSave = FUN_002fb96c(slot)
pos  = (180.0, 0.0, 332.0) ; rot = s16 {0,0,0}
FUN_0069dfe8(npcMgr, *(u16*)0x887220 /*0x189*/, &arg, &pos, &rot)
```
`FUN_0069dfe8` / `FUN_006a1ab8` only append a 0x20-byte request to the vector at npcMgr+0xEB60
(begin/end/cap, capacity 10, storage npcMgr+0xEB6C); BsNpcMgr turns requests into actors during scene
start-up with the same call it uses everywhere:
`actor = FUN_0057b9dc(profile, npcMgr, &arg, &pos, &rot)` (e.g. `FUN_003172a0`, 0x69fb58). After the
scene has started the request vector is no longer serviced (I), so a mid-dialogue spawn must call
`FUN_0057b9dc` directly.
- All stock users also install a module-specific talk recept through the one-shot hook
  `*(u8*)0x94d92c = 1; *(u32*)0x94d930 = factory` (read and cleared in `FUN_002c4c60`; sets
  actor+0xB1A). It only replaces the recept object used by their demo scripts. Without it the embedded
  static `NpcDemoDollTalkRecept` is used and actor+0xB1A/+0xB1B stay 0. **No stock caller uses the doll
  without the hook — this is the main untested point.**

### 4.3 Spawn primitive (V, raw)
```
0x57b9dc: cmp r1,#0 ; moveq r0,#0 ; bxeq lr
          ldr r4,=0x94dfd8 ; ldr ip,[sp,#8] ; stm r4,{r3,ip}   ; pos*, rot* for the actor ctor
          mov r3,#2 ; b 0x529c80
```
`void* FUN_0057b9dc(u32 profile, void* parent, void* arg, Vec3* pos, s16* rot /*on stack*/)` — returns
the actor (constructed synchronously; `FUN_00529c80` returns 0 if the parent is being deleted or the
new process was flagged dead). actor+8 keeps the **arg pointer** until init copies it, so `arg` must be
static memory, not stack. Delete: `FUN_005204b0(actor)` (already used by the mod).
BsNpcMgr keeps an actor list (+0xEB54 begin / +0xEB58 end) that callers append to by hand; on actor
destruction `FUN_0069579c(mgr, actor)` only zeroes a matching slot. **Do not append the preview doll**:
unlisted actors still run and draw as children of the manager, slots are never reused, and manager-wide
loops (ready checks, lookups) then ignore the doll.

### 4.4 Memory (V)
`BsPlayerMgr` setup vt+0x40 `FUN_001c418c` -> `FUN_001c3f74`:
(decompiled excerpt removed)
Room 0x63 (flags 0x18) -> 4 player sets; size from the constants at 0x1c4148.. = **0x1EB280**. The heap
object is `*(*(0x950368)+0x14)`. Human animation packs: ScStage calls `FUN_006e4e80` for every room;
flag 8 adds packs 1 (Indoor) and 9 to Common. The mod's patch G/C enlargements are not needed for this.

## 5. Recipe

### 5.1 Static data block `PV` (0x24 bytes in writable padding, e.g. next to the mailbox at 0x944e00 —
pick a free offset in build_mod.py)
| off | content |
|---|---|
| +0x00 | u32 doll actor (0 = none) |
| +0x04 | u32 BsNpcMgr instance the doll was spawned under |
| +0x08 | arg: `02 00 00 00`, then u32 playerSave (written at spawn) |
| +0x10 | pos: f32 352.0, 0.0, 448.0 (`0x43B00000, 0, 0x43E00000`) |
| +0x1C | rot: s16 0, 0, 0 (+2 pad). yaw 0xE000 would turn it 45 degrees towards Isabelle |

### 5.2 Code (ARM, about 45 instructions; the tail cave is full -> use dead block B 0x14e148-0x14e314,
see v11_sites.md item 9)
```
PV_HIDE:  push {r4,r5,lr}            ; delete the doll if it is ours and still valid
          ldr r4,=PV ; ldr r5,=0x950148 ; ldr r5,[r5]
          ldr r0,[r4] ; ldr r1,[r4,#4] ; mov r2,#0 ; str r2,[r4]
          cmp r0,#0 ; popeq {r4,r5,pc}          ; no doll
          cmp r1,r5 ; popne {r4,r5,pc}          ; spawned under another (dead) BsNpcMgr -> forget it
          ldr r1,[r0] ; ldr r2,=0x8f3b4c
          cmp r1,r2 ; bleq 0x5204b0             ; still an AcNpcDemoDollPlayer -> delete
          pop {r4,r5,pc}
PV_SHOW:  push {r4,r5,lr} ; bl PV_HIDE
          ldr r4,=PV ; ldr r5,=0x950148 ; ldr r5,[r5] ; cmp r5,#0 ; popeq {r4,r5,pc}
          bl 0x2fb94c ; cmp r0,#0 ; popeq {r4,r5,pc}
          str r0,[r4,#0xc]
          sub sp,sp,#8 ; add r0,r4,#0x1c ; str r0,[sp]        ; rot*
          ldr r0,=0x887220 ; ldrh r0,[r0]                      ; profile 0x189
          mov r1,r5 ; add r2,r4,#8 ; add r3,r4,#0x10
          bl 0x57b9dc ; add sp,sp,#8
          str r0,[r4] ; str r5,[r4,#4] ; pop {r4,r5,pc}
```
In the existing LOOK cave (hook 0x29da14, r1 = b): after the byte store for `0x1vv/0x2vv/0x3vv` call
`PV_SHOW` **only if `PV+0 != 0`** (refresh an already visible doll); add `b == 0x400` -> `PV_SHOW`,
`b == 0x500` -> `PV_HIDE`; all return 1.

### 5.3 Flow edits (`tools/build_title.py`)
- EVENT 7 / 0x400 on entering the "Change my look" menu, EVENT 7 / 0x500 on **every** way out of it
  (back, done), so `PV+0` is 0 before the scene can end. The doll is a child of BsNpcMgr and dies with
  the scene anyway, but a stale `PV+0` must never survive into another scene; the manager compare and the
  vtable compare in `PV_HIDE` are the second line of defence.
- Each value event already exists; it now also respawns the doll. The model loads asynchronously
  (resource reads), so the character disappears for some frames and pops back with the new look.
- Two dolls coexist for a frame or two during a respawn (old one not yet destructed); the bank heap
  holds 4 sets, so this fits.

### 5.4 Why respawn instead of an in-place update
- Hair colour: only `FUN_001d05d4` (build) reads model+0x228. Tan: only `FUN_001cef5c` reads it
  (`FUN_00712c48` has three callers: 0x1cef90, flow cond 0x2B, 0x5f9b98). Face: only `FUN_00270ce8`, which
  returns early once the bank slot is loaded. (V)
- Shampoodle's path on the real player, `FUN_0068a80c(AcPlayer*)`: copies clothes with
  `FUN_001d32c8(model, equip)`, `FUN_001d2e8c(model, u8 hairStyle, u32 hairColor)` (two plain stores),
  eye colour to model+0x22C, then `player+0x173 |= 0x28` so AcPlayer's own code re-dresses the model.
  That last step is AcPlayer logic, not available on the doll, and never covers face or tan.
- Re-running the build in place (clearing model+0x1C8 and calling `FUN_001ceb78` again) would take
  fresh bank slots without releasing the old ones.

## 6. Risks / what only a live test can settle
| # | question | read |
|---|---|---|
| 1 | Does the doll come up without the demo-recept hook? | `PV+0` != 0; actor+0x9A8 == 2, actor+0x9AC == `*(0xAAF14C)`; model flags `u8 actor[0xB24+0x1C8]` should reach bit2 (value 6 or 7) within a second |
| 2 | Is (352,0,448) in frame, and how big is the doll? | camera `*(0x950874)+0xB4` (target Vec3); Isabelle `*(recept+0xF0)`+0x14 (pos), +0x2E (yaw); doll actor+0x14. If off-screen, try x = 304 |
| 3 | Pose / animation of an unscripted doll | actor+0x830 (u16 animation id; Thumb 0x10b8dc stores 0xC when loading finishes; the scripted path uses 0xAE via `FUN_001d2694(0,0,0,model)`) |
| 4 | Spawning from inside Isabelle's event handler (creation while BsNpcMgr iterates its children) | crash or not on the first 0x400 event |
| 5 | Are "mol"/"ttl" really hidden at (352,0,448) in the normal case, and is `R_floor` lit? | visual |
| 6 | Bank heap head-room during a respawn | heap object `*(*(0x950368)+0x14)`: vt+0x3C free size (sead::ExpHeap, as for StageHeap `*(0x952c3c)`) |
| 7 | `*(0x950148)` (BsNpcMgr) non-null in room 0x63; `*(0xa84790+0x29204)` null | direct read |
| 8 | Leaving the scene with a doll alive (enter game / back to title) | no fault on scene change |

Difficulty: moderate (one new cave of ~45 instructions in a new cave range, 2-3 new flow nodes).
Risk: medium. The model/appearance side is solid (stock code, stock data path, reserved memory); the
open points are 1, 2 and 4 above.
