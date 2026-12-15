"""Extract exheader, decompressed code.bin and RomFS listing/files from a decrypted .3ds."""
import struct, sys, os

MU = 0x200
ROM = sys.argv[1]
OUT = sys.argv[2]

def blz_decompress(data):
    """3DS backward-LZSS (.code) decompression."""
    buf_top, = struct.unpack_from("<I", data, len(data) - 8)
    extra, = struct.unpack_from("<I", data, len(data) - 4)
    comp_size = buf_top & 0xFFFFFF
    footer = buf_top >> 24
    out = bytearray(data) + bytearray(extra)
    src = len(data) - footer
    dst = len(data) + extra
    end = len(data) - comp_size
    while src > end:
        src -= 1
        ctrl = out[src]
        for _ in range(8):
            if src <= end:
                break
            if ctrl & 0x80:
                src -= 2
                v = out[src] | (out[src + 1] << 8)
                length = (v >> 12) + 3
                disp = (v & 0xFFF) + 3
                for _ in range(length):
                    dst -= 1
                    out[dst] = out[dst + disp]
            else:
                src -= 1
                dst -= 1
                out[dst] = out[src]
            ctrl = (ctrl << 1) & 0xFF
    return bytes(out)

class RomFS:
    def __init__(self, f, base):
        self.f = f
        f.seek(base)
        ivfc = f.read(0x60)
        assert ivfc[:4] == b"IVFC"
        master_hash_size, = struct.unpack_from("<I", ivfc, 8)
        block = 1 << struct.unpack_from("<I", ivfc, 0x4C)[0]
        l3 = base + ((0x60 + master_hash_size + block - 1) & ~(block - 1))
        self.l3 = l3
        f.seek(l3)
        h = struct.unpack("<10I", f.read(0x28))
        (_, self.dh_off, self.dh_sz, self.dm_off, self.dm_sz,
         self.fh_off, self.fh_sz, self.fm_off, self.fm_sz, self.data_off) = h
        f.seek(l3 + self.dm_off); self.dm = f.read(self.dm_sz)
        f.seek(l3 + self.fm_off); self.fm = f.read(self.fm_sz)

    def walk(self, doff=0, path=""):
        parent, sib, child, ffile, nxt, nlen = struct.unpack_from("<6I", self.dm, doff)
        fo = ffile
        while fo != 0xFFFFFFFF:
            par, fsib, off, size, fnxt, fnlen = struct.unpack_from("<IIQQII", self.fm, fo)
            name = self.fm[fo + 0x20: fo + 0x20 + fnlen].decode("utf-16le")
            yield path + name, self.l3 + self.data_off + off, size
            fo = fsib
        co = child
        while co != 0xFFFFFFFF:
            cnlen, = struct.unpack_from("<I", self.dm, co + 0x14)
            name = self.dm[co + 0x18: co + 0x18 + cnlen].decode("utf-16le")
            yield from self.walk(co, path + name + "/")
            co, = struct.unpack_from("<I", self.dm, co + 4)

with open(ROM, "rb") as f:
    f.seek(0x120)
    p0 = struct.unpack("<I", f.read(4))[0] * MU
    f.seek(p0)
    ncch = f.read(0x200)
    exefs_off = p0 + struct.unpack_from("<I", ncch, 0x1A0)[0] * MU
    romfs_off = p0 + struct.unpack_from("<I", ncch, 0x1B0)[0] * MU
    f.seek(p0 + 0x200)
    exh = f.read(0x800)
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "exheader.bin"), "wb").write(exh)
    compressed = exh[0xD] & 1
    text_addr, text_pages, text_size = struct.unpack_from("<III", exh, 0x10)
    stack, = struct.unpack_from("<I", exh, 0x1C)
    ro_addr, ro_pages, ro_size = struct.unpack_from("<III", exh, 0x20)
    data_addr, data_pages, data_size = struct.unpack_from("<III", exh, 0x30)
    bss, = struct.unpack_from("<I", exh, 0x3C)
    print(f"name={exh[:8]!r} compressed={compressed}")
    print(f"text  {text_addr:#x} pages={text_pages:#x} size={text_size:#x}")
    print(f"ro    {ro_addr:#x} pages={ro_pages:#x} size={ro_size:#x}")
    print(f"data  {data_addr:#x} pages={data_pages:#x} size={data_size:#x}")
    print(f"bss   size={bss:#x} stack={stack:#x}")
    f.seek(exefs_off)
    eh = f.read(0x200)
    for j in range(10):
        name = eh[j*16:j*16+8].rstrip(b"\0")
        foff, fsz = struct.unpack_from("<II", eh, j*16+8)
        if name == b".code":
            f.seek(exefs_off + 0x200 + foff)
            code = f.read(fsz)
            if compressed:
                code = blz_decompress(code)
            open(os.path.join(OUT, "code.bin"), "wb").write(code)
            print(f"code.bin {len(code):#x} bytes")
    r = RomFS(f, romfs_off)
    files = sorted(r.walk())
    with open(os.path.join(OUT, "romfs_files.txt"), "w", encoding="utf-8") as lf:
        for name, off, size in files:
            lf.write(f"{size:10d} {off:#011x} {name}\n")
    print(f"romfs files: {len(files)}, total {sum(s for _,_,s in files)/1e6:.1f} MB")
    if len(sys.argv) > 3:
        want = sys.argv[3:]
        for name, off, size in files:
            if any(name.startswith(w) or name == w for w in want):
                dst = os.path.join(OUT, "romfs", name)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                f.seek(off)
                with open(dst, "wb") as o:
                    o.write(f.read(size))
