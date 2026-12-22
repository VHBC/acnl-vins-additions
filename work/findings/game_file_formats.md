# The game's file: containers, encryption, code compression (2026-12-12)

Learned while making the release builder (D:/acnl-recomp/builder/dump.py, ACNLRecomp os_loader.cpp ProgramOffset).

- Card image (.3ds/.cci): "NCSD" at 0x100; partition 0 offset = u32 at 0x120 × 0x200, size = u32 at 0x124 × 0x200.
  Our dump: the game partition at 0x4000, 931,274,752 bytes; the file is 1 GiB.
- Program alone (.cxi): the same NCCH at offset 0. Cutting partition 0 out of the .3ds gives a working .cxi.
- Install file (.cia): header size 0x2020; certificate chain, ticket and TMD sizes at 0x08, 0x0C, 0x10, each section
  aligned to 64 bytes. The TMD (big-endian) starts with a signature type (0x10004: 0x100 + 0x3C bytes of signature
  and padding); content count at header+0x9E; content chunk records (0x30 bytes each: id, index, type, u64 size)
  after the 0xC4 header and 64 × 0x24 info records. Content index 0 is the game; type bit 0 = encrypted.
- Decrypted or not: NCCH flags[7] (0x18F) bit 0x04 = NoCrypto. Our USA Welcome amiibo dump: decrypted.
- Code compression: the exheader's byte 0x0D bit 0 says .code is compressed (3DS "BLZ": LZ77 read backwards
  from the end; footer u32 (header length << 24 | compressed length), u32 extra size). Our dump's code is NOT
  compressed (flag 0) but retail dumps usually are. Decompression is in place, so compressors leave the start of the
  code raw (a test compressor needed a 256 KB raw prefix for this game's code).
- The decompressed code: 8,925,184 bytes, SHA-256 99c993f5581b204d1496d8df3efec4f7fecc10b2c0f0dfb84e28bd5f447a5b6b
  (title 0004000000198E00). Its 38 .cro modules + static.crs sit at the romfs root.
- Romfs: 16,277 files; by size: bcstm 475 MB, bcres 302 MB (10,412 files), umsbt 66 MB, bcsar 33 MB, arc 22 MB.

## Needs from the console (found 2026-12-12)
- The game opens the system's shared extra data 0xF000000B (play coins gamecoin.dat, Mii database CFL_DB.dat) at
  start and calls svcBreak if it is not formatted. An empty formatted archive is enough: the game makes both files.

## Photos (JPEG encoder)
Pictures (the photo booth, screenshots) are saved as JPEG to sdmc DCIM/100NIN03/HNI_nnnn.JPG by the game's own
encoder: FUN_00470640 writes the JFIF header and tables, then per block a pixel callback (encoder +0x300), the DCT
FUN_0014d9f4 and the Huffman block coder FUN_0014b4a8 (hand-written assembly; bit writer 0x14b640 with its state at
encoder +0x34c..: bit count, bit buffer, write pointer, end at +0xc). Output buffer 32 KB: when it fills, the writer
leaves through the coder's exit 0x14b5f0 (r0 = 0) straight back to 0x470640, which gives up on the picture ("buffer
full", LAB_00470a40). Photo booth pictures reach that limit.
