"""The pattern roller's use animation (romfs/Vins/Anim/vins_roll.bcres, "vins_roll"): the player bends, puts the
roller down on the ground in front, rolls it forward over the next tile and back, and straightens up.

It stands in for the watering can's pour (animation 0x64, jyoro_raise1, 60 frames) while the roller is in the hand
(native port_dpages.cpp aims 0x64's table entry at it), so it starts and ends in the can's carry pose (nml_wait1 with
jyoro_wait1's right arm) and is 60 frames long like the pour.

The roller is the model's (build_roller_model.py): in the hand's frame (the right hand bone, no offset) its sleeve's
centre is ROLL_C and it lies along the hand's Y. Each frame the roller's spot on the ground is planned first; the hand
is turned so the sleeve lies across (world X) with the grip pitched by PHI, put where that leaves the sleeve on the
ground, and the right arm reaches it (two-bone IK) from a trunk that leans and sinks with the reach. The feet stay
planted (leg IK). Checked here: the sleeve's lowest point on the ground through the stroke, never under it.

A second animation, "vins_roll_walk" (the user, 2026-11-16: hold A to keep going, "Walk and roll"): the right arm
only (Rarm1, Rarm2, Rhand, as the can's carry pose jyoro_wait1 has), the roller held down on the ground a little ahead,
from an upright chest, so the game's own walk keeps the legs and the body. Native port_dpages.cpp puts it in place of
the carry pose (animation 5) while A is held. Checked here over the stock walk (nml_walk1): the sleeve stays near the
ground through the step.

usage: build_roll_anim.py [out.bcres]   (+ work/roller/roll_preview.png, roll_walk_preview.png)
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault("HUG_ONLY", "cat00")             # (hug_rig measures villagers: one is enough)
from hug_rig import *
import cgfx_anim as ca
import build_roller_model as brm

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT_DIR, "mod", "romfs", "Vins", "Anim", "vins_roll.bcres")
PREVIEW = os.path.join(ROOT_DIR, "work", "roller", "roll_preview.png")
AN = ROOT + "/HumanAnim/humanAnimCommon.bcres"

N = 60
T_DOWN = (0, 14)          # from the carry pose to the roller on the ground
T_FWD = (14, 27)          # rolled forward
T_BACK = (27, 40)         # and back
T_UP = (44, 60)           # back to the carry pose
LAY_FRAME = 16            # the design goes down here (native: port_dpages.cpp ROLL_LAY_FRAME)
Z0, Z1 = 12.0, 19.5       # the sleeve's centre ahead of the player: where it lands, how far it rolls
XR = -4.0                 # ... and sideways (the right hand's side, a little in)
PHI = 0.10                # the grip pitched down this much (radians) as it rolls
LEAN_H = (0.25, 0.40)     # the hips lean forward (at Z0, at Z1)
LEAN_C = (0.28, 0.50)     # the chest leans further
SINK = (1.8, 2.8)         # the body sinks (knees bend)
HEAD_DOWN = 0.32          # looking down at the roller

ROLL_C = brm.ROLL_C
ROLL_R = brm.ROLL_R
X, Y, Zax = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)

sk_ = sk
stand = ca.read_anim(AN, "nml_wait1", sk_)["bones"]
carry_arm = ca.read_anim(AN, "jyoro_wait1", sk_)["bones"]


def carry_pose():
    rot, bt = {}, None
    for n in BONES + ["root"]:
        src = carry_arm.get(n) or stand.get(n)
        if not src:
            if n in BONES:
                rot[n] = R0.get(n, REST[n])           # (bones the stand leaves out: as they stand)
            continue
        q, t, s = src[0]
        rot[n] = qnorm(q)
        if n == "base":
            bt = t
    return rot, bt


CARRY, CARRY_BT = carry_pose()


def basis_quat(xw, yw, zw):
    """the rotation taking the local axes to xw, yw, zw (columns)"""
    m = [xw[0], yw[0], zw[0], 0.0, xw[1], yw[1], zw[1], 0.0, xw[2], yw[2], zw[2], 0.0]
    return qnorm(ca.quat_from_mat(m))


def hand_frame(phi):
    """the hand's world rotation with the roller across (its Y on world +X) and the grip (its Z) pointing forward,
    pitched down by phi"""
    zw = (0.0, -math.sin(phi), math.cos(phi))
    yw = (1.0, 0.0, 0.0)
    xw = cross(yw, zw)
    return basis_quat(xw, yw, zw)


def trunk(lean_h, lean_c):
    wb = qmul(qaxis(X, lean_h), W0["base"])
    wc = qmul(qaxis(X, lean_c), W0["chest"])
    return wb, wc


HIP = {s: qrot(W0["waist"], T[s + "foot1"]) for s in ("L", "R")}
FOOT0 = {s: P0[s + "foot3"] for s in ("L", "R")}
LEG_MAX = LEG1 + LEG2 - 0.15


def legs(rot, by, wb):
    """feet planted where they stand; the hips follow the base -> the base's height (lowered if the legs need it)"""
    ww = qmul(wb, qmul(qconj(W0["base"]), W0["waist"]))
    hips = {s: qrot(ww, T[s + "foot1"]) for s in ("L", "R")}
    for s in ("L", "R"):
        t = FOOT0[s]
        hx, hz = hips[s][0] - t[0], hips[s][2] - t[2]
        top = t[1] + math.sqrt(max(LEG_MAX * LEG_MAX - hx * hx - hz * hz, 0.0)) - hips[s][1]
        by = min(by, top)
    for s in ("L", "R"):
        hip = add((0.0, by, 0.0), hips[s])
        v1, v2, _ = ik2(hip, FOOT0[s], LEG1, LEG2, (0.3 if s == "L" else -0.3, 0.0, 1.0))
        t1 = qmul(arc(XB[s + "foot1"], v1), BW[s + "foot1"])
        t2 = qmul(arc(XB[s + "foot2"], v2), BW[s + "foot2"])
        rot[s + "foot1"] = qnorm(qmul(qconj(ww), t1))
        rot[s + "foot2"] = qnorm(qmul(qconj(t1), t2))
        rot[s + "foot3"] = qnorm(qmul(qconj(t2), W0[s + "foot3"]))
    rot["waist"] = qnorm(qmul(qconj(wb), ww))
    return by


def roll_z(f):
    if f <= T_FWD[0]:
        return Z0
    if f <= T_FWD[1]:
        return Z0 + (Z1 - Z0) * smooth((f - T_FWD[0]) / (T_FWD[1] - T_FWD[0]))
    if f <= T_BACK[1]:
        return Z1 + (Z0 - Z1) * smooth((f - T_BACK[0]) / (T_BACK[1] - T_BACK[0]))
    return Z0


def weight(f):
    if f <= T_DOWN[1]:
        return smooth((f - T_DOWN[0]) / (T_DOWN[1] - T_DOWN[0]))
    if f >= T_UP[0]:
        return 1.0 - smooth((f - T_UP[0]) / (T_UP[1] - T_UP[0]))
    return 1.0


def roll_pose(z):
    """the pose with the sleeve's centre at (XR, ROLL_R, z) -> (local rotations, base translation, how short the arm fell)"""
    k = (z - Z0) / (Z1 - Z0)
    lh = LEAN_H[0] + (LEAN_H[1] - LEAN_H[0]) * k
    lc = LEAN_C[0] + (LEAN_C[1] - LEAN_C[0]) * k
    sink = SINK[0] + (SINK[1] - SINK[0]) * k
    wb, wc = trunk(lh, lc)
    rot = dict(CARRY)
    rot["base"] = wb
    rot["chest"] = qmul(qconj(wb), wc)
    wh = qmul(qaxis(X, HEAD_DOWN), BWH)
    rot["head"] = qmul(qconj(wc), wh)
    by = legs(rot, T["base"][1] - sink, wb)
    bt = (T["base"][0], by, T["base"][2])
    wq, pos = fk(rot, bt)
    qh = hand_frame(PHI)
    hand = sub((XR, ROLL_R, z), qrot(qh, ROLL_C))
    S = pos["Rarm1"]
    u1, u2, short = ik2(S, hand, ARM[0], ARM[1], (-1.0, -0.3, -0.4))
    t1 = qmul(arc(XB["Rarm1"], u1), BW["Rarm1"])
    t2 = qmul(arc(XB["Rarm2"], u2), BW["Rarm2"])
    rot["Rarm1"] = qnorm(qmul(qconj(wc), t1))
    rot["Rarm2"] = qnorm(qmul(qconj(t1), t2))
    rot["Rhand"] = qnorm(qmul(qconj(t2), qh))
    return rot, bt, short


WALK_X = -5.0             # the roller's centre beside the right foot (the walk's legs keep clear of it)
WALK_SINK = 0.9           # aimed this far under the ground standing: the walk lifts the body up to ~1.8 in a step,
                          # so the roller dips and rises about the ground instead of floating
WALK_PHIS = [0.05 * k for k in range(-4, 17)]
WALK_BONES = ("Rarm1", "Rarm2", "Rhand")


def walk_pose():
    """the arm-only pose: the roller as far ahead as an upright arm can keep it on the ground -> (rot, z, phi)"""
    wq, pos = fk(CARRY, CARRY_BT)
    wc = wq["chest"]
    S = pos["Rarm1"]
    best = None
    for phi in WALK_PHIS:
        qh = hand_frame(phi)
        z = 4.0
        while z < 20.0:
            hand = sub((WALK_X, ROLL_R - WALK_SINK, z + 0.25), qrot(qh, ROLL_C))
            if length(sub(hand, S)) > ARM[0] + ARM[1] - 0.25:
                break
            z += 0.25
        if best is None or z > best[0]:
            best = (z, phi)
    z, phi = best
    qh = hand_frame(phi)
    hand = sub((WALK_X, ROLL_R - WALK_SINK, z), qrot(qh, ROLL_C))
    u1, u2, short = ik2(S, hand, ARM[0], ARM[1], (-1.0, -0.2, -0.6))
    assert short < 0.05, short
    t1 = qmul(arc(XB["Rarm1"], u1), BW["Rarm1"])
    t2 = qmul(arc(XB["Rarm2"], u2), BW["Rarm2"])
    rot = {"Rarm1": qnorm(qmul(qconj(wc), t1)), "Rarm2": qnorm(qmul(qconj(t1), t2)), "Rhand": qnorm(qmul(qconj(t2), qh))}
    return rot, z, phi


def mix(a, b, w):
    out = {}
    for n in set(a) | set(b):
        qa, qb = a.get(n, b.get(n)), b.get(n, a.get(n))
        out[n] = slerp(qa, qb, w)
    return out


def pose(f):
    w = weight(f)
    rr, rbt, short = roll_pose(roll_z(f))
    rot = mix(CARRY, rr, w)
    bt = lerp(CARRY_BT, rbt, w)
    return rot, bt, short if w > 0.999 else 0.0


def sleeve_low(rot, bt):
    """the sleeve's lowest point (world y) for a pose: its circle's bottom at both ends and the middle"""
    wq, pos = fk(rot, bt)
    q, p = wq["Rhand"], pos["Rhand"]
    low = 1e9
    for yy in (-brm.ROLL_HALF, 0.0, brm.ROLL_HALF):
        c = add(p, qrot(q, (ROLL_C[0], yy, ROLL_C[2])))
        ax = qrot(q, (0.0, 1.0, 0.0))
        # the lowest point of a circle of radius R round axis ax: c - R * (the down direction minus its part on ax)
        d = sub((0.0, -1.0, 0.0), mul(ax, -ax[1]))
        L = length(d)
        low = min(low, c[1] - ROLL_R * (L if L > 1e-9 else 0.0))
    return low


def tracks(seq):
    out = []
    for n in BONES:
        rots = []
        for rot, _ in seq:
            q = rot[n]
            if rots and sum(x * y for x, y in zip(rots[-1], q)) < 0:
                q = tuple(-v for v in q)
            rots.append(q)
        out.append((n, rots, [bt for _, bt in seq] if n == "base" else None))
    return out


def main():
    seq, worst = [], 0.0
    for f in range(N + 1):
        rot, bt, short = pose(f)
        seq.append((rot, bt))
        low = sleeve_low(rot, bt)
        w = weight(f)
        if w > 0.999:
            assert abs(low) < 0.35, (f, low)              # on the ground while rolling
            assert short < 0.3, (f, short)                # the arm reaches it
        assert low > -0.35, (f, low)                      # never under the ground
        worst = max(worst, abs(low) if w > 0.999 else 0.0)
    arm, wz, wphi = walk_pose()
    walk = ca.read_anim(AN, "nml_walk1", sk_)
    lows = []
    wseq = []
    for f in range(int(walk["frames"]) + 1):
        rot = {}
        bt = None
        for n in BONES + ["root"]:
            src = walk["bones"].get(n) or stand.get(n)
            if src:
                q, tt, s = src[min(f, len(src) - 1)]
                rot[n] = qnorm(q)
                if n == "base":
                    bt = tt
            elif n in BONES:
                rot[n] = R0.get(n, REST[n])
        rot.update(arm)
        lows.append(sleeve_low(rot, bt))
        wseq.append((rot, bt))
    print(f"walk and roll: sleeve {wz:.2f} ahead, grip pitched {wphi:.2f}; over the walk its lowest point "
          f"{min(lows):.2f} .. {max(lows):.2f} (0 = on the ground)")
    assert min(lows) > -1.2 and max(lows) < 1.2, lows
    arm_tracks = [(n, [arm[n], arm[n]], None) for n in WALK_BONES]
    anims = [dict(name="vins_roll", frames=N, loop=False, tracks=tracks(seq)),
             dict(name="vins_roll_walk", frames=1, loop=True, tracks=arm_tracks)]
    data = ca.write(anims)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "wb").write(data)
    print(f"wrote {OUT}: {len(data)} bytes, {N} frames; sleeve off the ground while rolling at most {worst:.2f}")
    if "--preview" in sys.argv or True:
        preview(seq)
        n = len(wseq) - 1
        preview(wseq, frames=tuple(sorted(set([0, n // 4, n // 2, 3 * n // 4, n]))),
                path=PREVIEW.replace("roll_preview", "roll_walk_preview"))


def preview(seq, frames=(0, 8, 14, 21, 27, 34, 40, 52, 60), path=PREVIEW):
    import hug_view as hv
    import cgfx_model as cm
    P = hv.Actor.player()
    m = cm.load(os.path.join(ROOT_DIR, "mod", "romfs", "Item", "Model", "Custom", "pattern_roller", "model.bcres"))
    tex = {p.material: next(iter(m["textures"].values())) for p in m["parts"]}
    Tl = hv.Actor(m["skeleton"], [(p, p.material) for p in m["parts"]], {}, tex)
    shots, labels = [], []
    for f in frames:
        rot, bt = seq[f]
        wq, pos = fk(rot, bt)
        shots.append((P.posed(wq, pos), Tl.posed({b.name: wq["Rhand"] for b in m["skeleton"]},
                                                 {b.name: pos["Rhand"] for b in m["skeleton"]})))
        labels.append(f"f{f}")
    views = [("front-left", 35.0, 12.0), ("side", 90.0, 5.0)]
    img = hv.sheet(shots, views=views, labels=labels, size=(220, 300), scale=5.6, centre=(0.0, 17.0, 6.0))
    img.save(path)
    print("preview", path)


if __name__ == "__main__":
    main()
