"""The "Hug" interaction's animations (the recomp's native/port_pet.cpp, the hug part, and port_kiss.cpp).

The user's request (2026-11-16): a Hug interaction, animated per species like the pet and the kiss. Second version the
same day (the player slid too much after the hug; a step back wanted): the first one was judged on stick figures; drawn with the real meshes
(hug_view.py) it showed the two standing BESIDE each other with their heads tilted AWAY from one another, which reads
as avoiding, and the heads inside each other before and after; and the player was slid 30 units back in two hops.

What the sizes force: a head is a ball about 21 across on a body 11 wide, so two heads can never be closer than 21
(more with snouts, ears, antlers): chest to chest is impossible. What reads as a hug with these builds (tried in
pictures: hug_view.py):
  - the two stand front to front, the other a little to the own left (SIDE), so the heads pass each other: cheek to
    cheek, each looking past the other's head;
  - both lean BACK a little from the hips, bellies toward each other (a squeeze), which is what lets the heads be
    side by side with the bodies close; leaning in pushes the bodies apart;
  - the villager turns its head as far as its snout needs to pass over the player's shoulder (a wolf's or an
    elephant's would otherwise hold the player at arm's length): found per species against its real head mesh;
  - the player crouches for small villagers (down to a full squat for a hamster or a mouse) so the heads are level;
  - arms round the other's body as far as they reach.
The player's place in the hold is solved per species (DIST ahead of the villager; the least that keeps the real head
mesh off the player's head ball, and the bodies apart).

Nobody slides: port_kiss.cpp walks the player (the game's walk) to a spot STEP short of the hold, where two standing
heads are clear of each other; the animation then takes four quick steps in (arms opening), holds (a squeeze, a sway
together, eyes shut), lets go and takes four steps back to that spot, and ends on a happy hop in place. While it plays
port_kiss.cpp moves the actor by progress(frame) * STEP, and the feet are planted against exactly that (leg IK here and
in port_pet.cpp), so each foot stays where it was put down.

Everything about a species' HOLD is worked out here; port_pet.cpp blends standing <-> hold along the timeline and
makes the legs (the same gait, the same IK), writing the frames into the two place holders this file makes.

Outputs:
  romfs/Vins/Anim/vins_hug.bcres   vins_hug_live (the player; every bone baked, the base's translation too) and
                                    vins_hugged_live (the villager; rotations only, so every species keeps its build)
  native/port_hug_data.h            the timeline, each species' hold and distances, and test frames that port_pet.cpp
                                    makes again and compares at boot
  work/hug_anim_preview.png         the real meshes at a few frames, for a few species
HUG_NO_WRITE=1: work everything out, write nothing (hug_look.py).
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from hug_rig import *
import cgfx_anim as ca

OUT = sys.argv[1] if len(sys.argv) > 1 else r"C:/Projects/acnl-outdoor-furniture/mod/romfs/Vins/Anim/vins_hug.bcres"
HEADER = r"D:/acnl-recomp/ACNLRecomp/src/core/arm/recomp/native/port_hug_data.h"
PREVIEW = r"C:/Projects/acnl-outdoor-furniture/work/hug_anim_preview.png"
WRITE = os.environ.get("HUG_NO_WRITE") != "1"

# ---- the timeline (frames): port_pet.cpp and port_kiss.cpp get these through the header ----
N = 152
T_OPEN0, T_OPEN = 0, 10         # the arms open
T_IN0, T_IN = 0, 12             # the body takes the hold's pose: leaning back, the head aside (before any head is near)
T_STEP0, T_STEP1 = 10, 30       # four steps in
T_KNEE0, T_KNEE = 20, 32        # the knees bend for a small villager, on arriving
T_WRAP0, T_WRAP = 20, 33        # the arms close round
T_REL = 96                      # letting go: the arms open again
T_UNWRAP = 106                  # ... are open by
T_RISE0, T_RISE = 96, 106       # the knees straighten
T_BACK0, T_BACK1 = 102, 122     # four steps back
T_OUT0, T_OUT = 114, 126        # the body stands straight again (once the heads are apart)
T_DOWN0, T_DOWN = 112, 126      # the arms come down
T_CLOSE, T_SHUT_OPEN = 36, 94   # the eyes shut (port_kiss.cpp)
T_SWAY0, T_SWAY1 = 34, 96       # the sway, side to side, together
SWAY, SWAY_PERIOD = 0.07, 31.0  # (radians, frames)
SQUEEZE, T_SQ1, T_SQ2 = 0.035, 50.0, 78.0   # a squeeze, twice, in the hold
T_BOUNCE = 128                  # the happy hops, in place
TV_HAPPY = 112                  # the villager's wiggle starts
BOUNCE_H = 1.5
SWINGS = 4                      # steps each way (right, left, right, left in; left, right, left, right back)
LEAD, LIFT = 2.5, 1.3           # a foot is put down this far ahead of the body; how high it is lifted
LEG_SLACK = 0.15                # the legs never quite straighten

# ---- the hold's style (the same for everyone; the plan adds what a species needs) ----
RP = 10.5                       # the player's head: a ball this big round the joint "feel"
GAP = 0.7                       # left between the two heads in the hold (the squeeze and the sway use some)
GAP_BODY = 0.5                  # between the two bodies
GAP_STAND = 1.5                 # between two standing heads where the steps begin
SIDE = 8.0                      # the other's root is this far to the own left
LEAN_H, LEAN_C = -0.10, -0.13   # the hips and the chest lean (back: negative)
SIDE_H, SIDE_C = 0.08, 0.15     # ... and to the own right, away from the other's head
YAW_H, YAW_C = 0.10, 0.20       # ... and turn to the other (left)
HEAD_ROLL = 0.12                # the head tilts with the body, to the own right
P_YAW = 0.30                    # the player looks past the villager's head: its head turned right
V_YAWS = [0.05 * k for k in range(0, 15)]    # the villager's head turned right: the least of these that helps
YAW_COST = 6.0                  # a radian of that turn is worth this much distance
CROUCH0, CROUCH_MAX = 4.0, 9.0  # the player's head may be this much higher than the villager's; its knees bend at most
STEP_MIN, STEP_MAX = 10.0, 20.0 # the steps in cover this much
P_FRONT, P_BACK, P_HALF = 5.0, 5.4, 5.6    # the player's torso (its shirt, measured: tops_mdl/shtN)
OPEN_HAND = (7.5, -1.5, 8.0)    # the arms open: a hand from its shoulder (out to the side, up, forward)
HAND = 0.8                      # a hand's thickness off the other's body
V_OPEN = 0.7                    # the villager opens its arms this much of the way

# ---- poses ----
def trunk(lean_h, lean_c, side_h, side_c, yaw_h, yaw_c):
    """the hips and the chest: leaning (forward: positive), tilting to the own right, turned left -> world rotations"""
    wb = qmul(qmul(qmul(qaxis(Y, yaw_h), qaxis(Zax, side_h)), qaxis(X, lean_h)), W0["base"])
    wc = qmul(qmul(qmul(qaxis(Y, yaw_c), qaxis(Zax, side_c)), qaxis(X, lean_c)), W0["chest"])
    return wb, wc

def head_rot(pitch, roll, yaw):
    """a head in the world: looking down by pitch, tilted to the own right by roll, turned right by yaw"""
    return qmul(qmul(qmul(qaxis(Y, -yaw), qaxis(Zax, roll)), qaxis(X, pitch)), BWH)

def trunk_locals(rot, wb, wc, wh):
    rot["base"] = wb
    rot["chest"] = qmul(qconj(wb), wc)
    rot["head"] = qmul(qconj(wc), wh)
    rot["waist"] = qmul(qconj(wb), W0["waist"])

def spine_at(pos, y):
    """where an actor's spine is (x, z) at height y (along base -> chest -> head)"""
    chain = [pos["base"], pos["chest"], pos["head"]]
    if y <= chain[0][1]: return chain[0][0], chain[0][2]
    for a, b in zip(chain, chain[1:]):
        if y <= b[1]:
            t = (y - a[1]) / max(b[1] - a[1], 1e-6)
            return a[0] + (b[0] - a[0]) * t, a[2] + (b[2] - a[2]) * t
    return chain[-1][0], chain[-1][2]

def arm_locals(rot, wc, S, target, l, pole, bw, xb, arm):
    """the arm's two bones toward target (their local rotations into rot); the hand as it stood"""
    a1, a2, hand = arm, arm[0] + "arm2", arm[0] + "hand"
    u1, u2, short = ik2(S, target, l[0], l[1], pole)
    t1 = qmul(arc(xb[a1], u1), bw[a1])
    t2 = qmul(arc(xb[a2], u2), bw[a2])
    rot[a1] = qnorm(qmul(qconj(wc), t1))
    rot[a2] = qnorm(qmul(qconj(t1), t2))
    rot[hand] = R0[hand]
    return short

def open_arms():
    """the arms opened for the hug, standing: the hands out to the sides and forward, a little under the shoulders, the
    elbows bent and down (local rotations, the same for everyone)"""
    rot = {}
    for arm in ("Larm1", "Rarm1"):
        sgn = 1.0 if arm == "Larm1" else -1.0
        S = P0[arm]
        target = add(S, (sgn * OPEN_HAND[0], OPEN_HAND[1], OPEN_HAND[2]))
        arm_locals(rot, W0["chest"], S, target, ARM, (sgn * 0.3, -1.0, -0.4), BW, XB, arm)
    return rot
OPEN = open_arms()
OPEN_BONES = ("Larm1", "Larm2", "Rarm1", "Rarm2")

def torso_pt(c, y, front, back, half, side, th, out):
    """a point on the OTHER's torso (an ellipse round its spine c = (x, z) at height y; it faces back at us, -z), th
    from its front (0) round to its back (pi) on its own left (side +1) or right (-1), `out` off it"""
    depth = front if math.cos(th) >= 0 else back
    return (c[0] - side * (half + out) * math.sin(th), y, c[1] - (depth + out) * math.cos(th))

def reach(S, l, mk, th_hi=2.7, th_lo=0.7):
    """the hand's spot: as far round the other's back as the arm (from S, lengths l) reaches; its front side at the least"""
    th = th_hi
    while th > th_lo:
        t = mk(th)
        if length(sub(t, S)) <= l[0] + l[1] - 0.3: return t
        th -= 0.05
    return mk(th_lo)

# ---- the steps: the body goes `A` in and back; each foot stays where it was put down ----
HIP = {s: qrot(W0["waist"], T[s + "foot1"]) for s in ("L", "R")}     # the hips from the base (the waist as it stood)
FOOT0 = {s: P0[s + "foot3"] for s in ("L", "R")}                     # the ankles, standing
LEG_MAX = LEG1 + LEG2 - LEG_SLACK

def progress(f):
    """how much of the way in the body is at frame f (0 .. 1)"""
    if f <= T_STEP1: return smooth((f - T_STEP0) / (T_STEP1 - T_STEP0))
    return 1.0 - smooth((f - T_BACK0) / (T_BACK1 - T_BACK0))

def gait(f, A):
    """-> each foot: how far ahead of where it stands under the body (z), how high it is lifted"""
    if f <= T_STEP1: u, a, b, order = (f - T_STEP0) / (T_STEP1 - T_STEP0), 0.0, A, "RLRL"
    else: u, a, b, order = (f - T_BACK0) / (T_BACK1 - T_BACK0), A, 0.0, "LRLR"
    u = clamp(u, 0.0, 1.0)
    p = a + (b - a) * smooth(u)
    sign = 1.0 if b > a else -1.0
    at = {"L": a, "R": a}
    lift = {"L": 0.0, "R": 0.0}
    for i in range(SWINGS):
        side = order[i]
        if i < SWINGS - 2:                               # put down ahead of where the body will be
            q = a + (b - a) * smooth((i + 1) / SWINGS) + sign * LEAD
            q = min(q, b) if sign > 0 else max(q, b)
        else: q = b                                      # the last two: where the body stops
        s = clamp(u * SWINGS - i, 0.0, 1.0)
        if s >= 1.0: at[side] = q
        elif s > 0.0:
            at[side] = at[side] + (q - at[side]) * smooth(s)
            lift[side] = LIFT * math.sin(math.pi * s)
    return {s: (at[s] - p, lift[s]) for s in ("L", "R")}

def legs(rot, by, feet, up):
    """the legs for a base `by` high and each foot (z ahead, lifted) (+ `up`: off the ground in a hop): their local
    rotations into rot; -> the base's height (lowered as far as the legs need to reach both feet)"""
    ww = W0["waist"]
    tgt = {}
    for s in ("L", "R"):
        dz, lf = feet[s]
        tgt[s] = (FOOT0[s][0], FOOT0[s][1] + lf + up, FOOT0[s][2] + dz)
        hx, hz = HIP[s][0] - tgt[s][0], HIP[s][2] - tgt[s][2]
        top = tgt[s][1] + math.sqrt(max(LEG_MAX * LEG_MAX - hx * hx - hz * hz, 0.0)) - HIP[s][1]
        by = min(by, top)
    for s in ("L", "R"):
        hip = add((0.0, by, 0.0), HIP[s])
        v1, v2, _ = ik2(hip, tgt[s], LEG1, LEG2, (0.5 if s == "L" else -0.5, 0.0, 1.0))
        t1 = qmul(arc(XB[s + "foot1"], v1), BW[s + "foot1"])
        t2 = qmul(arc(XB[s + "foot2"], v2), BW[s + "foot2"])
        rot[s + "foot1"] = qnorm(qmul(qconj(ww), t1))
        rot[s + "foot2"] = qnorm(qmul(qconj(t1), t2))
        rot[s + "foot3"] = qnorm(qmul(qconj(t2), W0[s + "foot3"]))
    return by

# ---- the plan: one species' hold ----
def head_cloud(s, vq, vp):
    turn = qmul(vq["head"], qconj(BWH))
    return [add(vp["feel"], qrot(turn, p)) for p in s["head"]]

def gap_at(cloud, C, D, L):
    """how far the villager's head (every vertex) is from the player's head ball at C"""
    return min(length(sub(flip(p, D, L), C)) for p in cloud) - RP

def least(ok, lo, hi):
    """the least value in lo .. hi for which ok() holds (it holds from there on)"""
    if ok(lo): return lo
    for _ in range(22):
        mid = 0.5 * (lo + hi)
        if ok(mid): hi = mid
        else: lo = mid
    return hi

def body_depth(s, pos, vp, L):
    """how far ahead the villager's root has to be so the bodies just meet (two ellipses round the spines, seen from
    above, at the lower one's chest height)"""
    yc = min(pos["chest"][1], vp["chest"][1]) + 1.0
    px, pz = spine_at(pos, yc); vx, vz = spine_at(vp, yc)
    def clear(D):
        cx, cz = L - vx, D - vz
        for k in range(48):
            a = 2 * math.pi * k / 48
            dep = s["front"] if math.cos(a) >= 0 else s["back"]
            x, z = cx - s["half"] * math.sin(a), cz - dep * math.cos(a)
            dz = z - pz
            d = (P_FRONT if dz > 0 else P_BACK) + GAP_BODY
            if ((x - px) / (P_HALF + GAP_BODY)) ** 2 + (dz / d) ** 2 < 1.0: return False
        return True
    return least(clear, 0.0, 40.0)

def plan(code):
    """the species' hold: both actors' local rotations, the player's height, where it stands, how far it steps"""
    s = SPECIES[code]
    L = SIDE
    dy = s["feel_y"] - P0["feel"][1]
    vy = -clamp(-dy - CROUCH0, 0.0, CROUCH_MAX)                  # the player's knees bend for a small villager
    over = clamp(((P0["feel"][1] + vy) - s["feel_y"]) / 6.0, -1.0, 1.0)     # how much higher the player's head still is
    p_pitch = 0.12 * over                                        # the higher one looks down a little, the lower one up
    v_pitch = -0.15 * over
    # the player
    rp = dict(R0)
    wbp, wcp = trunk(LEAN_H, LEAN_C, SIDE_H, SIDE_C, YAW_H, YAW_C)
    trunk_locals(rp, wbp, wcp, head_rot(p_pitch, HEAD_ROLL, P_YAW))
    bt = (0.0, BASE_Y + vy, 0.0)
    _, pos = fk(rp, bt)
    # the villager, the same way in its own space; its head turned as far as brings the two closest
    wbv, wcv = trunk(LEAN_H, LEAN_C, SIDE_H, SIDE_C, YAW_H, YAW_C)
    best = None
    for yaw in V_YAWS:
        rv = dict(R0)
        trunk_locals(rv, wbv, wcv, head_rot(v_pitch, HEAD_ROLL, yaw))
        vq, vp = fk(rv, None, s["skel"])
        cloud = head_cloud(s, vq, vp)
        d_head = least(lambda D: gap_at(cloud, pos["feel"], D, L) >= GAP, -5.0, 45.0)
        D = max(d_head, body_depth(s, pos, vp, L))
        if best is None or D + YAW_COST * yaw < best[0] - 1e-9:
            best = (D + YAW_COST * yaw, D, yaw, rv, vp, d_head)
    _, D, v_yaw, rv, vp, d_head = best
    # the arms. The player's left round the villager's far (own right) side low, its right over to the villager's
    # (own left) upper back; the villager's the same way round the player
    vsh, psh = vp["Larm1"][1], pos["Larm1"][1]
    def v_at(y):
        x, z = spine_at(vp, y); return (L - x, D - z)
    def p_at(y):
        x, z = spine_at(pos, y); return (L - x, D - z)
    y_lo = clamp(vp["chest"][1] + 0.5, 4.0, psh - 3.0)
    y_hi = clamp(vsh - 0.5, 6.0, psh + 2.0)
    tl = reach(pos["Larm1"], ARM, lambda th: torso_pt(v_at(y_lo), y_lo, s["front"], s["back"], s["half"], -1, th, HAND))
    tr = reach(pos["Rarm1"], ARM, lambda th: torso_pt(v_at(y_hi), y_hi, s["front"], s["back"], s["half"], 1, th, HAND))
    short = [arm_locals(rp, wcp, pos["Larm1"], tl, ARM, (1.0, -0.8, -0.3), BW, XB, "Larm1"),
             arm_locals(rp, wcp, pos["Rarm1"], tr, ARM, (-0.6, -1.0, -0.2), BW, XB, "Rarm1")]
    v_lo = clamp(vp["chest"][1] + 0.5, 4.0, psh - 4.0)
    v_hi = clamp(vsh + 1.0, 6.0, psh - 1.0)
    tvl = reach(vp["Larm1"], s["arm"], lambda th: torso_pt(p_at(v_lo), v_lo, P_FRONT, P_BACK, P_HALF, -1, th, HAND))
    tvr = reach(vp["Rarm1"], s["arm"], lambda th: torso_pt(p_at(v_hi), v_hi, P_FRONT, P_BACK, P_HALF, 1, th, HAND))
    short += [arm_locals(rv, wcv, vp["Larm1"], tvl, s["arm"], (1.0, -0.8, -0.3), s["BW"], s["XB"], "Larm1"),
              arm_locals(rv, wcv, vp["Rarm1"], tvr, s["arm"], (-0.6, -1.0, -0.2), s["BW"], s["XB"], "Rarm1")]
    legs(rp, bt[1], {"L": (0.0, 0.0), "R": (0.0, 0.0)}, 0.0)
    # how far back the steps begin: where two standing heads are clear of each other
    sq, sp_ = fk(R0, None, s["skel"])
    stand_cloud = head_cloud(s, sq, sp_)
    A = least(lambda a: gap_at(stand_cloud, P0["feel"], D + a, L) >= GAP_STAND, STEP_MIN, STEP_MAX)
    return dict(code=code, D=D, L=L, A=A, vy=vy, v_yaw=v_yaw, d_head=d_head, rp=rp, bt=bt, rv=rv, short=short,
                stand_gap=gap_at(stand_cloud, P0["feel"], D + A, L))

# ---- the timeline: both actors blend between standing and the hold ----
def weights(f):
    """into the hold's pose (0 .. 1), the arms open, the arms round, the sway, the squeeze, the hop, the knees"""
    if f <= T_REL:
        e = smooth((f - T_IN0) / (T_IN - T_IN0))
        a_open = smooth((f - T_OPEN0) / (T_OPEN - T_OPEN0))
        a_wrap = smooth((f - T_WRAP0) / (T_WRAP - T_WRAP0))
        knee = smooth((f - T_KNEE0) / (T_KNEE - T_KNEE0))
    else:
        e = 1.0 - smooth((f - T_OUT0) / (T_OUT - T_OUT0))
        a_wrap = 1.0 - smooth((f - T_REL) / (T_UNWRAP - T_REL))
        a_open = 1.0 - smooth((f - T_DOWN0) / (T_DOWN - T_DOWN0))
        knee = 1.0 - smooth((f - T_RISE0) / (T_RISE - T_RISE0))
    w = clamp((f - T_SWAY0) / 8.0, 0.0, 1.0) * clamp((T_SWAY1 - f) / 8.0, 0.0, 1.0)
    sway = SWAY * w * math.sin(2 * math.pi * (f - T_SWAY0) / SWAY_PERIOD)
    sq = SQUEEZE * (math.exp(-((f - T_SQ1) / 5.0) ** 2) + math.exp(-((f - T_SQ2) / 5.0) ** 2))
    t = clamp((f - T_BOUNCE) / (N - 4 - T_BOUNCE), 0.0, 1.0)
    bounce = abs(math.sin(2 * math.pi * t)) * (1.0 - 0.5 * t)
    return e, a_open, a_wrap, sway, sq, bounce, knee

ARMS = ("Larm1", "Rarm1")
def blend(f, H, open_scale, sway_sign):
    """the pose at frame f for an actor whose hold is H (local rotations): -> local rotations, the weights.
    sway_sign: the two sway the same way in the world (the player to its left when the villager goes to its right)"""
    e, a_open, a_wrap, sway, sq, bounce, knee = weights(f)
    rot = {}
    for n in BONES:
        rot[n] = slerp(R0[n], H[n], e)
    for a in ARMS:                                   # out to open, then round to the hold
        for b in (a, a[0] + "arm2"):
            op = slerp(R0[b], OPEN[b], open_scale)
            rot[b] = slerp(slerp(R0[b], op, a_open), H[b], a_wrap)
        b = a[0] + "hand"
        rot[b] = slerp(R0[b], H[b], a_wrap)
    rot["base"] = qmul(qaxis(Zax, sway_sign * sway), rot["base"])
    rot["chest"] = qmul(qaxis(X, sq), rot["chest"])
    rot["waist"] = qmul(qconj(rot["base"]), W0["waist"])      # the legs hang as they stood, whatever the hips do
    return rot, knee, bounce

def hpose(f, H, vy, A):
    """the player at frame f: local rotations, the base's translation"""
    rot, knee, bounce = blend(f, H, 1.0, -1.0)
    up = BOUNCE_H * bounce
    by = legs(rot, BASE_Y + vy * knee + up, gait(f, A), up)
    return rot, (0.0, by, 0.0)

def vhpose(f, H):
    """the villager at frame f: local rotations"""
    rot, _, _ = blend(f, H, V_OPEN, 1.0)
    t = clamp((f - TV_HAPPY) / (N - 4 - TV_HAPPY), 0.0, 1.0)
    wig, lift = math.sin(4 * math.pi * t) * math.sin(math.pi * t), math.sin(math.pi * t)    # pleased: a wiggle, a lift
    rot["chest"] = qmul(qaxis(Zax, 0.06 * wig), rot["chest"])
    rot["head"] = qmul(qmul(qaxis(Zax, -0.08 * wig), qaxis(X, -0.10 * lift)), rot["head"])
    return rot

# ---- every species' hold ----
CODES = list(SPECIES)
HOLDS = {c: plan(c) for c in CODES}
bwh = max(max(abs(a - b) for a, b in zip(SPECIES[c]["BW"]["head"], BWH)) for c in CODES)
print(f"{len(CODES)} species (their heads' bind differs from the player's by {bwh:.4f} at most)")
print("per species: the villager's root ahead / to the side in the hold, the steps in, the player's knees, the villager's "
      "head turned, the bodies apart, two standing heads apart where the steps begin, how short the arms fall (player L R, villager L R)")
for c in CODES:
    h = HOLDS[c]
    print(f"  {c}: D {h['D']:5.1f}  L {h['L']:4.1f}  steps {h['A']:4.1f}  knees {h['vy']:+.1f}  turned {h['v_yaw']:.2f}  "
          f"stand gap {h['stand_gap']:+.1f}  short {' '.join(f'{x:4.1f}' for x in h['short'])}")

def posed(c, f):
    """both actors at frame f in the hold spot's space (the player's root where it stands in the hold)"""
    hd, s = HOLDS[c], SPECIES[c]
    rp, bt = hpose(f, hd["rp"], hd["vy"], hd["A"])
    back = (1.0 - progress(f)) * hd["A"]
    wq, pos = fk(rp, bt)
    pos = {k: (p[0], p[1], p[2] - back) for k, p in pos.items()}
    vq, vp = fk(vhpose(f, hd["rv"]), None, s["skel"])
    return wq, pos, vq, vp

worst_all = 1e9
for c in CODES:
    hd, s = HOLDS[c], SPECIES[c]
    worst, at = 1e9, 0
    for f in range(0, N + 1, 2):
        wq, pos, vq, vp = posed(c, f)
        g = gap_at(head_cloud(s, vq, vp), pos["feel"], hd["D"], hd["L"])
        if g < worst: worst, at = g, f
    worst_all = min(worst_all, worst)
    if worst < 0.0: print(f"  {c}: the heads come within {worst:+.2f} at frame {at}")
print(f"through the whole animation the heads stay {worst_all:+.2f} apart at the least")
for f in range(N + 1):                                     # each foot stays where it was put down
    for A in (STEP_MIN, STEP_MAX):
        g0, g1 = gait(f, A), gait(f + 1, A) if f < N else gait(f, A)
        p0, p1 = progress(f) * A, progress(min(f + 1, N)) * A
        for sd in ("L", "R"):
            if g0[sd][1] == 0.0 and g1[sd][1] == 0.0:
                assert abs((g0[sd][0] + p0) - (g1[sd][0] + p1)) < 1e-6, (f, sd)
assert all(abs(z) < 1e-9 and l == 0.0 for f in (0, T_STEP1, T_BACK0, N) for z, l in gait(f, 12.0).values())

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

# ---- the header for port_pet.cpp ----
def fl(v):
    t = f"{v:.9g}"
    return (t if ("." in t or "e" in t) else t + ".0") + "f"
def fq(q): return "{" + ", ".join(fl(v) for v in q) + "}"
def fv(v): return "{" + ", ".join(fl(x) for x in v) + "}"
TESTS = [c for c in ("cat", "mus", "bea") if c in HOLDS]
TEST_FRAMES = [0, 5, 10, 13, 17, 21, 24, 27, 30, 33, 50, 70, 96, 101, 105, 109, 113, 117, 120, 124, 130, 135, 142, 152]

if WRITE:
    assert len(CODES) == 35 and len(TESTS) == 3
    cat = HOLDS["cat"]
    anims = [dict(name="vins_hug_live", frames=N, loop=False,
                  tracks=tracks([hpose(f, cat["rp"], cat["vy"], cat["A"]) for f in range(N + 1)], True)),
             dict(name="vins_hugged_live", frames=N, loop=False,
                  tracks=tracks([(vhpose(f, cat["rv"]), None) for f in range(N + 1)], False))]
    data = ca.write(anims)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "wb").write(data)
    print(f"wrote {OUT}: {len(data)} bytes, 2 animations of {N} frames, {len(BONES)} bones")
    h = ["// GENERATED by the mod's tools/build_hug_anim.py (C:/Projects/acnl-outdoor-furniture): do not edit.",
         "// The hug's timeline, each species' hold poses (worked out there from the models) and distances, and test frames",
         "// that port_pet.cpp (that script's pose makers in C++) makes again and compares. The skeleton and the standing",
         "// pose: port_pet_data.h.",
         "#pragma once", "", "namespace Native::Port::HugData {", "",
         f"constexpr int N = {N}, T_OPEN0 = {T_OPEN0}, T_OPEN = {T_OPEN}, T_STEP0 = {T_STEP0}, T_STEP1 = {T_STEP1}, T_IN0 = {T_IN0}, T_IN = {T_IN};",
         f"constexpr int T_KNEE0 = {T_KNEE0}, T_KNEE = {T_KNEE}, T_RISE0 = {T_RISE0}, T_RISE = {T_RISE};",
         f"constexpr int T_WRAP0 = {T_WRAP0}, T_WRAP = {T_WRAP}, T_REL = {T_REL}, T_UNWRAP = {T_UNWRAP}, T_BACK0 = {T_BACK0}, T_BACK1 = {T_BACK1};",
         f"constexpr int T_OUT0 = {T_OUT0}, T_OUT = {T_OUT}, T_DOWN0 = {T_DOWN0}, T_DOWN = {T_DOWN}, T_CLOSE = {T_CLOSE}, T_SHUT_OPEN = {T_SHUT_OPEN};",
         f"constexpr int T_SWAY0 = {T_SWAY0}, T_SWAY1 = {T_SWAY1}, T_BOUNCE = {T_BOUNCE}, TV_HAPPY = {TV_HAPPY}, SWINGS = {SWINGS};",
         f"constexpr float SWAY = {SWAY}f, SWAY_PERIOD = {SWAY_PERIOD}f, SQUEEZE = {SQUEEZE}f, T_SQ1 = {T_SQ1}f, T_SQ2 = {T_SQ2}f, BOUNCE_H = {BOUNCE_H}f;",
         f"constexpr float LEAD = {LEAD}f, LIFT = {LIFT}f, LEG_SLACK = {LEG_SLACK}f, V_OPEN = {V_OPEN}f;",
         "inline const float OPEN[4][4] = {" + ", ".join(fq(OPEN[b]) for b in OPEN_BONES) + "};   // the arms opened (Larm1, Larm2, Rarm1, Rarm2)",
         "inline const float HIP[2][3] = {" + fv(HIP["L"]) + ", " + fv(HIP["R"]) + "};   // the hips from the base (L, R)",
         "inline const float FOOT0[2][3] = {" + fv(FOOT0["L"]) + ", " + fv(FOOT0["R"]) + "};   // the ankles, standing (L, R)",
         "", "// by the model's code: where the villager's root is from the player's in the hold (ahead, to its left); how far the",
         "// player steps in for it (and back); how far its body comes down; the player's hold, the villager's (16 local rotations)",
         f"constexpr int SPECIES = {len(CODES)};",
         "inline const char* const CODE[SPECIES] = {" + ", ".join(f'"{c}"' for c in CODES) + "};",
         "inline const float DIST[SPECIES] = {" + ", ".join(fl(HOLDS[c]["D"]) for c in CODES) + "};",
         "inline const float SIDE[SPECIES] = {" + ", ".join(fl(HOLDS[c]["L"]) for c in CODES) + "};   // to the player's left",
         "inline const float STEP[SPECIES] = {" + ", ".join(fl(HOLDS[c]["A"]) for c in CODES) + "};",
         "inline const float KNEES[SPECIES] = {" + ", ".join(fl(HOLDS[c]["vy"]) for c in CODES) + "};",
         "inline const float HOLD_P[SPECIES][16][4] = {"]
    for c in CODES:
        h.append("    {" + ", ".join(fq(HOLDS[c]["rp"][b]) for b in BONES) + "},")
    h += ["};", "inline const float HOLD_V[SPECIES][16][4] = {"]
    for c in CODES:
        h.append("    {" + ", ".join(fq(HOLDS[c]["rv"][b]) for b in BONES) + "},")
    h += ["};", "", "// the makers' tests: species (index), frames",
          f"constexpr int TESTS = {len(TESTS)}, TEST_COUNT = {len(TEST_FRAMES)};",
          "inline const int TEST_SPECIES[TESTS] = {" + ", ".join(str(CODES.index(c)) for c in TESTS) + "};",
          "inline const int TEST_FRAME[TEST_COUNT] = {" + ", ".join(str(f) for f in TEST_FRAMES) + "};",
          "inline const float TEST_ROT[TESTS][TEST_COUNT][16][4] = {"]
    T_P = {c: [hpose(f, HOLDS[c]["rp"], HOLDS[c]["vy"], HOLDS[c]["A"]) for f in TEST_FRAMES] for c in TESTS}
    for c in TESTS:
        h.append("    {")
        for rot, _ in T_P[c]:
            h.append("        {" + ", ".join(fq(rot[b]) for b in BONES) + "},")
        h.append("    },")
    h += ["};", "inline const float TEST_BASE[TESTS][TEST_COUNT][3] = {"
          + ", ".join("{" + ", ".join(fv(bt) for _, bt in T_P[c]) + "}" for c in TESTS) + "};",
          "inline const float TEST_PROGRESS[TEST_COUNT] = {" + ", ".join(fl(progress(f)) for f in TEST_FRAMES) + "};",
          "inline const float TEST_VROT[TESTS][TEST_COUNT][16][4] = {"]
    for c in TESTS:
        h.append("    {")
        for f in TEST_FRAMES:
            r = vhpose(f, HOLDS[c]["rv"])
            h.append("        {" + ", ".join(fq(r[b]) for b in BONES) + "},")
        h.append("    },")
    h += ["};", "", "} // namespace Native::Port::HugData", ""]
    open(HEADER, "w", newline="\n").write("\n".join(h))
    print("wrote", HEADER)

# ---- pictures to look at: the real meshes ----
def picture(codes, frames, path, views=None):
    import hug_view as hv
    views = views or [("side", 90.0, 5.0), ("game camera", 180.0, 40.0), ("front-left", 35.0, 12.0)]
    Pm = hv.Actor.player()
    out = None
    from PIL import Image
    for r, c in enumerate(codes):
        V = hv.Actor.villager(SPECIES[c]["model"])
        hd = HOLDS[c]
        cols = []
        for f in frames:
            wq, pos, vq, vp = posed(c, f)
            cols.append([Pm.posed(wq, pos), V.posed(vq, vp, place=(hd["L"], hd["D"]))])
        sh = hv.sheet(cols, views=views, labels=[f"{c} f{f}" for f in frames], size=(250, 280), scale=5.0, centre=(4.0, 21.0, 1.0))
        if out is None: out = Image.new("RGB", (sh.size[0], sh.size[1] * len(codes)), (255, 255, 255))
        out.paste(sh, (0, r * sh.size[1]))
    out.save(path)
    print("picture:", path)

if WRITE:
    picture([c for c in ("cat", "wol", "bea", "ham") if c in HOLDS], [0, 12, 20, 26, 34, 60, 104, 112, 118, 152], PREVIEW,
            views=[("side", 90.0, 5.0), ("game camera", 180.0, 40.0)])
