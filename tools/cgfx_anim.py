"""CTR .bcres skeletal animations (CANM): read the game's, write our own. Pure Python (the Blender add-on bundles it).

File: "CGFX" header (0x14), one DATA block whose 16 (count, offset) slots point at name dictionaries; slot 9 holds
the skeletal animations. All offsets are self-relative.

DICT: a Patricia tree. Node 0 is the root (refbit 0xffffffff); node i: u32 refbit, u16 left, u16 right, name, data.
Bit n of a name is (name[n >> 3] >> (n & 7)) & 1 (bytes past the end read 0). Built by inserting the names in order;
a new node's refbit is the highest bit where it differs from the node its search ends on (the root: an empty name).
This reproduces every one of the 404 dictionaries in humanAnimCommon.bcres exactly.

CANM (0x28): "CANM", 0x07000001, name, type name ("SkeletalAnimation"), u32 loop (1 = loops), f32 frame count,
element count, element DICT, user data count and DICT (0).
Element: u32 flags, name (the bone), u32 type, then
  type 8 (baked): rotation, translation, scale tracks (offsets; flags 0x10 / 0x08 / 0x20 = that track absent).
     Track: f32 start, f32 end, u32 0, u32 0, then (end - start + 2) entries for frames start..end plus a copy of
     the last: rotation = quaternion x, y, z, w + u32 0; translation / scale = x, y, z + u32 0. Values are the
     bone's whole local transform.
  type 5 (curves): ten words: scale x y z, rotation x y z (Euler XYZ, radians), unused, translation x y z. Flag bit
     6 + k: word k is a constant value; bit 16 + k: component absent (the bone's rest value); otherwise word k is an
     offset to a curve.
Curve: f32 start, f32 end, u8 pre-repeat, u8 post-repeat, u16 0, u32 ?, u32 segment count, segment offsets.
Segment: f32 start, f32 end, u32 flags (interpolation (flags >> 2) & 3: 0 step, 1 linear, 2 hermite; quantization
(flags >> 5) & 7), u32 key count, f32 1 / duration, [f32 value scale, f32 value offset, f32 frame scale] for
quantized keys, then the keys. Key frames are relative to the segment start.
"""
import math, struct
try:
    from . import cgfx_model as cm
except ImportError:
    import cgfx_model as cm

# ---- dictionaries ----------------------------------------------------------------------------------------------
def _bit(name, i):
    p = i >> 3
    return (name[p] >> (i & 7)) & 1 if p < len(name) else 0

def dict_tree(names):
    """-> [(refbit, left, right)] for the root and then each name, in order."""
    N = [[0xffffffff, 0, 0, b""]]
    for s in names:
        nm = s.encode("latin1")
        p, x = 0, N[0][1]
        while N[p][0] > N[x][0]:
            p, x = x, (N[x][2] if _bit(nm, N[x][0]) else N[x][1])
        other = N[x][3]
        i = max(j for j in range(max(len(nm), len(other)) * 8) if _bit(nm, j) != _bit(other, j))
        p, x = 0, N[0][1]
        while N[p][0] > N[x][0] and N[x][0] > i:
            p, x = x, (N[x][2] if _bit(nm, N[x][0]) else N[x][1])
        z = len(N)
        N.append([i, x, z, nm] if _bit(nm, i) else [i, z, x, nm])
        if p == 0 or not _bit(nm, N[p][0]): N[p][1] = z
        else: N[p][2] = z
    return [(a, l, r) for a, l, r, _ in N]

# ---- reading ---------------------------------------------------------------------------------------------------
def _seg_eval(rd, sg, t):
    """Value of a curve segment at t frames after its start."""
    fl, n = rd.u32(sg + 8), rd.u32(sg + 12)
    interp, q = (fl >> 2) & 3, (fl >> 5) & 7
    d = rd.d
    keys = []                                             # (frame, value, in slope, out slope)
    if q in (0, 3, 6):                                    # float keys
        o = sg + 0x14
        for i in range(n):
            if q == 0: f, v, a, b = struct.unpack_from("<4f", d, o + 16 * i)
            elif q == 3: f, v, a = struct.unpack_from("<3f", d, o + 12 * i); b = a
            else: f, v = struct.unpack_from("<2f", d, o + 8 * i); a = b = 0.0
            keys.append((f, v, a, b))
    else:
        sc, off, fs = struct.unpack_from("<3f", d, sg + 0x14)
        o = sg + 0x20
        for i in range(n):
            if q == 1:                                    # hermite 64: frame 12, value 20 | in s16, out s16
                lo, hi = struct.unpack_from("<Ii", d, o + 8 * i)
                f, v = lo & 0xfff, lo >> 12
                a, b = ((hi & 0xffff) ^ 0x8000) - 0x8000, hi >> 16
            elif q == 2:                                  # hermite 48: frame u8, value u16, in/out s12
                bs = d[o + 6 * i:o + 6 * i + 6]
                f, v = bs[0], bs[1] | bs[2] << 8
                w = bs[3] | bs[4] << 8 | bs[5] << 16
                a, b = ((w & 0xfff) ^ 0x800) - 0x800, ((w >> 12) ^ 0x800) - 0x800
            elif q == 4:                                  # unified hermite 48: frame u16 / 32, value u16, slope s16
                f, v, a = struct.unpack_from("<HHh", d, o + 6 * i); f /= 32.0; b = a
            elif q == 5:                                  # unified hermite 32: frame u8, value 12, slope s12
                w = struct.unpack_from("<I", d, o + 4 * i)[0]
                f, v, a = w & 0xff, (w >> 8) & 0xfff, ((w >> 20) ^ 0x800) - 0x800; b = a
            else:                                         # step / linear 32: frame 12, value 20
                w = struct.unpack_from("<I", d, o + 4 * i)[0]
                f, v, a, b = w & 0xfff, w >> 12, 0, 0
            keys.append((f * fs, v * sc + off, a * sc, b * sc))
    if not keys: return 0.0
    if t <= keys[0][0]: return keys[0][1]
    if t >= keys[-1][0]: return keys[-1][1]
    for k in range(len(keys) - 1):
        f0, v0, _, o0 = keys[k]; f1, v1, i1, _ = keys[k + 1]
        if f0 <= t <= f1:
            if f1 == f0 or interp == 0: return v0 if t < f1 else v1
            s = (t - f0) / (f1 - f0)
            if interp == 1: return v0 + (v1 - v0) * s
            h = f1 - f0
            return (v0 * (2 * s ** 3 - 3 * s ** 2 + 1) + v1 * (-2 * s ** 3 + 3 * s ** 2)
                    + o0 * h * (s ** 3 - 2 * s ** 2 + s) + i1 * h * (s ** 3 - s ** 2))
    return keys[-1][1]

def _curve_eval(rd, cu, f):
    st, en = rd.f32(cu), rd.f32(cu + 4)
    pre, post = rd.d[cu + 8], rd.d[cu + 9]
    if en > st and ((f < st and pre) or (f > en and post)):
        f = st + (f - st) % (en - st)
    f = min(max(f, st), en)
    segs = [cu + 0x14 + 4 * s + rd.u32(cu + 0x14 + 4 * s) for s in range(rd.u32(cu + 0x10))]
    for sg in segs:
        if rd.f32(sg) <= f <= rd.f32(sg + 4) or sg == segs[-1]:
            return _seg_eval(rd, sg, f - rd.f32(sg))
    return 0.0

def quat_from_mat(m):
    """3x4 (rotation part, no scale) -> (x, y, z, w)."""
    r00, r01, r02, r10, r11, r12, r20, r21, r22 = m[0], m[1], m[2], m[4], m[5], m[6], m[8], m[9], m[10]
    tr = r00 + r11 + r22
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        return ((r21 - r12) / s, (r02 - r20) / s, (r10 - r01) / s, 0.25 * s)
    if r00 > r11 and r00 > r22:
        s = math.sqrt(1.0 + r00 - r11 - r22) * 2
        return (0.25 * s, (r01 + r10) / s, (r02 + r20) / s, (r21 - r12) / s)
    if r11 > r22:
        s = math.sqrt(1.0 + r11 - r00 - r22) * 2
        return ((r01 + r10) / s, 0.25 * s, (r12 + r21) / s, (r02 - r20) / s)
    s = math.sqrt(1.0 + r22 - r00 - r11) * 2
    return ((r02 + r20) / s, (r12 + r21) / s, 0.25 * s, (r10 - r01) / s)

def list_anims(path):
    rd = cm.R(open(path, "rb").read())
    return [(n, rd.f32(o + 0x14)) for n, o in rd.sections()[9]]

def read_anim(path, name, skeleton):
    """One animation sampled at every whole frame -> dict(name, frames, loop, bones={bone: [(quat, t, s)] per frame}).
    skeleton: cgfx_model.skeleton() bones (rest values for what the animation leaves out)."""
    rd = cm.R(open(path, "rb").read())
    o = dict(rd.sections()[9])[name]
    frames = rd.f32(o + 0x14)
    nf = int(math.ceil(frames)) + 1
    rest = {b.name: b for b in skeleton}
    bones = {}
    for bn, e in rd.dict(rd.rel(o + 0x1c)):
        if bn not in rest: continue
        rb, fl, ty = rest[bn], rd.u32(e), rd.u32(e + 8)
        out = []
        if ty == 8:
            tracks = {}
            for k, off, sz, n_ in (("r", 0xc, 20, 4), ("t", 0x10, 16, 3), ("s", 0x14, 16, 3)):
                if rd.u32(e + off):
                    tk = rd.rel(e + off); st, en = rd.f32(tk), rd.f32(tk + 4)
                    tracks[k] = (st, int(en - st) + 1, [struct.unpack_from(f"<{n_}f", rd.d, tk + 16 + sz * i)
                                                        for i in range(int(en - st) + 1)])
            rq = quat_from_mat(cm.mat_srt((1, 1, 1), rb.r, (0, 0, 0)))
            def at(k, f, dflt):
                if k not in tracks: return dflt
                st, n_, vals = tracks[k]
                return vals[min(max(int(round(f - st)), 0), n_ - 1)]
            for f in range(nf):
                out.append((tuple(at("r", f, rq)), tuple(at("t", f, rb.t)), tuple(at("s", f, rb.s))))
        elif ty == 5:
            dflt = list(rb.s) + list(rb.r) + [0.0] + list(rb.t)
            for f in range(nf):
                v = []
                for k in range(10):
                    w = e + 0xc + 4 * k
                    if k == 6: v.append(0.0)
                    elif (fl >> (16 + k)) & 1: v.append(dflt[k])
                    elif (fl >> (6 + k)) & 1: v.append(rd.f32(w))
                    else: v.append(_curve_eval(rd, w + rd.u32(w), float(f)))
                q = quat_from_mat(cm.mat_srt((1, 1, 1), v[3:6], (0, 0, 0)))
                out.append((q, tuple(v[7:10]), tuple(v[0:3])))
        else:
            continue
        bones[bn] = out
    return dict(name=name, frames=frames, loop=bool(rd.u32(o + 0x10) & 1), bones=bones)

# ---- writing ---------------------------------------------------------------------------------------------------
class _Out:
    """A growing buffer with self-relative pointers patched at the end (to objects or to pooled strings)."""
    def __init__(self):
        self.b = bytearray(); self.fix = []; self.strs = {}
    def here(self): return len(self.b)
    def u32(self, v): self.b += struct.pack("<I", v)
    def f32(self, v): self.b += struct.pack("<f", v)
    def ptr(self, target):                       # target: an offset (int), a string (str) or None (0)
        self.fix.append((len(self.b), target)); self.b += b"\0\0\0\0"
    def finish(self):
        for s in sorted({t for _, t in self.fix if isinstance(t, str)}):
            self.strs[s] = len(self.b); self.b += s.encode("latin1") + b"\0"
        while len(self.b) % 4: self.b += b"\0"
        for at, t in self.fix:
            if t is None: continue
            to = self.strs[t] if isinstance(t, str) else t
            struct.pack_into("<i", self.b, at, to - at)

def _dict(out, names, targets):
    """A DICT of names -> targets (offsets, filled in later through `targets`, a list of lazy callables)."""
    tree = dict_tree(names)
    at = out.here()
    out.b += b"DICT"; out.u32(0x1c + 0x10 * len(names)); out.u32(len(names))
    slots = []
    for i, (rb, l, r) in enumerate(tree):
        out.u32(rb); out.b += struct.pack("<HH", l, r)
        if i == 0: out.u32(0); out.u32(0)
        else: out.ptr(names[i - 1]); slots.append(out.here()); out.ptr(None)
    return at, slots

def _aim(out, slot, target):
    out.fix = [(a, target if a == slot else t) for a, t in out.fix]

def write(anims):
    """anims: [dict(name, frames (int N), loop, tracks=[(bone, rots (N+1 quats x,y,z,w) or None, trans (N+1 xyz)
    or None)])] -> .bcres bytes. Frames 0..N are written (N = the frame count; a looping animation's frame N
    should equal frame 0)."""
    out = _Out()
    out.b += b"CGFX" + struct.pack("<HHII", 0xFEFF, 0x14, 0x05000000, 0) + struct.pack("<I", 1)
    data = out.here()
    out.b += b"DATA"; out.u32(0)
    secs = out.here()
    for k in range(16): out.u32(0); out.u32(0)
    struct.pack_into("<I", out.b, secs + 8 * 9, len(anims))
    struct.pack_into("<I", out.b, secs + 8 * 9 + 4, 0)            # placed below
    top, top_slots = _dict(out, [a["name"] for a in anims], None)
    struct.pack_into("<i", out.b, secs + 8 * 9 + 4, top - (secs + 8 * 9 + 4))
    for a, slot in zip(anims, top_slots):
        n = int(a["frames"])
        canm = out.here(); _aim(out, slot, canm)
        out.b += b"CANM"; out.u32(0x07000001); out.ptr(a["name"]); out.ptr("SkeletalAnimation")
        out.u32(1 if a.get("loop") else 0); out.f32(float(n)); out.u32(len(a["tracks"]))
        dslot = out.here(); out.ptr(None); out.u32(0); out.u32(0)
        ed, eslots = _dict(out, [t[0] for t in a["tracks"]], None)
        _aim(out, dslot, ed)
        for (bone, rots, trans), es in zip(a["tracks"], eslots):
            el = out.here(); _aim(out, es, el)
            flags = 0x20 | (0 if trans else 0x08) | (0 if rots else 0x10)
            out.u32(flags); out.ptr(bone); out.u32(8)
            rs = out.here(); out.ptr(None); ts = out.here(); out.ptr(None); out.u32(0)
            for vals, slot_, n_ in ((rots, rs, 4), (trans, ts, 3)):
                if not vals: continue
                assert len(vals) == n + 1, (bone, len(vals), n)
                _aim(out, slot_, out.here())
                out.f32(0.0); out.f32(float(n)); out.u32(0); out.u32(0)
                for v in list(vals) + [vals[-1]]:
                    out.b += struct.pack(f"<{n_}f", *v); out.u32(0)
    out.finish()
    struct.pack_into("<I", out.b, data + 4, len(out.b) - data)
    struct.pack_into("<I", out.b, 0xc, len(out.b))
    return bytes(out.b)
