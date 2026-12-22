# Big town research: the town map screens and Rover's train scene (topic "ui")

Static research only (code.bin at load address 0x100000, the cached decompiles, the layout archives and flow/text
files of the ROM's romfs, and the CRO modules loaded statically for disassembly). Nothing was run.

Marks: **V** = verified, I read that code path or file; **I** = inferred, not read end to end.
"Module +0xNNNN" is an offset from the start of a CRO file (the module's load address changes from run to run).
Town sizes: the stock town is 7x6 acres (5x4 playable inside a border ring); the big town would be 9x8 (7x6
playable). One acre is 16x16 tiles.

## 1. Summary

- The map picture is a fixed layout: 30 picture panes (20 acres as a 5x4 grid of 36x36 px, a 5-pane top strip and a
  5-pane bottom strip) stored in `map_00.bclyt` inside `Layout/Menu/map_village.arc`. No pane is created in code. A
  big town needs a second layout with 42 + 7 + 7 panes; at 36 px an acre it would be 252x247 px and not fit the
  320x240 screen, so the acres must shrink to about 26 px (182x179 px, almost exactly today's 180x175 px). (V)
- All marker maths (houses, buildings, player) is generic: it is derived at run time from the size of pane `P_mp_00`
  and from two stored numbers "acres across" and "acres down". Those two numbers are the only hard-coded town size
  in the marker code: the floats 7.0 and 6.0 at 0x22026c and 0x220270. (V)
- The acre pictures are filled by three separate copies of one 5x5 loop with a 25-entry pane table each: the map
  menu (0x2b3858), the public works demolition list (inside 0x29e4c8) and the train scene's map choice (ModuleTrain
  +0x7748). All three then call the same marker function 0x220c94, which is the natural single place for a native
  replacement of the fill. (V)
- The train scene lives in `ModuleTrain.cro` (not decompiled in work/dc). Its map choice is its own menu class
  (BsMenuMapSelect) but it reuses the main executable's map code and the same archive and layout. (V)
- The four candidate towns are not made up front. Each one is generated into the real save's town data at the
  moment it is shown, one generator step per frame, index 0, 1, 2, 3, 0, ... The accepted town is simply the last
  one generated: there is no copy step. (V)
- A new question fits cleanly into `Script/Flow/NPC_Rover_Train.msbf` between node 33 and node 122, which is before
  the seeds are rolled and before the first generator call. Rover's talk receiver reaches the two flow dispatchers
  that the native mods already hook (0x5d908c and 0x5d97a8), so a mod event id can deliver the answer. The message
  file has two empty messages (0x3d, 0x3e) ready to use. (V for the structure, I for the insertion working)
- Biggest risks: (1) the same generator also runs outside the train scene (the SvProc start-mode functions,
  section 5.5), so the size choice must be valid there too; (2) the 7.0/6.0 default is shared with the tour island
  maps, and the Village room also shows other people's towns, so the switch has to follow the town being shown, not
  the local save; (3) at 26 px an acre the fixed-size icons crowd each other; (4) the fill loop of the train scene
  is module code, and whether hooks can target a module was not checked.
- Overall: moderate. One new layout file, two constants, three loops (or one replacement at 0x220c94), one flow
  edit with one message. No data structure of the map screens overflows.

## 2. Every hard-coded size assumption found

"Generic" = follows from data read at run time, no change needed. Instruction addresses are the exact instruction;
"lit" is the literal pool word it loads.

### 2a. Layout files (data)

| Where | What it bounds | Kind | What a 9x8 town needs | V/I |
|---|---|---|---|---|
| `Layout/Menu/map_village.arc`, `blyt/map_00.bclyt`, panes `P_mp_00`..`P_mp_19` | The 20 playable acres: 5 columns x 4 rows, each 36x36 px, centres x = -72, -36, 0, 36, 72 and y = 54, 18, -18, -54, row-major from top-left | Hard-coded in the file | 42 panes (7x6), about 26x26 px each, grid centred on (0,0) of `N_map` (the marker formula assumes that) | V |
| same file, `P_mp_20`..`P_mp_24` | Top strip (acre row 0, the railway): 5 panes 36x22 px at y = 83. Default pictures grd_En_3, grd_En_2, grd_En_C_0, grd_En_0, grd_En_1 | Hard-coded in the file | 7 panes, about 26x16 px; the middle ones need default pictures because code only sets one corner (see 2b) | V |
| same file, `P_mp_25`..`P_mp_29` | Bottom strip (ocean): 5 panes 36x9 px at y = -76.5. Default pictures grd_Osw_0_s, grd_Os_0_s (x3), grd_Ose_0_s. Never set by code | Hard-coded in the file | 7 panes, about 26x6.5 px, defaults only | V |
| same file, `N_mp_win_00` (178x162 at (0,0)) | Rectangle the player marker and the second marker are clamped to | Read at run time, sized for 5x4 at 36 px | Size it to the new grid (about 180x160) | V |
| same file, `W_mp_win_00` (190x184 at (2,5)), `N_map` at (0,-6) | Frame around the map and the map's offset | File data | Keep if the big map stays about 180x179 px | V |
| `Layout/Menu/map_island.arc` (5x4 panes of 38 px, strips 38x9, `N_mp_win_00` 198x178), `map_lobby.arc` (42 px panes), `map_downtown.arc`, `map_exb.arc` | Tour island, island lobby, Main Street, model home maps | Separate layouts | Nothing: not the town | V |

The left and right border columns (acre x = 0 and x = 6) and the bottom border row are not drawn at all.

### 2b. Main executable

| Address | What it bounds | Kind | What a 9x8 town needs | V/I |
|---|---|---|---|---|
| FUN_00220110: `vldr s0` at 0x220240 (lit 0x22026c = 7.0) and `vldr s1` at 0x220244 (lit 0x220270 = 6.0), stored to map+0xb3d4 / +0xb3d8 | Acres across / down of the whole town, used to centre every marker. Default branch, taken for village rooms AND tour islands | **Hard-coded** | 9.0 and 8.0, but only when the town on screen is a big one; tour islands must keep 7 and 6 | V |
| FUN_00220110: `vldr s19` at 0x22013c (lit 0x220258 = 0.0625), result to map+0xb3d0 | Pixels per tile = width of `P_mp_00` / 16 (2.25 today) | Generic | Nothing: a 26 px pane gives 1.625 | V |
| FUN_00220110: other branches, lits 0x22025c = 2.0 (island lobby, 2x2), 0x220264 = 4.0 (model homes 4x4, Main Street 4x2), 0x220268 = 0.5 | Other maps | Hard-coded, other rooms | Nothing | V |
| FUN_0021fce4 (tile to pixel): lits 0x21fdf4 = 0.5, 0x21fdf8 = 0.8, 0x21fdfc = 1.0 | x = tileX * pxPerTile - 0.5 * acreW * acresX + originX, y = 0.5 * acreH * acresY - tileY * pxPerTile + originY, times 0.8 on the top-screen variant | Generic | Nothing once +0xb3d4/+0xb3d8 are right | V |
| FUN_002b3858 (map menu fill): `cmp r4,#5` at 0x2b3914 (columns), `cmp r6,#5` at 0x2b3920 (rows 0..4), `add r1,r4,#1` at 0x2b38ac (acre column = loop column + 1) | Reads acre ids for columns 1..5, rows 0..4 with FUN_0075db98 (call at 0x2b38b4) | **Hard-coded** | Columns 1..7, rows 0..6 | V |
| FUN_002b3858: 25-word table at 0x84b314 = 20..24, 0..4, 5..9, 10..14, 15..19 (loaded at 0x2b38cc) | Pane number for (row, column); name built with "%s_%02d" (0x84b3f0) and "P_mp" (0x84b3f8) | **Hard-coded** | A 7x7 table (49 entries) for the new layout | V |
| FUN_002b3858: 0x2b3970..0x2b3990 | In row 0 only one pane is set: loop column 4 if the town's first byte is 1, else column 0. The other top-strip panes keep the layout's default picture | **Hard-coded** | Column 6 or 0 | V |
| FUN_0029e4c8 (public works demolition list, top-screen map): `cmp r4,#5` at 0x29e604, `cmp r7,#5` at 0x29e610, `add r1,r4,#1` at 0x29e5a8, table at 0x848a9c (same contents), name format at 0x848cb4 | Same fill; here all five panes of row 0 are set | **Hard-coded** | Same as above | V |
| FUN_00220c94: `cmp r0,#0x10` at 0x220cf8 | Buildings with tile x below 16 (left border column) get no marker. No test on the right side or on y | Generic (16 = one acre) | Nothing | V |
| FUN_00221170 (player marker): lit 0x2212e8 = 512.0; tail of FUN_00220c94 (second marker): lit 0x221040 = 512.0 | World units per acre, divided by the pane width; then the same centre formula and a clamp to `N_mp_win_00` (margins 1.0 / 3.0 / 2.0 at 0x2212f4 / 0x221300 / 0x221304, and 8.0 for the second marker) | Generic | Nothing | V |
| FUN_002206c0 (icon pools) | 4 player houses and 10 villager houses (one pool of 14), 10, 8, 16 (model home map only) and 8 further icons, 2 position markers; each icon object is 0x314 bytes; FUN_00221790 sorts up to 0x19 (25) icons | Hard-coded counts of things, not of acres | Nothing unless the big town also gets more houses or buildings | V |
| FUN_00222c80 with FUN_006055e0, table 0x94e4c4 (361 names) | Acre id to picture name ("grd_*" + ".bclim", or "_s.bclim" for strip panes; strings 0x222ddc / 0x222de8) | Generic | Nothing as long as the big town uses existing acre ids | V |
| FUN_002226cc: lits 0x22288c = 0.8, 0x222890 = 1.0 | Scale of the whole layout on the top-screen variant | Generic | Nothing | V |
| FUN_0027c8f8 (generator step, called by the train scene): `cmp r4,#7` at 0x27ca78 and `cmp r6,#6` at 0x27ca84 | Copy of the acre ids into the map object, 7x6 | **Hard-coded** | 9 and 8 (generator topic) | V for the instructions |
| FUN_0027c8f8: `cmp r4,#5` at 0x27caec, `cmp r5,#4` at 0x27caf8 | Layer pointers per playable acre, 5x4 (calls 0x613704, 0x2faea4, 0x317148, 0x57bc20) | **Hard-coded** | 7 and 6 | V for the instructions |
| FUN_0027c8f8: `cmp r8,#6` at 0x27cbd8 with `cmp sb,#5` at 0x27cbe4; `cmp r7,#6` at 0x27cc8c with `cmp r8,#5` at 0x27cc98 | Placing each playable acre's fixed items (FUN_006e4b30) and fixed buildings (FUN_001de400): acres 1..5 by 1..4 | **Hard-coded** | 1..7 by 1..6 | V for the instructions, I for which register is x |
| FUN_0027c8f8: `cmp sl,#4` at 0x27c94c, 0x27c9e8, 0x27cee0, 0x27d094; `cmp r4,#5` at 0x27cfe0 | Candidate index below 4; the count of five starting villager houses | Not a town size | Nothing | I |
| FUN_006a6408 (called after every generation by the SvProc start-mode functions) | Links the map object; has a 7x6 and a 5x4 loop | Hard-coded | Belongs to the map/generator topic; instruction addresses not extracted here | I |

### 2c. ModuleTrain.cro (the train scene's map choice)

| Address | What it bounds | Kind | What a 9x8 town needs | V/I |
|---|---|---|---|---|
| Module +0x7748, step 1: `cmp r5,#5` at +0x797c (columns), `cmp r4,#5` at +0x7988 (rows); calls FUN_0075db98 then FUN_00222c80 (at +0x7968) | Third copy of the fill loop | **Hard-coded** | Columns 1..7, rows 0..6 | V |
| Module data +0xe1dc, 25 words = 20..24, 0..4, 5..9, 10..14, 15..19 | Pane table of that loop | **Hard-coded** | 7x7 table | V |
| Module +0x7748, row 0 | Because the picture changes with every candidate, the loop first puts the default back on the opposite corner: town byte 0 == 1 (FUN_0075dbbc): pane 20 gets "grd_En_3.bclim" and column 4 comes from the town; otherwise pane 24 gets "grd_En_1.bclim" and column 0 comes from the town | **Hard-coded** pane numbers and names | Panes of the new layout's top strip | V |
| Module +0x8c64: `and r2,r2,#3` | Candidate index wraps 0..3 | Not a town size | Nothing | V |
| Module strings "Layout/Menu/map_village.arc" (+0x8fd0), "map_00", "P_mp_00", "P_mp", "%s_%02d" | Archive, layout and pane names | Hard-coded names | The big layout's name must be substituted (possible in the main executable at FUN_002226cc, which receives the name) | V |

### 2d. ModuleTour.cro (not the town, listed because it shares code)

| Address | What it bounds | Kind | What a 9x8 town needs | V/I |
|---|---|---|---|---|
| Module +0x4318 / +0x4324 (`cmp #4`, `cmp #4`), second loop near +0x4e40 with run-time bounds; both call FUN_00220110, FUN_00222c80, FUN_00220c94 | Island lobby and tour island map fills | Own loops | Nothing; but these maps go through the 7.0 / 6.0 default of FUN_00220110, so the big-town switch must not apply in tour rooms (room flag 0x80000) | V for the calls and bounds, I for which loop is which map |

## 3. Data sizes and coordinate encodings

- **Screen space.** The bottom screen is 320x240 and the map frame is 190x184. The stock map is 180 px wide (5 x 36)
  and 175 px tall (22 + 144 + 9). A 7x6 playable grid at 36 px is 252 x 247: too tall for the screen. At 26 px:
  182 wide, 156 + about 16 + about 6.5 = about 179 tall. Limit: about 26 px an acre if the frame stays. (V sizes,
  I for the choice of 26)
- **Marker precision.** Pixels per tile drops from 2.25 to 1.625. Positions are floats, rounded with +0.5 once per
  axis, so nothing overflows; neighbours just sit closer. The icons themselves keep their size (their layouts
  `map_icon_00`, `map_icon_01`, `map_icon_exb_00` are separate files). (V for the maths, I for the look)
- **Building coordinates.** The building list entries deliver x and y in tiles; 9 acres = 144 tiles and 8 acres =
  128 tiles both fit a byte. (V for the use in FUN_00220c94, I for the storage width)
- **Player position.** Float world coordinates divided by 512 per acre: no limit. (V)
- **Pane names.** "%s_%02d" has two digits: 56 panes (00..55) are fine. (V)
- **Pane tables.** Three tables of 25 words (0x84b314, 0x848a9c, module data +0xe1dc): a 7x7 fill needs 49. (V)
- **Pictures.** The acre pictures are 64x64 `grd_*.bclim` files in the archive, shared between panes; more panes
  need no more pictures. Whether the layout's memory budget has room for 26 more panes was not measured. (I)
- **Top-screen variant.** The demolition list draws the same layout at 0.8 scale; a map of the same outer size
  behaves the same. (V)
- **Candidates.** Seed table of four words at 0xad5bb0, four template bytes at 0x95df54, index masked with 3: no
  relation to town size. (V)
- **Talk window.** New lines must stay within about 310 px and 3 lines a page. Measured with tools/fontwidth.py, a
  two-line question such as "Oh, and one more thing! How big" (288 px) / "is the town you're heading to?" (266 px)
  fits, and so do two answers such as "Regular size." (110 px) and "Extra big!" (86 px). The answers are the lines
  after the choice tag and show in the choice bubble, not in the talk window (I for the bubble's own width limit;
  existing answers such as "I don't remember." are wider than these).
- **Message file.** `NPC_Rover_Train.umsbt` holds three language blocks (English, Spanish, French) of 63 messages
  each; a new text has to go into all three. (V)

## 4. Open questions (need a live test or another topic)

1. Does the layout system accept a second layout name from the same archive without further registration (the
   animation files are looked up as "<layout name>_<anim>.bclan", so the big layout needs copies of the `map_00_*`
   animations under its own name)? (I: follows from the name formatting in FUN_002226cc)
2. Is the look acceptable at 26 px an acre with unchanged icon sizes, and is the 64x64 picture scaled down cleanly?
3. Can a hook be placed inside module code (ModuleTrain +0x7748)? If not, the fill has to be redone from the main
   executable, for example at the entry of FUN_00220c94, which all three users call right after their fill.
4. On entering room 0x5f (VillagePrologue) after the train, which SvProc start-mode function runs? Three of them
   regenerate the town when SvProc+4 is negative, and the train scene sets it to -1 when it rolls the seeds. The
   real game keeps the accepted town, so that transition must use another mode, but this was not traced. (I)
5. Is the answer of a choice still readable from an EVENT node placed directly after the MSG node (the stock
   handlers read it from a BRANCH node directly after the MSG node)? If not, use a BRANCH node as the stock flow
   does (section 5.4).
6. The generator runs outside the train scene too (FUN_005cc844 and the conditional start-mode functions,
   section 5.5), presumably for the title screen of a console with no town. Which size should that town have, and
   does anything sized at that time survive into the train scene?
7. The Village room also shows other towns (visits, dream towns). Where the map menu should take the size from in
   those cases was not examined; `ModuleDream.cro` does not call the map functions at all. (V for the last part)
8. Whether the HD Textures mod's replacement pictures for the map apply to a new layout in the same archive.
9. What event 7 with first parameter 5 does differently for its second parameter 1 (the path of a new resident in an
   existing town, nodes 124 and 125) was not read.

## 5. Reference detail

### 5.1 The town map menu (bottom screen)

Files (V): `Layout/Menu/map_village.arc` holds `blyt/map_00.bclyt` (the map), `list_00.bclyt` (the list beside it),
`map_icon_00.bclyt`, `map_icon_01.bclyt`, `map_icon_exb_00.bclyt` (icons), animations `map_00_in`, `map_00_out`,
`map_00_in_list`, `map_00_out_list`, `map_00_irre_00`, `list_00_*`, `map_icon_*` (`.bclan`), and 237 `grd_*.bclim`
acre pictures plus `tc_*` pictures. Pane tree of `map_00.bclyt`: RootPane 320x240, `N_All`, `N_list` at (0,1),
`N_map` at (0,-6), under it `N_mp_win_00`, `W_mp_win_00`, `P_mp_win_00` and `P_mp_00`..`P_mp_29`.

Classes (V, from the run-time type tables):
- BsMenuMap (vtable 0x8f92cc, state function 0x6d15f4) is a dispatcher. By room it creates one sub-menu and keeps
  the kind at +0x40: kind 0 for rooms with flag 0x20 (Village 0x00, Title 0x5e, VillagePrologue 0x5f) and rooms
  0x26 (Office), 0x2a (StationPrologueDemo), 0xa4 (AmiiboCamera): BsMenuMapVillage, profile 0x21a; kind 1 for tour
  islands (flag 0x80000): profile 0x21c; kind 2 for room 0x5d (Train): BsMenuMapSelect, profile 0x21b; kind 3 for
  the island lobby (flag 0x40000): 0x21d; kind 4 for the model homes (flag 0x400): 0x21f; kind 5 for Main Street
  (flag 0x200): 0x21e. Profile ids are the words at 0x88733e..0x887348. FUN_006d1bf4 forwards a "change" request to
  the sub-menu, FUN_006d1bc8 asks whether it is done. Room flags come from FUN_002f74c8 / FUN_002f74e0 (table
  0x889074, names 0x9575d8).
- BsMenuMapVillage (vtable 0x8f1698, factory 0x7ef14c, object size 0xe7ac). Its load function FUN_002b32f0 goes
  through steps: load the archive (name string at 0x2b355c); FUN_002226cc(map object at this+0xa7c, names, 0) with
  layout name "map_00"; FUN_002206c0 until done (icons); the list (FUN_002242b8, FUN_002240b0, FUN_00223880);
  FUN_002b3858 (acre pictures); FUN_00220c94(map, 0, 1) (markers).
- The map object itself is BsMenuMapBase (vtable 0x8edfa0, constructor FUN_002230d8). Every sub-menu embeds one.
  Its fields used here: +0xb34c pane `N_map`; +0xb394/+0xb398 centre and +0xb39c/+0xb3a0 half size of
  `N_mp_win_00`; +0xb3a4 top-screen flag; +0xb3d0 pixels per tile; +0xb3d4/+0xb3d8 acres across/down;
  +0xb3dc/+0xb3e0 acre pane width/height; +0xb3e4/+0xb3e8 origin.

Functions (V):
- FUN_002226cc(map, {archive, layout, name}, topScreenFlag): builds "<name>.bclyt" and "<name>_<anim>.bclan",
  finds `N_map`, stores the flag. Callers: 0x2b33c8, 0x29e54c, and the modules Train, Tour, Exhibition, Downtown.
- FUN_00220110(map, "P_mp_00"): reads that pane's size and sets the scale fields; see table 2b. Callers: 0x2b3874,
  0x29e558, ModuleTrain +0x8e68, and the modules Tour (twice), Exhibition, Downtown.
- FUN_0021fce4(map, tileX, tileY, icon, flag): the tile-to-pixel formula of table 2b. For the stock town this gives
  x = tileX * 2.25 - 126 and y = 108 - tileY * 2.25, so tile 16 lands on the left and top edge of `P_mp_00`.
  Callers: 0x220de0 (FUN_00220c94), 0x221778 (FUN_002216cc), 0x221eac (FUN_00221de8), 0x220628 (FUN_00220584,
  used by ModuleTour).
- FUN_00220c94(map, listKind, flag): walks the building list from FUN_00314a04(listKind) (count and entry through
  its vtable: x, y, type), maps the type to an icon with FUN_00221f38 (types 0..3 player houses, 8..0x11 villager
  houses, 0x42..0x4b, 0x59 and others), positions each with FUN_0021fce4, then the player marker (FUN_00221170),
  the sort (FUN_00221790) and the second marker. Callers: 0x2b34b0, 0x29e624, ModuleTrain +0x7788, ModuleTour.
- FUN_00222c80(map, paneName, acreId, isStrip): sets a pane's picture from the acre id.
- FUN_002b3858: the fill of table 2b. The town data it reads is at FUN_002fb328() + 0x53480 (the train scene
  addresses the same data as FUN_002fae84() + 0x53400; that these are the same block is I).

A 9x8 town therefore needs, for this menu: the new layout; 9.0/8.0 in FUN_00220110; a 7x7 fill.

### 5.2 The map choice in the train scene

`ModuleTrain.cro` (romfs root, 106,496 bytes, code size 0xd44c) contains the classes AcNpcSpTrain with its talk
receiver, TrainCamera, BsMenuMapSelect, a two-button control (ComButton2Lyt / Control2Button) and a few unrelated
ones. BsMenuMapSelect is profile 0x21b (factory in the main executable at 0x7ee878, object size 0xc6a8). (V)

Its load state (module +0x8d90) calls FUN_0027c568 (loads what the generator needs), loads
"Layout/Menu/map_village.arc", calls FUN_002226cc(this+0x3cc, names, 0) with "map_00", FUN_00220110(this+0x3cc,
"P_mp_00"), FUN_002206c0, then the step function at module +0x7748, and creates the two buttons with
FUN_002688cc(this+0xbb50, 0x4b, 0x4a, "SYS_2D_UI"): messages 0x4a "Here!" and 0x4b "Nope!" of
`Script/Str/SYS_2D_UI.umsbt`. So the picture is the same layout and the same code as the map menu; only the fill
loop is the module's own copy. (V)

Step function, module +0x7748 (step counter at this+0xc6a0, candidate index at this+0xc6a4) (V):
- step 0: one call a frame of FUN_0027c8f8(town data, index) until it returns non-zero;
- step 1: the fill loop of table 2c;
- step 2: FUN_00220c94(this+0x3cc, 0, 0), then done.

Buttons (module +0x8c1c) (V): when the two-button control reports a result (FUN_0071ef10), result 1 ("Here!") goes
to the closing state; anything else adds 1 to the index, masks it with 3, fades the map out (module +0x8cc0), runs
the step function again (module +0x8c94) and then idles (module +0x8d50) until Rover's flow asks for the next map.
So the next candidate is generated right after "Nope!", while Rover says his next line. On closing (module +0x9188)
the menu calls FUN_0027c448 (generator cleanup).

### 5.3 Other map views

- Public works demolition list (class PWorkDeleteList, vtable 0x8f0db4): FUN_0029e4c8 loads the same archive
  (string at 0x29e804) and layout as a top-screen variant (FUN_002226cc with flag 1, map object at this+0x3f04),
  with its own fill loop (table 2b) and then the project markers. This is the only other user of the town map in
  the main executable. (V: the complete caller lists of FUN_002226cc, FUN_00220110, FUN_00222c80, FUN_00220c94 in
  the main executable are the map menu and this function.)
- Choosing the house plot with Nook happens in room 0x5f, which has the village flag, so the normal map menu
  applies; no separate map was found. (I)
- Placing a public work with Isabelle: no map code of its own was found. (I)
- Tour islands and the island lobby: `ModuleTour.cro`, classes BsMenuMapIsland and BsMenuMapLobby, archives
  `Layout/Menu/map_island.arc` and `map_lobby.arc`, own fill loops, shared BsMenuMapBase code. (V)
- Main Street: `ModuleDowntown.cro`, BsMenuMapShoppingStreet, `Layout/Menu/map_downtown.arc`, hand-placed shop
  panes and no acre grid. Model homes: `ModuleExhibition.cro`, BsMenuMapModelHome, `Layout/Menu/map_exb.arc`. (V)
- `ModuleDream.cro` and `ModuleAmiiboCamera.cro` make no calls into the map code. A dream town is shown in the
  Village room and so uses the normal map menu. (V for the calls, I for the dream town)
- `Layout/Friend/map_bestFrnd.arc` is the best-friend list, not a town map. (V)
- No other module contains the map archive names or `P_mp_00` (all `Module*.cro` files were searched). (V)

### 5.4 How the train scene is scripted, and where a new question goes

Files (V): flow `Script/Flow/NPC_Rover_Train.msbf` (2800 bytes, 126 nodes, 60 branch-table entries, string pool at
0x868 of the node section; entry labels: node 3 "NPC_Rover_Train", node 105 "ENT_TRAIN_TOWNNAME" leading to node
31, node 119 "ENT_TRAIN_GIRL" leading to node 21); text `Script/Talk/NPC_Rover_Train.umsbt` (63 messages per
language, message nodes use file id 0x0bb3). Other prologue files, not examined: `Script/Flow/NPC_Prologue_1`,
`_1B`, `_1C`, `_2` .. `_6`, `NNPC_Sp_Prologue`, `NPC_Station_Prologue` (`.msbf`) and
`Script/Talk/NPC_Prologue_1`, `_2`, `_3_4`, `_5` (`.umsbt`).

Order of the scene (V, node numbers):
1. Node 4 branches on condition 0xf (FUN_005db718, a test on the save's town block: existing town or not).
2. Message 0: what time it is (two answers), then the clock.
3. Event 7 (0,0): Rover sits down. Message 8 asks the name; node 15 = event 0x10 parameter 1 (name keyboard);
   message 9 (three answers: cool, cute, misspoke); messages 0xa/0xb; event 7 (4, 0 or 1) sets the gender.
4. Node 120 branches on condition 0xf again: existing town: node 124 (event 7 (5,1)), message 0x36, node 125
   (event 7 (6,0)), node 49; no map choice on this path. New town: node 30.
5. Node 30, message 0xe: where are you headed. Node 31 = event 0x10 parameter 2 (town name keyboard). Node 32,
   message 0xf: "The town of X?" with two answers. Node 33 = branch on condition 3 with two cases: case 0 (branch
   table entry 15) goes to node 122, case 1 (entry 16) goes to node 34 and back to node 31.
6. **Node 122 = event 7 (5,0)**: rolls the four seeds and starts loading. Node 35, message 0x10 (Rover looks for
   his map). **Node 123 = event 7 (6,0)**: waits for the load. **Node 36 = event 0x10 parameter 3**: the map
   appears. Node 37 = branch on condition 0x58: case 0 (accepted) goes to node 48, case 1 to node 38.
7. Rejected: message 0x11, node 39 (event 0x10 parameter 4), branch 0x58, message 0x12, node 41 (parameter 5),
   branch, message 0x13, node 45 (parameter 6), branch, message 0x14, back to node 36.
8. Node 48 onward: conditions 0x50 and 0x51, the questions that decide the face (messages 0x17..0x2c, event 7
   (1, 0..0xb)), event 7 (2,0), message 0x30, event 7 (3,0): scene change to room 0x5f.

Handlers (V unless marked):
- Rover's event handler is module +0x1370. It first calls the main executable's NPC talk handler FUN_0023014c,
  which calls the base event dispatcher FUN_005d908c. If that handled the event and it was event 0x10 with
  parameter 1 or 2, the typed name is copied into the word slots. If it was not handled and the event id is 7, the
  first parameter (0..6) selects a module routine through the table at module +0x1500: +0x151c, +0x190c, +0x1c4c,
  +0x1fcc, +0x2328, +0x2428, +0x24cc. The one for parameter 5 calls FUN_005cc82c(0x95c350) at module +0x2490
  (FUN_0027d310 rolls the seeds, then the chosen index is set to -1) and starts a load through module +0x8714.
- Rover's branch handler calls FUN_0023083c (module +0x26b8), which reaches the base branch dispatcher
  FUN_005d97a8.
- Base event 0x10 is FUN_005da7e0 (table 0x892664). Parameters 3, 4, 5 and 6 share one case: if no map menu
  exists yet it is requested, otherwise FUN_006d1bf4 sends the "change" request; then the event waits for
  FUN_006d1bc8. The parameter value is not a map index: the index lives in the menu (5.2).
- Base branch 0x58 is at 0x5dc3e4 (table 0x8922c8): the case is 1 while the map menu object still exists
  (pointer at +0x1e4 of the object behind 0x94fd3c), 0 once it has closed. "Here!" closes the menu, "Nope!" keeps
  it. Other base branches used here: 2 and 4 at 0x5da230, 3 and 5 at 0x5db4c0, 0xf at 0x5db718, 0x50 at 0x5dd024,
  0x51 at 0x5dcd3c.
- A talk choice is read by the base branches 2..0xb as the result of virtual function 0x18 of the object at
  +0x34c of the talk window reached through the receiver (receiver+4, then +4, then +0x34c); a result below 0 or
  not below the case count selects the last case. In the text, a choice is the tag of group 15 at the end of the
  message followed by one line per answer: type 0..4 means 2..6 answers, type 5..9 the same with the B button
  choosing the last answer. Message 0xf ends with the tag of type 5 (bytes 0e 00 0f 00 05 00 04 00 and four zero
  bytes) followed by the two answer lines.

Where to insert the new question (I for the whole proposal; each fact used is V):
- Text: messages 0x3d and 0x3e of `NPC_Rover_Train.umsbt` are empty in all three language blocks and no flow node
  uses them (unused by the flow are also 0x2d, 0x2e, 0x2f, 0x37, 0x38, 0x39, which were not checked for content).
  Put the question in 0x3d: at most three lines of at most about 310 px, then the choice tag (group 15, type 0 for
  two answers, or type 5 if B should pick the second answer) and the two answer lines.
- Flow: change branch-table entry 15 (case 0 of node 33) from 122 to a new node 126. Node 126: message 0x3d, next
  127. Node 127: branch with condition 2 (for tag type 0; condition 3 for type 5), two cases in two new
  branch-table entries (60 and 61) leading to nodes 128 and 129. Nodes 128 and 129: an event with a free native
  mod id and parameter 0 or 1, next 122. Everything after node 122 stays as it is.
- The native mods already hook both dispatchers (hooks.txt: `at 0x5d908c flow_event`, `at 0x5d97a8 flow_branch`;
  event ids 0xF0..0xF7 and branch ids 0xF8..0xFF are routed to mod code, of which 0xF0..0xF4, 0xF8 and 0xF9 are in
  use). Rover's handlers reach both dispatchers, so a mod event such as 0xF5 arrives in native code with its
  parameter, and that is where "the size" is recorded.
- The flow's two events of kind 5 (node 104 with parameter 0x868, node 118 with parameter 0x87b) hold offsets into
  the string pool. Adding N nodes and M branch-table entries moves the pool by 16 N + 2 M bytes; for 4 nodes and 2
  entries both values grow by 0x44.
- Timing: the question runs before node 122, so before the seeds are rolled and before the first FUN_0027c8f8
  call (which happens when the map menu loads at node 36). The entry "ENT_TRAIN_TOWNNAME" re-enters at node 31 and
  also passes node 33, so the question is asked again on that path, which is harmless.
- Where to keep the answer: phase 0 of the generator clears the whole town block (FUN_006137d8, called at
  0x27c990), so the answer cannot sit in the town block before generation. It has to live in the mod's own
  memory until the town is final, and be stored with the save afterwards.

### 5.5 When the candidate towns are generated

(V unless marked.)
- FUN_0027d310 rolls four random seeds into the table at 0xad5bb0 (the literal at 0x27d134 and 0x27d38c) and four
  bytes at 0x95df54 that are either 1,0,1,0 or 0,1,0,1 (which of two template sets each candidate uses).
- FUN_0027c8f8(town, index) is a three-phase step function (phase at 0x95df50, its random generator at 0xad5ec8;
  FUN_0027c554 resets the phase). Phase 0: seed from the table entry, clear the town block, two random bytes
  (town +1 and +2), choose the acre template (FUN_00528d60) by the candidate's byte, FUN_0027d158, copy the acre
  ids into the map object (7x6), set the layer pointers (5x4), place each playable acre's fixed items and fixed
  buildings; it then requires exactly one building of each of three groups (ids 0x54..0x57 by FUN_006cc97c, ids
  0x50..0x53 by FUN_006cc958, and the group tested by FUN_006cc934) and otherwise rerolls that seed and starts
  over. Phase 1: the five starting villagers (FUN_00240c80(5, ...), I for the meaning), their houses
  (FUN_001ddfcc), one building of id 0x59 (FUN_006fa76c with FUN_0024201c); it requires five houses and one
  building 0x5c, else rerolls. Phase 2: FUN_006f8f18 and FUN_002e38b4, then it returns 1. The names of these
  building ids were not established here.
- FUN_0027c2c8(town, index) is the blocking form: load resources, loop FUN_0027c8f8 until done, clean up.
- In the train scene: seeds at event 7 (5,0); candidate 0 when the map menu loads (event 0x10 parameter 3); each
  further candidate right after "Nope!"; after candidate 3 comes candidate 0 again with the same seed, so the same
  town. The town is generated in place in the save data, including villagers and buildings, every time. Accepting
  copies nothing.
- The player's own house plot is not part of this; it is chosen later with Nook in room 0x5f. (I)
- Outside the train scene the generator is called by SvProc start-mode functions (object at 0x95c350, vtable
  0x8f7c48, chosen index at +4): FUN_005cc844 always rolls seeds and generates index 0; FUN_005cc684, FUN_005ccdb0
  and FUN_005cd5b0 do so only when the index is negative (0x5cc690..0x5cc6b4: load the index, skip if not
  negative, roll, store 0, generate). All four then call FUN_006a6408 and FUN_00241d34. They are entries of the
  11-function table at 0x88f2c4, called from the scene-change code FUN_001d3720 (at 0x1d3aac) with an index taken
  from four bits of the scene flags (`and r0,r0,#0x3c0` at 0x1d3a44). FUN_005cc82c is also called from 0x608780
  and 0x608ba8.

### 5.6 Which module holds what

- Main executable: all shared map code (5.1), the base flow dispatchers and event/branch tables, the generator,
  SvProc, the profile factories of the map sub-menus.
- `ModuleTrain.cro`: Rover (AcNpcSpTrain and his talk receiver), the train camera, BsMenuMapSelect, the two-button
  control. It is not decompiled in work/dc. From the main executable alone one can see everything it calls (393
  distinct targets, among them FUN_0027c8f8, FUN_0027c568, FUN_0027c448, FUN_005cc82c, FUN_002226cc,
  FUN_00220110, FUN_002206c0, FUN_00220c94, FUN_00222c80, FUN_0075db98, FUN_0075dbbc, FUN_002688cc) but not the
  loop bounds, the pane table or the state order, which are in the module (tables 2c, 5.2).
- `ModuleTour.cro`, `ModuleDowntown.cro`, `ModuleExhibition.cro`: the other map sub-menus (5.3).
- Note on tools: the profile list printed by tools/profiles.py is off by one for these entries (the factory at
  0x7ef14c builds BsMenuMapVillage, which is profile 0x21a).

### 5.6 The question as built (2026-12-18)

`tools/build_bigtown.py` does the insertion of 5.4 with these details:
- Text in message 0x3d (empty in all three language blocks; the message count stays 63). Choice tag type 0 (two
  answers, B picks nothing), as Rover's own two-answer questions 0x0a, 0x0b, 0x18 .. 0x2a use, followed by a branch
  with condition 2, sub type 6, two cases (the pair the game uses 110 times in its flows; condition 3 goes with
  type 5).
- Four new nodes appended (126..129), two branch-table entries (60, 61); branch-table entry 15 (case 0 of node 33)
  now leads to the question's message node; both answers lead to an event node (sub type 6, id 0xF5, first
  parameter 0 or 1) whose next node is 122. The two string-pool offsets (nodes 104 and 118) grow by 0x44.
- The event's first parameter is the u16 at +4 of the node's data, its id the u16 at +0xa.
- Confirmed in play 2026-12-18 (the question, both answers, four tall maps). Note: the town the game makes for a new save before the train (a call from
  0x5cc864 at start) is made before the question and is regular; the size changes when the first map is made.

### 5.7 The map of an extra big town, as built (2026-12-18; untested in play)

One taller map instead of two pages, because the train's choice has to show the whole town.

- Data: `Layout/Menu/map_village_big.arc`, made by `tools/build_bigtown_map.py` from the game's
  `map_village.arc` (same file list, same order). Only four layouts differ:
  - `blyt/map_00.bclyt`: an acre is 20 x 20 px (36 in the game's). P_mp_00..19 are acre rows 1..4, the new
    P_mp_30..49 (copies of P_mp_00, each with a material of its own, added after P_mp_29 under N_map) rows 5..8;
    the strip above is 20 x 12, the strip below 20 x 5 under row 8; N_mp_win_00 (the player marker's rectangle) is
    98 x 170; the frame (W_mp_win_00 = the shadow, alpha 70, and its child P_mp_win_00 = the tiled background) is
    110 x 186, and the background's texture matrix (the game's: scale 11 x 9 tiles, translate 5.25, 4.0 over
    190 x 184) is rescaled so a tile keeps its size. The ten acre rows are centred on N_map, as the game's six are
    (row r's centre is at acre size x ((rows - 1) / 2 - r); the game's P_mp_00 at y 54 = 36 x 1.5 follows the
    same rule), so the marker maths needs nothing but the row count.
  - `blyt/map_icon_00`, `_01`, `_exb_00.bclyt`: N_All's scale 0.75 (nothing animates N_All there; the icon
    animations target N_mpi_00, P_mpi_00 and B_mpi).
  - The six `map_00_*` animations only move N_map (pane SRT), so they fit both layouts.
- Material record of a picture pane here (0x50 bytes): name 20 bytes, seven colours 28 bytes, flags u32, texture map
  (u16 texture index, two wrap bytes), then the texture matrix as five floats (translate x, y, rotation, scale x, y)
  at +56.
- Native (port_bigtown.cpp, "the map screens"):
  - FUN_00567e24(reader, path) is the "load a layout archive" call (returns 0 until it is there; called again each
    frame). Hooked: the path "Layout/Menu/map_village.arc" becomes the big archive when the town about to be shown
    is extra big (outdoors: the ground map has more than six rows; elsewhere: this save's town is extra big) and
    the file exists (read once to find out).
  - FUN_00220110 stores P_mp_00's size at map+0xb3dc / +0xb3e0, pixels per tile at +0xb3d0 (width / 16), and the
    acres across / down at +0xb3d4 / +0xb3d8. Hooked: a 20 px acre pane with 7.0 / 6.0 means our layout; then acres
    down becomes 10.0 and a flag is kept for the fill loops (so a regular layout is never asked for P_mp_30).
  - The three fill loops load a 5 x 5 pane-number table and count five rows: the table load and the row compare
    are hooked (map menu 0x2b387c / 0x2b3920; public works list 0x29e588 / 0x29e610; train, by code offset,
    ModuleTrain+0x7784 / +0x7808). Our table is 9 x 5: 20..24, 0..19, 30..49.
- The train's map menu (BsMenuMapSelect, ModuleTrain) is created by Rover's event 0x10 parameter 3, i.e. after the
  size question, and loads the archive then (state function at module dump address 0x2008d90: wait, load archive,
  build "map_00" + FUN_00220110, icons, fill, done). So the size is known when the archive is chosen.
- The layout is built with a command-list size of 0x4000 (FUN_002226cc). 52 picture panes should fit (the mod's own
  menu box overflowed 0x4000 at about 90 panes), but it is the first thing to suspect if the map fails to open.
