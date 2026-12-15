"""The rig the hug's animations are worked out on (build_hug_anim.py; also what hug_view.py's pictures are posed with):
quaternions, the player's skeleton and standing pose, forward kinematics, two-bone IK, and every villager species'
build, head mesh, torso and arms measured from its model.

HUG_ONLY=cat,bea in the environment loads only those species (for trying things quickly).
"""
import glob, math, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import cgfx_model as cm, cgfx_anim as ca

ROOT = r"C:/Projects/acnl-outdoor-furniture/work/romfs"

# ---- quaternions (x, y, z, w) and vectors ----
def qmul(a, b):
    ax, ay, az, aw = a; bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)
def qconj(q): return (-q[0], -q[1], -q[2], q[3])
def qnorm(q):
    n = math.sqrt(sum(v * v for v in q)); return tuple(v / n for v in q)
def qaxis(axis, ang):
    s = math.sin(ang / 2); return (axis[0] * s, axis[1] * s, axis[2] * s, math.cos(ang / 2))
def qrot(q, v):
    p = qmul(qmul(q, (v[0], v[1], v[2], 0.0)), qconj(q)); return (p[0], p[1], p[2])
def slerp(a, b, t):
    d = sum(x * y for x, y in zip(a, b))
    if d < 0: b = tuple(-v for v in b); d = -d
    if d > 0.9995: return qnorm(tuple(x + (y - x) * t for x, y in zip(a, b)))
    th = math.acos(d); s = math.sin(th)
    return tuple((math.sin((1 - t) * th) * x + math.sin(t * th) * y) / s for x, y in zip(a, b))
def add(a, b): return tuple(x + y for x, y in zip(a, b))
def sub(a, b): return tuple(x - y for x, y in zip(a, b))
def mul(a, k): return tuple(x * k for x in a)
def dot(a, b): return sum(x * y for x, y in zip(a, b))
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def length(a): return math.sqrt(dot(a, a))
def unit(a):
    l = length(a); return tuple(x / l for x in a)
def lerp(a, b, t): return tuple(x + (y - x) * t for x, y in zip(a, b))
def arc(a, b):
    """the shortest rotation taking direction a to direction b (both unit)"""
    d = dot(a, b)
    if d > 0.999999: return (0.0, 0.0, 0.0, 1.0)
    if d < -0.999999:
        ax = unit(cross(a, (0.0, 1.0, 0.0)) if abs(a[1]) < 0.9 else cross(a, (1.0, 0.0, 0.0)))
        return (ax[0], ax[1], ax[2], 0.0)
    ax = cross(a, b)
    return qnorm((ax[0], ax[1], ax[2], 1.0 + d))
def smooth(t): t = min(max(t, 0.0), 1.0); return t * t * (3 - 2 * t)
def clamp(v, lo, hi): return min(max(v, lo), hi)
X, Y, Zax = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)

# ---- the player's skeleton and standing pose (the same as build_kiss_anim.py's: port_pet_data.h has them) ----
sk = cm.load(ROOT + "/Player/sklt_mdl/Common.bcres")["skeleton"]
stand = ca.read_anim(ROOT + "/HumanAnim/humanAnimCommon.bcres", "nml_wait1", sk)["bones"]
BONES = ["base", "chest", "Larm1", "Larm2", "Lhand", "Rarm1", "Rarm2", "Rhand", "head", "waist",
         "Lfoot1", "Lfoot2", "Lfoot3", "Rfoot1", "Rfoot2", "Rfoot3"]    # the tracks, in this order: parents first
REST = {b.name: qnorm(ca.quat_from_mat(cm.mat_srt((1, 1, 1), b.r, (0, 0, 0)))) for b in sk}
R0 = {n: (qnorm(stand[n][0][0]) if n in stand else REST[n]) for n in BONES}
T = {b.name: tuple(b.t) for b in sk}
T["base"] = tuple(stand["base"][0][1])
PARENT = {b.name: (sk[b.parent].name if b.parent >= 0 else None) for b in sk}
BASE_Y = T["base"][1]

def fk(rot, base_t=None, skel=None):
    """world rotations and joint positions for local rotations rot (bones left out: their rest)"""
    skel = skel or sk
    wq, pos = {}, {}
    for b in skel:
        rest = qnorm(ca.quat_from_mat(cm.mat_srt((1, 1, 1), b.r, (0, 0, 0))))
        q = rot.get(b.name, rest)
        if b.parent < 0:
            wq[b.name], pos[b.name] = q, tuple(b.t)
        else:
            p = skel[b.parent].name
            t = base_t if (b.name == "base" and base_t is not None) else (T[b.name] if skel is sk else tuple(b.t))
            wq[b.name] = qmul(wq[p], q)
            pos[b.name] = add(pos[p], qrot(wq[p], t))
    return wq, pos

BW, _ = fk({})                          # the bind pose: where each bone's own x axis points, and its twist
W0, P0 = fk(R0)                         # standing
XB = {n: qrot(BW[n], X) for n in BONES}
LEG1, LEG2 = T["Lfoot2"][0], T["Lfoot3"][0]
BWH = BW["head"]                        # a head held level: as it was modelled
ARM = (T["Rarm2"][0], T["Rhand"][0])    # the player's upper arm, forearm

def ik2(S, target, l1, l2, pole):
    """two bones from S toward target, bending toward pole -> (first bone's direction, second's, how far short)"""
    d = sub(target, S); dist = length(d)
    reach = min(max(dist, abs(l1 - l2) + 0.2), l1 + l2 - 0.05)
    dh = unit(d) if dist > 1e-6 else (0.0, -1.0, 0.0)
    p = sub(pole, mul(dh, dot(pole, dh)))
    p = unit(p) if length(p) > 1e-6 else (0.0, 0.0, 1.0)
    ca_ = (l1 * l1 + reach * reach - l2 * l2) / (2 * l1 * reach)
    a = math.acos(min(1.0, max(-1.0, ca_)))
    u1 = unit(add(mul(dh, math.cos(a)), mul(p, math.sin(a))))
    E = add(S, mul(u1, l1))
    u2 = unit(sub(add(S, mul(dh, reach)), E))
    return u1, u2, dist - reach

# ---- the villagers: each species' build, head, torso, arms ----
def descend(skel, names):
    ids = {b.id for b in skel if b.name in names}
    grew = True
    while grew:
        grew = False
        for b in skel:
            if b.parent in ids and b.id not in ids: ids.add(b.id); grew = True
    return ids
def pct(v, q):
    v = sorted(v); return v[min(len(v) - 1, int(q * (len(v) - 1)))]
def wpos(b): return (b.world[3], b.world[7], b.world[11])

ONLY = [c for c in os.environ.get("HUG_ONLY", "").split(",") if c]
SPECIES = {}
for path in sorted(glob.glob(ROOT + "/Npc/Normal/Model/*.bcres")):
    code = os.path.basename(path)[:3]
    if ONLY and code not in ONLY: continue
    m = cm.load(path)
    vs = m["skeleton"]
    by = {b.name: b for b in vs}
    assert [by[n].id for n in ("root", "base", "chest", "head", "feel")] == [0, 1, 2, 9, 10], code
    assert all(vs[by[n].parent].name == PARENT[n] for n in BONES), code      # (the player's bone tree)
    feel = wpos(by["feel"])
    head_ids = descend(vs, {"head"})
    cut = descend(vs, {"Larm1", "Rarm1", "head", "Lfoot1", "Rfoot1", "tail1"})
    head, trunk = [], []
    for part in m["parts"]:
        for v, w in zip(part.pos, part.weights):
            tot = sum(wt for b, wt in w)
            if tot <= 0: continue
            if sum(wt for b, wt in w if b in head_ids) / tot >= 0.6:
                head.append(sub(v, feel))
            elif sum(wt for b, wt in w if b in cut) / tot <= 0.3:
                trunk.append(v)
    s = SPECIES.setdefault(code, dict(skel=vs, model=os.path.basename(path)[:-6], models=0, head=[], trunk=[]))
    s["models"] += 1
    s["head"] += head
    s["trunk"] += trunk
for code, s in SPECIES.items():
    by = {b.name: b for b in s["skel"]}
    sh = wpos(by["Larm1"])[1]
    band = [p for p in s["trunk"] if sh - 4.0 <= p[1] <= sh + 0.5] or s["trunk"]
    s["front"] = clamp(pct([p[2] for p in band], 0.9), 2.0, 9.0)
    s["back"] = clamp(-pct([p[2] for p in band], 0.1), 2.0, 9.0)
    s["half"] = clamp(pct([abs(p[0]) for p in band], 0.9), 2.5, 9.0)
    s["arm"] = (length(by["Larm2"].t), length(by["Lhand"].t))
    s["feel_y"] = wpos(by["feel"])[1]
    s["sh_y"] = sh
    s["sh_x"] = abs(wpos(by["Larm1"])[0])
    s["BW"], s["P"] = fk({}, None, s["skel"])
    s["XB"] = {n: qrot(s["BW"][n], X) for n in BONES}
    s["head"] = [p for i, p in enumerate(s["head"]) if i % max(1, s["models"]) == 0]   # (one model's worth, about)
    s["trunk"] = [p for i, p in enumerate(s["trunk"]) if i % max(1, s["models"]) == 0]

def flip(p, D, L):
    """the villager's own space -> the player's (its root L to the player's left and D ahead, facing back), and back"""
    return (L - p[0], p[1], D - p[2])
