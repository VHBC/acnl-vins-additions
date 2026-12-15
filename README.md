# Vins Additions (Animal Crossing: New Leaf mod): tools, sources and notes

Vins Additions is a mod for Animal Crossing: New Leaf - Welcome amiibo (USA), made for
[ACNLRecomp](https://github.com/VHBC/ACNLRecomp), the static recompilation of the game for Windows. This repository
holds the tools that build the mod's data, the original sources of its game code, its own art, and the research
notes written while working out how the game does things.

**No game files are here**: no code, no data, no textures, no decompiled code. Everything the tools make from the
game comes from your own copy of it and stays on your computer.

## Just want to play?

Download the newest release of [ACNLRecomp](https://github.com/VHBC/ACNLRecomp/releases). It comes with Vins
Additions, already built.

## What the mod adds

- furniture outdoors (up to 200 pieces in town);
- more pattern pages and storage, a pattern roller, and items and furniture standing on ground patterns;
- custom furniture, clothing, head wear, villagers and animations, made with the Blender add-ons;
- Leif pots flowers; body paint at Shampoodle;
- aiming while fishing (hold A); faster text;
- a debug menu, and more.

## Layout

| Folder | What is in it |
| --- | --- |
| `tools/` | Python tools: game file formats (romfs, DARC, BCLYT, BCLIM, CGFX/BCRES, MSBT/MSBF, ETC1), and the `build_*.py` scripts that make the mod's data from your own extract of the game |
| `blob/` | the mod's game code as first written: C for a code blob loaded into the 3DS game. The PC build no longer uses it; that code now lives natively in ACNLRecomp (`src/core/arm/recomp/native`) |
| `custom_button/` | the mod's own UI art (menus, icons, buttons) and the scripts that draw it |
| `work/findings/` | research notes: how the game's systems work, by topic (addresses are for the USA Welcome amiibo version) |

`work/` otherwise holds your game extract, decompiles and scratch files; `.gitignore` keeps all of that, and
anything made from the game, out of the repository.

## Building

The tools need Python 3 (some also need `capstone`, `numpy` and `Pillow`) and a decrypted dump of the game,
extracted into `work/`. Most paths in the scripts are the author's folders; change them to yours. The built data
goes to `mod/`; copy the files a build made into the game's `mods/Vins Additions/` folder.

## License

GPLv2 or any later version (see LICENSE.txt and LICENSE-gplv2.txt), the same as ACNLRecomp.

Animal Crossing and Nintendo 3DS are trademarks of Nintendo. This project is not affiliated with or endorsed by
Nintendo. You need your own legally obtained copy of the game.
