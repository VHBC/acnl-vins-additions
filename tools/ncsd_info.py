"""Print NCSD/NCCH header facts for a .3ds (CCI) image."""
import struct, sys

MU = 0x200  # media unit

def main(path):
    with open(path, "rb") as f:
        hdr = f.read(0x200)
        assert hdr[0x100:0x104] == b"NCSD", hdr[0x100:0x104]
        media_id = struct.unpack_from("<Q", hdr, 0x108)[0]
        print(f"NCSD media id {media_id:016X}")
        for i in range(8):
            off, size = struct.unpack_from("<II", hdr, 0x120 + i * 8)
            if not size:
                continue
            f.seek(off * MU)
            n = f.read(0x200)
            magic = n[0x100:0x104]
            prog_id = struct.unpack_from("<Q", n, 0x118)[0]
            product = n[0x150:0x160].rstrip(b"\0").decode("ascii", "replace")
            flags = n[0x188:0x190]
            ver = struct.unpack_from("<H", n, 0x112)[0]
            exh_size = struct.unpack_from("<I", n, 0x180)[0]
            exefs_off, exefs_size = struct.unpack_from("<II", n, 0x1A0)
            romfs_off, romfs_size = struct.unpack_from("<II", n, 0x1B0)
            print(f"part {i}: off={off*MU:#x} size={size*MU:#x} magic={magic} "
                  f"programId={prog_id:016X} product={product} ncchVer={ver}")
            print(f"   flags={flags.hex()} nocrypto={bool(flags[7] & 4)} "
                  f"fixedkey={bool(flags[7] & 1)} cryptoMethod={flags[3]} "
                  f"contentType={flags[5]:#x}")
            print(f"   exheader={exh_size:#x} exefs@{off*MU+exefs_off*MU:#x}+{exefs_size*MU:#x} "
                  f"romfs@{off*MU+romfs_off*MU:#x}+{romfs_size*MU:#x}")
            if exefs_size:
                f.seek(off * MU + exefs_off * MU)
                e = f.read(0x200)
                for j in range(10):
                    name = e[j*16:j*16+8].rstrip(b"\0")
                    foff, fsz = struct.unpack_from("<II", e, j*16+8)
                    if name or fsz:
                        print(f"      exefs[{j}] {name!r} off={foff:#x} size={fsz:#x}")
            if romfs_size:
                f.seek(off * MU + romfs_off * MU)
                print(f"      romfs magic {f.read(4)!r}")

main(sys.argv[1])
