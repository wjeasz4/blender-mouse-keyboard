"""Clips that need exact hands: bow, two-handed weapons, staff, reins.

    import combat
    C = combat.moves(arm, "Bow_Shoot", "Bow_Aim")              # bow in L, arrow in R
    C = combat.moves(arm, "Heavy_Idle", "Heavy_Strike", "Staff_Cast")
    combat.two_hands(arm, motions.play(arm, "Sword_Heavy_Combo"), .16)      # any one-handed clip becomes two-handed

The hands are solved, not guessed: you say where the grip is and where it points, the elbow follows.
"""
import math

import bpy
from mathutils import Matrix, Quaternion, Vector

import gear
import rig


def _frame(a, b):
    a = a.normalized()
    b = (b - a * b.dot(a)).normalized()
    return Matrix((a, b, a.cross(b))).transposed()


def _solve(arm, s, wrist, elbow):
    """World directions of the upper arm and forearm that bring the wrist to a point. Returns (upper, fore, missing meters)."""
    B, P = arm.data.bones, arm.pose.bones
    a, b = B[f"upper_arm.{s}"].length, (B[f"hand.{s}"].head_local - B[f"forearm.{s}"].head_local).length
    S = P[f"upper_arm.{s}"].head
    d = wrist - S
    full = (a + b) * .995
    n = max(min(d.length, full), abs(a - b) + .01)
    u = d.normalized()
    side = elbow - u * elbow.dot(u)
    side = side.normalized() if side.length > 1e-4 else Vector((0, 1, 0))
    c = max(-1, min(1, (a * a + n * n - b * b) / (2 * a * n)))
    E = S + u * a * c + side * a * math.sqrt(1 - c * c)
    return (E - S).normalized(), (S + u * n - E).normalized(), max(0, d.length - full)


def grip_at(arm, s, point, up, forward, elbow=(0, 0, -1), frame=None):
    """Put the grip of hand s at a point: up = where a blade would point, forward = where its edge would point.

    Everything in armature space. Keys the arm if a frame is given. Returns how many meters are missing.
    """
    B, P = arm.data.bones, arm.pose.bones
    bpy.context.view_layer.update()
    M, p, _ = gear._hand(arm, s)
    rest = M.to_3x3()
    up, forward = Vector(up), Vector(forward)
    y = -(forward - up.normalized() * forward.dot(up.normalized())).normalized()
    z = up.normalized()
    R = Matrix((y.cross(z), y, z)).transposed() @ rest.inverted()               # turn of the hand from rest
    wrist = Vector(point) - R @ (p - B[f"hand.{s}"].head_local)
    u, f, miss = _solve(arm, s, wrist, Vector(elbow))
    n = f.cross(u)
    n = n.normalized() if n.length > .02 else P[f"upper_arm.{s}"].matrix.to_3x3() @ B[f"upper_arm.{s}"].matrix_local.to_3x3().inverted() @ Vector((1, 0, 0))
    turn = {}
    for b, d in ((f"upper_arm.{s}", u), (f"forearm.{s}", f)):
        r = (B[b].tail_local - B[b].head_local) if "upper" in b else B[f"hand.{s}"].head_local - B[b].head_local
        turn[b] = _frame(d, n) @ _frame(r, Vector((1, 0, 0))).inverted()
    # half of the wrist twist belongs to the forearm
    q = (turn[f"forearm.{s}"].inverted() @ R).to_quaternion()
    axis = (B[f"hand.{s}"].head_local - B[f"forearm.{s}"].head_local).normalized()
    tw = 2 * math.atan2(Vector((q.x, q.y, q.z)).dot(axis), q.w)
    tw = (tw + math.pi) % (2 * math.pi) - math.pi
    turn[f"forearm.{s}"] = turn[f"forearm.{s}"] @ Matrix.Rotation(tw * .6, 3, axis)
    turn[f"hand.{s}"] = R
    par = P[f"upper_arm.{s}"].parent
    base = par.matrix.to_3x3() @ par.bone.matrix_local.to_3x3().inverted()
    for b in (f"upper_arm.{s}", f"forearm.{s}", f"hand.{s}"):
        L = B[b].matrix_local.to_3x3()
        q = (L.inverted() @ base.inverted() @ turn[b] @ L).to_quaternion()
        if q.dot(P[b].rotation_quaternion) < 0:
            q.negate()
        P[b].rotation_quaternion = q
        if frame is not None:
            P[b].keyframe_insert("rotation_quaternion", frame=frame, group=b)
        base = turn[b]
    bpy.context.view_layer.update()
    return miss


def grip_now(arm, s):
    """Where the grip of hand s is right now: (point, up, forward)."""
    M, p, _ = gear._hand(arm, s)
    b = arm.pose.bones[f"hand.{s}"]
    T = b.matrix @ b.bone.matrix_local.inverted()
    R = T.to_3x3() @ M.to_3x3()
    return T @ p, R.col[2].copy(), -R.col[1]


def _wipe(act, bones):
    for la in act.layers:
        for st in la.strips:
            for cb in st.channelbags:
                for fc in [f for f in cb.fcurves if any(f'"{b}"' in f.data_path for b in bones)]:
                    cb.fcurves.remove(fc)


def _use(arm, act):
    arm.animation_data.action = act
    if act.slots:
        arm.animation_data.action_slot = act.slots[0]


def two_hands(arm, act, below=.15, lead="R"):
    """Bring the other hand to the same handle, `below` meters under (or, if negative, above) the leading hand."""
    _use(arm, act)
    sc, o = bpy.context.scene, "L" if lead == "R" else "R"
    a, b = (int(round(v)) for v in act.frame_range)
    H = arm.data.bones["head"].tail_local.z / 1.8
    want, pull = [], []
    el = Vector((.6 if o == "L" else -.6, .2, -1))
    B, P = arm.data.bones, arm.pose.bones
    M, p, _ = gear._hand(arm, o)
    wr = M.to_3x3().inverted() @ (B[f"hand.{o}"].head_local - p)
    for f in range(a, b + 1):
        sc.frame_set(f)
        G, up, fw = grip_now(arm, lead)
        y = -fw
        R = Matrix((y.cross(up), y, up)).transposed()
        S = P[f"upper_arm.{o}"].head
        C = (S + P[f"upper_arm.{lead}"].head) / 2 + P["chest"].matrix.to_3x3() @ B["chest"].matrix_local.to_3x3().inverted() @ Vector((0, -.16 * H, -.10 * H))
        s = 0.0                                                   # bring the weapon closer to the chest until both arms reach it
        while s < 1 and _solve(arm, o, G.lerp(C, s) - up * below * H + R @ wr, el)[2] > 0:
            s += .04
        want.append([G, up, fw, C])
        pull.append(min(s, 1))
    n = len(pull)
    ring = (lambda i: i % (n - 1)) if act.use_cyclic else (lambda i: max(0, min(n - 1, i)))
    pull = [max(pull[ring(i + d)] for d in (-2, -1, 0, 1, 2)) for i in range(n)]
    for _ in range(2):
        pull = [(pull[ring(i - 1)] + 2 * pull[i] + pull[ring(i + 1)]) / 4 for i in range(n)]
    _wipe(act, [f"{x}.{s}" for x in ("upper_arm", "forearm", "hand") for s in "LR"])
    far = 0
    for f, (G, up, fw, C), s in zip(range(a, b + 1), want, pull):
        sc.frame_set(f)
        G = G.lerp(C, s)
        grip_at(arm, lead, G, up, fw, (-el.x, el.y, el.z), frame=f)
        far = max(far, grip_at(arm, o, G - up * below * H, up, fw, el, frame=f))
    if far > .04:
        print(f"WARN {act.name}: the {o} hand misses the handle by {far * 100:.0f} cm at worst; try a smaller distance or a calmer clip")
    act["library"] = act.get("library", "hands")
    rig._finish(arm, act, b, act.use_cyclic)
    return act


# ---------- ready-made clips ----------
# Poses are written for a body of height 1. R and L: (grip point, up, forward, elbow).

def _bow(draw, lift=1.0, low=0.0):
    """draw 0..1 pulls the string, low 0..1 lowers the bow."""
    y = -.405 + .13 * low
    z = .815 - .27 * low
    grip = Vector((.02 + .05 * low, y, z))
    aim = Vector((0, -1, .0 - .9 * low)).normalized()
    up = Vector((-.22 - .3 * low, -.9 * low, 1)).normalized()
    hand = grip - aim * (.075 + .315 * draw) + Vector((-.012, 0, 0))
    return {"L": (grip, up, aim, (.5, .3, -1)), "R": (hand, (-.15, 0, 1), aim, (-1, .5, .35 * draw - .3)), "string": draw}


STAND = {"hips@loc": (.0, 0, -.028), "ik_foot.L@loc": (.0, -.125, 0), "ik_foot.R@loc": (-.0, .105, 0), "ik_foot.L": (0, 0, -18), "ik_foot.R": (0, 0, -62)}


def _side(turn, **more):
    """Body turned sideways by turn degrees, eyes to the front."""
    return {**STAND, "hips": (0, 0, -turn * .62), "spine": (0, 0, -turn * .16), "chest": (0, 0, -turn * .22), "neck": (0, 0, turn * .4), "head": (0, 0, turn * .56), **more}


def _over(x, y, z, up, fw=(0, -1, 0)):
    return {"R": (Vector((x, y, z)), up, fw, (-1, .1, -.5)), "below": .13}


WIDE = {"ik_foot.L@loc": (.03, -.12, 0), "ik_foot.R@loc": (-.03, .11, 0), "ik_foot.L": (0, 0, 10), "ik_foot.R": (0, 0, -35)}
GUARD = {**WIDE, "hips@loc": (0, 0, -.045), "hips": (4, 0, -22), "spine": (4, 0, -4), "chest": (4, 0, -4), "head": (-6, 0, 26), **_over(-.055, -.20, .60, (.12, -.45, 1), (0, -1, -.45))}
CLIPS = {
    "Bow_Aim": ({1: {**_side(72), **_bow(1)}, 30: {**_side(72, spine=(-1, 0, -11.5)), **_bow(1)}, 60: {**_side(72), **_bow(1)}}, True),
    "Bow_Shoot": ({1: {**_side(25), **_bow(0, low=1)}, 9: {**_side(36), **_bow(.0, low=.25)}, 14: {**_side(44), **_bow(.05)}, 27: {**_side(72), **_bow(1)}, 38: {**_side(73), **_bow(1)},
                   39: {**_side(73), **_bow(1), "string": 0}, 42: {**_side(76), **_bow(1.13), "string": 0}, 50: {**_side(72), **_bow(1.05, low=.1), "string": 0}, 66: {**_side(25), **_bow(0, low=1)}}, False),
    "Heavy_Idle": ({1: GUARD, 30: {**GUARD, "hips@loc": (0, 0, -.051), "chest": (5.5, 0, -4), **_over(-.055, -.20, .592, (.12, -.47, 1), (0, -1, -.47))}, 60: GUARD}, True),
    "Heavy_Strike": ({1: GUARD,
                      11: {**WIDE, "hips@loc": (-.01, .05, -.03), "hips": (-4, 0, -32), "spine": (-6, 0, -8), "chest": (-10, 0, -10), "head": (8, 0, 44), **_over(-.09, .03, 1.02, (.1, .95, .35), (0, -.35, 1))},
                      15: {**WIDE, "ik_foot.L@loc": (.03, -.20, .03), "hips@loc": (0, -.01, -.03), "hips": (0, 0, -20), "spine": (-4, 0, -4), "chest": (-6, 0, -6), "head": (4, 0, 26), **_over(-.06, -.08, 1.04, (.02, .65, .8), (0, -.8, .65))},
                      18: {**WIDE, "ik_foot.L@loc": (.03, -.24, 0), "hips@loc": (0, -.08, -.09), "hips": (10, 0, 6), "spine": (12, 0, 4), "chest": (12, 0, 4), "head": (-18, 0, -8), **_over(.0, -.335, .69, (0, -1, .25), (0, -.25, -1))},
                      21: {**WIDE, "ik_foot.L@loc": (.03, -.24, 0), "hips@loc": (0, -.09, -.12), "hips": (15, 0, 10), "spine": (16, 0, 5), "chest": (14, 0, 5), "head": (-24, 0, -10), **_over(.02, -.33, .43, (.05, -1, -.42), (0, .42, -1))},
                      28: {**WIDE, "ik_foot.L@loc": (.03, -.24, 0), "hips@loc": (0, -.088, -.118), "hips": (14, 0, 9), "spine": (15, 0, 5), "chest": (13, 0, 5), "head": (-22, 0, -9), **_over(.02, -.33, .44, (.05, -1, -.40), (0, .40, -1))},
                      44: GUARD}, False),
    "Staff_Cast": ({1: {**WIDE, "hips@loc": (0, 0, -.03), "hips": (0, 0, -14), "chest": (3, 0, -4), "head": (-2, 0, 16), "R": (Vector((-.17, -.17, .60)), (.05, -.05, 1), (.2, -1, 0), (-1, .5, -.6))},
                    14: {**WIDE, "hips@loc": (0, .03, -.02), "hips": (-5, 0, -26), "spine": (-6, 0, -4), "chest": (-10, 0, -6), "head": (-6, 0, 32), "R": (Vector((-.17, -.10, .87)), (.05, .15, 1), (.2, -1, .1), (-1, .5, -.6)),
                         "L": (Vector((.19, -.13, .90)), (-1, .1, .5), (0, -.5, 1), (1, .4, -.5))},
                    18: {**WIDE, "hips@loc": (0, -.045, -.055), "hips": (8, 0, -4), "spine": (8, 0, 2), "chest": (8, 0, 2), "head": (-18, 0, 2), "R": (Vector((-.12, -.36, .61)), (.05, -.45, 1), (.2, -1, -.4), (-1, .3, -.6)),
                         "L": (Vector((.14, -.345, .78)), (-1, 0, .25), (0, -.35, 1), (1, .2, -.6))},
                    34: {**WIDE, "hips@loc": (0, -.045, -.057), "hips": (8, 0, -5), "spine": (7, 0, 2), "chest": (7, 0, 2), "head": (-16, 0, 3), "R": (Vector((-.12, -.36, .615)), (.05, -.43, 1), (.2, -1, -.4), (-1, .3, -.6)),
                         "L": (Vector((.14, -.34, .785)), (-1, 0, .25), (0, -.35, 1), (1, .2, -.6))},
                    50: None}, False),
}
CLIPS["Staff_Cast"][0][50] = CLIPS["Staff_Cast"][0][1]
MARK = {"Bow_Shoot": (39, "the arrow leaves: hide the one in the hand and send your own"), "Heavy_Strike": (18, "the blow lands"), "Staff_Cast": (18, "the spell leaves")}


def _ease(t):
    return t * t * (3 - 2 * t)


def moves(arm, *names):
    """Build ready-made clips by name (see CLIPS). Prints the frame at which the shot or blow happens."""
    out, H = [], arm.data.bones["head"].tail_local.z
    for name in names or CLIPS:
        poses, loop = CLIPS[name]
        act = rig._start(arm, name)
        F = sorted(poses)
        last = F[-1]
        body = {b for p in poses.values() for b in p if b not in ("L", "R", "string", "below")} | {"hips", "spine", "chest", "neck", "head", "hips@loc", "ik_foot.L@loc", "ik_foot.R@loc", "ik_foot.L", "ik_foot.R"}
        worst = 0
        for f in range(1, last + 1):
            i = max(j for j in range(len(F)) if F[j] <= f)
            A, Z = poses[F[i]], poses[F[min(i + 1, len(F) - 1)]]
            t = _ease((f - F[i]) / max(1, F[min(i + 1, len(F) - 1)] - F[i]))
            mix = lambda a, b: tuple(x + (y - x) * t for x, y in zip(a, b))
            pose = {}
            for b in body:
                v = mix(A.get(b, (0, 0, 0)), Z.get(b, (0, 0, 0)))
                pose[b] = tuple(x * H for x in v) if b.endswith("@loc") else v
            rig._key(arm, f, pose)
            near = Vector((0, 0, 0))                                  # short arms: bring the weapon closer instead of missing it
            for s in "RL":
                if s in A or s in Z:
                    a, z = A.get(s) or Z[s], Z.get(s) or A[s]
                    g = [Vector(mix(x, y)) for x, y in zip(a, z)]
                    g[0] = g[0] + near
                    if s == "R":
                        for _ in range(4):
                            m = grip_at(arm, s, g[0] * H, *g[1:])
                            if m < 1e-4:
                                break
                            step = (arm.pose.bones["upper_arm.R"].head / H - g[0]).normalized() * (m / H * 1.1)
                            g[0] += step
                            near += step if "string" in A or "string" in Z else step * 0
                    k = _ease(t) if s not in A else 1 - _ease(t) if s not in Z else 1
                    if k < 1:                                     # this hand only joins for a part of the clip
                        rig._key(arm, f, {f"upper_arm.{s}": (0, -6 if s == "L" else 6, 0), f"forearm.{s}": (-25, 0, 0), f"hand.{s}": (0, 0, 0)})
                        old = [arm.pose.bones[f"{x}.{s}"].rotation_quaternion.copy() for x in ("upper_arm", "forearm", "hand")]
                        grip_at(arm, s, g[0] * H, *g[1:])
                        for x, q in zip(("upper_arm", "forearm", "hand"), old):
                            pb = arm.pose.bones[f"{x}.{s}"]
                            pb.rotation_quaternion = q.slerp(pb.rotation_quaternion, k)
                            pb.keyframe_insert("rotation_quaternion", frame=f, group=pb.name)
                    else:
                        worst = max(worst, grip_at(arm, s, g[0] * H, *g[1:], frame=f))
                elif s == "L" and "below" in A:
                    G, up, fw = grip_now(arm, "R")
                    worst = max(worst, grip_at(arm, "L", G - up * A["below"] * H / 1.0, up, fw, (.8, .1, -.7), frame=f))
                else:
                    rig._key(arm, f, {f"upper_arm.{s}": (0, -6 if s == "L" else 6, 0), f"forearm.{s}": (-25, 0, 0)})
            if "bowstring" in arm.pose.bones:
                pb = arm.pose.bones["bowstring"]
                bpy.context.view_layer.update()
                d = A.get("string", 0) + (Z.get("string", 0) - A.get("string", 0)) * t
                hand = grip_now(arm, "R")[0]
                L = pb.bone.matrix_local
                pull = (pb.parent.matrix @ pb.parent.bone.matrix_local.inverted()).inverted() @ hand - L.translation
                pb.location = L.to_3x3().inverted() @ (pull * (1 if d > .02 else 0))
                pb.keyframe_insert("location", frame=f, group=pb.name)
        act["library"] = "hands"
        rig._finish(arm, act, last, loop)
        if worst > .02:
            print(f"WARN {name}: a hand misses its place by {worst * 100:.0f} cm")
        if name in MARK:
            print(f"EVENT {name}: frame {MARK[name][0]}, {MARK[name][1]}")
        out.append(act)
    return out
