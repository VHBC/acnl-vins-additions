"""Read the current map's item grid over RPC. usage: map.py [list|addr X Y|near X Y]"""
import sys, struct
sys.path.insert(0, r"C:/Projects/acnl-outdoor-furniture/tools")
from rpc import *
d = open(r"C:/Projects/acnl-outdoor-furniture/work/code.bin", "rb").read()
MAPVAR = struct.unpack_from("<I", d, 0x6a5e40 - 0x100000)[0]
def themap():
    m = u32(MAPVAR)
    b = struct.unpack("<4i", rd(m, 16))
    return m, b
def tile_addr(x, y, layer=0):
    m, (x0, y0, x1, y1) = themap()
    ax, ay, tx, ty = x >> 4, y >> 4, x & 15, y & 15
    if not (x0 <= ax <= x1 and y0 <= ay <= y1): return None
    w = x1 - x0 + 1
    acres = u32(m + 0x20)
    for idx in (ay * w + ax, (ay - y0) * w + (ax - x0)):
        a = acres + idx * 0xc
        lp = u32(a + 4 + 4 * layer)
        if 0x08000000 <= lp < 0x40000000:
            return lp + (ty * 16 + tx) * 4, idx
    return None
if __name__ == "__main__":
    m, b = themap(); print(f"map {m:#x} acre bounds {b} acres@{u32(m+0x20):#x}")
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "list":
        x0, y0, x1, y1 = b
        for ay in range(y0, y1 + 1):
            for ax in range(x0, x1 + 1):
                r = tile_addr(ax * 16, ay * 16)
                if not r: continue
                blk = rd(r[0], 0x400)
                for i in range(256):
                    v = struct.unpack_from("<I", blk, i * 4)[0]
                    if 0x29df <= (v & 0x7fff) <= 0x30cb:
                        print(f"  furniture item {v:#010x} {'PLACED' if v & 0x8000 else 'dropped'} at tile ({ax*16+i%16},{ay*16+i//16}) addr {r[0]+i*4:#x}")
    elif cmd == "addr":
        print(tile_addr(int(sys.argv[2]), int(sys.argv[3])))
    elif cmd == "near":
        X, Y = int(sys.argv[2]), int(sys.argv[3])
        for y in range(Y - 3, Y + 4):
            print(" ".join(f"{u32(tile_addr(x, y)[0]):08x}" for x in range(X - 3, X + 4)))
