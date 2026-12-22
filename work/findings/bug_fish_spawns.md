# Bugs, fish and sea creatures: how many, where, and when they go

Read from the main executable (managers) and the outdoor module (the bugs' own place functions), 2026-12-19.

## The managers

| | bugs | fish | sea creatures |
|---|---|---|---|
| object | BsInsectFieldMgr, pointer at 0x94f524 | BsFishFieldMgr, pointer at 0x94f268 | inside the fish manager |
| set up / a frame / end | 0x2ac89c / 0x2acb78 / 0x2accc4 | 0x254e9c / 0x253a04 (from 0x2554a0) / 0x2554fc | - / 0x252ea4 / - |
| most at once | 12 (+ 2 permanent slots: kinds 0xC, 0x1D) | 8 (counts +0x360 and +0x364 together) | 7 (15 on one tour island), count at +0x118a |
| slots | +0x1220, 0x18 bytes each: {object, next, ...}; used list +0x1c, free list +0x20 | +0x24, same shape, same lists | +0x374, 0xf0 bytes each; state +0x86 of an entry (0 free, 1 fading in, 2 about, 3 fading out) |
| wait between two | timer +0x11fc, reset from +0x11f8 | timer +0x120, from +0x11c | timer +0x1184 |
| one is made by | 0x2ab3bc -> 0x2ab460 -> 0x2ac358 | 0x25269c -> 0x253f50 | 0x252ea4 -> 0x254648 |

The slots, their model memory and the 6-byte network records are all inside the managers: raising a limit means
rebuilding the objects. The limits are for the whole map, whatever its size.

## Where one is put

Each picker tries up to 10 times: a random acre of the whole map (none that has one of the same sort already), then the
acre's 256 tiles from a random one on until the kind's own test says yes.

- Bugs 0x1f3e24: playable acres. All 24 place functions of the outdoor module call it, so do all kinds of bug. Not in
  view of a player once the town runs.
- Fish 0x1f38d8: the map without its north row (and without the sea column on one side); the acre must have the kind's
  water (river, pool, mouth, sea).
- Sea creatures 0x1f4380: the whole map, acres with sea, not in view.
- Underground cricket (kind 0x1D) 0x1f46d4: every playable acre in turn from a random one; state at 0x94f520
  (1 to be placed, 2 placed, 3 there), tile at +8, +0xc.

Kind 0x42 comes from one thing lying on the ground (state +2 of 0x94f520, place +0x10), up to four at a time.

## When they go

- Fish (class update 0x1ec74c): further than 48 tiles from every player for a while -> leaves. (An earlier note called
  this class an insect: it is the fish.)
- Any of them can be removed with 0x5210a8(object); its destructor gives the slot back (bugs 0x2ab19c, fish 0x27d674,
  which also starts the wait again).
- Sea creatures: entry +0x4c is the time left (-1 until the player has been near); 0x251ca4(manager, n, 0) ends one, with no
  splash when that time is 0.

## Larger towns (native/port_bigtown.cpp "bugs, fish and sea creatures")

Twelve bugs in 72 acres instead of 20 are 3.6 times as thin. The amounts stay; the places change: the picked acre is
taken from as many acres as a regular town has, round the player (hooks 0x1f3a70, 0x1f3f50, 0x1f443c, 0x1f4714), and one more
than an acre outside of those is removed at once, its slot filled again without the wait (hooks on 0x2acb78, 0x252ea4).
Kind 0x42 is left alone: it would be put back at once, and the ordinary bugs would never get a turn.

Check without playing: ACNL_BIGTOWN_SPAWNTEST="x,y,x2,y2" (map acres) stands in for the player of a boot test, moves them
after 300 frames, and logs the acres of the bugs and fish every 60 frames. Sea creatures only appear while the player swims, so
that part has not been seen running.
