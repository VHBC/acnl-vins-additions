"""The cheek kiss's animations (the relationships' phase 2, 2026-11-16: native/port_pet.cpp, the cheek part, and
port_kiss.cpp): a partner kisses the player's cheek.

The player turns its head to its left and offers its right cheek; the villager leans in with its hands behind its
back and puts the tip of its snout (its face's frontmost point) on that cheek, square to it, eyes shut; then it steps
back, pleased, and the player puts a hand to its cheek, bashful. As the hug: the player walks (port_kiss.cpp) to a spot
STEP short of where it stands for the kiss, takes two small steps in, and two back at the end (feet planted: the hug's
gait and leg IK); the villager stands where it is.

Per species, worked out HERE against its real head mesh (hug_rig.py): the cheek is a point on the player's head
ball (radius RP round "feel") whose height is solved so that the villager, leaning as little as it can, reaches it
with its snout pointed straight into the ball; the villager's place (DIST ahead, SIDE to the player's left: negative =
to its right) follows. Small villagers: the player bends its knees; tall ones bow more. The rest of the villager's
head is checked to stay off the ball.

Outputs (as build_hug_anim.py's): romfs/Vins/Anim/vins_cheek.bcres (vins_cheek_live, vins_cheeked_live),
native/port_cheek_data.h, work/cheek_anim_preview.png. HUG_NO_WRITE=1: work it out, write nothing.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from hug_rig import *
import cgfx_anim as ca

OUT = sys.argv[1] if len(sys.argv) > 1 else r"C:/Projects/acnl-outdoor-furniture/mod/romfs/Vins/Anim/vins_cheek.bcres"
HEADER = r"D:/acnl-recomp/ACNLRecomp/src/core/arm/recomp/native/port_cheek_data.h"
PREVIEW = r"C:/Projects/acnl-outdoor-furniture/work/cheek_anim_preview.png"
WRITE = os.environ.get("HUG_NO_WRITE") != "1"

# ---- the timeline (frames) ----
N = 120
# (Order matters, seen in the pictures: the villager aims its snout BEFORE the player steps in, and the player steps
# back BEFORE the villager straightens; a standing head at the kiss's distance is inside the other.)
T_HANDS0, T_HANDS = 0, 12       # the villager's hands behind its back
T_IN0, T_IN = 2, 16             # it leans and aims its snout at the cheek
T_TURN0, T_TURN = 4, 18         # the player's head turns: the cheek offered
T_STEP0, T_STEP1 = 10, 26       # two small steps in
T_KNEE0, T_KNEE = 14, 28        # its knees bend for a small villager
T_CLOSE, T_SHUT_OPEN = 26, 50   # both shut their eyes (port_kiss.cpp)
T_NUZ0, T_NUZ1 = 28, 48         # a little nuzzle
T_BACK0, T_BACK1 = 50, 66       # two steps back
T_UNTURN0, T_UNTURN = 52, 64    # the player's head turns back, its knees straighten
T_OUT0, T_OUT = 58, 74          # the villager straightens
T_TOUCH0, T_TOUCH = 58, 72      # the player's right hand to its cheek
T_UNTOUCH0, T_UNTOUCH = 96, 108
T_HANDS_OFF0, T_HANDS_OFF = 80, 94   # the villager's hands come from behind its back
TV_HAPPY = 74                   # the villager's wiggle
SWINGS = 2
LEAD, LIFT = 2.0, 1.1
LEG_SLACK = 0.15

# ---- the sizes ----
RP = 10.5                       # the player's head: a ball round "feel"
TOUCH = 0.25                    # the snout this far off the ball (a touch)
GAP = 0.4                       # every other part of the villager's head at least this far off
GAP_STAND = 1.5                 # two standing heads where the steps begin
GAP_BODY = 0.6
P_YAW, P_ROLL, P_PITCH = 0.75, -0.15, 0.0   # the player's head: turned left, tilted to its right (away), level
CHEEK = (-0.88, -0.20, 0.42)    # the right cheek on the player's head ball (head space: +x left, +y up, +z ahead)
SMALL0, KNEES_MAX = 4.0, 8.0    # the player's knees: its head may be this much higher than the villager's
LEANS = [0.06 + 0.04 * k for k in range(14)]     # the villager's lean (hips share LEAN_HIPS), the least that works
LEAN_HIPS = 0.4
STEP_MIN, STEP_MAX = 6.0, 14.0
P_FRONT, P_BACK, P_HALF = 5.0, 5.4, 5.6

# ---- small helpers (as build_hug_anim.py's) ----
def trunk_lean(lean):
    wb = qmul(qaxis(X, LEAN_HIPS * lean), W0["base"])
    wc = qmul(qaxis(X, lean), W0["chest"])
    return wb, wc

def trunk_locals(rot, wb, wc, wh):
    rot["base"] = wb
    rot["chest"] = qmul(qconj(wb), wc)
    rot["head"] = qmul(qconj(wc), wh)
    rot["waist"] = qmul(qconj(wb), W0["waist"])

def head_rot(pitch, roll, yaw):
    """a head in the world: down by pitch, tilted to its right by roll (negative: its left), turned LEFT by yaw"""
    return qmul(qmul(qmul(qaxis(Y, yaw), qaxis(Zax, -roll)), qaxis(X, pitch)), BWH)

def arm_locals(rot, wc, S, target, l, pole, bw, xb, arm):
    a1, a2, hand = arm, arm[0] + "arm2", arm[0] + "hand"
    u1, u2, short = ik2(S, target, l[0], l[1], pole)
    t1 = qmul(arc(xb[a1], u1), bw[a1])
    t2 = qmul(arc(xb[a2], u2), bw[a2])
    rot[a1] = qnorm(qmul(qconj(wc), t1))
    rot[a2] = qnorm(qmul(qconj(t1), t2))
    rot[hand] = R0[hand]
    return short

def least(ok, lo, hi):
    if ok(lo): return lo
    for _ in range(22):
        mid = 0.5 * (lo + hi)
        if ok(mid): hi = mid
        else: lo = mid
    return hi

def spine_at(pos, y):
    chain = [pos["base"], pos["chest"], pos["head"]]
    if y <= chain[0][1]: return chain[0][0], chain[0][2]
    for a, b in zip(chain, chain[1:]):
        if y <= b[1]:
            t = (y - a[1]) / max(b[1] - a[1], 1e-6)
            return a[0] + (b[0] - a[0]) * t, a[2] + (b[2] - a[2]) * t
    return chain[-1][0], chain[-1][2]

HIP = {s: qrot(W0["waist"], T[s + "foot1"]) for s in ("L", "R")}
FOOT0 = {s: P0[s + "foot3"] for s in ("L", "R")}
LEG_MAX = LEG1 + LEG2 - LEG_SLACK

def progress(f):
    if f <= T_STEP1: return smooth((f - T_STEP0) / (T_STEP1 - T_STEP0))
    return 1.0 - smooth((f - T_BACK0) / (T_BACK1 - T_BACK0))

def gait(f, A):
    if f <= T_STEP1: u, a, b, order = (f - T_STEP0) / (T_STEP1 - T_STEP0), 0.0, A, "RL"
    else: u, a, b, order = (f - T_BACK0) / (T_BACK1 - T_BACK0), A, 0.0, "LR"
    u = clamp(u, 0.0, 1.0)
    p = a + (b - a) * smooth(u)
    at = {"L": a, "R": a}
    lift = {"L": 0.0, "R": 0.0}
    for i in range(SWINGS):
        side = order[i]
        s = clamp(u * SWINGS - i, 0.0, 1.0)
        if s >= 1.0: at[side] = b
        elif s > 0.0:
            at[side] = at[side] + (b - at[side]) * smooth(s)
            lift[side] = LIFT * math.sin(math.pi * s)
    return {s: (at[s] - p, lift[s]) for s in ("L", "R")}

def legs(rot, by, feet):
    ww = W0["waist"]
    tgt = {}
    for s in ("L", "R"):
        dz, lf = feet[s]
        tgt[s] = (FOOT0[s][0], FOOT0[s][1] + lf, FOOT0[s][2] + dz)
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

# ---- the player's poses (the same for every species but its knees) ----
def player_turned():
    """the player with its cheek offered: local rotations (head only; the knees are the timeline's)"""
    rot = dict(R0)
    trunk_locals(rot, W0["base"], W0["chest"], head_rot(P_PITCH, P_ROLL, P_YAW))
    return rot

TOUCH_CHEEK = (-0.93, -0.30, 0.22)   # where its hand goes on its right cheek (further back than the kiss: not the eye)
TOUCH_POLE = (-0.5, -1.0, 0.1)
def player_touch():
    """after: head straight (a little down, tilted), its right hand on its right cheek; -> the pose (the head only:
    the arm is made each frame) and the hand's way: from where it hangs to the cheek (from the shoulder)"""
    rot = dict(R0)
    trunk_locals(rot, W0["base"], W0["chest"], head_rot(0.12, 0.10, 0.0))
    wq, pos = fk(rot, (0.0, BASE_Y, 0.0))
    turn = qmul(wq["head"], qconj(BWH))
    cheek = add(pos["feel"], qrot(turn, mul(unit(TOUCH_CHEEK), RP + 1.0)))
    return rot, sub(P0["Rhand"], P0["Rarm1"]), sub(cheek, P0["Rarm1"])

P_TURN = player_turned()
P_TOUCH, HAND_REST, HAND_CHEEK = player_touch()

def touch_arm(rot, touch):
    """the right arm on its way to the cheek (touch 0..1): IK to a point along the line, blended in from the arm as it
    hangs over the first quarter (so touch 0 is the standing arm exactly)"""
    if touch <= 0.0:
        return
    target = add(P0["Rarm1"], lerp(HAND_REST, HAND_CHEEK, touch))
    ik = {}
    arm_locals(ik, W0["chest"], P0["Rarm1"], target, ARM, TOUCH_POLE, BW, XB, "Rarm1")
    k = min(1.0, touch * 4.0)
    for b in ("Rarm1", "Rarm2"):
        rot[b] = slerp(R0[b], ik[b], k)

# ---- the plan: one species' kiss ----
def snout_tip(s):
    """the frontmost point of its face (head-level, from feel), near the middle line"""
    mid = [p for p in s["head"] if abs(p[0]) < 2.5] or s["head"]
    return max(mid, key=lambda p: p[2])

def villager_pose(s, lean, d_v):
    """the villager leaning `lean`, its snout pointed along d_v (its own space): local rotations, world rotations,
    joint positions"""
    rot = dict(R0)
    wb, wc = trunk_lean(lean)
    tip = unit(snout_tip(s))
    wh = qmul(arc(tip, unit(d_v)), BWH)
    trunk_locals(rot, wb, wc, wh)
    vq, vp = fk(rot, None, s["skel"])
    return rot, wc, vq, vp

def plan(code):
    s = SPECIES[code]
    tip = snout_tip(s)
    tl = length(tip)
    dy = s["feel_y"] - P0["feel"][1]
    best = None
    for vy in [0.0] + [-k for k in range(1, int(KNEES_MAX) + 1)]:
        if vy < 0 and dy - vy > -SMALL0 + 2.0: break     # knees only as far as a small villager needs
        bt = (0.0, BASE_Y + vy, 0.0)
        rp = dict(P_TURN)
        wq, pos = fk(rp, bt)
        turn = qmul(wq["head"], qconj(BWH))
        n0 = unit(qrot(turn, CHEEK))                     # the cheek's outward direction as offered
        h = unit((n0[0], 0.0, n0[2]))
        for lean in LEANS:
            def at(e):
                n = add(mul(h, math.cos(e)), (0.0, math.sin(e), 0.0))
                T_ = add(pos["feel"], mul(n, RP + TOUCH))
                d = mul(n, -1.0)                         # the snout points into the ball
                d_v = (-d[0], d[1], -d[2])               # (in the villager's own space: it faces back at us)
                rot, wc, vq, vp = villager_pose(s, lean, d_v)
                F = add(T_, mul(n, tl))                  # its feel, in our space
                return F[1] - vp["feel"][1], n, T_, F, rot, wc, vq, vp
            lo, hi = -0.75, 0.75
            r_lo, r_hi = at(lo)[0], at(hi)[0]
            if r_lo * r_hi > 0:
                continue                                 # this lean can't make the heights meet
            for _ in range(30):
                mid = 0.5 * (lo + hi)
                if (at(mid)[0] > 0) == (r_lo > 0): lo = mid
                else: hi = mid
            _, n, T_, F, rot, wc, vq, vp = at(0.5 * (lo + hi))
            L, D = F[0] + vp["feel"][0], F[2] + vp["feel"][2]
            # the rest of its head off the ball
            hturn = qmul(vq["head"], qconj(BWH))
            cloud = [add(vp["feel"], qrot(hturn, p)) for p in s["head"]]
            gaps = [length(sub(flip(p, D, L), pos["feel"])) - RP for p in cloud
                    if length(sub(p, add(vp["feel"], qrot(hturn, tip)))) > 2.5]
            g = min(gaps) if gaps else 9.0
            if g < 0.1:   # another part sticks out further (a gorilla's lips): back along the kiss's line till it just touches
                L, D = L + n[0] * (0.1 - g), D + n[2] * (0.1 - g)
                gaps = [length(sub(flip(p, D, L), pos["feel"])) - RP for p in cloud]
                g = min(gaps)
            # the bodies apart
            yc = min(pos["chest"][1], vp["chest"][1]) + 1.0
            px, pz = spine_at(pos, yc); vx, vz = spine_at(vp, yc)
            cx, cz = L - vx, D - vz
            dx, dz = (cx - px) / (P_HALF + s["half"] + GAP_BODY), (cz - pz) / (P_FRONT + s["front"] + GAP_BODY)
            body = math.hypot(dx, dz) >= 1.0
            # its head turned from its body (the snout's way against straight ahead) must stay natural
            yaw = math.atan2(abs(d_v_x := -(-n[0])), max(abs(-n[2]), 1e-6))
            e_up = math.asin(clamp(n[1], -1, 1))
            ok = g >= GAP and body and abs(math.atan2(n[0], n[2])) < 1.2
            cost = lean * 10 - vy * 0.6 + abs(e_up) * 8 + (0 if ok else 100) + max(0.0, GAP - g) * 50
            if best is None or cost < best[0]:
                best = (cost, dict(code=code, D=D, L=L, vy=vy, lean=lean, e=e_up, gap=g, body=body, ok=ok, rv=rot, wcv=wc,
                                   vp=vp, pos=pos, n=n))
    h = best[1]
    # its hands behind its back
    vp, rv, wcv = h["vp"], h["rv"], h["wcv"]
    yb = vp["base"][1] + 1.5
    for side, arm in ((1, "Larm1"), (-1, "Rarm1")):
        target = (side * 1.2, yb, vp["base"][2] - s["back"] - 1.8)
        arm_locals(rv, wcv, vp[arm], target, s["arm"], (side * 1.0, -0.6, -0.6), s["BW"], s["XB"], arm)
    # where the steps begin: two standing heads clear
    sq, sp_ = fk(R0, None, s["skel"])
    hturn = qmul(sq["head"], qconj(BWH))
    stand = [add(sp_["feel"], qrot(hturn, p)) for p in s["head"]]
    A = least(lambda a: min(length(sub(flip(p, h["D"] + a, h["L"]), P0["feel"])) for p in stand) - RP >= GAP_STAND,
              STEP_MIN, STEP_MAX)
    h.update(A=A, rv=rv)
    return h

CODES = list(SPECIES)
PLANS = {c: plan(c) for c in CODES}
print("per species: the villager's root ahead / to the side (negative: to the player's right), the steps, the "
      "player's knees, the villager's lean, the cheek's height on the ball, its head's gap elsewhere, bodies apart")
for c in CODES:
    h = PLANS[c]
    print(f"  {c}: D {h['D']:5.1f}  L {h['L']:+5.1f}  steps {h['A']:4.1f}  knees {h['vy']:+.0f}  lean {h['lean']:.2f}  "
          f"cheek {h['e']:+.2f}  gap {h['gap']:+.2f}  body {'ok' if h['body'] else 'TOUCH'}{'' if h['ok'] else '  (NOT OK)'}")

# ---- the timeline: both blend between standing and the kiss ----
def ramp(f, a, b): return smooth((f - a) / (b - a))
def weights(f):
    """the player's head turned, its knees, its hand on its cheek; the villager leaning in, its hands behind it"""
    turn = ramp(f, T_TURN0, T_TURN) - ramp(f, T_UNTURN0, T_UNTURN)
    knee = ramp(f, T_KNEE0, T_KNEE) - ramp(f, T_UNTURN0, T_UNTURN)
    touch = ramp(f, T_TOUCH0, T_TOUCH) - ramp(f, T_UNTOUCH0, T_UNTOUCH)
    lean = ramp(f, T_IN0, T_IN) - ramp(f, T_OUT0, T_OUT)
    hands = ramp(f, T_HANDS0, T_HANDS) - ramp(f, T_HANDS_OFF0, T_HANDS_OFF)
    return turn, knee, touch, lean, hands

def cpose(f, vy, A):
    """the player at frame f: local rotations, the base's translation"""
    turn, knee, touch, _, _ = weights(f)
    rot = {}
    for n in BONES:
        rot[n] = slerp(slerp(R0[n], P_TURN[n], turn), P_TOUCH[n], touch)
    touch_arm(rot, touch)
    by = legs(rot, BASE_Y + vy * knee, gait(f, A))
    return rot, (0.0, by, 0.0)

VARMS = ("Larm1", "Larm2", "Lhand", "Rarm1", "Rarm2", "Rhand")
def vcpose(f, H, nuz_amp):
    """the villager at frame f (its nuzzle this big): local rotations"""
    _, _, _, lean, hands = weights(f)
    rot = {}
    for n in BONES:
        rot[n] = slerp(R0[n], H[n], hands if n in VARMS else lean)
    k = clamp((f - T_NUZ0) / 6.0, 0.0, 1.0) * clamp((T_NUZ1 - f) / 6.0, 0.0, 1.0)
    nuz = nuz_amp * k * math.sin(2 * math.pi * (f - T_NUZ0) / 10.0)      # a little nuzzle
    rot["head"] = qmul(qaxis(Zax, nuz), rot["head"])
    t = clamp((f - TV_HAPPY) / (N - 10 - TV_HAPPY), 0.0, 1.0)
    wig, lift = math.sin(4 * math.pi * t) * math.sin(math.pi * t), math.sin(math.pi * t)    # pleased
    rot["chest"] = qmul(qaxis(Zax, 0.07 * wig), rot["chest"])
    rot["head"] = qmul(qmul(qaxis(Zax, -0.09 * wig), qaxis(X, -0.10 * lift)), rot["head"])
    return rot

def posed(c, f):
    h, s = PLANS[c], SPECIES[c]
    rp, bt = cpose(f, h["vy"], h["A"])
    back = (1.0 - progress(f)) * h["A"]
    wq, pos = fk(rp, bt)
    pos = {k: (p[0], p[1], p[2] - back) for k, p in pos.items()}
    vq, vp = fk(vcpose(f, h["rv"], h.get("nuz", 0.0)), None, s["skel"])
    return wq, pos, vq, vp

def worst_gap(c, frames):
    h, s = PLANS[c], SPECIES[c]
    worst, at = 9.0, 0
    for f in frames:
        wq, pos, vq, vp = posed(c, f)
        hturn = qmul(vq["head"], qconj(BWH))
        g = min(length(sub(flip(add(vp["feel"], qrot(hturn, p)), h["D"], h["L"]), pos["feel"])) for p in s["head"]) - RP
        if g < worst: worst, at = g, f
    return worst, at

worst_all = 9.0
for c in CODES:
    h = PLANS[c]
    for amp in (0.07, 0.05, 0.03, 0.015, 0.0):    # the biggest nuzzle that keeps the rest of the head off
        h["nuz"] = amp
        if worst_gap(c, range(T_NUZ0, T_NUZ1 + 1, 2))[0] >= -0.1:
            break
    worst, at = worst_gap(c, range(0, N + 1, 2))
    worst_all = min(worst_all, worst)
    if worst < -0.3: print(f"  {c}: the heads come within {worst:+.2f} at frame {at}")
print(f"through the whole animation the heads stay {worst_all:+.2f} apart at the least (the kiss itself: {TOUCH})")

def tracks(seq, with_base_t):
    out = []
    for n in BONES:
        rots = []
        for rot, _ in seq:
            q = rot[n]
            if rots and sum(x * y for x, y in zip(rots[-1], q)) < 0: q = tuple(-v for v in q)
            rots.append(q)
        out.append((n, rots, [bt for _, bt in seq] if (n == "base" and with_base_t) else None))
    return out

def fl(v):
    t_ = f"{v:.9g}"
    return (t_ if ("." in t_ or "e" in t_) else t_ + ".0") + "f"
def fq(q): return "{" + ", ".join(fl(v) for v in q) + "}"
def fv(v): return "{" + ", ".join(fl(x) for x in v) + "}"
TESTS = [c for c in ("cat", "ham", "wol") if c in PLANS]
TEST_FRAMES = [0, 6, 12, 16, 20, 26, 32, 40, 50, 56, 62, 68, 74, 84, 96, 100, 104, 110, 120]

if WRITE:
    assert len(CODES) == 35 and len(TESTS) == 3
    cat = PLANS["cat"]
    anims = [dict(name="vins_cheek_live", frames=N, loop=False,
                  tracks=tracks([cpose(f, cat["vy"], cat["A"]) for f in range(N + 1)], True)),
             dict(name="vins_cheeked_live", frames=N, loop=False,
                  tracks=tracks([(vcpose(f, cat["rv"], cat["nuz"]), None) for f in range(N + 1)], False))]
    data = ca.write(anims)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "wb").write(data)
    print(f"wrote {OUT}: {len(data)} bytes, 2 animations of {N} frames")
    h = ["// GENERATED by the mod's tools/build_cheek_anim.py (C:/Projects/acnl-outdoor-furniture): do not edit.",
         "// The cheek kiss's timeline, the player's two poses, each species' kiss (the villager's pose, where it stands,",
         "// the steps, the player's knees) and test frames port_pet.cpp makes again and compares at boot.",
         "#pragma once", "", "namespace Native::Port::CheekData {", "",
         f"constexpr int N = {N}, T_STEP0 = {T_STEP0}, T_STEP1 = {T_STEP1}, T_TURN0 = {T_TURN0}, T_TURN = {T_TURN}, T_KNEE0 = {T_KNEE0}, T_KNEE = {T_KNEE};",
         f"constexpr int T_IN0 = {T_IN0}, T_IN = {T_IN}, T_HANDS0 = {T_HANDS0}, T_HANDS = {T_HANDS}, T_CLOSE = {T_CLOSE}, T_SHUT_OPEN = {T_SHUT_OPEN};",
         f"constexpr int T_NUZ0 = {T_NUZ0}, T_NUZ1 = {T_NUZ1}, T_OUT0 = {T_OUT0}, T_OUT = {T_OUT}, T_UNTURN0 = {T_UNTURN0}, T_UNTURN = {T_UNTURN};",
         f"constexpr int T_TOUCH0 = {T_TOUCH0}, T_TOUCH = {T_TOUCH}, T_UNTOUCH0 = {T_UNTOUCH0}, T_UNTOUCH = {T_UNTOUCH}, T_HANDS_OFF0 = {T_HANDS_OFF0}, T_HANDS_OFF = {T_HANDS_OFF};",
         f"constexpr int T_BACK0 = {T_BACK0}, T_BACK1 = {T_BACK1}, TV_HAPPY = {TV_HAPPY}, SWINGS = {SWINGS};",
         f"constexpr float LIFT = {LIFT}f, LEG_SLACK = {LEG_SLACK}f;",
         "inline const float HAND_REST[3] = " + fv(HAND_REST) + ", HAND_CHEEK[3] = " + fv(HAND_CHEEK) + ", TOUCH_POLE[3] = "
         + fv(TOUCH_POLE) + ";   // the hand's way to the cheek, from the shoulder",
         "inline const float P_TURN[16][4] = {" + ", ".join(fq(P_TURN[b]) for b in BONES) + "};   // the player, its cheek offered",
         "inline const float P_TOUCH[16][4] = {" + ", ".join(fq(P_TOUCH[b]) for b in BONES) + "};   // ... its head after (the hand: IK)",
         "", "// by the model's code: where the villager's root is from the player's in the kiss (ahead, to its left); how far the",
         "// player steps in for it (and back); how far its knees bend; the villager's pose (16 local rotations)",
         f"constexpr int SPECIES = {len(CODES)};",
         "inline const char* const CODE[SPECIES] = {" + ", ".join(f'"{c}"' for c in CODES) + "};",
         "inline const float DIST[SPECIES] = {" + ", ".join(fl(PLANS[c]["D"]) for c in CODES) + "};",
         "inline const float SIDE[SPECIES] = {" + ", ".join(fl(PLANS[c]["L"]) for c in CODES) + "};",
         "inline const float STEP[SPECIES] = {" + ", ".join(fl(PLANS[c]["A"]) for c in CODES) + "};",
         "inline const float KNEES[SPECIES] = {" + ", ".join(fl(PLANS[c]["vy"]) for c in CODES) + "};",
         "inline const float NUZ[SPECIES] = {" + ", ".join(fl(PLANS[c]["nuz"]) for c in CODES) + "};   // the nuzzle's size",
         "inline const float HOLD_V[SPECIES][16][4] = {"]
    for c in CODES:
        h.append("    {" + ", ".join(fq(PLANS[c]["rv"][b]) for b in BONES) + "},")
    h += ["};", "", f"constexpr int TESTS = {len(TESTS)}, TEST_COUNT = {len(TEST_FRAMES)};",
          "inline const int TEST_SPECIES[TESTS] = {" + ", ".join(str(CODES.index(c)) for c in TESTS) + "};",
          "inline const int TEST_FRAME[TEST_COUNT] = {" + ", ".join(str(f) for f in TEST_FRAMES) + "};",
          "inline const float TEST_PROGRESS[TEST_COUNT] = {" + ", ".join(fl(progress(f)) for f in TEST_FRAMES) + "};",
          "inline const float TEST_ROT[TESTS][TEST_COUNT][16][4] = {"]
    T_P = {c: [cpose(f, PLANS[c]["vy"], PLANS[c]["A"]) for f in TEST_FRAMES] for c in TESTS}
    for c in TESTS:
        h.append("    {")
        for rot, _ in T_P[c]:
            h.append("        {" + ", ".join(fq(rot[b]) for b in BONES) + "},")
        h.append("    },")
    h += ["};", "inline const float TEST_BASE[TESTS][TEST_COUNT][3] = {"
          + ", ".join("{" + ", ".join(fv(bt) for _, bt in T_P[c]) + "}" for c in TESTS) + "};",
          "inline const float TEST_VROT[TESTS][TEST_COUNT][16][4] = {"]
    for c in TESTS:
        h.append("    {")
        for f in TEST_FRAMES:
            r = vcpose(f, PLANS[c]["rv"], PLANS[c]["nuz"])
            h.append("        {" + ", ".join(fq(r[b]) for b in BONES) + "},")
        h.append("    },")
    h += ["};", "", "} // namespace Native::Port::CheekData", ""]
    open(HEADER, "w", newline="\n").write("\n".join(h))
    print("wrote", HEADER)

def picture(codes, frames, path, views=None):
    import hug_view as hv
    from PIL import Image
    views = views or [("other side", 270.0, 5.0), ("game camera", 180.0, 40.0)]
    Pm = hv.Actor.player()
    out = None
    for r, c in enumerate(codes):
        V = hv.Actor.villager(SPECIES[c]["model"])
        h = PLANS[c]
        cols = []
        for f in frames:
            wq, pos, vq, vp = posed(c, f)
            cols.append([Pm.posed(wq, pos), V.posed(vq, vp, place=(h["L"], h["D"]))])
        sh = hv.sheet(cols, views=views, labels=[f"{c} f{f}" for f in frames], size=(230, 270), scale=4.6, centre=(-3.0, 21.0, 4.0))
        if out is None: out = Image.new("RGB", (sh.size[0], sh.size[1] * len(codes)), (255, 255, 255))
        out.paste(sh, (0, r * sh.size[1]))
    out.save(path)
    print("picture:", path)

if WRITE:
    picture([c for c in ("cat", "wol", "bea", "ham") if c in PLANS], [0, 10, 18, 26, 38, 54, 62, 72, 100, 120], PREVIEW)
elif os.environ.get("CHEEK_PIC"):
    picture(os.environ["CHEEK_PIC"].split(","), [0, 10, 18, 26, 38, 54, 62, 72, 100, 120], PREVIEW)

# ---- pictures: the hold, real meshes ----
def picture_hold(codes, path):
    import hug_view as hv
    Pm = hv.Actor.player()
    cols = []
    for c in codes:
        h = PLANS[c]
        rp = dict(P_TURN)
        bt = (0.0, BASE_Y + h["vy"], 0.0)
        legs(rp, bt[1], {"L": (0.0, 0.0), "R": (0.0, 0.0)})
        wq, pos = fk(rp, bt)
        vq, vp = fk(h["rv"], None, SPECIES[c]["skel"])
        V = hv.Actor.villager(SPECIES[c]["model"])
        cols.append([Pm.posed(wq, pos), V.posed(vq, vp, place=(h["L"], h["D"]))])
    views = [("side", 90.0, 5.0), ("other side", 270.0, 5.0), ("game camera", 180.0, 40.0), ("front-left", 35.0, 12.0)]
    hv.sheet(cols, views=views, labels=codes, size=(250, 280), scale=5.0, centre=(0.0, 21.0, 6.0)).save(path)
    print("picture:", path)

if os.environ.get("CHEEK_HOLD_PIC"):
    picture_hold(os.environ["CHEEK_HOLD_PIC"].split(","), r"C:/Projects/acnl-outdoor-furniture/work/cheek_hold.png")
