# chat_surroundings: where to read "what is going on right now" (2026-12-19)

USA Welcome amiibo. Static research only (decompiles, raw disassembly, a linear scan of the ARM code for
save-relative reads, and offsets checked for plausibility on three backup saves). Nothing was run.
**V** = read in code, **S** = only seen to hold sensible values in the backup saves, **I** = inferred / taken from
the Vapecord structs without a code read.

## 0. Summary

- Save buffer `S = *(u32*)0x95BF74` (getter `FUN_002fb328()`; Ghidra wrongly marks it "does not return", which
  cuts many decompiles short). `FUN_002fae84()` returns `S + 0x80`; the Thumb code uses offsets from that, so
  subtract 0x80 from any offset below when matching Thumb literals. All offsets here are from `S`
  (= garden_plus.dat offsets).
- The player's equipment is 8 items at player block +0x0A; the layout from the save editors is right except that
  +0x12 is the visible upper garment (top, dress OR wetsuit) and +0x16 is the top kept under a wetsuit.
- Weather now: `FUN_0062f03c()` -> 0..6.
- A resident's home items: slot +0x249A, 21 x u32 (clothes, song, wallpaper, carpet, umbrella, 16 furniture).
- Shops: one state byte each in the town block, all read directly by the game (table in 5).
- Buildings, public works and most "something is in town today" facts come from the building list ids.
- Not found: a sick flag, the event-type id table, what the two bits 9-10 of the villager flags mean exactly.

Common accessors (ARM unless marked):

| what | how |
|---|---|
| current time | struct at `0xAD56B0` (`FUN_002fb378()` returns the pointer): u16 year +0, u8 month +4, u8 day +5, u8 hour +7, u8 minute +8 (V) |
| current player block | `P = *(u32*)(0xAAEF18+0x234)` = `FUN_002fb94c()`; player i: `S + 0xA0 + i*0xA480` (V) |
| local player actor | `FUN_005c33cc(4, 0)`; its player index is the byte at actor+0x1AC (V) |
| resident slot i | `S + 0x292A4 + i*0x2518`; from an NPC actor: `*(u32*)(actor + 0x1028)` (V) |
| villager static record | `*(u32*)(0xA83AEC+4) + id*0x22` (ConstPack, 399 records) (V) |
| room now | `FUN_002f74c8()` (u8); `FUN_002f74e0(mask, room)` tests the room's flag word (V) |
| item helpers | item = {u16 id, u16 flags}; empty when `(id & 0x7fff) == 0x7ffe` (`FUN_002fcaf4(Item*)`); kind = `FUN_002fcb34(Item*)` (Item.bin +0x0a, 0x9b = no record); the static empty item is at `0x95BFDC` (V) |

## 1. Player: clothes and tool

Equipment block `E = P + 0x0A`: 8 items + 1 byte. `FUN_0068a80c(actor)` copies it from the save to the actor
(`FUN_0010ac50(actor+0x920, P+0x0A)`), then to the model (`FUN_001d32c8(model = actor+0x1B4, actor+0x920)` ->
model +0x200..+0x220). (V)

| P offset | slot | checked by (equip class = Item.bin +0x0d >> 4, `FUN_0076ab28`) | nothing |
|---|---|---|---|
| +0x0A | hat / helmet / wig | class 1 (`FUN_0071a7ec`; id 0x2000 is also accepted there) (V) | 0x7ffe |
| +0x0E | accessory | class 2 (`FUN_0071a820`) (V) | 0x7ffe |
| +0x12 | upper garment: top (kind 6), dress (kind 7) or wetsuit (kind 8) | class 3 (`FUN_0071a868`) (V) | never empty in the saves; defaults are ids 0x2493/0x2494 |
| +0x16 | the top kept while a wetsuit is on | class 3 (`FUN_0071a578`) (V for the slot, I for the role; 0x7ffe in every backup save) | 0x7ffe |
| +0x1A | bottoms | class 4 (`FUN_0071a6b8`) (V) | 0x7ffe (with a dress); the game then shows default 0x26f6/0x26f7 by gender |
| +0x1E | socks | class 5 (`FUN_0071a694`) (V) | 0x7ffe |
| +0x22 | shoes | class 6 (`FUN_0071a88c`) (V) | 0x7ffe |
| +0x26 | tool in the hands | class 7 (`FUN_0071a844`, `FUN_0030bb10`) (V) | 0x7ffe |
| +0x2A | u8 (bit 0 picks the default-bottoms gender entry) | (V) | |

- Wetsuit on = the item at +0x12 has kind 8 (ids 0x26ED-0x26F5). The getters for bottoms and socks
  (`FUN_0071a3a8`, `FUN_0071a8b0`) return "nothing" in that case, so do not describe bottoms/socks then. (V)
- Kind table (0x877770, 12 bytes per kind: first id, last id, count, name): 6 Tops 0x2495-0x2681, 7 OnePiece
  0x2682-0x26EC, 8 TopsWetSuit, 9 Bottoms 0x26F8-0x2776, 10 Socks 0x2777-0x279E, 11 Shoes 0x279F-0x27E5, 12 Cap
  0x280B-0x28F4, 13 Acce 0x28F5-0x292E, 14 Axe 0x334C.., 15 Net, 16 FishingRod, 17 Scoop, 18 Pachinko (slingshot),
  19 Watering, 20 hammer, 21 Megaphone, 22 Timer, 25 Umbrella 0x27E6-0x280A, 28 Balloon, 29 Windmill ... (V)
- Design clothes sit in the slot as id 0x33A7.. with the design number in the flags.
- Fresher copy: the save is written first and the actor refreshed from it (equip from the pockets
  `FUN_005c2484` writes P+0x26 and calls `FUN_0068a80c`), so the save is current for clothes and tool. The only
  truly live value is the tool object: `Item* FUN_0070e594(actor + 0x1B4)` returns the item of the tool object
  in the hands (pointer to the empty item when none). Use it only if "put away for a moment" matters (swimming,
  sitting); otherwise P+0x26. (V)
- Tool category: `FUN_003117bc(Item*)` = Item.bin +0x0f (3 = fishing rod; others not mapped).

Birthday: P+0x55D4 month, P+0x55D5 day; valid only when bit 3 of P+0x5705 is set. Registered (town move-in)
date: u16 year P+0x55D6, month +0x55D8, day +0x55D9. `FUN_0030fc18(P, date*)` = "is this the player's birthday"
(handles 29 February). (V; the registered date S)

## 2. Weather

`char FUN_0062f03c(void)`: the weather at the current hour.

| value | meaning |
|---|---|
| 0 | clear (also returned in rooms 0x5D, 0x99, 0x9B) |
| 1 | light clouds (I) |
| 2 | cloudy |
| 3 | rain |
| 4 | heavy rain / storm |
| 5 | snow |
| 6 | heavy snow |

- How (V): today's weather pattern `p` (0..0x33; `FUN_0062fed4(date*)`, or `FUN_0062ff8c()` in rooms with flag
  0x20000 = the island) indexes a pointer table at `0x95DF9C`; each row is 24 bytes, one per hour starting at
  6:00 (index = hour - 6, wrapped). Rows hold 0..4; 3 and 4 become 5 and 6 when the season table says snow
  (`FUN_001e5e88(8) == 1`). 0..4 = the Vapecord weather names (sunny, -, cloudy, rainy, stormy), 5 = snowy.
- Debug override: byte at `0x95DF98`, 7 = none; any other value is returned as the weather. (V)
- `FUN_0062f04c(date*)`: the same for another time (date struct as at 0xAD56B0).
- Aurora: `int FUN_0062fa38(void)` returns 1 on a night that has one (deep-winter season, no event, pattern 1..4
  or 0x33). It says "tonight", not "visible now". (V for the code, I for the name: it holds the address
  Vapecord patches for "aurora always".)
- Rainbow / shooting stars: `FUN_0062fc6c()` returns 0xD/0xE/0xF for patterns 0x13..0x17 and -1 otherwise; which
  is which was not worked out.

## 3. A resident's home

Slot `V = S + 0x292A4 + i*0x2518`, empty when the u16 at V+0x2C is 0xFFFF.

| V offset | what |
|---|---|
| +0x249A | clothes (V: see villager_wear.md) |
| +0x249E | song (V: the daily update `FUN_005b8214` swaps it for a music item the villager was given) |
| +0x24A2 | wallpaper (V: read by the room builders `FUN_0052953c`, `FUN_005b8840`) |
| +0x24A6 | carpet (V: `FUN_00529334`, `FUN_006c6714`) |
| +0x24AA | umbrella (V: `FUN_002fc928`) |
| +0x24AE | furniture, 16 x u32, empty = 0x7ffe (V) |
| +0x24F0 | u8 room template number |
| +0x24F2 | catchphrase, UTF-16, 11 units |

- Wallpaper and carpet are told apart safely by item kind (3 Wall, 4 Carpet); their order here follows the
  Package.bin order (I for which of the two offsets is which).
- Accessor `FUN_00310828(Item* out, slot, idx)` (Thumb) does not walk the array in memory order: idx 0..9 ->
  +0x24AE.., idx 10 -> +0x24E6, idx 11 -> +0x24EA, idx 12..15 -> +0x24D6..+0x24E2. For a description just read
  the 16 words. Furniture ids are 0x29DF-0x30CB (kind 5) plus wall items, music, etc.
- Other item groups in the slot (not the room): +0x8C6 4 items, +0x8D6 4 items (`FUN_0011a1a0` counts the
  non-empty ones), +0x8E6 1 item. Meaning not worked out (gifts / things it carries, I).

## 4. A resident's state

Flags word u32 at V+0x2510:

| bits | meaning |
|---|---|
| 0 | in boxes (`FUN_0011a1c8`) (V) |
| 1 | arrived and still unpacking: set by the installer `FUN_0030bc90`; the day update `FUN_0010df64` shows the boxes (sets bit 0) on the first day and clears both bits after that (V) |
| 0 set, 1 clear | in boxes because it is moving OUT (`FUN_00119fcc`) (V) |
| 2 | cleared for all ten at a day change (`FUN_0010e9a8`); meaning unknown |
| 3-6 | one bit per player (`FUN_0010d644` sets, `FUN_0011a7de` tests); meaning unknown |
| 9-10 | 0 / 1 / 2, set from two talk-flow handlers (`FUN_0033f2c4` = 1, `FUN_004db24c` = 2), cleared by the day update; a move-out that was settled in a talk (I) |
| 11-13 | a day counter 0..7 (`FUN_005b769c`) |

- Moving out soon = bit 0 set and bit 1 clear. Just moved in = bit 1 set, or compare the move-in date
  (u16 year V+0x250A, month +0x250C, day +0x250D) with today. V+0x2508 is how it arrived (0 first residents,
  1 normal move-in, 5 planned ...), not how recently. (V / S)
- Thinking of moving: four signed bytes at `S + 0x42A04` (= slots + 0x19760): [0] days since the last move
  (counts up, `FUN_0010f138`), [1] a countdown, [2] the index of one resident or -1, [3] the index of the resident
  that leaves at the next day change or -1 (`FUN_0011188c`). The talk code compares [2] with the villager being
  talked to (reads at 0x63F03C and 0x640D18), so [2] is very likely "the one who wants to move" (I). (V for [0],
  [1], [3].)
- Birthday: static, in the ConstPack record: day = s8 at +3, month = (u8 at +0x1D) >> 4. "Is it today":
  `int FUN_00309a44(slot, date* or 0)` (Thumb; 0 = today). The player-birthday twin is `FUN_0030fc18`. (V)
- Where it is today: V+0x250E (at home today) and V+0x250F (see residents.md); the daily assignment
  (`FUN_0010ccbc`) writes 0x17 for a birthday at home (I, the branch follows the birthday test) and 0x18 as the
  start value.
- Sick: not found. Nothing in the slot was identified as "has a cold". There is a ten-entry runtime table of
  per-resident day records (`FUN_002fe450(i)`, 0x50 bytes each, flag word at +0x44, bit array at +0) that the
  daily code consults before placing a resident; the sick state may be one of those flags.

## 5. Town state

Shop state bytes (each one read directly with these compares, V):

| what | S offset | values |
|---|---|---|
| Nooklings' store | 0x62264 | 0 Nookling Junction, 1 T&T Mart, 2 Super T&T, 3 T.I.Y., 4 T&T Emporium (the game tests != 0, == 2, == 3, >= 4, < 5; names I) |
| garden shop (Leif) | 0x666F4 | 0 none, 1 being built, >= 2 open (3 and 4 follow the Nooklings' upgrades, I) |
| Kicks | 0x6682C | 2 = open (1 being built, I) |
| Club LOL | 0x6AD82 | >= 2 = open |
| Dream Suite | 0x6ADA2 | != 0 exists, 1 = open |
| fortune shop (Katrina's own) | 0x6ADA4 | != 0 exists, 1 = open |
| Shampoodle | 0x6ADB4 | >= 2 = open |
| museum second floor / shop | 0x6ACBC | != 0 (I: Vapecord's name; only passed to an init function in the code I saw) |

The code at 0x58894C-0x5889E8 counts "fortune == 1, Dream Suite == 1, Club LOL == 2, Shampoodle == 2, Kicks == 2" in
one go, which is where the "open" values come from.

Ordinance: byte at `S + 0x621CF`, bit 1 Early Bird (`int FUN_00758de4(void)`), bit 2 Night Owl
(`int FUN_00758e08(void)`), bit 3 Bell Boom, bit 4 Beautiful Town (V for bits 1-2 and for bit 4 being tested; names
of 3-4 from Vapecord). None set = no ordinance.

Buildings: `S + 0x4BE88`, 58 x {u16 id, u8 x, u8 y}; 0xFC = empty. Entries 0-55 are the town's, 56-57 the event
slots. `S + 0x4BE84` = number of used entries among the 56, `S + 0x4BE85` = used event entries (S; they are not
public-works counts). Ids (Vapecord's list; the ones marked * were seen in the backup saves):

| id | what |
|---|---|
| 0x00-0x03 * | player houses; 0x04-0x07 mailboxes |
| 0x08-0x11 * | resident houses (slot = id - 8) |
| 0x4C / 0x4D * | police station (modern / classic) |
| 0x4E, 0x4F | café, Reset Center |
| 0x50-0x53 * | town hall (classic, zen, fairy-tale, modern) |
| 0x54-0x57 * | train station (same four styles) |
| 0x58 *, 0x59 *, 0x5A *, 0x5B * | Re-Tail, plaza, crossing, bulletin board |
| 0x5C *, 0x5D * | island box and Kapp'n's boat at the dock (the island is open) |
| 0x5E | Katrina's tent |
| 0x5F | a camper's tent (someone is at the campsite) |
| 0x60 | Redd's tent |
| 0x61 * | Chip's tent (fishing tourney) |
| 0x62 | Nat's tent (bug-off) |
| 0x63 | Franklin's table (harvest festival) |
| 0x64 | Pavé's stage (Festivale) |
| 0x65 | countdown board |
| 0x66 | Redd's stand (fireworks) |
| 0x6B-0x7E | the small-holiday photo standees |
| 0x90-0xA7 * | bridges: cobblestone 0x90-0x93, suspension 0x94-0x97, brick 0x98-0x9B, modern 0x9C-0x9F, zen 0xA0-0xA3, fairy-tale 0xA4-0xA7 |
| 0xA8-0xAF * | benches: yellow, blue, wood, metal, log, modern, fairy-tale, zen |
| 0xB0-0xB9 * | flower bed, drinking fountain, instrument shelter, sandbox, garbage can, pile of pipes, water well, fountain, tire toy, jungle gym |
| 0xBA-0xBD * | clocks: park, modern, fairy-tale, zen |
| 0xBE-0xC3 * | lights: street lamp, round, streetlight, modern, fairy-tale, zen |
| 0xC4, 0xC5 | balloon arch, flower arch |
| 0xC6 * | campsite |
| 0xC7-0xCC | picnic blanket, hammock, fire pit, camping cot, outdoor chair, torch |
| 0xCD *-0xD7 | zen garden, hot spring, geyser, statue fountain, stone tablet, water pump, wisteria trellis, bell, zen bell, scarecrow, rack of rice |
| 0xD8 *-0xE0 | fence, bus stop, fire hydrant, traffic signal, design sign, face-cutout standee, caution / do-not-enter / yield sign |
| 0xE1-0xE7 | cube / archway / chair sculpture, illuminated heart / arch / clock / tree |
| 0xE8-0xF5 | stadium light, video screen, drilling rig, parabolic antenna, solar panels, wind turbine, windmill 0xEE, lighthouse 0xEF, tower, Stonehenge, totem pole, moai, pyramid, sphinx |
| 0xF6-0xF9 | round / square / tulip topiary, flower clock |

- Public works built = entries with id 0x90..0xF9, plus 0x4C-0x4F (police station, café, Reset Center). (I)
- Campsite = an entry 0xC6; police station = 0x4C or 0x4D; island = 0x5D. (V that the camper code tests 0xC6 /
  0x5F, see custom_villagers.md; the rest I + S)
- The project being collected for: struct at `S + 0x6E2A4` (byte +2 != 0 = one is open, building id at +0xC);
  `FUN_003094f0(id)` tests it. (V)
- Unlocked (buildable) public works: bit field at `S + 0x50330` (Vapecord `Unlocked_PWPs`). (I)
- Town tree size: u8 `S + 0x4BE86`, 1..7 (I + S). Days played: u16 `S + 0x6223E` (I + S).
- Museum donations: count the non-zero bytes of `S + 0x6B300`, 0x112 entries (museum.md).
- Town name / id: `S + 0x621B8` (u16 id, then the name), also P+0x55BE.
- Residents' camper record: see custom_villagers.md (S + 0x4091A, id at +0x2C).

## 6. Today's event

- Cheapest: the two event entries of the building list (index 56 and 57, `S + 0x4BF68` and `S + 0x4BF6C`) and
  any 0x5E-0x66 / 0x6B-0x7E id in the whole list, with the table above: fishing tourney, bug-off, fireworks,
  Festivale, harvest festival, countdown, Redd, Katrina, a camper. (S: one backup save from a tourney day has
  0x61 there; names from Vapecord.)
- The game's own schedule: a manager at `0x9524D4` holds a linked list of today's events (head at +8, next at
  +4, flags at +0x1A, type byte at +0x1B; classes event::EventDate, EventMonthlyWeekday, EventNpcBirthday,
  EventPlayerBirthday ...). `int FUN_002fdf10(u32 type)` = "an event of this type is on today";
  `char FUN_00308e80(void)` = today's main event type, 0x26 when none; `FUN_00309bd4(type, date*)` asks the
  event object itself. All events are built in the static initialiser `FUN_0078835c`. (V)
- The type numbers were NOT mapped to names (the name strings passed to the constructors are empty in this
  build, and the arguments are built on the stack). Seen in use: type 0x0D and type 4 in the residents' daily
  code, 0x26 = none.
- Visitors who walk around (Gulliver, Saharah, Pascal ...) have no building; not found.

## 7. Open questions

1. A resident's sick state (see 4).
2. Event type numbers -> names (see 6): decode the constructor arguments in `FUN_0078835c`, or log
   `FUN_00308e80()` on known dates.
3. Bits 2, 3-6, 9-10 and 11-13 of the resident flags word; byte [2] of the mover record.
4. Weather value 1 and the return values of `FUN_0062fc6c` (rainbow / shooting stars).
5. Museum second floor byte and the Leif levels 3-4: confirm on a save that has them.
6. Which special visitor is in town when there is no tent.

## What the mod does with it (2026-12-19)

At the start of a chat (and for the bulletin board's writer) the game side turns these reads into lines of text:
weather, what the player wears and holds, the tops in the pockets, the villager's shirt, home and state (boxes, just
moved in, thinking of moving, birthday), the same news about the neighbours, Main Street's shops, the ordinance,
public works, the day's event tents, the island and the museum count. A start-up switch (`ACNL_CHAT_SCENE_TEST=1`)
writes that text to the log for the first resident: on the title screen it gave a snow day, a home's furniture,
wallpaper, floor and song, the shop states and the public works, all plausible. The player part needs a loaded
player, so it was not seen there.
