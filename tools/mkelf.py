"""Wrap the raw 3DS code.bin in an ARM ELF so Ghidra loads segments at the right addresses."""
import struct, sys
code = open(sys.argv[1], "rb").read()
exh = open(sys.argv[2], "rb").read()
segs = []
for off, flags in ((0x10, 5), (0x20, 4), (0x30, 6)):
    addr, pages, size = struct.unpack_from("<III", exh, off)
    segs.append((addr, pages * 0x1000, size, flags))
bss, = struct.unpack_from("<I", exh, 0x3C)
EH, PH = 52, 32
phnum = len(segs)
data_start = (EH + PH * phnum + 0xFFF) & ~0xFFF
out = bytearray()
phdrs = b""
foff = data_start
cur = 0
blobs = []
for i, (addr, span, size, flags) in enumerate(segs):
    blob = code[cur:cur + span]
    cur += span
    memsz = len(blob) + (bss if i == 2 else 0)
    phdrs += struct.pack("<8I", 1, foff, addr, addr, len(blob), memsz, flags, 0x1000)
    blobs.append(blob)
    foff += len(blob)
ident = b"\x7fELF" + bytes([1, 1, 1, 0]) + b"\0" * 8
ehdr = ident + struct.pack("<HHIIIIIHHHHHH", 2, 40, 1, segs[0][0], EH, 0, 0x05000200, EH, PH, phnum, 0, 0, 0)
out += ehdr + phdrs
out += b"\0" * (data_start - len(out))
for b in blobs:
    out += b
open(sys.argv[3], "wb").write(out)
print("wrote", sys.argv[3], hex(len(out)), [(hex(a), hex(s)) for a, s, _, _ in segs])
