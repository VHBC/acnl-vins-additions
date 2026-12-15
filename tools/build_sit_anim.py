"""Build romfs/Vins/Anim/vins_sit.bcres: getting down to sit on the ground, and getting up again (blob/kiss.c sit_tick).

The game has no sitting on the ground: the walk's sit uses the chair pose (chair_sitdown_wait1) with both actors
lowered by a seat's height (SIT_DROP 14.5 in kiss.c). The game's own ways into a chair hop and turn, which the user
did not like, so these two are made here from the game's standing pose (nml_wait1, frame 0) and its chair pose:

  vins_sitdown  N frames: a squat with the feet planted, then the legs slide forward as the body settles
  vins_situp    the same frames backwards

Heights. s = smoothstep(frame / N) is how far down the body is. The blob lowers the actor by 14.5 * s on the same
frames, and the hips' track here goes from the standing 14 to the chair pose's 19.2 by the same s, so on screen the
hips sink from 14 to 4.7 above the ground. Only values between the two stock poses are used for the hips, because
how the game fits that track to each villager species is not known; both ends are what the game itself plays.

Tracks: rotations for every bone the two stock poses animate, a translation for "base" only (as the stock
animations: the other bones keep each skeleton's own lengths, so villagers are not bent into the player's shape).
The legs are solved on the player's skeleton: hip and knee angles (about the axis the stock poses bend them on) that
put the ankle where it should be.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import cgfx_model as cm, cgfx_anim as ca

ROOT = r"C:/Projects/acnl-outdoor-furniture/work/romfs"
OUT = sys.argv[1] if len(sys.argv) > 1 else r"C:/Projects/acnl-outdoor-furniture/mod/romfs/Vins/Anim/vins_sit.bcres"
N = 30                      # frames (kiss.c SIT_N)
DROP = 14.5                 # kiss.c SIT_DROP
PLANT = 0.55                # until this s the feet stay where they stood
LEAN = 0.40                 # the chest's forward lean at the middle (radians)

# ---- quaternions (x, y, z, w) ----
def qmul(a, b):
    ax, ay, az, aw = a; bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)
def qconj(q): return (-q[0], -q[1], -q[2], q[3])
def qnorm(q):
    n = math.sqrt(sum(v * v for v in q)); return tuple(v / n for v in q)
def qaxis(axis, ang):
    s = math.sin(ang / 2); return (axis[0] * s, axis[1] * s, axis[2] * s, math.cos(ang / 2))
def slerp(a, b, t):
    d = sum(x * y for x, y in zip(a, b))
    if d < 0: b = tuple(-v for v in b); d = -d
    if d > 0.9995: return qnorm(tuple(x + (y - x) * t for x, y in zip(a, b)))
    th = math.acos(d); s = math.sin(th)
    return tuple((math.sin((1 - t) * th) * x + math.sin(t * th) * y) / s for x, y in zip(a, b))
def qmat(q, t):
    x, y, z, w = q
    return [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), t[0],
            2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), t[1],
            2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y), t[2], 0, 0, 0, 1]
def smooth(t): t = min(max(t, 0.0), 1.0); return t * t * (3 - 2 * t)

sk = cm.load(ROOT + "/Player/sklt_mdl/Common.bcres")["skeleton"]
common = ROOT + "/HumanAnim/humanAnimCommon.bcres"
stand = ca.read_anim(common, "nml_wait1", sk)["bones"]
sit = ca.read_anim(common, "chair_sitdown_wait1", sk)["bones"]
bones = [b.name for b in sk if b.name in stand and b.name in sit and b.name != "root"]
R0 = {n: qnorm(stand[n][0][0]) for n in bones}; R1 = {n: qnorm(sit[n][0][0]) for n in bones}
T = {b.name: b.t for b in sk}

def fk(rot, base_y):
    """joint positions (player skeleton) for local rotations rot and the hips' height"""
    world, pos = {}, {}
    for b in sk:
        if b.name in rot:
            loc = qmat(rot[b.name], (0.0, base_y, 0.0) if b.name == "base" else T[b.name])
        else: loc = b.local
        world[b.id] = loc if b.parent < 0 else cm.mat_mul(world[b.parent], loc)
        pos[b.name] = (world[b.id][3], world[b.id][7], world[b.id][11])
    return pos

def bend_axis(n):
    """the axis (in the bone's own frame) the stock poses turn bone n about, from standing to sitting"""
    d = qmul(qconj(R0[n]), R1[n])
    if d[3] < 0: d = tuple(-v for v in d)
    l = math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2)
    return (d[0] / l, d[1] / l, d[2] / l), 2 * math.atan2(l, d[3])

P0, P1 = fk(R0, 14.0), fk(R1, 19.2)
legs = []
for side in "LR":
    th, sh, ft = side + "foot1", side + "foot2", side + "foot3"
    ax, ang = bend_axis(th)
    # hip flexion: a positive angle must bring the knee forward (+z)
    test = dict(R0); test[th] = qmul(R0[th], qaxis(ax, 0.5))
    if fk(test, 14.0)[sh][2] < P0[sh][2]: ax = tuple(-v for v in ax)
    legs.append((th, sh, ft, ax))
    print(f"{side} leg: thigh turns {math.degrees(ang):.0f} deg from standing to sitting, axis {tuple(round(v, 2) for v in ax)}")
cax, _ = bend_axis("chest")
test = dict(R0); test["chest"] = qmul(R0["chest"], qaxis((0, 0, 1), 0.3))
# the chest's lean axis: the local axis that carries the head forward the most
best = None
for axis in ((1, 0, 0), (0, 1, 0), (0, 0, 1), (-1, 0, 0), (0, -1, 0), (0, 0, -1)):
    test = dict(R0); test["chest"] = qmul(R0["chest"], qaxis(axis, 0.3))
    dz = fk(test, 14.0)["head"][2] - P0["head"][2]
    if best is None or dz > best[0]: best = (dz, axis)
lean_axis = best[1]

def solve(rot, base_y, th, sh, ax, target, guess):
    """hip angle a and knee angle k (the knee folds back: -k on the shin) that bring the ankle to target"""
    def err(a, k):
        r = dict(rot); r[th] = qmul(R0[th], qaxis(ax, a)); r[sh] = qmul(R0[sh], qaxis(ax, -k))
        p = fk(r, base_y)[sh.replace("2", "3")]
        return (p[1] - target[1]) ** 2 + (p[2] - target[2]) ** 2
    a, k = guess; step = 0.4; e = err(a, k)
    while step > 1e-4:
        moved = False
        for da, dk in ((step, 0), (-step, 0), (0, step), (0, -step), (step, step), (-step, -step), (step, -step), (-step, step)):
            na, nk = min(max(a + da, -0.3), 2.6), min(max(k + dk, 0.0), 2.9)
            ne = err(na, nk)
            if ne < e - 1e-12: a, k, e, moved = na, nk, ne, True
        if not moved: step /= 2
    return a, k, math.sqrt(e)

frames = []; guess = {l[0]: (0.0, 0.0) for l in legs}; worst = 0.0
for f in range(N + 1):
    s = smooth(f / N)
    base_y = 14.0 + 5.2 * s; drop = DROP * s
    rot = {n: slerp(R0[n], R1[n], s) for n in bones}
    rot["chest"] = qmul(rot["chest"], qaxis(lean_axis, LEAN * math.sin(math.pi * s)))
    u = smooth((s - PLANT) / (1 - PLANT)) if s > PLANT else 0.0
    for th, sh, ft, ax in legs:
        a0, a1 = P0[ft], (P1[ft][0], P1[ft][1] - DROP, P1[ft][2])           # ankle on screen: standing, sitting
        tgt = (0.0, a0[1] + (a1[1] - a0[1]) * u + drop, a0[2] + (a1[2] - a0[2]) * u)   # (animation space: + drop)
        a, k, e = solve(rot, base_y, th, sh, ax, tgt, guess[th]); guess[th] = (a, k); worst = max(worst, e)
        solved_t, solved_s = qmul(R0[th], qaxis(ax, a)), qmul(R0[sh], qaxis(ax, -k))
        w = smooth((f - (N - 6)) / 6.0)                                    # the last frames: onto the stock pose itself
        rot[th], rot[sh] = slerp(solved_t, R1[th], w), slerp(solved_s, R1[sh], w)
    frames.append((rot, base_y))
    p = fk(rot, base_y)
    if f % 5 == 0 or f == N:
        print(f"frame {f:2d} s {s:.2f}  hips {p['base'][1] - drop:5.1f}  knee y {p['Lfoot2'][1] - drop:5.1f} z {p['Lfoot2'][2]:5.1f}"
              f"  ankle y {p['Lfoot3'][1] - drop:5.1f} z {p['Lfoot3'][2]:5.1f}  head z {p['head'][2]:5.1f}")
print(f"largest ankle miss {worst:.2f}")

def tracks(seq):
    out = []
    for n in bones:
        rots = []
        for rot, _ in seq:
            q = rot[n]
            if rots and sum(x * y for x, y in zip(rots[-1], q)) < 0: q = tuple(-v for v in q)   # no sign flips
            rots.append(q)
        out.append((n, rots, [(0.0, by, 0.0) for _, by in seq] if n == "base" else None))
    return out

data = ca.write([dict(name="vins_sitdown", frames=N, loop=False, tracks=tracks(frames)),
                 dict(name="vins_situp", frames=N, loop=False, tracks=tracks(frames[::-1]))])
os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, "wb").write(data)
print(f"wrote {OUT}: {len(data)} bytes, {len(bones)} bones: {' '.join(bones)}")
