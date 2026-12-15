"""Dump an AcFtr actor's nw::gfx::Model and the objects it points to (one level) to a pickle."""
import sys, struct, pickle
sys.path.insert(0, r"C:/Projects/acnl-outdoor-furniture/tools")
from rpc import *
slot = int(sys.argv[1]); out = sys.argv[2]
sa = u32(0x9c7a14 + 4 * slot); m = u32(sa + 0x1b8)
isheap = lambda v: 0x08000000 <= v < 0x40000000
d = {"actor": sa, "model": m, "item": u32(sa + 0x5e4), "room": u8(u32(0x2f74d4) + 2), "blobs": {}}
mb = rd(m, 0x200); d["blobs"]["model"] = mb
for off in range(0, 0x200, 4):
    p = struct.unpack_from("<I", mb, off)[0]
    if isheap(p) and p != m:
        try:
            b = rd(p, 0x100); d["blobs"][f"model+{off:03x}"] = b
            if off in (0x28, 0x34, 0x130):      # arrays of sub-objects: follow first few pointers
                for j in range(0, 0x20, 4):
                    q = struct.unpack_from("<I", b, j)[0]
                    if isheap(q): d["blobs"][f"model+{off:03x}[{j//4}]"] = rd(q, 0x180)
        except Exception as e: pass
pickle.dump(d, open(out, "wb"))
print(f"room {d['room']:#x} actor {sa:#x} item {d['item']:#x} model {m:#x}: {len(d['blobs'])} blobs")
