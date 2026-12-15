@ Blob header and jump table. IPS hooks branch to fixed slots here (0xAF9000 + 8 + 4*n).
    .section .header, "ax"
    .arm
    .global __blob_header
__blob_header:
    .ascii "VINS"                       @ +0 magic (the boot loader copies the file only once)
    .word  __blob_file_end - __blob_header   @ +4 size of the file part
    b      blob_init                    @ +8  slot 0: called once after loading
    b      hook_player_exec             @ +12 slot 1: AcPlayer execute (vtable word 0x8f8654)
    b      hook_tan                     @ +16 slot 2: daily tan update call (0x20c198)
    b      tab_stub                     @ +20 slot 3: tab bar, a newly pressed tab (0x6d54d0)
    b      hook_choice                  @ +24 slot 4: player message choice result (vtable word 0x8f8770)
    b      hook_move                    @ +28 slot 5: player move/collision calls (0x68d144, 0x6897ec, 0x689820)
    b      c_tab_req                    @ +32 slot 6: tab bar's menu request in state 5 (0x6d701c)
    b      c_cat_destroy                @ +36 slot 7: BsMenuCatalog destroy (vtable word 0x8edd34)
    b      c_cat_order                  @ +40 slot 8: catalog "order placed" (0x21c188)
    b      cat_gate                     @ +44 slot 9: catalog "not orderable?" calls (0x21a5a4, 0x21adf0, 0x21afd8)
    b      cat_bits                     @ +48 slot 10: catalog list builder's collected bits (0x1b0098)
    b      c_grid_pages                 @ +52 slot 11: storage list page count (vtable word 0x8f472c)
    b      c_grid_get                   @ +56 slot 12: storage list item for a slot (vtable word 0x8f4740)
    b      l1_link                      @ +60 slot 13: town acre setup (0x6a64e0, 0x27cae4, 0x525f94; guarded)
    b      l1get_stub                   @ +64 slot 14: occupancy lookup entry (0x7457e8)
    b      l1set_stub                   @ +68 slot 15: occupancy write entry (0x4e9738)
    b      l1clr_stub                   @ +72 slot 16: occupancy clear entry (0x4e9894)
    b      reset_4e9dc8                 @ +76 slot 17: occupancy resets
    b      reset_4e74d8                 @ +80 slot 18
    b      reset_4e1204                 @ +84 slot 19
    b      place_gate_stub              @ +88 slot 20: pocket "place" room test (0x19a8cc)
    b      c_place_spawn                @ +92 slot 21: indoor place spawn (0x19fbd4)
    b      yaw_stub                     @ +96 slot 22: drum matrix yaw for town furniture (MTXHOOK)
    b      c_pick                       @ +100 slot 23: outdoor pickup call (0x67824c)
    b      onoff_stub_r4                @ +104 slot 24: saved on/off state lookup at spawn (0x56ed6c, actor r4)
    b      onoff_stub_r5                @ +108 slot 25: same (0x570e68, actor r5)
    b      c_bgm_update                 @ +112 slot 26: music manager per-frame update (vtable word 0x8EBCC8)
    b      c_tab5_shown                 @ +116 slot 27: is the bottom-left tab shown (0x6d5014)
    b      chest_stub                   @ +120 slot 28: events sent by "check object" mode 2 (0x165308; guarded)
    b      replace_stub                 @ +124 slot 29: flow runner "replace the current flow" (0x60028c; guarded)
    b      win_color_stub               @ +128 slot 30: message window colour (bl 0x6e59c0 at 0x602570; guarded)
    b      c_npc_branch                 @ +132 slot 31: villager talk BRANCH answer (entry of 0x6331b8; guarded)
    b      c_npc_talkflow               @ +136 slot 32: villager talk flow pick (entry of 0x634e58; guarded)
    b      c_gettext                    @ +140 slot 33: message window's LMS GetText (bl 0x1597e0 at 0x601f60; guarded)
    b      c_npc_talk                   @ +144 slot 34: "talk to this NPC" (entry of 0x578054; guarded)
    b      c_talk_req                   @ +148 slot 35: the player's talk mode request (entry of 0x52c1a0; guarded)
    b      c_flowname                   @ +152 slot 36: talk flow name "NNPC_" + suffix (entry of 0x2371cc; guarded)
    b      c_npc_req1                   @ +156 slot 37: villager talk requests (entries of 0x52c8c4, 0x52ca50,
    b      c_npc_req2                   @ +160 slot 38:   0x52cacc, 0x52cbe0; guarded)
    b      c_npc_req3                   @ +164 slot 39
    b      c_npc_req4                   @ +168 slot 40
    b      c_talk_start                 @ +172 slot 41: a villager talk starts its flow (bl 0x6001f0 at 0x23bb1c; guarded)
    b      c_check_req                  @ +176 slot 42: "check / talk to this" request (entry of 0x52c4d8; guarded)
    b      c_item_rec                   @ +180 slot 43: Item.bin record for an item (replaces FUN_005361a8)
    b      c_indoor_rec                 @ +184 slot 44: ItemIndoor.bin record (replaces FUN_00535a1c)
    b      c_item_pick                  @ +188 slot 45: random item pick from a bit list (entry of 0x2fea2c)
    b      c_item_multipick             @ +192 slot 46: pick n different items from a bit list (entry of 0x3004c4)
    b      c_bit_set                    @ +196 slot 47: per-item bit list: set (replaces FUN_0024a5f4)
    b      c_bit_clear                  @ +200 slot 48: clear (replaces FUN_0024a63c)
    b      c_bit_get                    @ +204 slot 49: test (replaces FUN_00770438 and FUN_007701b8)
    b      c_bit_got                    @ +208 slot 50: set by raw id (replaces FUN_00303094)
    b      c_item_name                  @ +212 slot 51: an item's name (bl 0x312a4c at 0x56df68)
    b      c_cat_list                   @ +216 slot 52: catalog page id list (entry of 0x1b0070)
    b      c_save_commit                @ +220 slot 53: save commit (entry of 0x1b9400)
    b      c_save_load                  @ +224 slot 54: whole save read (entry of 0x1b96a0)
    b      custom_id_at                 @ +228 slot 55: debug storage list: k-th custom piece (patch AD)
    b      c_gift_src                   @ +232 slot 56: an item from a villager (entry of 0x5baa00)
    b      c_mail_present               @ +236 slot 57: a villager's mailed present (entry of 0x166730)
    b      c_sell_price                 @ +240 slot 58: the price the game pays for an item (entry of 0x7696b4)
    b      c_npc_text                   @ +244 slot 59: villager name / catchphrase lookups (0x56d8c0, 0x3122ec)
    b      c_npc_model                  @ +248 slot 60: villager model path (0x69662c, 0x2041fc)
    b      c_room_template              @ +252 slot 61: villager room template (entry of 0x318fbc)
    b      c_movein                     @ +256 slot 62: random move-in install (Thumb bl at 0x10fe78)
    b      c_movein_planned             @ +260 slot 63: planned move-in install (Thumb bl at 0x10cb2a)
    b      c_item_sort                  @ +264 slot 64: catalog list sort (entry of 0x1af914)
    b      c_save_done                  @ +268 slot 65: save task end (bl at 0x1d3c80, 0x1d3ce0)
    b      c_map_set                    @ +272 slot 66: map item setter (entry of 0x168868, via the K cave)
    b      c_ftr_frame                  @ +276 slot 67: BsFtrMgr per frame (via the E cave)
    b      c_can_move                   @ +280 slot 68: furniture move check (entry of 0x576280)
    b      c_save_stage                 @ +284 slot 69: save staging copy (entry of 0x5ca688)
    b      c_bg_create                  @ +288 slot 70: BsMenuBg create (vtable 0x8f8904 slot 3)   (blob/vui.c)
    b      c_bg_exec                    @ +292 slot 71: BsMenuBg execute (slot 9)
    b      c_bg_draw                    @ +296 slot 72: BsMenuBg draw (slot 12)
    b      c_bg_stop                    @ +300 slot 73: BsMenuBg teardown (slot 6)
    b      c_bg_dtor                    @ +304 slot 74: BsMenuBg destructor (slot 1)
    b      c_bg_ddtor                   @ +308 slot 75: BsMenuBg deleting destructor (slot 0)
    b      c_kind_conv                  @ +312 slot 76: kind -> kind item converter (entry of 0x6b9858)
    b      c_wall_back                  @ +316 slot 77: wall twin -> clothing and the like (entry of 0x6b9798)
    b      c_balloon_list               @ +320 slot 78: balloon present contents (bl at 0x19ded8)  (blob/balloon.c)
    b      c_camper                     @ +324 slot 79: the campsite's camper pick (b at 0x5b73ec)  (blob/villagers.c)
    b      c_camper_movein              @ +328 slot 80: a camper moves in (Thumb bl at 0x10cb60)
    b      c_cam_view                   @ +332 slot 81: main camera view build (bl at 0x68f704)  (blob/fpcam.c)
    b      c_stick                      @ +336 slot 82: the player's stick read (bl at 0x68d8ac)
    b      c_gfx_alloc                  @ +340 slot 83: graphic::MemoryMgr alloc (vtable 0x90abc0 slot 2)  (blob/ftrvram.c)
    b      c_gfx_free                   @ +344 slot 84: graphic::MemoryMgr free (slot 3)
    b      c_dsn_setup                  @ +348 slot 85: design screen button setup (bl FUN_0025ab64 at 0x25a774)  (blob/design.c)
    b      c_dsn_decide                 @ +352 slot 86: design screen decision (cave from 0x257b64)
    b      c_dsn_tick                   @ +356 slot 87: design screen buttons update (bl FUN_002f71e4 at 0x25aa2c)
    b      c_able_data                  @ +360 slot 88: FUN_001df40c, the shop's design data (guarded cave)
    b      c_able_data_w                @ +364 slot 89: FUN_001df368, the same for writing (guarded cave)
    b      c_tile_tex                   @ +368 slot 90: a ground design's texture address (guarded cave from 0x5901ec)  (blob/dpages.c)
    b      c_tile_owner                 @ +372 slot 91: a ground design's owner (guarded cave from 0x590100)
    b      c_place_design               @ +376 slot 92: a design put on the ground (bl FUN_00304f30 at 0x598340)
    b      c_dsn_refresh                @ +380 slot 93: FUN_006ab0b0, a design's textures (guarded cave)
    b      c_dsn_tiles                  @ +384 slot 94: FUN_006aaf98, a design changed (guarded cave)
    b      c_dsn_build                  @ +388 slot 95: the pattern screen's layout build (bl FUN_00569184 at 0x25a5a8)  (blob/design.c)
    b      c_edit_open                  @ +392 slot 96: the pocket screen opens the editor (bl FUN_006d1e74 at 0x1a0cd4)  (blob/dpages.c)
    b      c_edit_model                 @ +396 slot 97: the editor's preview model (bl FUN_002f5110 at 0x195510)
    b      c_edit_turn                  @ +400 slot 98: part picker opens (bl FUN_002f4ab0 at 0x23f080)
    b      c_edit_back                  @ +404 slot 99: part picker closes (bl FUN_002f48c4 at 0x23f35c)
    b      c_tile_flags                 @ +408 slot 100: a ground object's flags, as the draw reads them (guarded cave)  (blob/dpages.c)
    b      c_tile_fade                  @ +412 slot 101: the draw's fade state (blne FUN_0058fcb0 at 0x590468)
    b      c_canvas_load                @ +416 slot 102: design to editor canvas (bl FUN_0070ba0c)
    b      c_canvas_get                 @ +420 slot 103: editor canvas to design (bl FUN_0070d904 in FUN_001b3340)
    b      c_pal_build                  @ +424 slot 104: the editor palette's layout build (bl FUN_00569184 at 0x60ed3c)
    b      c_icon_tex                   @ +428 slot 105: a pattern icon's texture (bl FUN_0070bd74 at five places)
    b      c_canvas_write               @ +432 slot 106: every editor canvas write (FUN_001c4bf4)
    b      c_canvas_read                @ +436 slot 107: every editor canvas read (FUN_0070d904)
    b      c_module_note                @ +440 slot 108: a module request (FUN_006a42e4, before it)
    b      c_room_modules               @ +444 slot 109: a room's modules (bl FUN_006a4530 at 0x606c94, 0x606cdc)
    b      c_pot_event                  @ +448 slot 110: Leif's potting events (event 7, parameter 0x7000 and up)
    b      c_pal_back                   @ +452 slot 111: the palette screen's Back puts a colour back (bl FUN_001b3174)
    b      c_frame_exec                 @ +456 slot 112: a frame's logic (blx at 0x54d038)  (blob/hfps.c)
    b      c_frame_sys                  @ +460 slot 113: a frame's input step (bl at 0x24eaac)  (blob/hfps.c)
    b      c_mesh_node                  @ +464 slot 114: a model is about to be drawn (blob/hfps.c)
    b      c_lyt_added                  @ +468 slot 115: a layout registers for drawing (blob/hfps.c)
    b      c_show_step                  @ +472 slot 116: a show object's step (blob/hfps.c)
    b      c_rec_before                 @ +476 slot 117: a layout is about to record (blob/hfps.c)
    b      c_rec_after                  @ +480 slot 118: ... and has (blob/hfps.c)
    b      c_design_rec                 @ +484 slot 119: a design item's record (FUN_00769d2c entry, blob/dpages.c)
    b      c_local_design               @ +488 slot 120: the local player's design as an item (blob/dpages.c)
    b      c_worn_rec                   @ +492 slot 121: a worn piece's design record (blob/dpages.c)
    b      c_dsn_grid                   @ +496 slot 122: the pattern grid's update (bl at 0x25a9a0, blob/design.c)
    b      c_room_go                    @ +500 slot 123: a room change with a place to arrive at (FUN_005b5b78 entry, guarded, blob/cave.c)
    b      cave_sw_stub                 @ +504 slot 124: the room panel: no light switch / storage in the cave (bl at 0x327430, blob/cave.c)
    b      stone_commit_stub            @ +508 slot 125: a furniture piece's map write: not for the stepping stones (bl at 0x575840, blob/stones.c)
    b      c_rod_a                      @ +512 slot 126: A with a fishing rod (bl FUN_0066fb94 at 0x67c018, blob/fish.c)
    b      c_cast_target                @ +516 slot 127: the cast's landing spot (bl FUN_00763b7c at 0x66fc5c, blob/fish.c)
    b      flow_event_stub              @ +520 slot 128: flow EVENT dispatcher (entry of 0x5d908c, guarded, blob/aichat.c)
    b      c_tile_set                   @ +524 slot 129: furniture's footprint write (bl FUN_002fc994 at 0x4e5a90, blob/under.c)
    b      drop_empty_stub              @ +528 slot 130: the drop check's "tile empty" (bl FUN_002fcaf4 at 0x164f70, blob/under.c)
    b      c_ftr_empty                  @ +532 slot 131: the furniture checks' "tile empty" (bl FUN_002fcaf4, six sites, blob/under.c)
    b      c_tile_build                 @ +536 slot 132: a tile's ground objects (bl FUN_0059dab8 at 0x59a548, 0x59a604, blob/under.c)
    b      event_empty_stub             @ +540 slot 133: a ground event's "tile empty" (tail of FUN_005a0410 at 0x5a0544, blob/under.c)

@ bl from 0x164f70 in the drop check FUN_00164ea8 (r0 = the tile's item, r8 = the check's mode; r1 is free there).
drop_empty_stub:
    mov    r1, r8
    b      c_drop_empty
@ b from 0x5a054c, the end of the ground-event validator FUN_005a0410 for the kinds that need an empty tile
@ (r0 = the tile's item, r1 = the event's kind byte, loaded at 0x5a0548 in place of the pop done here).
event_empty_stub:
    pop    {r4, r5, r6, lr}
    lsr    r1, r1, #2
    b      c_event_empty

@ The IFlowRecept event dispatcher's entry (0x5d908c; r0 recept, r1 flow, r2 node, r3 free): our event ids
@ 0xF0..0xF3 (the villager chat, blob/aichat.c) go to c_flow_event, which returns 0/1/2 to the dispatcher's caller;
@ any other runs the replaced instruction and the stock dispatcher.
flow_event_stub:
    ldr    r3, [r2, #4]
    ldrh   r3, [r3, #0xa]
    sub    r3, r3, #0xf0
    cmp    r3, #3
    bls    c_flow_event
    push   {r4, r5, r6, r7, r8, sb, sl, lr}
    ldr    pc, =0x5d9090
    .ltorg

@ At 0x6d54d0 the tab bar has just decided which tab was pressed: r4 = BsMenuTab, r8 = index.
@ r0-r3, ip and lr are free. A nonzero result from c_tab_pressed takes the tab bar's own "not now" path.
tab_stub:
    mov    r0, r4
    mov    r1, r8
    bl     c_tab_pressed
    cmp    r0, #0
    ldrne  pc, =0x6d55f8
    ldr    r0, =0x94fd88                @ the replaced instruction
    ldr    pc, =0x6d54d4
    .ltorg

@ Catalog "is this item unavailable?" (list->vt[0x28], called as blx r1): never while the debug catalog is open.
cat_gate:
    ldr    ip, =vins_cat_open
    ldrb   ip, [ip]
    cmp    ip, #0
    movne  r0, #0
    bxne   lr
    bx     r1

@ The catalog's list builder takes the save's "collected" bits from r7 + 0xc20; while the debug catalog is
@ open, hand it our own bit array instead (all items, or search results). r7 only; flags are recomputed after.
cat_bits:
    add    r7, r7, #0xc20
    ldr    ip, =cat_bits_ptr
    ldr    ip, [ip]
    cmp    ip, #0
    movne  r7, ip
    bx     lr
    .ltorg

@ Occupancy grid, layer 1 in a village room: our 64x80 grid (layer1.c); everything else: stock.
l1get_stub:                             @ (grid, x, y, layer=r3)
    cmp    r3, #1
    bne    1f
    push   {r0-r3, ip, lr}
    bl     village
    cmp    r0, #0
    pop    {r0-r3, ip, lr}
    bne    c_l1_get
1:  push   {r4, r5, r6, r7, lr}
    ldr    pc, =0x7457ec
l1set_stub:                             @ (grid, actor, x, y, [sp] = layer)
    ldr    ip, [sp]
    cmp    ip, #1
    bne    1f
    push   {r0-r3, ip, lr}
    bl     village
    cmp    r0, #0
    pop    {r0-r3, ip, lr}
    bne    c_l1_set
1:  push   {r4, r5, r6, r7, r8, r9, lr}
    ldr    pc, =0x4e973c
l1clr_stub:
    ldr    ip, [sp]
    cmp    ip, #1
    bne    1f
    push   {r0-r3, ip, lr}
    bl     village
    cmp    r0, #0
    pop    {r0-r3, ip, lr}
    bne    c_l1_clr
1:  push   {r4, r5, r6, r7, r8, r9, r10, lr}
    ldr    pc, =0x4e9898
reset_4e9dc8:
    push   {r0-r3, ip, lr}
    bl     l1_reset
    pop    {r0-r3, ip, lr}
    push   {r4, r5, r6, r7, r8, lr}
    ldr    pc, =0x4e9dcc
reset_4e74d8:
    push   {r0-r3, ip, lr}
    bl     l1_reset
    pop    {r0-r3, ip, lr}
    push   {r4, r5, r6, r7, r8, r9, r10, r11, lr}
    ldr    pc, =0x4e74dc
reset_4e1204:
    push   {r0-r3, ip, lr}
    bl     l1_reset
    pop    {r0-r3, ip, lr}
    ldr    r0, =0x9529d4
    ldr    pc, =0x4e1208

@ 0x19a8cc: bl room_flag(8, room) -> also true for "place on a table top" in the town. r5 = Item*.
place_gate_stub:
    mov    r2, r5
    b      c_place_gate

@ In MTXHOOK (patch H) instead of ldrsh r2,[r0,#0x2e]: r0 = actor, r3 = out matrix (keep r0, r1, r3).
yaw_stub:
    push   {r0, r1, r3, lr}
    bl     c_yaw
    mov    r2, r0
    pop    {r0, r1, r3, pc}
    .ltorg

@ The spawn code asks the room's on/off bitmap for a piece's initial state (FUN_00582b1c(x, y, layer, room));
@ pass the actor along so the town (which has no bitmap) can use the item's default instead.
onoff_stub_r4:
    ldr    ip, =onoff_actor
    str    r4, [ip]
    b      c_onoff
onoff_stub_r5:
    ldr    ip, =onoff_actor
    str    r5, [ip]
    b      c_onoff
    .ltorg

@ 0x165308 (blx r3): the object's event handler (r0 = actor, r2 = event). Run it, then let c_chest_event
@ answer storage furniture in the town.
chest_stub:
    push   {r0, r1, r2, r3, r4, lr}
    blx    r3
    ldr    r0, [sp]
    ldr    r1, [sp, #8]
    bl     c_chest_event
    pop    {r0, r1, r2, r3, r4, pc}

@ 0x60028c: the flow runner's "replace the current flow" (r0 = runner, r1 = flow, r2 = arg). Dropped while
@ flow_block is set, so a talk cut short by the Interact button does not start a follow-up flow (the
@ villager's goodbye). Otherwise its first instruction, then back into it.
replace_stub:
    ldr    ip, =flow_block
    ldr    ip, [ip]
    cmp    ip, #0
    bxne   lr
    ldr    r3, [r0, #0x18]
    ldr    pc, =0x600290
    .ltorg

@ 0x602570 (bl 0x6e59c0, r0 = window, r1 = colour frame 0..6): the message window sets its colour animation
@ when a message starts. blob/aichat.c c_win_color picks the frame (main.c win_color while our windows are up,
@ frame 7 = the AI chat's colours) and calls 0x6e59c0 itself.
win_color_stub:
    b      c_win_color

@ The stock villager-talk functions hooked at their entry (blob/kiss.c c_npc_branch, c_npc_talkflow): run their
@ first instruction here, then the rest of the function.
    .global orig_npc_branch, orig_npc_talkflow
orig_npc_branch:
    push   {r0, r1, r2, r4, r5, r6, r7, r8, sb, sl, fp, lr}
    ldr    pc, =0x6331bc
orig_npc_talkflow:
    push   {r4, r5, r6, r7, r8, sb, sl, fp, lr}
    ldr    pc, =0x634e5c
    .global orig_npc_talk
orig_npc_talk:
    push   {r4, r5, r6, lr}
    ldr    pc, =0x578058
    .global orig_talk_req
orig_talk_req:
    push   {r4, r5, r6, r7, r8, sb, sl, lr}
    ldr    pc, =0x52c1a4
    .global orig_flowname, orig_npc_req1, orig_npc_req2, orig_npc_req3, orig_npc_req4
orig_flowname:
    push   {r4, lr}
    ldr    pc, =0x2371d0
orig_npc_req1:
    push   {r4, r5, r6, r7, r8, sb, sl, lr}
    ldr    pc, =0x52c8c8
orig_npc_req2:
    push   {r4, r5, r6, r7, r8, sb, sl, lr}
    ldr    pc, =0x52ca54
orig_npc_req3:
    push   {r4, r5, r6, r7, r8, sb, sl, lr}
    ldr    pc, =0x52cad0
orig_npc_req4:
    push   {r4, r5, r6, r7, r8, sb, sl, lr}
    ldr    pc, =0x52cbe4
    .global orig_check_req
orig_check_req:
    push   {r4, r5, r6, r7, r8, sb, sl, lr}
    ldr    pc, =0x52c4dc
    .ltorg
    .global orig_pick
orig_pick:
    push   {r3, r4, r5, lr}
    ldr    pc, =0x2fea30
    .ltorg
    .global orig_multipick
orig_multipick:
    push   {r3, r4, r5, r6, r7, r8, sb, lr}
    ldr    pc, =0x3004c8
    .ltorg
    .global orig_cat_list
orig_cat_list:
    push   {r4, r5, r6, r7, r8, sb, sl, lr}
    ldr    pc, =0x1b0074
    .ltorg
    .global orig_save_commit
orig_save_commit:
    push   {r3, r4, r5, lr}
    ldr    pc, =0x1b9404
    .ltorg
    .global orig_save_load
orig_save_load:
    push   {r4, lr}
    ldr    pc, =0x1b96a4
    .ltorg
    .global orig_gift_src
orig_gift_src:
    push   {r4, r5, r6, r7, r8, sb, sl, lr}
    ldr    pc, =0x5baa04
    .ltorg
    .global orig_mail_present
orig_mail_present:
    push   {r4, r5, r6, r7, r8, lr}
    ldr    pc, =0x166734
    .ltorg
    .global orig_sell_price
orig_sell_price:
    push   {r4, r5, r6, lr}
    ldr    pc, =0x7696b8
    .ltorg
    .global orig_can_move
orig_can_move:
    push   {r0, r1, r2, r3, r4, r5, r6, r7, r8, sb, sl, fp, lr}
    ldr    pc, =0x576284
    .ltorg
@ bl from 0x327430 (BsMenuRoomLightSwitch "In" enter, where both ways of setting r5 = "light switch + storage slot
@ shown" meet; replaces ldr r0, [r4, #0x478]). r4 = the panel. No flags are read before the next cmp. Only in house
@ rooms, so never before the blob is loaded.
cave_sw_stub:
    push   {r1, r2, r3, lr}
    mov    r0, r4
    bl     c_cave_switch
    cmp    r0, #0
    movne  r5, #0
    pop    {r1, r2, r3, lr}
    ldr    r0, [r4, #0x478]
    bx     lr
@ bl from 0x575840 in FUN_00575824 (a furniture piece's footprint into the map and the occupancy grid; replaces
@ ldrb r0, [r6, #0x5ec] = its mode, then cmp r0, #2; beq out = the catalog preview's way out). The stepping stones
@ (items 0x372a + 1496 / 1497, tools/build_stones.py) stand in the river: their item must not go into the map.
@ r1-r3 are free here (FUN_005757d4 next takes only r0; the arguments are read again from the stack). Furniture is
@ only made once Item.bin is in, so never before the blob is loaded.
stone_commit_stub:
    ldrb   r0, [r6, #0x5ec]
    add    r1, r6, #0x500
    ldrh   r1, [r1, #0xe4]                @ the item, +0x5e4
    bic    r1, r1, #0x8000
    ldr    r2, =0x3d02
    sub    r1, r1, r2
    cmp    r1, #1
    movls  r0, #2
    bx     lr
    .ltorg
    .global orig_room_go
orig_room_go:
    push   {r4, r5, lr}
    ldr    pc, =0x5b5b7c
    .ltorg
    .global orig_save_stage
orig_save_stage:
    push   {r4, r5, r6, lr}
    ldr    pc, =0x5ca68c
    .ltorg
    .global orig_kind_conv
orig_kind_conv:
    push   {r4, r5, r6, lr}
    ldr    pc, =0x6b985c
    .ltorg
    .global orig_wall_back
orig_wall_back:
    push   {r4, lr}
    ldr    pc, =0x6b979c
    .ltorg
