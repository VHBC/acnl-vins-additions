"""The "Pet" interaction's animations (the recomp's native/port_pet.cpp and port_kiss.cpp, pet).

Third version (the user, 2026-11-15, with two clips: it only looked right against the smallest
species; otherwise it clipped and looked more like a kiss). What the clips and the model files showed:

  - the villagers' joint "feel" is the MIDDLE of the head, not its top (the second version aimed the palm at it:
    into the face). Heads are balls about 10 across the radius, like the player's own (27.6 to 47.7 above the ground);
  - the player's shoulder is 25.4 high and the arm 13.5 long: it cannot reach over a head whose top is 40 to 57 high,
    and leaning in to try puts the player's own big head in the villager's face (the "kiss").

So the villager now OFFERS its head: it bows (hips, chest, neck), which brings the top of its head down to about the
player's shoulder height and toward the player, and the player, standing upright with the head back, lays a hand on it
with a bent arm and ruffles it. How deep the bow is and where the hand goes are worked out for the villager in front
(plan(): its joints measured at run time, its skull's size from the table below) so nothing has to be reached for:

  the villager bows; the player turns the shoulder in a little, shifts its weight (a half step in, or back when the
  head comes close), raises the hand round the hip, hovers, lays it on, ruffles three times (the wrist trailing, the
  villager's head bobbing and rocking under it), lifts off; the villager comes up with a pleased wiggle.

Both animations are MADE AT RUN TIME (port_pet.cpp holds the same pose makers as pose() / vpose() below and writes
their frames into the tracks of the two place holders this file makes). With a tool in the right hand the player's
frames are mirrored: the free left hand does it.

Outputs:
  romfs/Vins/Anim/vins_pet.bcres    vins_pet_live (the player; every bone baked, the base's translation too) and
                                     vins_petted_live (the villager; rotations only, so every species keeps its build)
  native/port_pet_data.h             the timeline, the player's skeleton and standing pose, the skulls' sizes, and
                                     test cases that port_pet.cpp makes again and compares at boot
  work/pet_anim_preview.png          stick figures of a few villagers, to look at
"""
import glob, math, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import cgfx_model as cm, cgfx_anim as ca

ROOT = r"C:/Projects/acnl-outdoor-furniture/work/romfs"
OUT = sys.argv[1] if len(sys.argv) > 1 else r"C:/Projects/acnl-outdoor-furniture/mod/romfs/Vins/Anim/vins_pet.bcres"
HEADER = r"D:/acnl-recomp/ACNLRecomp/src/core/arm/recomp/native/port_pet_data.h"
PREVIEW = r"C:/Projects/acnl-outdoor-furniture/work/pet_anim_preview.png"

# ---- the timeline (frames) and the sizes: port_pet.cpp gets these through the header ----
N = 96
T_IN = 16                       # the player's body is in its stance
T_BOW0, T_BOW1 = 2, 18          # the villager bows
T_HOVER, T_ON = 20, 26          # the hand over the head, on it
T_OFF = 68                      # the ruffles end
T_LIFT = 76                     # the hand is off again
T_RISE0, T_RISE1 = 72, 90       # the villager comes up
T_OUT0, T_OUT1 = 74, 92         # the player's body goes back to standing
STROKES, STROKE_AMP = 3, 2.2
PALM = 1.9                      # the palm's middle, past the wrist
ARM = 6.75                      # each arm bone
SHIFT, SHIFT_DROP, STEP_FOOT = 3.0, 0.4, 1.7    # the weight shift: hips forward, down; the foot = 1.7 x the hips
LEAN, YAW = 0.03, 0.45                          # radians: the chest forward, the patting shoulder turned in
Z_NEAR, COMFORT, STRETCH = 11.5, 11.8, 13.0       # the palm no nearer than Z_NEAR ahead; shoulder to wrist: easy, the limit
BOW_HIPS, BOW_CHEST, BOW_HEAD = 0.26, 0.30, 0.44    # the villager's bow at depth 1 (radians)
S_MIN, S_MAX = 0.8, 1.5                             # its depth: the least, the most
PHI, PHI_MAX = 0.95, 1.45       # the palm rests this far round from straight above, toward the player; at most
H_GOOD, H_HIGH = 30.0, 32.0     # a palm up to this high is easy; higher than this it goes further round instead
HEAD_R, HEAD_Y, HEAD_FWD = 10.6, 37.4, 1.5      # the player's own head: a ball this big, its middle this high / ahead
GAP = 3.0                       # the two heads stay this far apart
BACK_MAX, HOP0, HOP_T, HOP_H = 10.0, 2, 9, 2.4  # the hop back when the bow comes too close: how far at most, from
                                                # which frame, how many frames, how high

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

# ---- the player's skeleton and standing pose (villagers play the same animations: the same bones and standing pose,
#      their own sizes) ----
sk = cm.load(ROOT + "/Player/sklt_mdl/Common.bcres")["skeleton"]
stand = ca.read_anim(ROOT + "/HumanAnim/humanAnimCommon.bcres", "nml_wait1", sk)["bones"]
BONES = ["base", "chest", "Larm1", "Larm2", "Lhand", "Rarm1", "Rarm2", "Rhand", "head", "waist",
         "Lfoot1", "Lfoot2", "Lfoot3", "Rfoot1", "Rfoot2", "Rfoot3"]    # the tracks, in this order: parents first
REST = {b.name: qnorm(ca.quat_from_mat(cm.mat_srt((1, 1, 1), b.r, (0, 0, 0)))) for b in sk}
R0 = {n: (qnorm(stand[n][0][0]) if n in stand else REST[n]) for n in BONES}
T = {b.name: tuple(b.t) for b in sk}
T["base"] = tuple(stand["base"][0][1])
PARENT = {b.name: (sk[b.parent].name if b.parent >= 0 else None) for b in sk}
assert all(PARENT[b] == "root" or BONES.index(PARENT[b]) < i for i, b in enumerate(BONES))
assert max(abs(v) for v in REST["root"][:3]) < 1e-6
MIRROR = {b: ("R" + b[1:] if b[0] == "L" and b[1:] in ("arm1", "arm2", "hand", "foot1", "foot2", "foot3") else
              "L" + b[1:] if b[0] == "R" and b[1:] in ("arm1", "arm2", "hand", "foot1", "foot2", "foot3") else b) for b in BONES}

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
XB = {n: qrot(BW[n], X) for n in ("Rarm1", "Rarm2", "Lfoot1", "Lfoot2", "Rfoot1", "Rfoot2")}
LEG1, LEG2 = T["Lfoot2"][0], T["Lfoot3"][0]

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

def strokes(f):
    """the ruffle at frame f: where in its swing (-1..1), how fast (-1..1)"""
    if not (T_ON <= f <= T_OFF): return 0.0, 0.0
    ph = (f - T_ON) / (T_OFF - T_ON)
    return math.sin(2 * math.pi * STROKES * ph), math.cos(2 * math.pi * STROKES * ph)

# ---- the villager ---------------------------------------------------------------------------------------------------
def vtrunk(f, s):
    """the villager's bow of depth s at frame f (f None: held, still): world rotations of base / chest / head"""
    if f is None: on, st, after = 1.0, 0.0, 0.0
    else:
        on = smooth((f - T_BOW0) / (T_BOW1 - T_BOW0)) if f <= T_RISE0 else 1.0 - smooth((f - T_RISE0) / (T_RISE1 - T_RISE0))
        st = strokes(f)[0]
        after = math.sin(math.pi * clamp((f - (T_RISE1 - 8)) / 14.0, 0.0, 1.0))        # a pleased lift at the end
    ab, ac = BOW_HIPS * s * on, BOW_CHEST * s * on
    ah = BOW_HEAD * s * on + 0.05 * st - 0.10 * after
    wb = qmul(qaxis(X, ab), W0["base"])
    wc = qmul(qmul(qaxis(X, ab + ac), qaxis(Zax, 0.04 * st)), W0["chest"])
    wh = qmul(qmul(qaxis(X, ab + ac + ah), qaxis(Zax, -0.07 * st)), W0["head"])
    return wb, wc, wh, on, st, after

def vpose(f, s):
    """the villager at frame f: local rotations of BONES"""
    wb, wc, wh, on, st, after = vtrunk(f, s)
    rot = dict(R0)
    rot["base"] = wb
    rot["chest"] = qmul(qconj(wb), wc)
    rot["head"] = qmul(qconj(wc), wh)
    rot["waist"] = qmul(qconj(wb), W0["waist"])                     # the legs stay as they stood
    lean = (BOW_HIPS + BOW_CHEST) * s * on
    for arm, sgn in (("Larm1", 1.0), ("Rarm1", -1.0)):              # the arms hang (they follow the bow only partly),
        wa = qmul(qaxis(X, 0.35 * lean), W0[arm])                   # come out a little and flap with the ruffles
        rot[arm] = qmul(qmul(qconj(wc), wa), qaxis(Zax, sgn * (0.10 * on + 0.07 * st + 0.14 * after)))
    return rot

def vhead(geo, s, round_):
    """where the bow of depth s puts the head (the villager's own space: it faces +z, the ground at 0):
    geo = (base joint, chest from base, head from chest, feel from head (each in its parent bone's frame), skull radius)
    -> the head's middle, the spot the palm rests on (round_ from straight above toward the front, no further than
    the top of the head has turned), how far round that is"""
    B, Tc, Th, Tf, R = geo
    wb, wc, wh, _, _, _ = vtrunk(None, s)
    F = add(add(add(B, qrot(wb, Tc)), qrot(wc, Th)), qrot(wh, Tf))
    phi = min((BOW_HIPS + BOW_CHEST + BOW_HEAD) * s, round_)
    K = add(F, (0.0, R * math.cos(phi), R * math.sin(phi)))
    return F, K, phi

# ---- the player -----------------------------------------------------------------------------------------------------
def body(u, e, st, H, Z):
    """the trunk for the weight shift u (0 .. 1 forward), how much the body takes part (e) and the ruffle (st):
    -> base translation, world rotations of base / chest / head / waist"""
    base_t = (0.0, T["base"][1] - SHIFT_DROP * u * e - 0.2 * e * st * st, SHIFT * u * e)
    lean = LEAN * e
    wb = qmul(qaxis(X, 0.5 * lean), W0["base"])
    wc = qmul(qmul(qaxis(Y, YAW * e + 0.03 * st), qaxis(X, lean)), qmul(qaxis(Zax, 0.03 * st), W0["chest"]))
    nod = clamp(math.atan2(HEAD_Y - H, max(Z, 4.0)) * 0.3, 0.0, 0.12)      # it looks at its hand; the head stays back
    wh = qmul(qmul(qaxis(Y, 0.12 * e), qaxis(X, nod * e)), qmul(qaxis(Zax, 0.04 * st * e), W0["head"]))
    return base_t, wb, wc, wh, W0["waist"]

def hop(f, back):
    """the hop back (and forward again at the end) at frame f: how far back the body is, how high off the ground"""
    if back <= 0.0: return 0.0, 0.0
    t = clamp((f - HOP0) / HOP_T if f <= T_OUT0 else 1.0 - (f - (T_OUT0 + 2)) / HOP_T, 0.0, 1.0)
    return back * smooth(t), HOP_H * min(back / 4.0, 1.0) * math.sin(math.pi * t)

def shoulder(base_t, wb, wc):
    chest = add(base_t, qrot(wb, T["chest"]))
    return add(chest, qrot(wc, T["Rarm1"]))

def contact(H, Z, phi):
    """where the palm rests, where it hovers before, which way the fingers point, which way is off the head"""
    n = (0.0, math.cos(phi), -math.sin(phi))
    tan = (0.0, math.sin(phi), math.cos(phi))
    on = add((-0.8, H, Z), mul(n, 0.5))
    hover = add(add(on, mul(n, 3.2)), mul(tan, -1.0))
    return on, hover, tan, n

def far(H, Z, phi, u):
    """shoulder to wrist with the palm on the head and the body at u: at rest, and at the ruffle's far end"""
    on, _, tan, _ = contact(H, Z, phi)
    base_t, wb, wc, _, _ = body(u, 1.0, 0.0, H, Z)
    S = shoulder(base_t, wb, wc)
    wrist = sub(on, mul(unit(add(tan, (0.15, 0.0, 0.0))), PALM))
    return length(sub(wrist, S)), max(length(sub(add(wrist, mul(tan, k * STROKE_AMP)), S)) for k in (-1.0, 1.0))

def solve_u(H, Z, phi):
    """the weight shift forward: as far as the arm needs"""
    k = 0
    while k < 20:
        d, df = far(H, Z, phi, 0.05 * k)
        if d <= COMFORT and df <= STRETCH: break
        k += 1
    return 0.05 * k

def reach(H, phi, u):
    """how far ahead a spot H high may be for the arm to be easy with the body at u"""
    z = 30.0
    while z > 4.0:
        d, df = far(H, z, phi, u)
        if d <= COMFORT and df <= STRETCH: break
        z -= 0.25
    return z

def plan(geo, D):
    """the pat for a villager whose root is D from the player (and facing it): -> the bow's depth, how far round the
    palm rests, its height, how far ahead of the player, how far the player walks closer first, how far it hops back"""
    k = 0
    while True:
        s = S_MIN + 0.05 * k
        F, K, phi = vhead(geo, s, PHI)
        if K[1] <= H_GOOD or s >= S_MAX - 1e-4: break
        k += 1
    j = 0
    while K[1] > H_HIGH and PHI + 0.05 * (j + 1) <= PHI_MAX + 1e-4:        # still high: the palm further round
        j += 1
        F, K, phi = vhead(geo, s, PHI + 0.05 * j)
    R, H, Z = geo[4], K[1], D - K[2]
    room = (R + HEAD_R + GAP) ** 2 - (HEAD_Y - F[1]) ** 2                   # the heads GAP apart: the spot this far ahead
    need = HEAD_FWD + (math.sqrt(room) if room > 0 else 0.0) - R * math.sin(phi)
    lo = max(Z_NEAR, min(need, reach(H, phi, 0.5)))
    hi = max(reach(H, phi, 0.6), lo)
    walk = back = 0.0
    if Z > hi:
        walk = Z - max(lo, min(reach(H, phi, 0.15), hi))
        if walk < 1.0: walk = 0.0
    elif Z < lo - 0.75:
        back = min(lo - Z, BACK_MAX)
    return s, phi, H, Z, walk, back

def pose(f, H, Z, phi, u, back):
    """the player at frame f: local rotations of BONES, the base's translation (the right hand pats). The palm's spot
    is H high and Z ahead of where the player stands; back: it hops that far back first, and forward again after"""
    e = smooth(f / T_IN) if f <= T_OUT0 else 1.0 - smooth((f - T_OUT0) / (T_OUT1 - T_OUT0))
    st, vel = strokes(f)
    hz, hy = hop(f, back)
    base_t, wb, wc, wh, ww = body(u, e, st, H, Z + back)
    base_t = add(base_t, (0.0, hy, -hz))
    rot = dict(R0)
    rot["base"] = wb
    rot["chest"] = qmul(qconj(wb), wc)
    rot["head"] = qmul(qconj(wc), wh)
    rot["waist"] = qmul(qconj(wb), ww)
    # the other arm hangs, a little back, and swings with the ruffles
    wl = qmul(qaxis(X, -0.12 * e + 0.05 * st), W0["Larm1"])
    rot["Larm1"] = qmul(qconj(wc), wl)
    # the palm
    on, hover, tan, n = contact(H, Z, phi)
    hand = unit(add(add(tan, (0.15, 0.0, 0.0)), mul(n, -0.22 * vel)))        # the wrist trails each ruffle
    if f <= T_HOVER: palm = hover
    elif f <= T_ON: palm = lerp(hover, on, smooth((f - T_HOVER) / (T_ON - T_HOVER)))
    elif f <= T_OFF: palm = add(add(on, mul(tan, -STROKE_AMP * st)), add((0.5 * vel, 0.0, 0.0), mul(n, 0.3 * st * st)))
    elif f <= T_LIFT: palm = lerp(on, hover, smooth((f - T_OFF) / (T_LIFT - T_OFF)))
    else: palm = hover
    wrist = sub(palm, mul(hand, PALM))
    idle = add(P0["Rhand"], (0.0, hy, -hz))
    k = smooth(f / T_HOVER) if f < T_HOVER else (1.0 - smooth((f - T_LIFT) / (N - 2 - T_LIFT)) if f > T_LIFT else 1.0)
    if k < 1.0:                                                    # up from / down to the hanging hand, round the hip
        mid = (idle[0] - 2.0, (idle[1] + wrist[1]) * 0.5, wrist[2] * 0.6)
        wrist = lerp(lerp(idle, mid, k), lerp(mid, wrist, k), k)
    S = shoulder(base_t, wb, wc)
    u1, u2, miss = ik2(S, wrist, ARM, ARM, (-0.75, -1.0, -0.15))
    w1 = qmul(arc(XB["Rarm1"], u1), BW["Rarm1"])
    w2 = qmul(arc(XB["Rarm2"], u2), BW["Rarm2"])
    w3 = qmul(arc(u2, hand), qmul(w2, REST["Rhand"]))
    wa = smooth(f / 10.0) if f <= T_LIFT else 1.0 - smooth((f - (N - 14)) / 12.0)
    rot["Rarm1"] = slerp(R0["Rarm1"], qnorm(qmul(qconj(wc), w1)), wa)
    rot["Rarm2"] = slerp(R0["Rarm2"], qnorm(qmul(qconj(w1), w2)), wa)
    rot["Rhand"] = slerp(R0["Rhand"], qnorm(qmul(qconj(w2), w3)), wa)
    # the legs: a half step in with the weight (the right foot), the other where it stood; both come along in the hop
    if f <= T_OUT0: sp = smooth((f - 2) / 12.0); moving = 2 < f < 14; mp = (f - 2) / 12.0
    else: sp = 1.0 - smooth((f - (T_OUT0 + 2)) / 12.0); moving = T_OUT0 + 2 < f < T_OUT0 + 14; mp = (f - T_OUT0 - 2) / 12.0
    fz = STEP_FOOT * SHIFT * u * sp
    lift = 1.3 * math.sin(math.pi * mp) * u if moving else 0.0
    for side, foot in (("L", P0["Lfoot3"]), ("R", add(P0["Rfoot3"], (0.0, lift, fz)))):
        foot = add(foot, (0.0, 1.3 * hy, -hz))
        hip = add(base_t, qrot(ww, T[side + "foot1"]))
        v1, v2, _ = ik2(hip, foot, LEG1, LEG2, (0.25 if side == "L" else -0.25, 0.0, 1.0))
        t1 = qmul(arc(XB[side + "foot1"], v1), BW[side + "foot1"])
        t2 = qmul(arc(XB[side + "foot2"], v2), BW[side + "foot2"])
        rot[side + "foot1"] = slerp(R0[side + "foot1"], qnorm(qmul(qconj(ww), t1)), e)
        rot[side + "foot2"] = slerp(R0[side + "foot2"], qnorm(qmul(qconj(t1), t2)), e)
        rot[side + "foot3"] = slerp(R0[side + "foot3"], qnorm(qmul(qconj(t2), W0[side + "foot3"])), e)
    return rot, base_t, (miss if T_ON <= f <= T_OFF else 0.0)

def mirrored(rot, base_t):
    """the same pose with left and right swapped (the left hand pats): every bone's turn away from standing, mirrored
    and given to its partner"""
    w = {}
    for b in BONES:
        w[b] = qmul(w[PARENT[b]], rot[b]) if PARENT[b] != "root" else rot[b]
    wm = {}
    for b in BONES:
        d = qmul(w[b], qconj(W0[b]))
        wm[MIRROR[b]] = qmul((d[0], -d[1], -d[2], d[3]), W0[MIRROR[b]])
    out = {}
    for b in BONES:
        out[b] = qnorm(qmul(qconj(wm[PARENT[b]]), wm[b]) if PARENT[b] != "root" else wm[b])
    return out, (-base_t[0], base_t[1], base_t[2])

def make(H, Z, phi, back=0.0, left=False):
    u = solve_u(H, Z + back, phi)
    frames, miss = [], 0.0
    for f in range(N + 1):
        rot, bt, m = pose(f, H, Z, phi, u, back)
        if left: rot, bt = mirrored(rot, bt)
        frames.append((rot, bt)); miss = max(miss, m)
    return frames, u, miss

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

# ---- the walk's speed (nml_walk1): how far the body goes while a foot is on the ground ----
walk = ca.read_anim(ROOT + "/HumanAnim/humanAnimCommon.bcres", "nml_walk1", sk)
wn = int(walk["frames"])
zs = []
for f in range(wn + 1):
    r = {n: qnorm(walk["bones"][n][f][0]) for n in walk["bones"] if n in T and n != "root"}
    bt = walk["bones"]["base"][f][1]
    _, p = fk(r, bt)
    zs.append(p["Lfoot3"][2] - p["base"][2])
WALK_SPEED = 2.0 * (max(zs) - min(zs)) / wn
print(f"nml_walk1: {wn} frames, a foot swings {max(zs) - min(zs):.2f}: {WALK_SPEED:.3f} a frame")

# ---- the villagers: each species' build (for the pictures and the table below) and its skull ----
SPECIES = {}
OVER = {"rbt": 10.3, "mus": 10.5, "mnk": 11.0, "rhn": 11.0, "flg": 7.5}    # ears / a horn / a tuft / eyes on the midline
def descend(skel, name):
    ids = {b.id for b in skel if b.name == name}
    grew = True
    while grew:
        grew = False
        for b in skel:
            if b.parent in ids and b.id not in ids: ids.add(b.id); grew = True
    return ids
for path in sorted(glob.glob(ROOT + "/Npc/Normal/Model/*.bcres")):
    code = os.path.basename(path)[:3]
    if code in SPECIES: continue
    m = cm.load(path)
    vs = m["skeleton"]
    by = {b.name: b for b in vs}
    assert [by[n].id for n in ("root", "base", "chest", "head", "feel")] == [0, 1, 2, 9, 10], code
    feel = (by["feel"].world[3], by["feel"].world[7], by["feel"].world[11])
    ids, top = descend(vs, "head"), 0.0
    for part in m["parts"]:
        for v, w in zip(part.pos, part.weights):
            if sum(wt for b, wt in w if b in ids) >= 0.6 and abs(v[0]) <= 2.5: top = max(top, v[1] - feel[1])
    skull = OVER.get(code, clamp(top, 7.0, 12.5))
    SPECIES[code] = dict(skel=vs, geo=(tuple(by["base"].t), tuple(by["chest"].t), tuple(by["head"].t), tuple(by["feel"].t), skull))
print(f"{len(SPECIES)} species; skulls:", " ".join(f"{c} {v['geo'][4]:.1f}" for c, v in SPECIES.items()))

print("the plan per species, the villager 34 / 38 from the player: bow depth, palm round / height / ahead, walk in, hop back")
for code, v in SPECIES.items():
    row = []
    for D in (34.0, 38.0):
        s, phi, H, Z, w, b = plan(v["geo"], D)
        row.append(f"s {s:.2f} phi {phi:.2f} H {H:4.1f} Z {Z:5.1f} walk {w:4.1f} back {b:4.1f}")
    print(f"  {code} (middle {v['skel'][10].world[7]:4.1f}): " + " | ".join(row))

def case(code, D, left=False):
    """everything for one villager D away: the player's frames, the villager's, D after the walk, ..."""
    v = SPECIES[code]
    s, phi, H, Z, w, b = plan(v["geo"], D)
    fr, u, miss = make(H, Z - w, phi, b, left)
    print(f"{code} {D:.0f} away{' (left hand)' if left else ''}: bow {s:.2f}, palm {phi:.2f} round, {H:.1f} high, {Z - w:.1f} ahead after "
          f"walking {w:.1f}, hop back {b:.1f}, weight {u:+.2f}; the wrist falls short by at most {max(miss, 0):.2f}")
    return dict(label=f"{code} {D:.0f}{' L' if left else ''}", frames=fr, vframes=[vpose(f, s) for f in range(N + 1)], D=D - w,
                skel=v["skel"], R=v["geo"][4], H=H, Z=Z - w, phi=phi, left=left)
sheets = [case("ham", 34.0), case("cat", 36.0), case("der", 37.0), case("der", 34.0, True), case("wol", 36.0), case("bea", 36.0),
          case("elp", 34.0)]

live, _, _ = make(30.0, 13.0, 0.9)
anims = [dict(name="vins_pet_live", frames=N, loop=False, tracks=tracks(live, True)),
         dict(name="vins_petted_live", frames=N, loop=False, tracks=tracks([(vpose(f, 1.0), None) for f in range(N + 1)], False))]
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
TEST = (29.5, 15.2, 0.95, 0.0)                          # the player's test: palm height, ahead, round, hop; then mirrored
TEST_NEAR = (31.0, 5.0, 1.3, 7.5)                       # ... and one where it hops back
TEST_FRAMES = [0, 9, 20, 30, 41, 72, 85, 96]
TEST_S = 1.1                                            # the villager's test: its bow's depth
TEST_GEO, TEST_D = SPECIES["der"]["geo"], 39.0          # the plan's tests: a deer (walks in), a bear (hops back)
TEST_GEO2, TEST_D2 = SPECIES["bea"]["geo"], 34.0
cases = [("the right hand", TEST, False), ("the left hand", TEST, True), ("hopping back", TEST_NEAR, False)]
h = ["// GENERATED by the mod's tools/build_pet_anim.py (C:/Projects/acnl-outdoor-furniture): do not edit.",
     "// The pet's timeline and sizes, the player's skeleton and standing pose (villagers share them), the species'",
     "// skulls, and test cases that port_pet.cpp (that script's pose makers in C++) makes again and compares.",
     "#pragma once", "", "namespace Native::Port::PetData {", "",
     f"constexpr int N = {N}, T_IN = {T_IN}, T_BOW0 = {T_BOW0}, T_BOW1 = {T_BOW1}, T_HOVER = {T_HOVER}, T_ON = {T_ON}, T_OFF = {T_OFF}, "
     f"T_LIFT = {T_LIFT}, T_RISE0 = {T_RISE0}, T_RISE1 = {T_RISE1}, T_OUT0 = {T_OUT0}, T_OUT1 = {T_OUT1}, STROKES = {STROKES};",
     f"constexpr float STROKE_AMP = {STROKE_AMP}f, PALM = {PALM}f, ARM = {ARM}f, SHIFT = {SHIFT}f, SHIFT_DROP = {SHIFT_DROP}f, "
     f"STEP_FOOT = {STEP_FOOT}f, LEAN = {LEAN}f, YAW = {YAW}f, Z_NEAR = {Z_NEAR}f, COMFORT = {COMFORT}f, STRETCH = {STRETCH}f;",
     f"constexpr float BOW_HIPS = {BOW_HIPS}f, BOW_CHEST = {BOW_CHEST}f, BOW_HEAD = {BOW_HEAD}f, S_MIN = {S_MIN}f, S_MAX = {S_MAX}f, "
     f"PHI = {PHI}f, PHI_MAX = {PHI_MAX}f, H_GOOD = {H_GOOD}f, H_HIGH = {H_HIGH}f, HEAD_R = {HEAD_R}f, HEAD_Y = {HEAD_Y}f, "
     f"HEAD_FWD = {HEAD_FWD}f, GAP = {GAP}f, BACK_MAX = {BACK_MAX}f, HOP_H = {HOP_H}f;",
     f"constexpr int HOP0 = {HOP0}, HOP_T = {HOP_T};",
     f"constexpr float WALK_SPEED = {WALK_SPEED:.6g}f, LEG1 = {LEG1}f, LEG2 = {LEG2}f, BASE_Y = {T['base'][1]}f;",
     "", f"constexpr int BONES = {len(BONES)};",
     "enum Bone { " + ", ".join(b for b in BONES) + " };",
     "inline const char* const NAME[BONES] = {" + ", ".join(f'"{b}"' for b in BONES) + "};",
     "inline const int PARENT[BONES] = {" + ", ".join(str(BONES.index(PARENT[b])) if PARENT[b] != "root" else "-1" for b in BONES) + "};",
     "inline const int MIRROR[BONES] = {" + ", ".join(str(BONES.index(MIRROR[b])) for b in BONES) + "};",
     "inline const float R0[BONES][4] = {" + ", ".join(fq(R0[b]) for b in BONES) + "};      // standing: local",
     "inline const float W0[BONES][4] = {" + ", ".join(fq(W0[b]) for b in BONES) + "};      // standing: world",
     "inline const float BW[BONES][4] = {" + ", ".join(fq(BW[b]) for b in BONES) + "};      // the bind pose: world",
     "inline const float T[BONES][3] = {" + ", ".join(fv(T[b]) for b in BONES) + "};       // each bone from its parent",
     f"inline const float REST_RHAND[4] = {fq(REST['Rhand'])};",
     f"inline const float P0_RHAND[3] = {fv(P0['Rhand'])}, P0_LFOOT3[3] = {fv(P0['Lfoot3'])}, P0_RFOOT3[3] = {fv(P0['Rfoot3'])};",
     "", "// the skull: from the head's middle (the joint \"feel\") to its top, by the species' model code",
     f"constexpr int SKULLS = {len(SPECIES)};",
     "inline const char* const SKULL_CODE[SKULLS] = {" + ", ".join(f'"{c}"' for c in SPECIES) + "};",
     "inline const float SKULL[SKULLS] = {" + ", ".join(fl(v["geo"][4]) for v in SPECIES.values()) + "};",
     "constexpr float SKULL_ANY = 10.0f;",
     "", "// the plan's tests: a villager's joints (base; chest, head, feel each from its parent), its skull, how far away;",
     "// -> the bow's depth, the palm round / high / ahead, the walk in, the hop back",
     "constexpr int TEST_PLANS = 2;",
     "inline const float TEST_GEO[TEST_PLANS][14] = {"
     + ", ".join("{" + ", ".join(fl(x) for part in g[:4] for x in part) + ", " + fl(g[4]) + ", " + fl(d_) + "}"
                 for g, d_ in ((TEST_GEO, TEST_D), (TEST_GEO2, TEST_D2))) + "};",
     "inline const float TEST_PLAN[TEST_PLANS][6] = {"
     + ", ".join("{" + ", ".join(fl(x) for x in plan(g, d_)) + "}" for g, d_ in ((TEST_GEO, TEST_D), (TEST_GEO2, TEST_D2))) + "};",
     "", "// the player's tests: palm height, ahead, round, hop back, the weight shift solved for them, the left hand?",
     f"constexpr int TEST_CASES = {len(cases)}, TEST_COUNT = {len(TEST_FRAMES)};",
     "inline const float TEST_IN[TEST_CASES][6] = {"
     + ", ".join("{" + ", ".join(fl(x) for x in (*c, solve_u(c[0], c[1] + c[3], c[2]), 1.0 if left else 0.0)) + "}" for _, c, left in cases) + "};",
     "inline const int TEST_FRAME[TEST_COUNT] = {" + ", ".join(str(f) for f in TEST_FRAMES) + "};",
     "inline const float TEST_ROT[TEST_CASES][TEST_COUNT][BONES][4] = {"]
made = [make(c[0], c[1], c[2], c[3], left)[0] for _, c, left in cases]
for fr in made:
    h.append("    {")
    for f in TEST_FRAMES:
        h.append("        {" + ", ".join(fq(fr[f][0][b]) for b in BONES) + "},")
    h.append("    },")
h += ["};", "inline const float TEST_BASE[TEST_CASES][TEST_COUNT][3] = {"
      + ", ".join("{" + ", ".join(fv(fr[f][1]) for f in TEST_FRAMES) + "}" for fr in made) + "};",
      "", f"// the villager's test: a bow of depth {TEST_S}", f"constexpr float TEST_S = {fl(TEST_S)};",
      "inline const float TEST_VROT[TEST_COUNT][BONES][4] = {"]
for f in TEST_FRAMES:
    h.append("    {" + ", ".join(fq(vpose(f, TEST_S)[b]) for b in BONES) + "},")
h += ["};", "", "} // namespace Native::Port::PetData", ""]
open(HEADER, "w", newline="\n").write("\n".join(h))
print("wrote", HEADER)

# ---- a picture to look at: side views (the player faces right, the villager faces it) and views from above ----
try:
    from PIL import Image, ImageDraw
    SHOW = [0, 10, 18, 24, 30, 37, 47, 70, 82, 96]
    CH, CW, S = 200, 230, 3.0
    img = Image.new("RGB", (CW * len(SHOW), CH * len(sheets) * 2), (250, 246, 232))
    d = ImageDraw.Draw(img)
    LINKS = [(b.name, PARENT[b.name]) for b in sk if b.parent >= 0]
    for r, c_ in enumerate(sheets):
        vlinks = [(b.name, c_["skel"][b.parent].name) for b in c_["skel"] if b.parent >= 0]
        hand_b = "Lhand" if c_["left"] else "Rhand"
        worst = 1e9
        for view in (0, 1):
            for c, f in enumerate(SHOW):
                wq, pos = fk(c_["frames"][f][0], c_["frames"][f][1])
                vq, vp = fk(c_["vframes"][f], None, c_["skel"])
                vp = {k: (-p[0], p[1], c_["D"] - p[2]) for k, p in vp.items()}      # the villager, in the player's space
                ox, oy = c * CW + 40, (2 * r + view) * CH + (CH - 14 if view == 0 else CH // 2)
                def pt(p): return (ox + p[2] * S, oy - p[1] * S) if view == 0 else (ox + p[2] * S, oy + p[0] * S)
                if view == 0: d.line([(c * CW, oy), (c * CW + CW, oy)], fill=(170, 150, 120))
                for centre, rad, col in ((vp["feel"], c_["R"], (200, 120, 160)), (pos["feel"], HEAD_R, (120, 150, 210))):
                    x, y = pt(centre); rr = rad * S
                    d.ellipse([x - rr, y - rr, x + rr, y + rr], outline=col, width=2)
                for a, b in vlinks:
                    d.line([pt(vp[a]), pt(vp[b])], fill=(170, 90, 130), width=2)
                for a, b in LINKS:
                    col = (60, 60, 90)
                    if a in ("Rarm1", "Rarm2", "Rhand"): col = (210, 60, 60)
                    if a in ("Larm1", "Larm2", "Lhand"): col = (230, 150, 40)
                    if a.startswith("Rfoot"): col = (40, 130, 60)
                    if a.startswith("Lfoot"): col = (40, 90, 170)
                    d.line([pt(pos[a]), pt(pos[b])], fill=col, width=2)
                tip = add(pos[hand_b], qrot(wq[hand_b], (-3.0 if c_["left"] else 3.0, 0, 0)))
                d.line([pt(pos[hand_b]), pt(tip)], fill=(20, 20, 20), width=3)
                if view == 0 and T_ON <= f <= T_OFF:
                    worst = min(worst, length(sub(pos["feel"], vp["feel"])) - c_["R"] - HEAD_R)
                d.text((c * CW + 3, (2 * r + view) * CH + 2), f"{c_['label']} {'side' if view == 0 else 'top'} f{f}" if c == 0 else f"f{f}", fill=(90, 60, 30))
        print(f"  {c_['label']}: heads at least {worst:.1f} apart in the frames drawn")
    img.save(PREVIEW)
    print("preview:", PREVIEW)
except ImportError:
    pass
