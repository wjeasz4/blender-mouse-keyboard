"""Natural, animator-made clips for every humanoid of this skill, stylized or realistic, fingers included.

    import motions as mo
    mo.play(arm, "Walk_Loop", "Walk");  mo.play(arm, "Sword_Regular_Combo", "Combo")
    mo.names("Sword")                   # what there is

The library is data/motions.npz: 84 clips from Quaternius' Universal Animation Library 1 and 2 (Standard, CC0).
Add your own from a .glb that uses the same bone names (Unreal mannequin):
    blender -b --factory-startup --python motions.py -- my_clips.glb my_clips.npz      then play(..., library="my_clips.npz")
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
LIBRARY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "motions.npz")
FPS = 30
MAP = {"hips": "pelvis", "spine": "spine_02", "chest": "spine_03", "neck": "neck_01", "head": "Head"}
for _s in "LR":
    _a = _s.lower()
    MAP |= {f"shoulder.{_s}": f"clavicle_{_a}", f"upper_arm.{_s}": f"upperarm_{_a}", f"forearm.{_s}": f"lowerarm_{_a}", f"hand.{_s}": f"hand_{_a}",
            f"thigh.{_s}": f"thigh_{_a}", f"shin.{_s}": f"calf_{_a}", f"foot.{_s}": f"foot_{_a}"}
    MAP |= {f"{f}{i}.{_s}": f"{f}_0{i}_{_a}" for f in ("thumb", "index", "middle", "ring", "pinky") for i in (1, 2, 3)}
BONES = list(MAP)
STOOP = {"spine": 4, "chest": 9, "shoulder.L": 6, "shoulder.R": 6, "neck": 12, "head": 11}
_cache = {}


def _library(path=None):
    path = os.path.abspath(path or LIBRARY)
    if path not in _cache:
        _cache[path] = dict(np.load(path))
    return _cache[path]


def names(part="", library=None):
    """Clips whose name contains part. Those ending in _Loop repeat."""
    return sorted(n[2:] for n in _library(library) if n.startswith("q:") and part.lower() in n.lower())


def _mix(a, b, t):
    """Blend two arrays of quaternions."""
    b = np.where((a * b).sum(-1, keepdims=True) < 0, -b, b)
    q = a * (1 - t) + b * t
    return q / np.linalg.norm(q, axis=-1, keepdims=True)


def play(arm, clip, name=None, loop=None, speed=1.0, wide=0.0, start=0.0, end=None, hold=None, upright=None, carry=None, library=None):
    """Transfer a library clip to a humanoid and return the action.

    speed: 1.2 = faster.  wide: degrees the arms stay away from the body, for armor or a stout build (try 6 to 12).
    start, end: seconds, to cut out a part.  hold: {"R": degrees} closes that hand around a grip, for example {"R": 60}.
    carry: {"L": "Idle_Shield_Loop"} takes that arm from another clip, so a walk keeps its shield or torch up.
    upright: 0 keeps the ready-to-fight stoop of the library, 1 stands straight. Idle, walk and talk clips default to .7.
    """
    import rig
    lib = _library(library)
    if "q:" + clip not in lib:
        raise SystemExit(f"No clip called {clip}. There are: {', '.join(names(library=library))}")
    Q, L = lib["q:" + clip].astype(np.float32) / 32767, lib["p:" + clip]
    head, tail = lib["head"], lib["tail"]                                 # joints of the source body
    loop = clip.endswith("_Loop") if loop is None else loop
    calm = clip.startswith(("Idle", "Walk", "Yes", "Interact", "Consume"))
    tall = (.7 if calm and "Shield" not in clip else 0.0) if upright is None else upright
    fps = bpy.context.scene.render.fps
    other = {s: lib["q:" + c].astype(np.float32) / 32767 for s, c in (carry or {}).items()}
    a, b = start * FPS, min(len(Q) - 1, end * FPS if end else len(Q) - 1)
    n = max(2, round((b - a) / FPS / speed * fps))
    B, have = arm.data.bones, [b for b in BONES if b in arm.data.bones]
    idx = {b: i for i, b in enumerate(BONES)}
    # Turn that brings each of our rest bones to the source's T-pose. The torso and feet already agree.
    fit = {}
    for x in have:
        fit[x] = Quaternion()
        if x.startswith(("upper_arm", "forearm", "hand", "thigh", "shin", "thumb", "index", "middle", "ring", "pinky")):
            want = Vector(tail[idx[x]] - head[idx[x]])
            if x.startswith("hand"):
                want = Vector(head[idx["middle1" + x[4:]]] - head[idx[x]])
            up = next((p for p in ("upper_arm", "forearm", "hand") if x.startswith(p)), None)
            before = fit.get({"forearm": "upper_arm", "hand": "forearm"}.get(up, "hand" if x[:-3] in ("thumb", "index", "middle", "ring", "pinky") else "") + x[-2:], Quaternion())
            d = before @ (B[x].tail_local - B[x].head_local)              # follow the parent first, so palms keep their side
            fit[x] = d.rotation_difference(want) @ before
    rest = {x: B[x].matrix_local.to_quaternion() for x in have}

    def leg(H, T):
        return sum(float(np.linalg.norm(T[idx[q]] - H[idx[q]])) for q in ("thigh.L", "shin.L"))
    k = (B["thigh.L"].length + B["shin.L"].length) / leg(head, tail)
    ankle = {s: B[f"ik_foot.{s}"].head_local.copy() for s in "LR"}
    knee = {s: B[f"ik_knee.{s}"].head_local.copy() for s in "LR"}
    reach = max((knee["L"] - B["shin.L"].head_local).length, .1)
    act = rig._start(arm, name or clip.replace("_Loop", ""))
    last, track = {}, {"L": [], "R": []}
    full = (B["thigh.L"].length + B["shin.L"].length) * .997

    def pose(f):
        """Source rotations and offsets at frame f, with our own leg geometry."""
        t = a + (b - a) * f / n
        i = min(int(t), len(Q) - 2)
        q = _mix(Q[i], Q[i + 1], t - i)
        p = L[i] * (1 - t + i) + L[i + 1] * (t - i)                       # hips, left ankle, right ankle: offset from rest
        hip, go = Vector(p[0]) * k, {}
        turn = Quaternion(q[idx["hips"]])
        sag, slack = 0.0, 1.0
        for j, s in enumerate("LR"):
            go[s] = Vector(p[1 + j]) * k
            foot, toe = Quaternion(q[idx[f"foot.{s}"]]), B[f"foot.{s}"].tail_local
            go[s].z += max(0, toe.z - .004 * k - (ankle[s] + go[s] + foot @ (toe - ankle[s])).z)       # no toe below the ground
            d = ankle[s] + go[s] - (B["hips"].head_local + hip + turn @ (B[f"thigh.{s}"].head_local - B["hips"].head_local))
            flat = d.xy.length
            slack = min(slack, math.sqrt(max((full * .985) ** 2 - flat ** 2, 0)) + d.z)
            if d.length > full:                                           # lower the hips instead of stretching the leg
                sag = max(sag, -d.z - math.sqrt(max(full ** 2 - flat ** 2, 0)))
        return q, hip, go, sag, slack
    poses = [pose(f) for f in range(n + 1)]
    if loop:
        poses[-1] = poses[0]
    sag = np.array([x[3] for x in poses])
    lift = tall * max(0, min(x[4] for x in poses))                         # straighter knees
    for _ in range(3):
        side = [np.roll(sag[:-1], d) if loop else np.pad(sag, 1, mode="edge")[1 + d:len(sag) + 1 + d] for d in (-1, 1)]
        side = [np.append(x, x[0]) if loop else x for x in side]
        sag = np.maximum(sag, (side[0] + side[1]) / 2)
    for f in range(n + 1):
        q, hip0, go_to = poses[f][:3]
        hip0 = hip0 - Vector((0, 0, float(sag[f]) - lift))
        W = {}
        for x in have:
            D = Quaternion(q[idx[x]])
            if x[-1] in other and x[-2] == "." and not x.startswith(("thigh", "shin", "foot")):
                o = other[x[-1]]
                o = o[int(round(f / n * (len(o) - 1)))]
                D = Quaternion(q[idx["chest"]]) @ Quaternion(o[idx["chest"]]).inverted() @ Quaternion(o[idx[x]])
            if tall and x in STOOP:
                D = Quaternion((1, 0, 0), math.radians(-STOOP[x] * tall)) @ D
            if wide and x[-1] in "LR" and not x.startswith(("shoulder", "thigh", "shin", "foot")):
                D = Quaternion((0, 1, 0), math.radians(-wide if x[-1] == "L" else wide)) @ D
            W[x] = D @ fit[x] @ rest[x]
            par = B[x].parent
            base = (W[par.name] @ rest[par.name].inverted() if par and par.name in W else Quaternion()) @ rest[x]
            r = base.inverted() @ W[x]
            if hold and x[-1] in hold and x[:-3] in ("index", "middle", "ring", "pinky", "thumb"):
                r = _grip(B, x, hold[x[-1]] * (.45 if x.startswith("thumb") else 1))
            if x in last and last[x].dot(r) < 0:
                r.negate()
            last[x] = r.copy()
            pb = arm.pose.bones[x]
            if not x.startswith(("thigh", "shin", "foot")):
                pb.rotation_quaternion = r
                pb.keyframe_insert("rotation_quaternion", frame=f + 1, group=x)
        rig._key(arm, f + 1, {"hips@loc": hip0})
        for s in "LR":
            go = go_to[s]
            foot = W[f"foot.{s}"] @ rest[f"foot.{s}"].inverted()
            forward = Quaternion(q[idx[f"thigh.{s}"]]) @ Vector((0, -1, 0))
            hip = B["hips"].head_local + hip0 + (W["hips"] @ rest["hips"].inverted()) @ (B[f"thigh.{s}"].head_local - B["hips"].head_local)
            mid = (hip + ankle[s] + go) / 2
            axis = (ankle[s] + go - hip).normalized()
            forward = (forward - axis * forward.dot(axis)).normalized()
            rig._key(arm, f + 1, {f"ik_foot.{s}@loc": go, f"ik_knee.{s}@loc": mid + forward * reach - knee[s]})
            ik = arm.pose.bones[f"ik_foot.{s}"]
            r = rest[f"foot.{s}"].inverted() @ foot @ rest[f"foot.{s}"]
            if (s, "f") in last and last[s, "f"].dot(r) < 0:
                r.negate()
            last[s, "f"] = r.copy()
            ik.rotation_quaternion = r
            ik.keyframe_insert("rotation_quaternion", frame=f + 1, group=ik.name)
            track[s].append(ankle[s] + go + foot @ (B[f"foot.{s}"].tail_local - ankle[s]))
    act["library"] = clip
    if loop:
        speeds = []
        for P in track.values():                                          # the foot on the ground tells how fast the character moves
            z = min(v.z for v in P)
            speeds += [(P[i + 1].y - P[i].y) * fps for i in range(n) if max(P[i].z, P[i + 1].z) < z + .012 * k and P[i + 1].y > P[i].y]
        v = float(np.median(speeds)) if speeds else 0
        if v > .25:
            act["speed"] = v
            print(f"SPEED {act.name}: move the character at {v:.2f} m/s in the game")
    rig._finish(arm, act, n + 1, loop)
    return act


def _grip(B, x, deg):
    """Curl a finger bone towards the palm."""
    s = x[-1]
    d = (B[x].tail_local - B[x].head_local).normalized()
    side = (B[f"index1.{s}"].head_local - B[f"pinky1.{s}"].head_local).normalized()
    palm = side.cross((B[f"middle1.{s}"].head_local - B[f"hand.{s}"].head_local)).normalized() * (-1 if s == "L" else 1)
    axis = d.cross(palm).normalized()
    R = B[x].matrix_local.to_quaternion()
    return R.inverted() @ Quaternion(axis, math.radians(deg)) @ R


def convert(paths, out):
    """Read clips from .glb files (Unreal mannequin bone names) into a small library file."""
    data = {}
    for path in paths:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.render.fps = FPS
        bpy.ops.import_scene.gltf(filepath=path)
        arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
        B = arm.data.bones
        src = [MAP[b] for b in BONES]
        data["head"] = np.array([B[s].head_local for s in src], np.float32)
        data["tail"] = np.array([_end(B, s) for s in src], np.float32)
        rest = {s: B[s].matrix_local.to_quaternion().inverted() for s in src}
        for tr in arm.animation_data.nla_tracks:
            tr.mute = True
        for act in list(bpy.data.actions):
            if "TPose" in act.name:
                continue
            arm.animation_data.action = act
            arm.animation_data.action_slot = act.slots[0]
            a, b = act.frame_range
            Q, P = [], []
            for f in range(int(round(a)), int(round(b)) + 1):
                bpy.context.scene.frame_set(f)
                pb = arm.pose.bones
                row = [pb[s].matrix.to_quaternion() @ rest[s] for s in src]
                low = [pb[s].matrix.to_quaternion() @ B[s].matrix_local.to_quaternion().inverted() for s in ("spine_01", "spine_02")]
                row[1], row[2] = low[0].slerp(low[1], .5), low[1].slerp(row[2], .5)       # three spine bones become two
                Q.append(row)
                P.append([pb[s].head - B[s].head_local for s in ("pelvis", "foot_l", "foot_r")])
            data["q:" + act.name] = np.round(np.array([[tuple(q) for q in r] for r in Q]) * 32767).astype(np.int16)
            data["p:" + act.name] = np.array(P, np.float32).astype(np.float16)
            print("CONVERTED", act.name, len(Q), "frames")
    np.savez_compressed(out, **data)
    print("SAVED", out, os.path.getsize(out))


def _end(B, s):
    """Where a bone really points: the next joint, because imported tails are guesses."""
    follow = {"upperarm": "lowerarm", "lowerarm": "hand", "thigh": "calf", "calf": "foot"}
    head, _, side = s.rpartition("_")
    n = f"{follow[head]}_{side}" if head in follow else f"{head[:-1]}{int(head[-1]) + 1}_{side}" if head[-2:] in ("01", "02") and side in "lr" else None
    return B[n].head_local if n and n in B else B[s].tail_local


if __name__ == "__main__" and "--" in sys.argv:
    *_in, _out = sys.argv[sys.argv.index("--") + 1:]
    convert(_in, _out)
