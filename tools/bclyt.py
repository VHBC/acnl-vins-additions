"""Dump a 3DS layout (CLYT / .bclyt): sections, pane tree, materials, textures, fonts.

  python tools/bclyt.py <file.bclyt> [pane-name-filter]
Section offsets are printed so a patcher can edit them in place.
"""
import struct, sys

def sections(d):
    assert d[:4] == b"CLYT"
    hdr = struct.unpack_from("<H", d, 6)[0]
    n = struct.unpack_from("<I", d, 0x10)[0]
    off = hdr; out = []
    for _ in range(n):
        tag = d[off:off + 4]; size = struct.unpack_from("<I", d, off + 4)[0]
        out.append((tag.decode(), off, size)); off += size
    return out

def strtab(d, off):
    """txl1 / fnl1: count, offsets (relative to the offset table), NUL-terminated names."""
    n = struct.unpack_from("<I", d, off + 8)[0]; base = off + 12
    res = []
    for i in range(n):
        o = struct.unpack_from("<I", d, base + 4 * i)[0]
        e = d.index(b"\0", base + o); res.append(d[base + o:e].decode())
    return res

def pane_name(d, off):
    return d[off + 0xC:off + 0xC + 0x10].split(b"\0")[0].decode()

def main(path, flt=""):
    d = open(path, "rb").read()
    depth = 0
    mats = []
    for tag, off, size in sections(d):
        if tag in ("txl1", "fnl1"):
            print(f"{tag} @{off:#x}: {strtab(d, off)}")
        elif tag == "mat1":
            n = struct.unpack_from("<I", d, off + 8)[0]
            for i in range(n):
                mo = off + struct.unpack_from("<I", d, off + 12 + 4 * i)[0]
                mats.append(d[mo:mo + 20].split(b"\0")[0].decode())
            print(f"mat1 @{off:#x}: {n} materials")
        elif tag in ("pas1", "grs1"):
            depth += 1
        elif tag in ("pae1", "gre1"):
            depth -= 1
        elif tag in ("pan1", "pic1", "txt1", "wnd1", "bnd1"):
            nm = pane_name(d, off)
            if flt and flt.lower() not in nm.lower(): continue
            flags, origin, alpha = d[off + 8], d[off + 9], d[off + 0xA]
            tx, ty, tz = struct.unpack_from("<3f", d, off + 0x24)
            sx, sy = struct.unpack_from("<2f", d, off + 0x3C)
            w, h = struct.unpack_from("<2f", d, off + 0x44)
            extra = ""
            if tag == "pic1":
                mi = struct.unpack_from("<H", d, off + 0x5C)[0]
                extra = f" mat={mi}:{mats[mi] if mi < len(mats) else '?'}"
            if tag == "txt1":
                buf, slen, mi, font = struct.unpack_from("<HHHH", d, off + 0x4C)
                to = struct.unpack_from("<I", d, off + 0x58)[0]
                txt = d[off + to:off + to + slen].decode("utf-16-le", "replace") if slen else ""
                extra = f" mat={mi}:{mats[mi] if mi < len(mats) else '?'} font={font} buf={buf} len={slen} text={txt!r}"
            vis = "V" if flags & 1 else "-"
            print(f"{'  ' * depth}{tag} @{off:#x} {nm:16s} {vis} pos=({tx:.1f},{ty:.1f}) size=({w:.1f}x{h:.1f}) scale=({sx:.2f},{sy:.2f}) a={alpha}{extra}")
        elif tag not in ("lyt1", "usd1"):
            print(f"{tag} @{off:#x} size {size}")

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "")
