# bulletin_board — the town bulletin board: storage, record, add/delete, notices, "new" mark and bird

USA Welcome amiibo, main executable + ModuleOutdoor. Static research only (decompile, capstone ARM/Thumb
disassembly, message files). **V** = read in code or data, **I** = inferred. Nothing here was tried in a running game.
Scratch: `work/findings/scratch_bulletin/` (`td.py` Thumb/ARM disassembler with literal pools, `scan.py` literal and
Thumb call-site scanner, `md.py` disassembler for a loaded module image).

## 1. Summary

* The board is an array of **15 records of 0x1AC bytes** in the town save at **`*(u32*)0x95BF74 + 0x6E2B8`**
  (= `FUN_002fae84() + 0x6E238`; `FUN_002fae84` returns the pointer + 0x80). Posts are kept packed from index 0
  (oldest) upward; a record is in use when bit 0 of its u16 at +0x1AA is set. (V)
* Record: two 9-u16 name strings (+0x00, +0x12), text of 193 u16 (+0x24, 192 characters + terminator), date
  {u16 year, u8 month, u8 day} at +0x1A6, u16 flags at +0x1AA. (V)
* **Add = `FUN_00301f08(board, record)`** (Thumb): copies the record into the first free slot; when all 15 are used it
  moves records 1..14 down by one (index 0, the oldest, is lost) and writes the new one at index 14. No sorting, no
  checks. The player's own post and every automatic notice go through it. (V)
* Automatic notices are built from message files `Script/Bbs/BBS_<name>.umsbt` with
  **`FUN_00301ea8(record, fileName, msgIndex, date*, name0, name1, tagSource*)`**, which runs the message engine
  into the record's text and returns non-zero on success; the caller then adds the record. (V)
* "New": flag bits 0x02/0x04/0x08/0x10 = "read by player slot 0/1/2/3". The viewer shows the "new" mark on a post
  whose bit for the current player is clear and sets the bit when the page is left. The **bird** is spawned by the
  board's outdoor actor when it is created, if the **newest** post (index count-1) is unread for the current player.
  (V) So a freshly added post with clear read bits gets both, with no extra flag to set.
* The block is inside the town CRC part (recomputed by the game on every save write), so plain memory writes are
  enough. In a multiplayer session posts are relayed with packets 0x81 (add) / 0x82 (delete) by the menu code, not by
  the add function. (V)

## 2. Storage (V unless marked)

| what | value |
|---|---|
| board base | `*(u32*)0x95BF74 + 0x80 + 0x6E238` = town save pointer + **0x6E2B8** |
| count | 15 (0xF) |
| record size | 0x1AC (whole block 0x1914 bytes) |
| in use | `u16[+0x1AA] & 1` |
| order | packed, index 0 = oldest, index count-1 = newest |

Record layout:

| off | size | meaning |
|---|---|---|
| +0x000 | 9 x u16 | name 0 (8 characters + terminator). Signature name; **I**: a player name |
| +0x012 | 9 x u16 | name 1. **I**: a town name ("<name0> from <name1>") |
| +0x024 | 193 x u16 (0x182 bytes) | text, zero terminated, line break = 0x000A |
| +0x1A6 | u16 | year |
| +0x1A8 | u8 | month |
| +0x1A9 | u8 | day |
| +0x1AA | u16 | flags |

Flags (+0x1AA):

| bit | meaning | set by |
|---|---|---|
| 0x01 | record in use | `FUN_00118738` (init with date) |
| 0x02, 0x04, 0x08, 0x10 | read by player slot 0, 1, 2, 3 | `FUN_00118770(record, slot)` |
| 0x20 | text style variant: the viewer changes the alignment of its 6 text panes when set | `FUN_0011879c`, only when the region getter `FUN_00301484()` gives 0 or 3 (**I**: Japanese/Korean layout) |
| 0x40 | written by a player (changes which signature message is used) | `FUN_0011872a`, from the editor |

Small helpers (all Thumb):

| function | does |
|---|---|
| `FUN_003013c0(record)` | constructor: clears names, text, date; sets u16 at +0x1AA to 0 |
| `FUN_00118738(record, date*)` | clears the whole record, sets flags = 1, copies the date (year from the u16 at date+0, month from the byte at +4, day from the byte at +5) |
| `FUN_0011875c(record)` | clears the whole record (used when the message could not be built) |
| `FUN_00118792(holder, record)` | makes a string holder on record+0x24 with capacity 0xC1 |
| `FUN_001186fc(record, str)` / `FUN_001186cc(record, str)` | set name 0 / name 1 (9 u16 holders); a null argument clears |
| `FUN_00118b70(board)` | number of posts in use (index of the first free slot) |
| `FUN_00108420(board, i)` | record pointer, 0 when i >= 15 |
| `FUN_0011b53c(record, slot)` | 1 when the read bit of that slot is set (or the slot is not 0..3) |
| `FUN_0011b530(record)` / `FUN_0011b56a(record)` | flag 0x40 / flag 0x20 |
| `FUN_00301400(recordDate*, year, month, day)` | compares a stored date with a date: 1 / 0 / -1 |

Add / delete:

* `FUN_00301f08(board, record)` (Thumb): see the summary. After the copy it increments the s32 at **0x95C210** when
  that value is >= 0.
* `FUN_00107634(board, index)` (Thumb): deletes: moves every later used record down by one and clears the last one.
* 0x95C210 is a "posts added in this batch" counter for the daily update: `0x107538` sets it to 0, `0x1083fc` (when it
  is above 1) calls `0x107544(board)`, which sorts the last N added posts by date (oldest first) inside the block;
  `0x10767c` sets it to -1 (off). The daily update (Thumb, call sites 0x114d84 .. 0x114db0) brackets its three
  workers, the last being `FUN_00103a1c`, with begin/end. Outside that bracket the counter is only incremented and
  never read. (V)
* `FUN_001082c8(board)` clears all 15 (new save). `FUN_001082e8(board)` adds the two starting posts (BBS_Default
  messages 1 and 2, dated today) for a new town. `0x108354(board)` clears all 15 and adds BBS_Default message 3 (the
  "Dreamy Town of ..." post with the Dream Address); its one caller is at 0x5ca958 (**I**: preparing the dream copy).

Checksum: the board lies in the town part whose CRC-32C is stored at save +0x53424 and covers +0x53428..+0x71900
(see bigtown_save.md / museum.md; recomputed from the live buffer on every write). No board function touches a
checksum. (V for the absence; the range is from the earlier notes)

## 3. Who adds posts (V)

### 3.1 The player (BsMenuBbsEditer / BsMenuBbsMgr)
* The board menu is menu id 0x47 (`FUN_006d3738(newestRecordOrNull)` opens it; BsMenuBbsMgr create `FUN_001fab88`
  stores its instance at 0x94F6F0). The manager owns the edit buffer (string holder at manager+0x5C, pointer at
  +0x60, capacity 0xC9).
* Editor opener `FUN_002857d0`: keyboard mode 0xF, **max 0xC0 (192) characters**, button labels SYS_2D_UI 0x4C
  "Quit" / 0x47 "Check", layout `Layout/Board/board.arc`.
* `FUN_002858ec(editor)`: builds the record at editor+0x434: `FUN_00118738(record, FUN_002fb378())` (today), copies
  the typed text into the text holder, sets flag 0x40. Names stay empty.
* Commit (ARM, 0x285a84, the branch at 0x285b10): `FUN_00301f08(board, editor+0x434)`; `idx = FUN_00118b70(board)
  - 1`; if the current player is a resident (`FUN_005c2c80()`), marks the new post as read for that player
  (`FUN_00118770(post, FUN_002ff8b0(4))`) and gives the once-a-day approval points (`FUN_00312434(player, 3, 0)`,
  then player +0x5721 bit 0x10); then `FUN_001fa744(manager, 1, idx)` relays it when a session is active.
* Erase: `FUN_002eec98` calls `FUN_00107634(board, shownIndex)` and `FUN_001fa744(manager, 0, shownIndex)`.

### 3.2 Automatic notices
All use the same pattern: `FUN_003013c0(record)`, fill the tag source if the message has tags, `FUN_00301ea8(...)`,
and when it returns non-zero `FUN_00301f08(board, record)`.

`FUN_00301ea8(record, const char* file, int msgIndex, date*, name0, name1, tagSource*)` (Thumb): builds a message
context (`FUN_003026f8`), binds it to the message engine (`FUN_00302788`), lets the tag source register itself
(first virtual of `tagSource`, skipped when null), calls the worker, unbinds (`FUN_0030289c`) and destroys the context
(`FUN_003028b4`). Returns 1 when the message was expanded.

Worker `FUN_0030279c(ctx, record, file, msgIndex, date*, name0, name1)` (ARM): text holder on record+0x24 becomes the
engine's output, `FUN_00118738(record, date)`, the engine expands message `msgIndex` of the file synchronously
(`FUN_005dd400` + `FUN_005f4cf8`); on failure the record is cleared, otherwise the two names are stored (null =
empty; every stock caller passes 0, 0) and flag 0x20 is set for regions 0 and 3. `date*` is the game's 12-byte
date/time value (today = `FUN_002fb378()` = 0xAD56B0: u16 year at +0, month +4, day +5, hour +7, minute +8,
second +9).

Message files (folder **I** from the romfs, format string "Script/%s/%s.umsbt" at 0x5fd16c): 3 languages each.

| file | messages | used by |
|---|---|---|
| `Script/Bbs/BBS_Default.umsbt` | 3 | new town (1, 2), dream copy (3) |
| `Script/Bbs/BBS_Event.umsbt` | 64 | `FUN_0010768c(daysElapsed, date*)` (Thumb, from the daily update `FUN_00103a1c`): walks the missed days (at most 31) and posts event, holiday and visitor notices, one per table row that matches the day; also `FUN_002ff1cc` / `FUN_002e9e64` (tournament results, messages 0x3D/0x3E and 0x3F) |
| `Script/Bbs/BBS_Kodanuki.umsbt` | 28 | the Nooklings' shop: `FUN_001e4ea0` (message = kind + 8) and the two functions after it (sale, rare item, closing for expansion) |
| `Script/Bbs/BBS_Pworks.umsbt` | 20 | public works: `0x107ed0`, `0x107fb0`, `0x108018`, `0x1080ec`, `0x1081d8` (Thumb; called together from `0x107f84`) |

Stock messages use at most 6 lines and at most 164 u16 before tag expansion.

### 3.3 Network (V)
Packet handlers (table entries 0x87ba9c / 0x87baa0): `FUN_00183f8c` (0x81: copies the received 0x1AC record, adds it
with `FUN_00301f08`, and the host forwards it to the other players) and `FUN_00184410` (0x82: delete by index, same
forwarding). The sender is `FUN_001fa744(manager, isAdd, index)`, which does nothing unless `FUN_00300904()`
(session active) is non-zero. Nothing else sends board data during play. Dream towns: the dream copy gets its board
cleared and one generated post (section 2), so the real posts are **I** not uploaded.

## 4. Text and display (V unless marked)

* Capacity 193 u16 in the record; the stock editor allows 192 characters.
* The viewer (`FUN_001ae738`, used by the board menu `FUN_002ef27c` and the editor's check page `FUN_00504c54`) has
  **6 text panes = 6 lines**. A line breaker (`FUN_006aa1bc`) cuts the text at 0x000A and at the pane width, using
  the pane's own font and scale, and stops after the sixth line; anything beyond is not shown.
* Widest line in the stock English/French/Spanish messages: 257 px measured with `tools/fontwidth.py` (message font
  units), 31 characters. The pane width itself was not read (board.arc is not extracted here). **I**: keep lines at
  or under about 255 px to avoid an automatic wrap.
* Below the text: a signature, only when name 0 is not empty (SYS_2D_UI 0xB1 for a notice; for a player post 0xB0
  when name 1 is empty, else 0xAF "<name> from <town>"), the date (SYS_2D_UI 0xB2: month/day/year from +0x1A6) and
  the "n/total" counter.
* The "new" mark pane (`P_mrk_new_00` / `_01`) is visible when `FUN_005c2c80()` is non-zero and the post's read bit
  for the current player slot is clear.

## 5. The "new post" indicator (V)

* No separate flag. Per post, per player slot: bits 0x02 << slot.
* Set: `FUN_002ef1b8` (board menu, when the shown page changes it marks the previously shown post for the menu's
  player slot at menu+0x22F0) and the commit of an own post. Never cleared except by the record being rebuilt.
* Bird: ModuleOutdoor, the board actor's create function (module offset 0x7AF88; test at 0x7B1B0..0x7B25C). Spawns
  a child actor (profile 0x76, u16 at 0x886f14; **I**: the bird) when all of these hold: room id (`FUN_002f74c8`) is
  not 0x5E, no session is active (`FUN_00300904() == 0`), `FUN_00305f2c() != 3`, the board has at least one post,
  and `FUN_0011b53c(newest post, FUN_002ff8b0(4)) == 0`. It looks only at the newest post and only when the actor
  is created (entering the town area), so a post added while the player stands in town shows its bird after the
  next area load (**I**).
* The same actor's exec (module offset 0x7B710) opens the board with `FUN_006d3738(newest post or 0)`.

## 6. Preconditions (V unless marked)

* The town save must be loaded (`*(u32*)0x95BF74 != 0`). The functions only touch the save buffer, so any room
  works; the daily update itself adds notices during the load-time update, before the town is shown.
* The pointer always addresses the town currently loaded: skip when visiting, in a dream (room 0x5E) or while a
  session is active (`FUN_00300904() != 0`), because a local add is not relayed and would land in someone else's
  board copy (**I** for the visiting case).
* `FUN_00301f08`, `FUN_003013c0`, `FUN_00301ea8`, `FUN_00118738`, `FUN_00118b70`, `FUN_00108420`, `FUN_00107634`
  are **Thumb** functions (called with blx from ARM code). `FUN_0030279c`, `FUN_002fae84`, `FUN_002fb378` are ARM.
* `FUN_00301ea8` uses the global message engine; the stock callers run it from the daily update and from shop/menu
  code on the main thread. Not needed for a mod that supplies its own text.

## 7. Recipe: add a post with a given u16 text dated today

1. Check: `*(u32*)0x95BF74 != 0`, `FUN_00300904() == 0`, room is not 0x5E, and the town is the player's own.
2. `board = *(u32*)0x95BF74 + 0x6E2B8`.
3. Build a 0x1AC-byte record in a local buffer, all zero, then:
   * copy the text to +0x24: at most 192 u16 plus a zero terminator, lines separated by 0x000A, at most 6 lines,
     each about 255 px or less;
   * date from the clock at 0xAD56B0: `u16[+0x1A6] = u16[clock+0]`, `u8[+0x1A8] = u8[clock+4]`,
     `u8[+0x1A9] = u8[clock+5]`;
   * `u16[+0x1AA] = 0x0001` (in use, unread by everyone, notice style). Leave both names empty for no signature.
   (Same result as `FUN_00118738(record, 0xAD56B0)` followed by writing the text.)
4. Add it: call `FUN_00301f08(board, record)`, or do the same by hand: find the first index whose
   `u16[+0x1AA] & 1` is 0; if there is none, move records 1..14 to 0..13 and use index 14; copy the 0x1AC bytes.
5. Nothing else: the viewer shows the "new" mark, the board actor shows the bird at the next town load for every
   player who has not read it, and the next save recomputes the town CRC.
6. Once a day: the game keeps no per-day marker for this; keep the mod's own "last posted date", or scan the 15
   records for one with today's date and the mod's text before adding. To have the post sorted with the game's own
   notices of the same daily update, add it from a hook inside the daily update bracket (after `FUN_0010768c`, before
   `0x1083fc`).

## 8. Open questions

* Pane width of the six text lines and the font scale (board.arc not extracted here): the 255 px limit is
  empirical from the stock messages.
* Whether the Erase button is offered for notices (flag 0x40 clear): the delete code has no such check, the button
  logic was not read.
* Which string tags 17.0 / 17.1 / 17.2 of the signature messages map to name 0 / name 1 (only the "is empty"
  tests were read); no stock writer seen passes names.
* Flag 0x20: only its setter and the alignment switch in the viewer were read; the exact visual effect is inferred.
* Whether the bird actor is removed/re-evaluated while the player stays in town after reading (only the create-time
  test was read).
* The caller of the dream-copy board reset (0x5ca958) was not followed, so "real posts are not uploaded" is inferred.
* Stored text of stock notices is assumed to be plain characters plus 0x000A after tag expansion; no record from a
  real save was inspected.

## What the mod does with it (2026-12-19)

Once a game day (with the AI features on) one resident, picked by the date, writes a short post through Claude; the
game side adds it as a notice record (flags 1, both names empty, today's date) with `FUN_00301f08`, in town, with no
session active and not in room 0x5e. The text is wrapped to 250 px a line with the talk font's widths, at most five
lines, plus a sixth line "- Name". A log beside the chat files (one line a post) stops a second post on the same day
and tells Claude what the recent posts were about. Not tried in a running game yet when this was written: open
points are the real line width of the board's text panes and whether the bird shows without leaving town.
