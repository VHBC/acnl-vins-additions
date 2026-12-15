"""The "Kiss" interaction's animations (the recomp's native/port_pet.cpp, the kiss part, and port_kiss.cpp).

Second version (the user, 2026-11-15, after the pet: the same for the kiss, which always
clipped, with better animations). The first one played a fixed lean on the player and a stock
"approach" on the villager and slid both across the ground until their middles were 20 apart: two heads 10 in radius,
with snouts, beaks and trunks on top, always ended up inside each other.

Now the kiss is worked out for the villager in front (plan(): its build and its face from the tables below, which
this script takes from every villager model; the species comes from the villager's ID at run time):

  - the two faces meet at one point: the villager's "kiss point" (the front of its snout / beak / trunk, where a ball
    the size of the player's head first touches the head coming straight at it) and a point on the player's face a
    little below its nose;
  - the "line of the kiss" through that point tilts so the heights match: the taller one bows and looks down, the
    shorter one looks up (the player also bends its knees to small villagers, and stands on its toes to tall ones).
    Each head faces the other squarely along that line, so the two heads touch there and nowhere else, and both tilt
    their heads to their own right (about that line, so the point stays put);
  - how far both lean in follows from how far apart they stand; too far: the player walks closer first, too near
    (long snouts): its animation hops back, and forward again after.

  The player rocks back a touch, leans in with the arms trailing, the villager leans to meet it, they hold the kiss
  with the eyes shut (port_kiss.cpp), come apart, and the player does a giddy double bounce on its toes while the
  villager wiggles, pleased.

Both animations are MADE AT RUN TIME (port_pet.cpp holds the same planner and pose makers as plan() / kpose() /
vkpose() below and writes their frames into the tracks of the two place holders this file makes).

Outputs:
  romfs/Vins/Anim/vins_kiss.bcres   vins_kiss_live (the player; every bone baked, the base's translation too) and
                                     vins_kissed_live (the villager; rotations only, so every species keeps its build)
  native/port_kiss_data.h            the timeline, the sizes, the species' faces, and test cases that port_pet.cpp
                                     makes again and compares at boot
  work/kiss_anim_preview.png         stick figures of a few villagers, to look at
"""
import glob, math, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import cgfx_model as cm, cgfx_anim as ca

ROOT = r"C:/Projects/acnl-outdoor-furniture/work/romfs"
OUT = sys.argv[1] if len(sys.argv) > 1 else r"C:/Projects/acnl-outdoor-furniture/mod/romfs/Vins/Anim/vins_kiss.bcres"
HEADER = r"D:/acnl-recomp/ACNLRecomp/src/core/arm/recomp/native/port_kiss_data.h"
PREVIEW = r"C:/Projects/acnl-outdoor-furniture/work/kiss_anim_preview.png"

# ---- the timeline (frames) and the sizes: port_pet.cpp gets these through the header ----
N = 108
T_IN0, T_KISS = 6, 30           # the player leans in: from, the faces meet
TV_IN0 = 10                     # the villager starts to
T_REL, T_OUT = 60, 82           # the player comes away, stands again
TV_REL, TV_OUT = 63, 88         # the villager
T_CLOSE, T_OPEN = 22, 64        # the eyes shut (port_kiss.cpp)
T_BOUNCE = 78                   # the player's giddy bounce starts
TV_HAPPY = 74                   # the villager's wiggle starts
ALPHA = 0.30                    # the player's kiss point: this far below straight ahead on its head (radians)
RP = 10.5                       # ... which is a ball this big round the joint "feel"
GAP = 0.2                       # left between the two faces
ROLL, ROLL_SWAY = 0.20, 0.05    # both tilt the head to their own right; a little more through the kiss
ROLL_SIDE = 0.8                 # the villager's kiss point may move this far sideways by its tilt, no more
LEAN_HIPS = 0.45                # the hips' share of the lean (the chest has all of it)
L_NOM, L_MIN, L_MAX, L_STEP = 0.24, 0.06, 0.36, 0.02    # how far both lean in: liked, the least, the most
FZ_MIN, FZ_NOM, FZ_MAX = -0.5, 1.5, 3.5                 # the player's weight goes this far forward with it
BOW_P, BOW_V = 0.50, 0.45       # the taller one's extra bow at most (the player's, the villager's)
VY_DOWN, VY_UP = 3.5, 1.2       # the player's knees bend to a small villager; it stands on its toes to a tall one
VY_MIN, VY_MAX, FZ_LO, FZ_HI = -5.5, 2.5, -3.0, 6.0    # what the player's maker allows itself at most
G_LO, G_HI = -0.6, 0.9          # the kiss's line: how far it may tilt (up toward the player: positive)
BACK_MAX, HOP0, HOP_T, HOP_H = 12.0, 2, 9, 2.4          # the hop back when the villager's face comes too close
STEP_FOOT = 1.5                 # the stepping foot goes this many times the weight's way
BOUNCE_H = 1.8                  # the two hops after the kiss (port_kiss.cpp takes the player back to where it stood in them)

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
N0 = (0.0, -math.sin(ALPHA), math.cos(ALPHA))       # the player's kiss point, from its head's middle (head level)

# ---- the player's skeleton and standing pose (the same as build_pet_anim.py's: port_pet_data.h has them) ----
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
XB = {n: qrot(BW[n], X) for n in ("Lfoot1", "Lfoot2", "Rfoot1", "Rfoot2")}
LEG1, LEG2 = T["Lfoot2"][0], T["Lfoot3"][0]
BWH = BW["head"]                        # a head held level: as it was modelled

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

# ---- the plan --------------------------------------------------------------------------------------------------------
def rules(L, g):
    """for the lean L and the kiss's line g: the player's lean, how far its body rises (falls), the villager's lean"""
    down, up = clamp((g - 0.25) / 0.40, 0.0, 1.0), clamp((0.15 - g) / 0.30, 0.0, 1.0)
    vdown, vup = clamp((0.10 - g) / 0.30, 0.0, 1.0), clamp((g - 0.15) / 0.35, 0.0, 1.0)
    return (L + BOW_P * down - (L + 0.04) * up, -VY_DOWN * down + VY_UP * up, L + BOW_V * vdown - (L + 0.08) * vup)

def vroll(face):
    """how far the villager tilts its head: its kiss point stays within ROLL_SIDE of the middle"""
    return clamp(ROLL_SIDE / max(abs(face[0]), 0.1), 0.08, ROLL)

def pcontact(lp, g):
    """the player's kiss point with its body leaning lp and its base where it stands: (height, how far ahead)"""
    wb = qmul(qaxis(X, LEAN_HIPS * lp), W0["base"])
    wc = qmul(qaxis(X, lp), W0["chest"])
    wh = qmul(qaxis(X, g - ALPHA), BWH)
    F = add(add(add((0.0, BASE_Y, 0.0), qrot(wb, T["chest"])), qrot(wc, T["head"])), qrot(wh, T["feel"]))
    return F[1] - RP * math.sin(g), F[2] + RP * math.cos(g)

def vcontact(geo, face, lv, g):
    """the villager's side (its own space: it faces +z, the ground at 0): geo = (base joint, chest from base, head
    from chest, feel from head (each in its parent bone's frame)), face = its kiss point from "feel" (up, ahead; head
    level) -> where the player's kiss point has to be: (height, how far ahead of the villager's root)"""
    B, Tc, Th, Tf = geo[:4]
    wb = qmul(qaxis(X, LEAN_HIPS * lv), W0["base"])
    wc = qmul(qaxis(X, lv), W0["chest"])
    wh = qmul(qaxis(X, -g), BWH)
    F = add(add(add(B, qrot(wb, Tc)), qrot(wc, Th)), qrot(wh, Tf))
    K = add(F, qrot(qaxis(X, -g), (0.0, face[0] * math.cos(vroll(face)), face[1] + GAP)))
    return K[1], K[2]

def gap_at(geo, face, L, g):
    lp, vy, lv = rules(L, g)
    return pcontact(lp, g)[0] + vy - vcontact(geo, face, lv, g)[0]

def solve_g(geo, face, L):
    """the kiss's line: tilted so both kiss points are equally high"""
    lo, hi = G_LO, G_HI
    if gap_at(geo, face, L, lo) <= 0.0: return lo
    if gap_at(geo, face, L, hi) >= 0.0: return hi
    for _ in range(22):
        mid = 0.5 * (lo + hi)
        if gap_at(geo, face, L, mid) > 0.0: lo = mid
        else: hi = mid
    return 0.5 * (lo + hi)

def plan_at(geo, face, D, k):
    """with the lean L_NOM + k steps: -> the line, the leans, the kiss point's height and how far ahead of the
    villager, how far forward the player's weight has to go"""
    L = L_NOM + L_STEP * k
    g = solve_g(geo, face, L)
    lp, vy, lv = rules(L, g)
    H, zv = vcontact(geo, face, lv, g)
    return g, lp, lv, H, zv, (D - zv) - pcontact(lp, g)[1]

def plan(geo, face, D):
    """the kiss for a villager whose root is D from the player (and facing it): -> the line's tilt, the player's
    lean, the villager's lean, the kiss point's height and how far ahead of the villager's root it is, how far the
    player walks closer first, how far it hops back"""
    k = 0
    g, lp, lv, H, zv, fz = plan_at(geo, face, D, k)
    walk = back = 0.0
    if fz > FZ_MAX:
        while fz > FZ_MAX and L_NOM + L_STEP * (k + 1) <= L_MAX + 1e-4:
            k += 1
            g, lp, lv, H, zv, fz = plan_at(geo, face, D, k)
        if fz > FZ_MAX:                                     # still too far: walk up to it and lean in as liked
            g, lp, lv, H, zv, fz = plan_at(geo, face, D, 0)
            walk = fz - FZ_NOM
    elif fz < FZ_MIN:
        while fz < FZ_MIN and L_NOM + L_STEP * (k - 1) >= L_MIN - 1e-4:
            k -= 1
            g, lp, lv, H, zv, fz = plan_at(geo, face, D, k)
        if fz < FZ_MIN: back = min(FZ_MIN - fz, BACK_MAX)
    return g, lp, lv, H, zv, walk, back

# ---- the player -----------------------------------------------------------------------------------------------------
def ktimes(f):
    """how far in the player is (0 .. 1), its rock back before, the kiss's sway, the bounce after"""
    e = smooth((f - T_IN0) / (T_KISS - T_IN0)) if f <= T_REL else 1.0 - smooth((f - T_REL) / (T_OUT - T_REL))
    ant = math.sin(math.pi * clamp(f / 12.0, 0.0, 1.0))
    sway = math.sin(math.pi * clamp((f - T_KISS) / (T_REL - T_KISS), 0.0, 1.0))
    t = clamp((f - T_BOUNCE) / (N - 6 - T_BOUNCE), 0.0, 1.0)
    bounce = abs(math.sin(2 * math.pi * t)) * (1.0 - 0.5 * t)
    return e, ant, sway, bounce

def hop(f, back):
    """the hop back (and forward again after the kiss) at frame f: how far back the body is, how high off the ground"""
    if back <= 0.0: return 0.0, 0.0
    t = clamp((f - HOP0) / HOP_T if f <= T_REL else 1.0 - (f - (T_REL + 4)) / HOP_T, 0.0, 1.0)
    return back * smooth(t), HOP_H * min(back / 4.0, 1.0) * math.sin(math.pi * t)

def retreat(f):
    """how much of the way back to where it stood the player has gone at frame f: it goes in the two hops"""
    t = clamp((f - T_BOUNCE) / (N - 6 - T_BOUNCE), 0.0, 1.0)
    return 1.2 * t if t < 0.5 else 0.6 + 0.8 * (t - 0.5)

def shifts(H, Z, g, lp, back):
    """how far the player's body rises and goes forward so its kiss point is H high and Z ahead of where it stands"""
    cy, cz = pcontact(lp, g)
    return clamp(H - cy, VY_MIN, VY_MAX), clamp(Z + back - cz, FZ_LO, FZ_HI)

def kpose(f, g, lp, vy, fz, back):
    """the player at frame f: local rotations of BONES, the base's translation"""
    e, ant, sway, bounce = ktimes(f)
    hz, hy = hop(f, back)
    lean = lp * e - 0.06 * ant * (1.0 - e) - 0.05 * bounce
    up = vy * e + BOUNCE_H * bounce
    base_t = (0.0, BASE_Y + up + hy, fz * e - 0.5 * ant * (1.0 - e) - hz)
    wb = qmul(qaxis(X, LEAN_HIPS * lean), W0["base"])
    wc = qmul(qaxis(X, lean), W0["chest"])
    wk = qmul(qmul(qaxis(X, g - ALPHA), qaxis(N0, ROLL + ROLL_SWAY * sway)), BWH)       # the head in the kiss
    wh = qmul(qaxis(Zax, -0.08 * bounce), slerp(W0["head"], wk, e))
    ww = W0["waist"]
    rot = dict(R0)
    rot["base"] = wb
    rot["chest"] = qmul(qconj(wb), wc)
    rot["head"] = qmul(qconj(wc), wh)
    rot["waist"] = qmul(qconj(wb), ww)
    for arm, sgn in (("Larm1", 1.0), ("Rarm1", -1.0)):          # the arms trail behind; out with the bounce
        wa = qmul(qaxis(X, 0.8 * lean + 0.30 * e), W0[arm])
        rot[arm] = qmul(qmul(qconj(wc), wa), qaxis(Zax, sgn * (0.10 * e + 0.25 * bounce)))
    # the legs: a half step in with the weight (the right foot), the other where it stood; on the toes when the body
    # is up; both come along in the hop
    heel = max(vy * e, 0.0)
    air = BOUNCE_H * bounce
    step = STEP_FOOT * max(fz, 0.0)
    if f <= T_REL: sp = smooth((f - T_IN0) / 12.0); moving = T_IN0 < f < T_IN0 + 12; mp = (f - T_IN0) / 12.0
    else: sp = 1.0 - smooth((f - (T_REL + 2)) / 12.0); moving = T_REL + 2 < f < T_REL + 14; mp = (f - T_REL - 2) / 12.0
    lift = 1.3 * math.sin(math.pi * mp) * min(step / 3.0, 1.0) if moving else 0.0
    wl = smooth(f / 6.0) if f <= N - 12 else 1.0 - smooth((f - (N - 12)) / 10.0)
    toes = qaxis(X, 0.30 * min((heel + air) / 1.2, 1.0))
    for side, foot in (("L", P0["Lfoot3"]), ("R", add(P0["Rfoot3"], (0.0, lift, step * sp)))):
        foot = add(foot, (0.0, 0.7 * heel + 0.85 * air + 1.3 * hy, -hz))
        hip = add(base_t, qrot(ww, T[side + "foot1"]))
        v1, v2, _ = ik2(hip, foot, LEG1, LEG2, (0.25 if side == "L" else -0.25, 0.0, 1.0))
        t1 = qmul(arc(XB[side + "foot1"], v1), BW[side + "foot1"])
        t2 = qmul(arc(XB[side + "foot2"], v2), BW[side + "foot2"])
        rot[side + "foot1"] = slerp(R0[side + "foot1"], qnorm(qmul(qconj(ww), t1)), wl)
        rot[side + "foot2"] = slerp(R0[side + "foot2"], qnorm(qmul(qconj(t1), t2)), wl)
        rot[side + "foot3"] = slerp(R0[side + "foot3"], qnorm(qmul(qconj(t2), qmul(toes, W0[side + "foot3"]))), wl)
    return rot, base_t

# ---- the villager ---------------------------------------------------------------------------------------------------
def vkpose(f, g, lv, roll):
    """the villager at frame f: local rotations of BONES"""
    ev = smooth((f - TV_IN0) / (T_KISS - TV_IN0)) if f <= TV_REL else 1.0 - smooth((f - TV_REL) / (TV_OUT - TV_REL))
    sway = math.sin(math.pi * clamp((f - T_KISS) / (T_REL - T_KISS), 0.0, 1.0))
    t = clamp((f - TV_HAPPY) / (N - 4 - TV_HAPPY), 0.0, 1.0)
    wig, lift = math.sin(4 * math.pi * t) * math.sin(math.pi * t), math.sin(math.pi * t)    # pleased: a wiggle, a lift
    lean = lv * ev - 0.04 * lift
    wb = qmul(qaxis(X, LEAN_HIPS * lean), W0["base"])
    wc = qmul(qmul(qaxis(X, lean), qaxis(Zax, 0.06 * wig)), W0["chest"])
    wk = qmul(qmul(qaxis(X, -g), qaxis(Zax, roll + ROLL_SWAY * sway)), BWH)                 # the head in the kiss
    wh = qmul(qmul(qaxis(Zax, -0.08 * wig), qaxis(X, -0.10 * lift)), slerp(W0["head"], wk, ev))
    rot = dict(R0)
    rot["base"] = wb
    rot["chest"] = qmul(qconj(wb), wc)
    rot["head"] = qmul(qconj(wc), wh)
    rot["waist"] = qmul(qconj(wb), W0["waist"])                     # the legs stay as they stood
    for arm, sgn in (("Larm1", 1.0), ("Rarm1", -1.0)):              # the arms hang, come out a little, flap after
        wa = qmul(qaxis(X, 0.5 * lean + 0.10 * ev), W0[arm])
        rot[arm] = qmul(qmul(qconj(wc), wa), qaxis(Zax, sgn * (0.12 * ev + 0.14 * lift + 0.07 * wig)))
    return rot

def tracks(seq, with_base_t):
    out = []
    for n in BONES:
        rots = []
        for rot, _ in seq:
            q = rot[n]
            if rots and sum(x * y for x, y in zip(rots[-1], q)) < 0: q = tuple(-v for v in q)   # no sign flips
            rots.append(q)
        out.append((n, rots, [bt for _, bt in seq] if (n == "base" and with_base_t) else None))
    return out

# ---- the villagers: each species' build and its face ----
def descend(skel, name):
    ids = {b.id for b in skel if b.name == name}
    grew = True
    while grew:
        grew = False
        for b in skel:
            if b.parent in ids and b.id not in ids: ids.add(b.id); grew = True
    return ids
def med(v): v = sorted(v); return v[len(v) // 2]
def clear(pts, dy):
    """how far ahead of "feel" a ball RP big, coming straight at the head at height dy, first touches it"""
    return max(p[2] - RP + math.sqrt(RP * RP - p[0] * p[0] - (p[1] - dy) ** 2) for p in pts if p[0] * p[0] + (p[1] - dy) ** 2 < RP * RP)
FACE_DY = {"rhn": -3.0}                 # (its frontmost point is its horn)
SPECIES = {}
turned = 0.0
for path in sorted(glob.glob(ROOT + "/Npc/Normal/Model/*.bcres")):
    code = os.path.basename(path)[:3]
    m = cm.load(path)
    vs = m["skeleton"]
    by = {b.name: b for b in vs}
    assert [by[n].id for n in ("root", "base", "chest", "head", "feel")] == [0, 1, 2, 9, 10], code
    feel = (by["feel"].world[3], by["feel"].world[7], by["feel"].world[11])
    ids = descend(vs, "head")
    pts = [(v[0] - feel[0], v[1] - feel[1], v[2] - feel[2]) for part in m["parts"] for v, w in zip(part.pos, part.weights)
           if sum(wt for b, wt in w if b in ids) >= 0.6]
    front = max((p for p in pts if abs(p[0]) <= 3.0), key=lambda p: p[2])
    vq, _ = fk({}, None, vs)
    turned = max(turned, max(abs(a - b) for a, b in zip(vq["head"], BWH)), max(abs(a - b) for a, b in zip(vq["chest"], BW["chest"])))
    s = SPECIES.setdefault(code, dict(skel=vs, geo=(tuple(by["base"].t), tuple(by["chest"].t), tuple(by["head"].t), tuple(by["feel"].t)),
                                      pts=pts, all=[], fronts=[], mid=feel[1]))
    s["all"].append(pts); s["fronts"].append(front[1])
    here = (tuple(by["base"].t), tuple(by["chest"].t), tuple(by["head"].t), tuple(by["feel"].t))
    s["spread"] = max(s.get("spread", 0.0), max(abs(a - b) for u, v in zip(here, s["geo"]) for a, b in zip(u, v)))
print(f"the villagers' bind pose differs from the player's by at most {turned:.2g} (head, chest: quaternion parts)")
assert turned < 0.03          # (a degree or so on a few species)
for code, s in SPECIES.items():
    dy = FACE_DY.get(code, clamp(med(s["fronts"]), -7.0, 1.0))
    s["face"] = (dy, max(clear(p, dy) for p in s["all"]))
print(f"within a species the joints differ by at most {max(v['spread'] for v in SPECIES.values()):.3g}")
print(f"{len(SPECIES)} species; faces (the kiss point from the head's middle: up, ahead):")
print("  " + "  ".join(f"{c} {v['face'][0]:+.1f} {v['face'][1]:.1f}" for c, v in SPECIES.items()))
FACE_ANY = (-1.5, 13.0)
CAT = SPECIES["cat"]["geo"]

print("the plan per species, the villager 34 / 38 from the player: the line, the leans (player, villager), the point's height, "
      "the necks (player, villager), walk in, hop back")
for code, v in SPECIES.items():
    row = []
    for D in (34.0, 38.0):
        g, lp, lv, H, zv, w, b = plan(v["geo"], v["face"], D)
        vy, fz = shifts(H, D - w - zv, g, lp, b)
        row.append(f"g {g:+.2f} lean {lp:+.2f} {lv:+.2f} H {H:4.1f} necks {g - ALPHA - lp:+.2f} {-g - lv:+.2f} up {vy:+.1f} fwd {fz:+.1f} walk {w:4.1f} back {b:4.1f}")
    print(f"  {code} (middle {v['mid']:4.1f}): " + " | ".join(row))

def case(code, D):
    """everything for one villager D away: the player's frames, the villager's, D after the walk, ..."""
    v = SPECIES[code]
    g, lp, lv, H, zv, w, b = plan(v["geo"], v["face"], D)
    vy, fz = shifts(H, D - w - zv, g, lp, b)
    return dict(label=f"{code} {D:.0f}", frames=[kpose(f, g, lp, vy, fz, b) for f in range(N + 1)],
                vframes=[vkpose(f, g, lv, vroll(v["face"])) for f in range(N + 1)], D=D - w, skel=v["skel"], pts=v["pts"],
                face=v["face"], g=g)
sheets = [case(c, d) for c, d in (("mus", 36.0), ("ham", 36.0), ("cat", 36.0), ("cat", 30.0), ("cat", 46.0), ("der", 36.0), ("wol", 36.0),
                                  ("ant", 36.0), ("gor", 36.0), ("bea", 36.0), ("elp", 36.0))]

g, lp, lv, H, zv, w, b = plan(CAT, SPECIES["cat"]["face"], 36.0)
vy, fz = shifts(H, 36.0 - w - zv, g, lp, b)
anims = [dict(name="vins_kiss_live", frames=N, loop=False, tracks=tracks([kpose(f, g, lp, vy, fz, b) for f in range(N + 1)], True)),
         dict(name="vins_kissed_live", frames=N, loop=False,
              tracks=tracks([(vkpose(f, g, lv, vroll(SPECIES["cat"]["face"])), None) for f in range(N + 1)], False))]
data = ca.write(anims)
os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, "wb").write(data)
print(f"wrote {OUT}: {len(data)} bytes, 2 animations of {N} frames, {len(BONES)} bones")

# ---- the header for port_pet.cpp ----
def fl(v):
    t = f"{v:.9g}"
    return (t if ("." in t or "e" in t) else t + ".0") + "f"
def fq(q): return "{" + ", ".join(fl(v) for v in q) + "}"
def fv(v): return "{" + ", ".join(fl(x) for x in v) + "}"
TESTS = [("cat", 36.0), ("mus", 46.0), ("elp", 30.0), ("bea", 36.0)]       # as it stands, walking in, hopping back, bowing
TEST_FRAMES = [0, 5, 12, 20, 30, 45, 60, 66, 75, 84, 92, 100, 108]
plans = [plan(SPECIES[c]["geo"], SPECIES[c]["face"], d) for c, d in TESTS]
ins = []
for (c, d), p in zip(TESTS, plans):
    g, lp, lv, H, zv, w, b = p
    vy, fz = shifts(H, d - w - zv, g, lp, b)
    ins.append((H, d - w - zv, g, lp, b, vy, fz, lv, vroll(SPECIES[c]["face"])))
h = ["// GENERATED by the mod's tools/build_kiss_anim.py (C:/Projects/acnl-outdoor-furniture): do not edit.",
     "// The kiss's timeline and sizes, the species' faces, and test cases that port_pet.cpp (that script's planner and",
     "// pose makers in C++) makes again and compares. The skeleton and the standing pose: port_pet_data.h.",
     "#pragma once", "", "namespace Native::Port::KissData {", "",
     f"constexpr int N = {N}, T_IN0 = {T_IN0}, T_KISS = {T_KISS}, TV_IN0 = {TV_IN0}, T_REL = {T_REL}, T_OUT = {T_OUT}, TV_REL = {TV_REL}, "
     f"TV_OUT = {TV_OUT}, T_CLOSE = {T_CLOSE}, T_OPEN = {T_OPEN}, T_BOUNCE = {T_BOUNCE}, TV_HAPPY = {TV_HAPPY}, HOP0 = {HOP0}, HOP_T = {HOP_T};",
     f"constexpr float ALPHA = {ALPHA}f, RP = {RP}f, GAP = {GAP}f, ROLL = {ROLL}f, ROLL_SWAY = {ROLL_SWAY}f, ROLL_SIDE = {ROLL_SIDE}f, "
     f"LEAN_HIPS = {LEAN_HIPS}f, L_NOM = {L_NOM}f, L_MIN = {L_MIN}f, L_MAX = {L_MAX}f, L_STEP = {L_STEP}f;",
     f"constexpr float FZ_MIN = {FZ_MIN}f, FZ_NOM = {FZ_NOM}f, FZ_MAX = {FZ_MAX}f, BOW_P = {BOW_P}f, BOW_V = {BOW_V}f, VY_DOWN = {VY_DOWN}f, "
     f"VY_UP = {VY_UP}f, VY_MIN = {VY_MIN}f, VY_MAX = {VY_MAX}f, FZ_LO = {FZ_LO}f, FZ_HI = {FZ_HI}f, G_LO = {G_LO}f, G_HI = {G_HI}f;",
     f"constexpr float BACK_MAX = {BACK_MAX}f, HOP_H = {HOP_H}f, STEP_FOOT = {STEP_FOOT}f, BOUNCE_H = {BOUNCE_H}f;",
     f"inline const float FEEL_T[3] = {fv(T['feel'])};        // the player's \"feel\" from its head joint",
     "", "// the face: the kiss point from the head's middle (the joint \"feel\"), head level: up, ahead; by the model's code",
     f"constexpr int FACES = {len(SPECIES)};",
     "inline const char* const FACE_CODE[FACES] = {" + ", ".join(f'"{c}"' for c in SPECIES) + "};",
     "inline const float FACE[FACES][2] = {" + ", ".join(fv(v["face"]) for v in SPECIES.values()) + "};",
     f"inline const float FACE_ANY[2] = {fv(FACE_ANY)};",
     "", "// the build: the joints as modelled (base from the root; chest, head, feel each from its parent, in its frame). The",
     "// game's joint matrices cannot be asked: outdoors they are not in the world's space (the user's log, 2026-11-15)",
     "inline const float GEO[FACES][12] = {" + ", ".join("{" + ", ".join(fl(x) for part in v["geo"] for x in part) + "}" for v in SPECIES.values()) + "};",
     "", "// the plan's tests: a villager's joints (base; chest, head, feel each from its parent), its face, how far away;",
     "// -> the line, the player's lean, the villager's, the kiss point's height, how far ahead of the villager, the walk",
     "// in, the hop back",
     f"constexpr int TESTS = {len(TESTS)}, TEST_COUNT = {len(TEST_FRAMES)};",
     "inline const float TEST_GEO[TESTS][15] = {"
     + ", ".join("{" + ", ".join(fl(x) for part in SPECIES[c]["geo"] for x in part) + ", " + fl(SPECIES[c]["face"][0]) + ", "
                 + fl(SPECIES[c]["face"][1]) + ", " + fl(d) + "}" for c, d in TESTS) + "};",
     "inline const float TEST_PLAN[TESTS][7] = {" + ", ".join(fv(p) for p in plans) + "};",
     "", "// the makers' tests: the point's height, how far ahead of the player, the line, the player's lean, the hop back,",
     "// the body's rise and way forward solved for them; the villager's lean, its head's tilt",
     "inline const float TEST_IN[TESTS][9] = {" + ", ".join(fv(i) for i in ins) + "};",
     "inline const int TEST_FRAME[TEST_COUNT] = {" + ", ".join(str(f) for f in TEST_FRAMES) + "};",
     "inline const float TEST_ROT[TESTS][TEST_COUNT][16][4] = {"]
for i in ins:
    h.append("    {")
    for f in TEST_FRAMES:
        h.append("        {" + ", ".join(fq(kpose(f, i[2], i[3], i[5], i[6], i[4])[0][b]) for b in BONES) + "},")
    h.append("    },")
h += ["};", "inline const float TEST_BASE[TESTS][TEST_COUNT][3] = {"
      + ", ".join("{" + ", ".join(fv(kpose(f, i[2], i[3], i[5], i[6], i[4])[1]) for f in TEST_FRAMES) + "}" for i in ins) + "};",
      "inline const float TEST_VROT[TESTS][TEST_COUNT][16][4] = {"]
for i in ins:
    h.append("    {")
    for f in TEST_FRAMES:
        h.append("        {" + ", ".join(fq(vkpose(f, i[2], i[7], i[8])[b]) for b in BONES) + "},")
    h.append("    },")
h += ["};", "", "} // namespace Native::Port::KissData", ""]
open(HEADER, "w", newline="\n").write("\n".join(h))
print("wrote", HEADER)

# ---- a picture to look at: side views (the player faces right, the villager faces it), and how close the villager's
#      real head (every vertex of its mesh) comes to the player's head ----
def posed(c_, f):
    wq, pos = fk(c_["frames"][f][0], c_["frames"][f][1])
    vq, vp = fk(c_["vframes"][f], None, c_["skel"])
    turn = qmul(vq["head"], qconj(BWH))
    head = [add(vp["feel"], qrot(turn, p)) for p in c_["pts"]]
    flip = lambda p: (-p[0], p[1], c_["D"] - p[2])                     # the villager, in the player's space
    return wq, pos, {k: flip(p) for k, p in vp.items()}, [flip(p) for p in head], flip(add(vp["feel"], qrot(turn, (0.0, c_["face"][0], c_["face"][1]))))
for c_ in sheets:
    worst, held = 1e9, []
    for f in range(N + 1):
        wq, pos, vp, head, kp = posed(c_, f)
        d = min(length(sub(p, pos["feel"])) for p in head) - RP
        worst = min(worst, d)
        if T_KISS <= f <= T_REL: held.append(d)
    print(f"  {c_['label']}: line {c_['g']:+.2f}; the villager's head comes within {worst:.2f} of the player's (in the kiss: {min(held):.2f} .. {max(held):.2f})")
try:
    from PIL import Image, ImageDraw
    SHOW = [0, 8, 16, 23, 30, 45, 60, 68, 76, 84, 92, 100, 108]
    CH, CW, S = 190, 200, 2.6
    img = Image.new("RGB", (CW * len(SHOW), CH * len(sheets)), (250, 246, 232))
    d = ImageDraw.Draw(img)
    LINKS = [(b.name, PARENT[b.name]) for b in sk if b.parent >= 0]
    for r, c_ in enumerate(sheets):
        vlinks = [(b.name, c_["skel"][b.parent].name) for b in c_["skel"] if b.parent >= 0]
        for c, f in enumerate(SHOW):
            wq, pos, vp, head, kp = posed(c_, f)
            ox, oy = c * CW + 30, r * CH + CH - 12
            def pt(p): return (ox + p[2] * S, oy - p[1] * S)
            d.line([(c * CW, oy), (c * CW + CW, oy)], fill=(170, 150, 120))
            for p in head:
                if abs(p[0]) <= 4.0:
                    x, y = pt(p); d.point((x, y), fill=(225, 170, 195))
            x, y = pt(pos["feel"]); rr = RP * S
            d.ellipse([x - rr, y - rr, x + rr, y + rr], outline=(120, 150, 210), width=2)
            for a, b in vlinks:
                d.line([pt(vp[a]), pt(vp[b])], fill=(170, 90, 130), width=2)
            for a, b in LINKS:
                col = (60, 60, 90)
                if a in ("Rarm1", "Rarm2", "Rhand"): col = (210, 60, 60)
                if a in ("Larm1", "Larm2", "Lhand"): col = (230, 150, 40)
                if a.startswith("Rfoot"): col = (40, 130, 60)
                if a.startswith("Lfoot"): col = (40, 90, 170)
                d.line([pt(pos[a]), pt(pos[b])], fill=col, width=2)
            d.line([pt(vp["feel"]), pt(kp)], fill=(150, 40, 90), width=1)
            x, y = pt(kp); d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(220, 30, 60))
            d.text((c * CW + 3, r * CH + 2), f"{c_['label']} f{f}" if c == 0 else f"f{f}", fill=(90, 60, 30))
    img.save(PREVIEW)
    print("preview:", PREVIEW)
except ImportError:
    pass
