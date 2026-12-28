"""Rigging and animation helpers for headless Blender. Import next to kit.

All angles are degrees around the CHARACTER's axes, whatever the bone roll is:
    X: + leans the torso forward, + swings hanging arms and legs BACK (- = forward)
    Y: + tips the top of the torso toward the character's left
    Z: + turns toward the character's left
The character faces -Y and its left side (.L) is +X.
"""
import math

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

import kit

SIDES = (("L", 1), ("R", -1))


def humanoid(name="Rig", height=1.75, hip_width=None, shoulder_width=None, leg=0.5, head=0.13, joints=None):
    """Unity-ready humanoid with foot IK. leg and head are fractions of the height.

    joints = {bone: (head, tail)} places bones exactly; {bone: (head, tail, parent)} adds new ones.

    For chibi characters try leg=0.36, head=0.33.
    """
    H = height
    hw = hip_width or H * 0.1
    sw = shoulder_width or H * 0.21
    hip, ankle = H * leg, H * 0.05
    knee = (hip + ankle) / 2
    neck = H * (1 - head) - H * 0.03
    chest = hip + (neck - hip) * 0.45
    sh = neck - H * 0.03
    arm_len = (sh - hip) * 1.12
    data = bpy.data.armatures.new(name)
    arm = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")

    joints = dict(joints or {})

    def bone(n, a, b, parent=None, deform=True):
        a, b = joints.pop(n, (a, b))[:2]
        e = data.edit_bones.new(n)
        e.head, e.tail = a, b
        e.use_deform = deform
        if parent:
            e.parent = data.edit_bones[parent]

    bone("root", (0, 0, 0), (0, H * 0.12, 0), deform=False)
    bone("hips", (0, 0, hip), (0, 0, hip + (chest - hip) * 0.4), "root")
    bone("spine", (0, 0, hip + (chest - hip) * 0.4), (0, 0, chest), "hips")
    bone("chest", (0, 0, chest), (0, 0, neck), "spine")
    bone("neck", (0, 0, neck), (0, 0, H * (1 - head)), "chest")
    bone("head", (0, 0, H * (1 - head)), (0, 0, H), "neck")
    for s, k in SIDES:
        x = hw / 2 * k
        # Knees point slightly forward so IK always bends them the right way.
        bone(f"thigh.{s}", (x, 0, hip), (x, -H * 0.012, knee), "hips")
        bone(f"shin.{s}", (x, -H * 0.012, knee), (x, 0, ankle), f"thigh.{s}")
        bone(f"foot.{s}", (x, 0, ankle), (x, -H * 0.085, H * 0.01), f"shin.{s}")
        bone(f"ik_foot.{s}", (x, 0, ankle), (x, -H * 0.085, H * 0.01), "root", deform=False)
        # Knee direction. Move it sideways with "ik_knee.L@loc" to turn a knee in or out.
        bone(f"ik_knee.{s}", (x, -H * 0.6, knee), (x, -H * 0.65, knee), "root", deform=False)
        a = Vector((sw / 2 * k, 0, sh))
        d = Vector((math.sin(math.radians(12)) * k, 0, -math.cos(math.radians(12))))
        e, w = a + d * arm_len * 0.46, a + d * arm_len * 0.86
        bone(f"shoulder.{s}", (sw * 0.12 * k, 0, sh), a, "chest")
        bone(f"upper_arm.{s}", a, e, f"shoulder.{s}")
        bone(f"forearm.{s}", e, w, f"upper_arm.{s}")
        bone(f"hand.{s}", w, a + d * arm_len, f"forearm.{s}")
    for n, (a, b, parent) in list(joints.items()):
        bone(n, a, b, parent)
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    for s, _ in SIDES:
        c = arm.pose.bones[f"shin.{s}"].constraints.new("IK")
        c.target, c.subtarget, c.chain_count = arm, f"ik_foot.{s}", 2
        c.pole_target, c.pole_subtarget = arm, f"ik_knee.{s}"
        c.pole_angle = _pole_angle(arm, f"thigh.{s}", f"shin.{s}", f"ik_knee.{s}")
        c = arm.pose.bones[f"foot.{s}"].constraints.new("COPY_ROTATION")
        c.target, c.subtarget = arm, f"ik_foot.{s}"
    return arm


def _pole_angle(arm, upper, lower, pole):
    u, l = arm.data.bones[upper], arm.data.bones[lower]
    axis = l.tail_local - u.head_local
    normal = axis.cross(arm.data.bones[pole].head_local - u.head_local)
    want = normal.cross(u.tail_local - u.head_local)
    x = u.matrix_local.to_3x3().col[0]
    ang = x.angle(want)
    return -ang if x.cross(want).angle(u.tail_local - u.head_local) < 1 else ang


def quadruped(name="Beast", height=0.6, length=0.75, width=0.2, neck=0.3, head=0.25, tail=0.45, foot=0.07, rise=(.6, .8), dip=.15, joint=.47, hock=.05, droop=1.0, necks=1, extra=()):
    """Four-legged rig: height is the shoulder height, length runs shoulder to hip.

    Legs are front/hind + L/R: "thigh.FL", "shin.FL", "foot.FL", ... with ik_foot.* and ik_knee.*.
    rise: neck direction (forward, up); dip: how much the nose points down; joint: knee height, .47 = halfway.
    hock: how far the hind joint points back. droop: 1 = tail out like a fox, 2.5 = hanging like a horse. necks=2: "neck2" for long necks.
    extra: more bones [(name, head, tail, parent)], for wings, jaws, saddles.
    """
    H, y0, y1 = height, -length / 2, length / 2
    data = bpy.data.armatures.new(name)
    arm = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")

    def bone(n, a, b, parent=None, deform=True):
        e = data.edit_bones.new(n)
        e.head, e.tail, e.use_deform = a, b, deform
        if parent:
            e.parent = data.edit_bones[parent]
    bone("root", (0, 0, 0), (0, H * .2, 0), deform=False)
    bone("hips", (0, y1, H), (0, y1 * .35, H), "root")
    bone("spine", (0, y1 * .35, H), (0, y0 * .35, H), "hips")
    bone("chest", (0, y0 * .35, H), (0, y0, H * 1.02), "spine")
    n1 = Vector((0, y0 - neck * rise[0], H * 1.02 + neck * rise[1]))
    n0 = Vector((0, y0, H * 1.02))
    if necks == 2:
        mid = n0.lerp(n1, .5) + Vector((0, -neck * .07, -neck * .05))
        bone("neck", n0, mid, "chest")
        bone("neck2", mid, n1, "neck")
    else:
        bone("neck", n0, n1, "chest")
    bone("head", n1, n1 + Vector((0, -1, -dip)) * head * (math.sqrt(1.0225 / (1 + dip * dip)) if dip != .15 else 1), "neck2" if necks == 2 else "neck")
    t0 = Vector((0, y1, H))
    for i in range(3):
        t1 = t0 + Vector((0, tail / 3 * (.85 if droop == 1 else (.75, .28, .05)[i]), -tail / 3 * ((.6 - i * .35) if droop == 1 else (.55, .92, 1.0)[i])))
        bone(f"tail{i + 1}", t0, t1, f"tail{i}" if i else "hips")
        t0 = t1
    an = foot * .7
    for k, y, par, bend in (("F", y0 * .92, "chest", -1), ("H", y1 * .92, "hips", 1)):
        for s, sg in SIDES:
            x = width / 2 * sg
            kz = an + (H * .95 - an) * joint
            top, knee, ank = (x, y, H * .95), (x, y + bend * H * (hock if bend > 0 else .05), kz), (x, y, an)
            toe = (x, y - foot, foot * .15)
            bone(f"thigh.{k}{s}", top, knee, par)
            bone(f"shin.{k}{s}", knee, ank, f"thigh.{k}{s}")
            bone(f"foot.{k}{s}", ank, toe, f"shin.{k}{s}")
            bone(f"ik_foot.{k}{s}", ank, toe, "root", deform=False)
            bone(f"ik_knee.{k}{s}", (x, y + bend * H, kz), (x, y + bend * H * 1.1, kz), "root", deform=False)
    for q in extra:
        bone(*q)
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    for k in ("FL", "FR", "HL", "HR"):
        c = arm.pose.bones[f"shin.{k}"].constraints.new("IK")
        c.target, c.subtarget, c.chain_count = arm, f"ik_foot.{k}", 2
        c.pole_target, c.pole_subtarget = arm, f"ik_knee.{k}"
        c.pole_angle = _pole_angle(arm, f"thigh.{k}", f"shin.{k}", f"ik_knee.{k}")
        c = arm.pose.bones[f"foot.{k}"].constraints.new("COPY_ROTATION")
        c.target, c.subtarget = arm, f"ik_foot.{k}"
    return arm


def rest(arm):
    """Back to the rest pose, for example before k.save() so the review sheet shows it."""
    if arm.animation_data:
        arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.matrix_basis.identity()
    bpy.context.view_layer.update()


def at(arm, bone, t=0.0):
    """World position on a rest bone (0 = head, 1 = tail). Build body parts from these."""
    b = arm.data.bones[bone]
    return arm.matrix_world @ b.head_local.lerp(b.tail_local, t)


# ---------- skinning ----------

def bind_parts(arm, parts, name="Body"):
    """parts = {"head": [objects], ...}. Each part follows one bone, so nothing collapses.

    Best for low-poly, armored, robot or toy characters. Overlap parts at the joints.
    """
    order, spans, n = [], [], 0
    for b, obs in parts.items():
        for ob in obs if isinstance(obs, (list, tuple)) else [obs]:
            c = len(ob.data.vertices)
            spans.append((b, n, n + c))
            order.append(ob)
            n += c
    body = kit.join(name, order)
    for b, i, j in spans:
        g = body.vertex_groups.get(b) or body.vertex_groups.new(name=b)
        g.add(list(range(i, j)), 1.0, "REPLACE")
    return _parent(arm, body)


def _parent(arm, body):
    body.parent = arm
    body.modifiers.new("Armature", "ARMATURE").object = arm
    return body


def _seg(p, a, b):
    d = b - a
    t = max(0, min(1, (p - a).dot(d) / max(d.length_squared, 1e-12)))
    return (p - (a + d * t)).length


def bind_soft(arm, parts, name="Body", sharp=7, soften=0):
    """parts = [(object, "head"), (object, ["upper_arm.L", "forearm.L"]), ...].

    One bone: rigid. Several bones: smooth bending between exactly those bones, so sleeves bend
    at the elbow without gaps and the left leg never pulls the right one. Best for characters.
    soften: rounds of blending between neighbours; use about 10 for one fused animal skin.
    """
    bpy.context.view_layer.update()
    B = arm.data.bones
    weights, order = [], []
    for ob, bones in parts:
        if callable(bones):      # exact weights: function of the vertex position that returns {bone: weight}
            for v in ob.data.vertices:
                w = sorted(((x, b) for b, x in bones(ob.matrix_world @ v.co).items() if x > .01), reverse=True)[:4]
                s = sum(x for x, _ in w)
                weights.append([(b, x / s) for x, b in w])
            order.append(ob)
            continue
        bones = [bones] if isinstance(bones, str) else list(bones)
        rows = []
        for v in ob.data.vertices:
            p = ob.matrix_world @ v.co
            w = [1 / (_seg(p, B[b].head_local, B[b].tail_local) + 1e-3) ** sharp for b in bones]
            if soften:      # legs must not drag the middle of the chest and belly along
                for i, b in enumerate(bones):
                    x = abs(B[b].head_local.x)
                    if x > .01:
                        t = max(0, min(1, (abs(p.x) / x - .35) / .5))
                        w[i] *= t * t * (3 - 2 * t) + 1e-6
            s = sum(w)
            rows.append([x / s for x in w])
        if soften and len(bones) > 1:
            near = [[] for _ in rows]
            for e in ob.data.edges:
                i, j = e.vertices
                near[i].append(j)
                near[j].append(i)
            for _ in range(soften):
                rows = [[.5 * x + .5 * sum(rows[j][k] for j in n) / len(n) for k, x in enumerate(r)] if n else r for r, n in zip(rows, near)]
        for w in rows:
            s = sum(w)
            w = sorted(((x / s, b) for x, b in zip(w, bones) if x / s > 0.02), reverse=True)[:4]
            s = sum(x for x, _ in w)
            weights.append([(b, x / s) for x, b in w])
        order.append(ob)
    body = kit.join(name, order)
    for i, ws in enumerate(weights):
        for b, x in ws:
            (body.vertex_groups.get(b) or body.vertex_groups.new(name=b)).add([i], x, "REPLACE")
    return _parent(arm, body)


def bind_auto(arm, body):
    """Automatic weights for a single continuous mesh."""
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    free = sum(1 for v in body.data.vertices if not v.groups)
    print(f"WARN {free} vertices have no weight" if free else "WEIGHTS OK")
    return body


# ---------- posing ----------

def _rest(arm, bone):
    return arm.data.bones[bone].matrix_local.to_quaternion()


def rotate(arm, bone, xyz):
    q = _rest(arm, bone)
    r = Euler([math.radians(v) for v in xyz], "XYZ").to_quaternion()
    arm.pose.bones[bone].rotation_quaternion = q.inverted() @ r @ q


def move(arm, bone, xyz):
    """Offset from rest in meters along the character's axes (hips and ik_foot.* only)."""
    arm.pose.bones[bone].location = _rest(arm, bone).inverted() @ Vector(xyz)


def mirror(pose):
    """Swap left and right. Works for poses written as {bone: (x, y, z), "bone@loc": (x, y, z)}."""
    out = {}
    for k, (x, y, z) in pose.items():
        b, _, loc = k.partition("@")
        b = b[:-1] + {"L": "R", "R": "L"}[b[-1]] if "." in b and b[-1] in "LR" else b
        out[b + ("@loc" if loc else "")] = (-x, y, z) if loc else (x, -y, -z)
    return out


def _start(arm, name):
    arm.animation_data_create()
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    arm.animation_data.action = act
    for pb in arm.pose.bones:
        pb.rotation_quaternion = Quaternion()
        pb.location = (0, 0, 0)
    return act


def _key(arm, frame, pose):
    for k, v in pose.items():
        b, _, loc = k.partition("@")
        pb = arm.pose.bones[b]
        if loc:
            move(arm, b, v)
            pb.keyframe_insert("location", frame=frame, group=b)
        else:
            old = pb.rotation_quaternion.copy()
            rotate(arm, b, v)
            if old.dot(pb.rotation_quaternion) < 0:
                pb.rotation_quaternion.negate()
            pb.keyframe_insert("rotation_quaternion", frame=frame, group=b)


def fcurves(act):
    return [fc for la in act.layers for st in la.strips for cb in st.channelbags for fc in cb.fcurves]


def _finish(arm, act, last, loop):
    for fc in fcurves(act):
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
        if loop:
            fc.modifiers.new("CYCLES")
        fc.update()
    act.use_frame_range = True
    act.frame_start, act.frame_end = 1, last
    act.use_cyclic = loop
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, last - 1 if loop else last
    drape(arm, act)
    swing(arm, act)
    print(f"CLIP {act.name} frames=1-{last} loop={loop}")
    return act


def clip(arm, name, poses, loop=False, delay=None):
    """Key poses to an action. poses = {frame: {bone: (x, y, z), "hips@loc": (x, y, z)}}.

    Bones left out of a pose go to rest. For loops the last frame must repeat the first.
    delay = {bone: frames} makes a bone trail behind (follow-through), e.g. {"head": 2}.
    """
    act = _start(arm, name)
    used = {k for p in poses.values() for k in p}
    used |= {b.name for b in arm.pose.bones} | \
        {b.name + "@loc" for b in arm.pose.bones if b.name == "hips" or b.name.startswith("ik_foot.")}
    frames = sorted(poses)
    first, last = frames[0], frames[-1]
    for f in frames:
        for k in used:
            shift = (delay or {}).get(k.partition("@")[0], 0)
            v = poses[f].get(k, (0, 0, 0))
            if shift and not loop and f == first:
                _key(arm, f, {k: v})
            _key(arm, f + shift, {k: v})
    if loop and delay:
        # Wrap delayed keys, so the loop still starts and ends on the same pose.
        for f in frames[-3:-1]:
            for k in used:
                shift = delay.get(k.partition("@")[0], 0)
                if shift:
                    _key(arm, f + shift - (last - first), {k: poses[f].get(k, (0, 0, 0))})
        for f in frames[1:2]:
            for k in used:
                shift = delay.get(k.partition("@")[0], 0)
                if shift:
                    _key(arm, f + shift + (last - first), {k: poses[f].get(k, (0, 0, 0))})
    return _finish(arm, act, last, loop)


def _roll(v, deg):
    """How far the ankle moves when the foot (vector v, ankle to toe) pitches while the toe stays put."""
    a = math.radians(deg)
    return v.y - (v.y * math.cos(a) - v.z * math.sin(a)), v.z - (v.y * math.sin(a) + v.z * math.cos(a))


def _swing(t, stride, stance):
    """Path of a lifted foot. It leaves and meets the ground at ground speed, so nothing slips."""
    v = stride * (1 - stance) / stance
    return stride / 2 * (4 * t ** 3 - 6 * t * t + 1) + v * (2 * t ** 3 - 3 * t * t + t)


def _smooth(t):
    return t * t * (3 - 2 * t)


def walk(arm, name="Walk", frames=32, stride=None, stance=0.6, lift=0.07, bob=None, lean=4,
         arm_swing=26, elbow=18, hip_turn=6, chest_turn=8, sway=0.012, foot_gap=1.0, hold=""):
    """In-place locomotion loop. Planted feet move at a constant speed, so they cannot slide.

    Distances are fractions of the rig height except stride (meters). frames is one full cycle.
    Run: frames=20, stance=0.36, lift=0.16, lean=12, arm_swing=45, elbow=80.
    Heavy: frames=44, lean=9, sway=0.03, foot_gap=1.4. Sneak: lift=0.1, lean=20.
    hold="R" keeps that arm steady because it carries a weapon, staff or shield ("LR" for both).
    """
    b = arm.data.bones
    H = b["head"].tail_local.z
    L = b["thigh.L"].length + b["shin.L"].length
    fv = b["foot.L"].tail_local - b["foot.L"].head_local
    fl = abs(fv.y)
    stride = stride or L * (0.75 if stance > 0.5 else 0.8)  # ground covered by one planted foot
    act = _start(arm, name)
    run = stance < 0.5
    # Hips sink just enough for the leg to reach at contact and rise to an almost straight leg.
    low = 1.15 * (L - math.sqrt(max(L ** 2 - (stride / 2) ** 2, (0.5 * L) ** 2))) + 0.004 * L
    high = 0.05 * L if run else 0.008 * L
    bob = max((low - high) / 2 / H, 0.006) if bob is None else bob
    drop = low - bob * H

    def foot(p):
        """Offset (y, z) and pitch of an ankle at phase p, where 0 is heel contact."""
        p %= 1
        if p < stance:
            t = p / stance
            y = -stride / 2 + stride * t
            pitch = -18 * (1 - t / 0.15) if t < 0.15 and not run else 0
            if t > 0.65:
                pitch = 32 * _smooth((t - 0.65) / 0.35)
            z = 0
        else:
            t = (p - stance) / (1 - stance)
            y = _swing(t, stride, stance)
            z = lift * H * math.sin(math.pi * t) ** 1.2
            pitch = 32 * (1 - t) ** 1.5 + (25 * math.sin(math.pi * t) * (1 - t) if run else -18 * t ** 3)
        if pitch > 0:   # roll over the toe
            dy, dz = _roll(fv, pitch)
            y, z = y + dy, z + dz
        else:           # rest on the heel
            z += fl * 0.25 * math.sin(math.radians(-pitch))
        return y, z, pitch

    def wave(p, lag=0.0):
        return math.cos(2 * math.pi * (p - lag / frames))

    for i in range(frames + 1):
        for s, off, k in (("L", 0, 1), ("R", 0.5, -1)):
            y, z, pitch = foot(i / frames + off)
            gap = b[f"thigh.{s}"].head_local.x * (foot_gap - 1)
            _key(arm, i + 1, {f"ik_foot.{s}@loc": (gap, y, z), f"ik_foot.{s}": (pitch, 0, 0)})
    # Body: 8 editable poses per cycle.
    for i in range(9):
        p = i / 8
        # Walk is lowest just after contact; a run is lowest at mid-stance.
        up = -math.cos(4 * math.pi * (p - (stance / 2 if run else 0.07)))
        c, late = wave(p), wave(p, 1.5)
        pose = {
            "hips@loc": (sway * H * math.sin(2 * math.pi * p), 0, -drop + up * bob * H),
            "hips": (lean * 0.4, 2.5 * math.sin(2 * math.pi * p), -hip_turn * c),
            "spine": (lean * 0.3, -1.5 * math.sin(2 * math.pi * p), hip_turn * 0.6 * c),
            "chest": (lean * 0.3, -1.5 * math.sin(2 * math.pi * p), (hip_turn * 0.4 + chest_turn) * late),
            "neck": (-lean * 0.4, 0, -chest_turn * 0.5 * late),
            "head": (-lean * 0.4 + 1.5 * wave(2 * p, 3), 0, -chest_turn * 0.5 * late),
            "upper_arm.L": (arm_swing * late, 0, 0), "upper_arm.R": (-arm_swing * late, 0, 0),
            "forearm.L": (-elbow + elbow * 0.6 * wave(p, 3), 0, 0),
            "forearm.R": (-elbow - elbow * 0.6 * wave(p, 3), 0, 0),
            "hand.L": (6 * wave(p, 5), 0, 0), "hand.R": (-6 * wave(p, 5), 0, 0)}
        for s in hold:
            k = 1 if s == "L" else -1
            pose[f"upper_arm.{s}"] = (5 * k * late - lean * .6, 0, 0)
            pose[f"forearm.{s}"] = (-6 + 2 * k * wave(p, 3), 0, 0)
            pose[f"hand.{s}"] = (6 - 3 * k * late, 0, 0)
        _key(arm, round(1 + p * frames), pose)
    act["speed"] = stride / (stance * frames / bpy.context.scene.render.fps)
    _finish(arm, act, frames + 1, True)
    fps = bpy.context.scene.render.fps
    print(f"SPEED {name}: move the character at {stride / (stance * frames / fps):.2f} m/s in the game")
    return act


def gait(arm, name="Walk", frames=30, kind="walk", stride=None, lift=0.14, bob=0.012, sway=4, head_nod=5, tail_wag=12):
    """Four-legged loop for quadruped(). kind: "walk", "trot" or "gallop"."""
    phases, stance = {"walk": ({"HL": 0, "FL": .25, "HR": .5, "FR": .75}, .64),
                      "trot": ({"HL": 0, "FR": 0, "HR": .5, "FL": .5}, .46),
                      "gallop": ({"HL": 0, "HR": .1, "FL": .45, "FR": .55}, .32)}[kind]
    B = arm.data.bones
    H = B["hips"].head_local.z
    L = B["thigh.HL"].length + B["shin.HL"].length
    stride = stride or L * {"walk": .55, "trot": .7, "gallop": .85}[kind]
    act = _start(arm, name)
    reach = B["thigh.HL"].head_local.z - B["ik_foot.HL"].head_local.z
    drop = max(0.0, reach - math.sqrt(max(L ** 2 - (stride / 2) ** 2, (.5 * L) ** 2))) * 1.05 + (bob + .012) * H
    pitch_body = 7 if kind == "gallop" else 0
    if kind == "gallop":
        drop += abs(B["hips"].head_local.y) * math.sin(math.radians(pitch_body)) * .6
    for i in range(frames + 1):
        for k, ph in phases.items():
            p = (i / frames + ph) % 1
            if p < stance:
                t = p / stance
                y, z, a = -stride / 2 + stride * t, 0, 25 * _smooth(max(0, (t - .75) / .25))
            else:
                t = (p - stance) / (1 - stance)
                y = _swing(t, stride, stance)
                z = lift * H * math.sin(math.pi * t)
                a = 25 * (1 - t) + 30 * math.sin(math.pi * t)
            fv = B[f"foot.{k}"].tail_local - B[f"foot.{k}"].head_local
            dy, dz = _roll(fv, a)
            y, z = y + dy, z + dz
            _key(arm, i + 1, {f"ik_foot.{k}@loc": (0, y, z), f"ik_foot.{k}": (a, 0, 0)})
    n = 16 if kind == "gallop" else 8
    for i in range(n + 1):
        t = 2 * math.pi * i / n
        s, c, s2 = math.sin(t), math.cos(t), math.cos(2 * t)
        g = pitch_body * math.sin(t + .6)
        _key(arm, round(1 + frames * i / n), {
            "hips@loc": (.01 * H * s, 0, -drop + bob * H * (s if kind == "gallop" else s2)),
            "hips": (g, 0, sway * .5 * c), "spine": (-g * .8, 0, -sway * c), "chest": (-g * .4, 0, 0),
            "neck": (head_nod * .5 * s2 - g * .3, 0, sway * .3 * c), "head": (-head_nod * .4 * s2 + g * .3, 0, sway * .2 * c),
            "tail1": (4 * s2, 0, tail_wag * .5 * s), "tail2": (4 * s2, 0, tail_wag * math.sin(t - .7)),
            "tail3": (4 * s2, 0, tail_wag * 1.3 * math.sin(t - 1.4))})
    act["speed"] = stride / (stance * frames / bpy.context.scene.render.fps)
    _finish(arm, act, frames + 1, True)
    print(f"SPEED {name}: move the character at {stride / (stance * frames / bpy.context.scene.render.fps):.2f} m/s in the game")
    return act


def idle(arm, name="Idle", frames=90, breath=1.0):
    """Breathing with a slow weight shift."""
    H = arm.data.bones["head"].tail_local.z
    poses = {}
    for i in range(9):
        t = 2 * math.pi * i / 8
        s, c = math.sin(t), math.cos(2 * t)
        poses[round(1 + frames * i / 8)] = {
            "hips@loc": (0.008 * H * s, 0, -0.0035 * H - 0.0015 * H * c * breath),
            "spine": (1 + breath * c, -1.2 * s, 0), "chest": (1 - 2 * breath * c, -0.8 * s, 1.5 * s),
            "head": (1.2 * breath * c, 1.0 * s, -2.5 * s),
            "upper_arm.L": (1.5 * c, -3 - breath * c, 0), "upper_arm.R": (1.5 * c, 3 + breath * c, 0),
            "forearm.L": (-14 - 2 * c, 0, 0), "forearm.R": (-14 - 2 * c, 0, 0)}
    return clip(arm, name, poses, loop=True)


def drape(arm, act, margin=6, swing=5):
    """Swing the cape bones of a clip so the legs do not kick through the cloth. Call it once per finished clip."""
    if "cape1" not in arm.data.bones:
        return act
    sc = bpy.context.scene
    arm.animation_data.action = act
    if act.slots:
        arm.animation_data.action_slot = act.slots[0]
    a, b = (int(round(v)) for v in act.frame_range)
    loop, n = act.use_cyclic, b - a
    cape = [arm.pose.bones[f"cape{i}"] for i in (1, 2, 3)]
    for pb in cape:
        pb.rotation_quaternion = Quaternion()
    for fc in [f for f in fcurves(act) if '"cape' in f.data_path]:
        for la in act.layers:
            for st in la.strips:
                for cb in st.channelbags:
                    if fc in list(cb.fcurves):
                        cb.fcurves.remove(fc)
    H = arm.data.bones["head"].tail_local.z
    need = np.zeros((n + 1, 3))
    B, back = arm.data.bones, []                              # where the cape lies on the back at rest, tied to the torso bones
    y0, zn, zh = B["cape1"].head_local.y, B["neck"].head_local.z, B["hips"].head_local.z
    for i in range(1, 11):
        z = zn - .05 * H - (zn - zh + .03 * H) * i / 10
        b = next(b for b in ("chest", "spine", "hips") if z > B[b].head_local.z - (1 if b == "hips" else 0))
        for x in (-.05 * H, .05 * H):
            back.append((b, B[b].matrix_local.inverted() @ Vector((x, y0 + .018 * H, z))))
    for k in range(n + 1):
        sc.frame_set(a + k)
        root = cape[0].head.copy()
        rest = [arm.data.bones[f"cape{i}"].tail_local - arm.data.bones[f"cape{i}"].head_local for i in (1, 2, 3)]
        hits = []                                             # points at the back of the legs: (height, how far back)
        for s in "" if "floor" in act else "LR":              # a rider has the legs beside the horse
            sh, ft = arm.pose.bones[f"shin.{s}"], arm.pose.bones[f"foot.{s}"]
            for t in (0, .35, .7, 1):
                p = sh.head.lerp(sh.tail, t)
                hits.append((p.z, p.y + .045 * H))
            hits.append((ft.head.z - .02 * H, ft.head.y + .055 * H))
            th = arm.pose.bones[f"thigh.{s}"]
            hits.append(((th.head.z + th.tail.z) / 2, (th.head.y + th.tail.y) / 2 + .06 * H))
        for b_, v in back:
            v = arm.pose.bones[b_].matrix @ v
            hits.append((v.z, v.y))
        p = root
        for j, v in enumerate(rest):
            top, length = p.z, v.length
            want = math.radians(2)                            # cloth hangs down, however the body leans
            for z, y in hits:
                if z < top - .02 * H and math.hypot(top - z, y - p.y) < length * 1.35:
                    want = max(want, math.atan2(y - p.y, top - z))
            want = min(want, math.radians(88))
            room = max(0.0, p.z - act.get("floor", 0) - .015 * H - .01 * H * (2 - j)) / length                     # the floor
            want = max(want, math.acos(min(1, room)))
            need[k, j] = want
            p = p + Vector((0, math.sin(want), -math.cos(want))) * length
    pad = 2 if n < 26 else 3
    for j in range(3):                                        # cloth is slow: rise early, fall late
        r = need[:, j]
        if loop:
            r = r[:-1]
            m = np.max([np.roll(r, d) for d in range(-pad, pad + 1)], 0)
            for _ in range(3):
                m = (np.roll(m, 1) + m * 2 + np.roll(m, -1)) / 4
            m = np.append(m, m[0])
        else:
            q = np.pad(r, pad, mode="edge")
            m = np.max([q[pad + d:len(q) - pad + d] for d in range(-pad, pad + 1)], 0)
            for _ in range(3):
                q = np.pad(m, 1, mode="edge")
                m = (q[:-2] + 2 * m + q[2:]) / 4
        need[:, j] = m
    t = np.linspace(0, 2 * math.pi, n + 1)
    step = 2 if n > 8 else 1
    frames = sorted(set(range(0, n + 1, step)) | {n})
    for k in frames:
        sc.frame_set(a + k)
        prev = cape[0].parent.matrix.to_3x3()
        for j, pb in enumerate(cape):
            ang = need[k, j] + math.radians(margin * (.3 + .35 * j)) + (math.radians(swing * .3 * j) * math.sin(2 * t[k] - j) if loop else 0)
            goal = Vector((math.sin(t[k]) * math.radians(1.5) * j if loop else 0, math.sin(ang), -math.cos(ang))).normalized()
            R0 = arm.data.bones[pb.name].matrix_local.to_3x3()
            dir0 = (R0 @ Vector((0, 1, 0))).normalized()
            world = dir0.rotation_difference(goal).to_matrix() @ R0          # full target orientation in armature space
            base = prev @ (arm.data.bones[cape[j].parent.name].matrix_local.to_3x3().inverted() @ R0)
            q = (base.inverted() @ world).to_quaternion()
            if q.w < 0:
                q.negate()
            pb.rotation_quaternion = q
            pb.keyframe_insert("rotation_quaternion", frame=a + k, group=pb.name)
            prev = world
    for fc in fcurves(act):
        if '"cape' in fc.data_path:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
            if loop and not fc.modifiers:
                fc.modifiers.new("CYCLES")
            fc.update()
    return act


def _near(p, a, b):
    d = b - a
    t = max(0.0, min(1.0, (p - a).dot(d) / max(d.length_squared, 1e-9)))
    return a + d * t


def swing(arm, act, stiff=.55, drag=.22, weight=1.0):
    """Long hair (bones hair_*_1, hair_*_2) trails behind the head, hangs down and rests on the shoulders.

    In Unity, BlendsmithSway.cs does the same live, with wind and the real movement of the character.
    """
    chains = [[b.name for b in (arm.data.bones[n], *arm.data.bones[n].children_recursive)] for n in arm.data.bones.keys() if n.startswith("hair_") and n.endswith("_1")]
    if not chains:
        return act
    sc, B, P = bpy.context.scene, arm.data.bones, arm.pose.bones
    arm.animation_data.action = act
    if act.slots:
        arm.animation_data.action_slot = act.slots[0]
    names = {n for c in chains for n in c}
    for la in act.layers:
        for st in la.strips:
            for cb in st.channelbags:
                for fc in [f for f in cb.fcurves if '"hair_' in f.data_path]:
                    cb.fcurves.remove(fc)
    H = B["head"].tail_local.z
    solid = [("chest", 0, "neck", 0, .080), ("neck", 0, "head", 0, .042), ("upper_arm.L", 0, "upper_arm.R", 0, .045), ("upper_arm.L", 0, "upper_arm.L", 1, .036), ("upper_arm.R", 0, "upper_arm.R", 1, .036),
             ("spine", 0, "chest", 0, .075)]
    ends = lambda get: [(get(a, i), get(b, j)) for a, i, b, j, _ in solid]
    rest = ends(lambda b, i: B[b].tail_local if i else B[b].head_local)
    size = {n: [min(r * H, (B[n].tail_local - _near(B[n].tail_local, p, q)).length * .98) + (.012 * H if "cape1" in B else 0) for (*_, r), (p, q) in zip(solid, rest)] for n in names}
    a, b = (int(round(v)) for v in act.frame_range)
    loop, n = act.use_cyclic, b - a
    pose = []
    for k in range(n + 1):
        sc.frame_set(a + k)
        pose.append((P["head"].matrix @ B["head"].matrix_local.inverted(), ends(lambda b_, i: (P[b_].tail if i else P[b_].head).copy())))
    fps = sc.render.fps
    sub, dt = 2, 1 / fps / 2
    air = Vector((0, act.get("speed", 0) * .16, 0))
    tip = {m: pose[0][0] @ B[m].tail_local for m in names}
    old = dict(tip)
    order = ([k for _ in range(3) for k in range(n)] + [n]) if loop else [0] * 30 + list(range(n + 1))
    turn = {}
    for step, k in enumerate(order):
        M, caps = pose[k]
        for _ in range(sub):
            for c in chains:
                up, at = M.to_3x3(), M @ B[c[0]].head_local
                for m in c:
                    L = B[m].tail_local - B[m].head_local
                    want = (up @ L).normalized()
                    p = tip[m] + (tip[m] - old[m]) * (1 - drag) + (want * stiff + Vector((0, 0, -1)) * weight + air) * dt * H / 1.8 * 1.6
                    p = at + (p - at).normalized() * L.length
                    for (q0, q1), r in zip(caps, size[m]):
                        q = _near(p, q0, q1)
                        if (p - q).length < r:
                            p = q + (p - q).normalized() * r
                    p = at + (p - at).normalized() * L.length
                    old[m], tip[m] = tip[m], p
                    R = want.rotation_difference((p - at).normalized()).to_matrix() @ up
                    turn[m] = (up.copy(), R)
                    up, at = R, p
        if step >= len(order) - n - 1:
            f = a + step - (len(order) - n - 1)
            for m in names:
                base, R = turn[m]
                L = B[m].matrix_local.to_3x3()
                q = (L.inverted() @ base.inverted() @ R @ L).to_quaternion()
                if q.dot(P[m].rotation_quaternion) < 0:
                    q.negate()
                P[m].rotation_quaternion = q
                P[m].keyframe_insert("rotation_quaternion", frame=f, group=m)
    for fc in fcurves(act):
        if '"hair_' in fc.data_path:
            if loop:
                kp = fc.keyframe_points                       # share the small rest of the difference between both ends
                gap = kp[-1].co.y - kp[0].co.y
                for i in range(min(6, len(kp))):
                    kp[-1 - i].co.y -= gap * (1 - i / 6)
                fc.modifiers.new("CYCLES")
            fc.update()
    return act


MOVES = ("Jump", "Attack", "Punch", "Hit", "Death", "Block", "Wave", "Cheer", "Talk", "Sit")


def move_set(arm, *names):
    """Ready-made clips for humanoids: move_set(arm, "Jump", "Attack") or every one of MOVES. Returns the actions.

    Jump stays in place: the game lifts the character. Sit expects a seat at 28 % of the body height.
    """
    H = arm.data.bones["head"].tail_local.z

    def go(x=0, y=0, z=0):
        return (x * H, y * H, z * H)
    soft = {"forearm.L": (-14, 0, 0), "forearm.R": (-14, 0, 0), "upper_arm.L": (0, -4, 0), "upper_arm.R": (0, 4, 0), "hips@loc": go(z=-.008)}
    step = {"ik_foot.L@loc": go(.012, -.09), "ik_foot.R@loc": go(-.018, .09)}
    ready = {**step, "hips@loc": go(z=-.035), "hips": (0, 0, -8), "chest": (4, 0, -6), "head": (0, 0, 12),
             "upper_arm.R": (-22, 8, 0), "forearm.R": (-70, 0, 0), "upper_arm.L": (-28, -6, 0), "forearm.L": (-75, 0, 0)}

    def up(x):       # once the arms point up, the sideways angle works the other way round
        y = -12 if x > -90 else 14
        return {"upper_arm.L": (x, y, 0), "upper_arm.R": (x, -y, 0)}
    P = {
        "Jump": ({1: soft,
                  7: {"hips@loc": go(y=.02, z=-.12), "spine": (14, 0, 0), "chest": (12, 0, 0), "head": (-18, 0, 0), **up(42), "forearm.L": (-25, 0, 0), "forearm.R": (-25, 0, 0)},
                  11: {"hips@loc": go(z=-.004), "spine": (-4, 0, 0), "chest": (-5, 0, 0), "head": (-6, 0, 0), **up(-115), "forearm.L": (-25, 0, 0), "forearm.R": (-25, 0, 0)},
                  16: {"hips@loc": go(z=-.004), "ik_foot.L@loc": go(z=.13), "ik_foot.R@loc": go(y=.045, z=.08), "ik_foot.L": (25, 0, 0), "ik_foot.R": (35, 0, 0), "chest": (6, 0, 0),
                       "upper_arm.L": (-75, -35, 0), "upper_arm.R": (-75, 35, 0), "forearm.L": (-40, 0, 0), "forearm.R": (-40, 0, 0)},
                  21: {"hips@loc": go(z=-.012), "ik_foot.L@loc": go(z=.012), "ik_foot.R@loc": go(z=.014), "ik_foot.L": (8, 0, 0), "ik_foot.R": (8, 0, 0),
                       "upper_arm.L": (-40, -35, 0), "upper_arm.R": (-40, 35, 0), "forearm.L": (-30, 0, 0), "forearm.R": (-30, 0, 0)},
                  25: {"hips@loc": go(y=.02, z=-.10), "spine": (13, 0, 0), "chest": (10, 0, 0), "head": (-14, 0, 0), "upper_arm.L": (-15, -22, 0), "upper_arm.R": (-15, 22, 0), "forearm.L": (-45, 0, 0), "forearm.R": (-45, 0, 0)},
                  36: soft}, False, {"head": 1, "hand.L": 2, "hand.R": 2}),
        "Attack": ({1: ready,
                    10: {**step, "hips@loc": go(y=.03, z=-.045), "hips": (0, 0, -20), "spine": (-4, 0, -14), "chest": (-8, 0, -20), "head": (6, 0, 44), "upper_arm.R": (-160, 0, -10), "forearm.R": (-65, 0, 0),
                         "upper_arm.L": (-50, -8, 0), "forearm.L": (-55, 0, 0)},
                    13: {**step, "hips@loc": go(y=-.045, z=-.065), "hips": (8, 0, 16), "spine": (10, 0, 14), "chest": (14, 0, 18), "head": (-14, 0, -36), "upper_arm.R": (-48, 0, 15), "forearm.R": (-12, 0, 0),
                         "upper_arm.L": (28, -10, 0), "forearm.L": (-50, 0, 0)},
                    17: {**step, "hips@loc": go(y=-.048, z=-.07), "hips": (9, 0, 19), "spine": (11, 0, 16), "chest": (16, 0, 20), "head": (-15, 0, -40), "upper_arm.R": (-26, 0, 22), "forearm.R": (-14, 0, 0),
                         "upper_arm.L": (33, -12, 0), "forearm.L": (-55, 0, 0)},
                    28: ready}, False, {"head": 1, "forearm.R": 1, "hand.R": 2}),
        "Punch": ({1: ready,
                   6: {**ready, "hips": (0, 0, -18), "chest": (4, 0, -20), "head": (0, 0, 32), "upper_arm.R": (25, 14, 0), "forearm.R": (-115, 0, 0)},
                   9: {**ready, "hips@loc": go(y=-.03, z=-.045), "hips": (5, 0, 14), "spine": (4, 0, 10), "chest": (6, 0, 22), "head": (-4, 0, -40), "upper_arm.R": (-84, 0, 14), "forearm.R": (-8, 0, 0),
                       "upper_arm.L": (-20, -8, 0), "forearm.L": (-115, 0, 0)},
                   12: {**ready, "hips@loc": go(y=-.03, z=-.045), "hips": (5, 0, 15), "spine": (4, 0, 10), "chest": (6, 0, 23), "head": (-4, 0, -42), "upper_arm.R": (-82, 0, 15), "forearm.R": (-12, 0, 0),
                        "upper_arm.L": (-20, -8, 0), "forearm.L": (-115, 0, 0)},
                   22: ready}, False, {"head": 1}),
        "Hit": ({1: ready,
                 5: {**step, "hips@loc": go(y=.045, z=-.05), "hips": (-6, 0, 14), "spine": (-8, 4, 10), "chest": (-10, 6, 14), "neck": (10, 0, 0), "head": (14, 0, 8), "upper_arm.L": (-35, -28, 0),
                     "upper_arm.R": (-20, 30, 0), "forearm.L": (-55, 0, 0), "forearm.R": (-45, 0, 0)},
                 11: {**step, "hips@loc": go(y=.02, z=-.055), "hips": (6, 0, 4), "spine": (8, 0, 4), "chest": (10, 0, 4), "head": (6, 0, 4), "upper_arm.L": (-26, -12, 0), "upper_arm.R": (-18, 14, 0),
                      "forearm.L": (-70, 0, 0), "forearm.R": (-65, 0, 0)},
                 22: ready}, False, {"head": 1, "hand.L": 2, "hand.R": 2}),
        "Death": ({1: soft,
                   7: {"hips@loc": go(y=.03, z=-.03), "spine": (-8, 0, 0), "chest": (-12, 0, 0), "head": (-10, 0, 0), "upper_arm.L": (-30, -35, 0), "upper_arm.R": (-30, 35, 0), "forearm.L": (-40, 0, 0), "forearm.R": (-40, 0, 0)},
                   15: {"hips@loc": go(y=.14, z=-.22), "hips": (-14, 0, 3), "spine": (4, 0, 0), "chest": (6, 0, 0), "head": (14, 0, 0), "ik_foot.L@loc": go(y=-.02), "ik_foot.R@loc": go(y=.01), "upper_arm.L": (20, -45, 0),
                        "upper_arm.R": (20, 45, 0), "forearm.L": (-20, 0, 0), "forearm.R": (-20, 0, 0)},
                   22: {"hips@loc": go(y=.27, z=-.435), "hips": (-42, 0, 3), "spine": (4, 0, 0), "chest": (6, 0, 0), "head": (22, 0, 0), "ik_foot.L@loc": go(.01, -.08, .005), "ik_foot.R@loc": go(-.01, .02, .0),
                        "ik_foot.L": (-35, 0, 0), "upper_arm.L": (30, -50, 0), "upper_arm.R": (30, 50, 0), "forearm.L": (-12, 0, 0), "forearm.R": (-12, 0, 0)},
                   29: {"hips@loc": go(y=.29, z=-.445), "hips": (-86, 0, 4), "chest": (-2, 0, 0), "head": (0, 0, 10), "ik_foot.L@loc": go(.02, -.14, .015), "ik_foot.R@loc": go(-.02, .02, .0), "ik_foot.L": (-62, 0, 0),
                        "upper_arm.L": (4, -55, 0), "upper_arm.R": (4, 48, 0), "forearm.L": (-10, 0, 0), "forearm.R": (-14, 0, 0)},
                   33: {"hips@loc": go(y=.29, z=-.44), "hips": (-83, 0, 4), "chest": (0, 0, 0), "head": (4, 0, 14), "ik_foot.L@loc": go(.02, -.145, .015), "ik_foot.R@loc": go(-.02, .0, .0), "ik_foot.L": (-64, 0, 0),
                        "upper_arm.L": (2, -58, 0), "upper_arm.R": (2, 52, 0), "forearm.L": (-12, 0, 0), "forearm.R": (-16, 0, 0)},
                   42: {"hips@loc": go(y=.29, z=-.445), "hips": (-86, 0, 4), "chest": (-2, 0, 0), "head": (0, 0, 20), "ik_foot.L@loc": go(.02, -.15, .015), "ik_foot.R@loc": go(-.03, -.02, .0), "ik_foot.L": (-66, 0, 0),
                        "upper_arm.L": (3, -60, 0), "upper_arm.R": (3, 54, 0), "forearm.L": (-12, 0, 0), "forearm.R": (-16, 0, 0)}}, False, None),
        "Block": ({f: {**ready, "hips@loc": go(z=-.05 + d), "hips": (0, 0, -22), "chest": (8 + d * 200, 0, -8), "head": (0, 0, 26), "upper_arm.L": (-78, 6, 0), "forearm.L": (-85, 0, 0), "upper_arm.R": (-30, 10, 0),
                       "forearm.R": (-95, 0, 0)} for f, d in ((1, 0), (16, -.006), (31, 0))}, True, None),
        "Wave": ({f: {**soft, "chest": (0, 3, 0), "head": (0, -5 + a * .06, 0), "upper_arm.R": (-8, 128, 0), "forearm.R": (0, 32 + a, 0), "hand.R": (0, a * .5, 0)}
                  for f, a in ((1, 22), (8, -22), (15, 22), (22, -22), (29, 22))}, True, {"hand.R": 1}),
        "Cheer": ({f: {"hips@loc": go(z=-.06 if d else -.004), "spine": (6 * d, 0, 0), "chest": (-6 + 10 * d, 0, 0), "head": (-12 + 8 * d, 0, 0), "upper_arm.L": (-150 + 45 * d, 26 - 8 * d, 0), "upper_arm.R": (-150 + 45 * d, -26 + 8 * d, 0),
                       "forearm.L": (-25 - 50 * d, 0, 0), "forearm.R": (-25 - 50 * d, 0, 0)} for f, d in ((1, 1), (8, 0), (15, 1), (22, 0), (29, 1))}, True, {"hand.L": 1, "hand.R": 1}),
        "Talk": ({1: soft,
                  14: {**soft, "chest": (3, 0, 5), "head": (4, 0, 6), "upper_arm.L": (-24, -10, 0), "forearm.L": (-78, -12, 0), "hand.L": (-8, 0, 0)},
                  28: {**soft, "chest": (1, 0, -4), "head": (-3, 4, -6), "upper_arm.L": (-18, -14, 0), "forearm.L": (-60, -22, 0), "upper_arm.R": (-22, 12, 0), "forearm.R": (-72, 16, 0)},
                  44: {**soft, "chest": (3, 0, -6), "head": (5, 0, -4), "upper_arm.R": (-28, 8, 0), "forearm.R": (-84, 6, 0), "hand.R": (10, 0, 0)},
                  60: {**soft, "chest": (0, 0, 2), "head": (-2, -4, 3), "upper_arm.R": (-14, 10, 0), "forearm.R": (-46, 12, 0), "upper_arm.L": (-10, -8, 0), "forearm.L": (-34, 0, 0)},
                  76: soft}, True, {"head": 2, "hand.L": 3, "hand.R": 3}),
        "Sit": ({f: {"hips@loc": go(y=.20, z=-.225 - d * .002), "hips": (-4, 0, 0), "spine": (6 + d, 0, 0), "chest": (5 - 2 * d, 0, 0), "head": (-4 + d, 0, 3 * d), "ik_foot.L@loc": go(.015), "ik_foot.R@loc": go(-.015),
                     "upper_arm.L": (-30, -4, 0), "upper_arm.R": (-30, 4, 0), "forearm.L": (-42, 6, 0), "forearm.R": (-42, -6, 0)} for f, d in ((1, 0), (30, 1), (60, 0))}, True, None),
    }
    return [clip(arm, n, *P[n]) for n in (names or MOVES)]


# ---------- checking ----------

def check(arm, act, planted=None):
    """Measure sliding, sinking, pops and loop gaps instead of guessing from stills."""
    sc = bpy.context.scene
    arm.animation_data.action = act
    if act.slots:
        arm.animation_data.action_slot = act.slots[0]
    a, z = int(act.frame_start), int(act.frame_end)
    H = arm.data.bones["head"].tail_local.z if "head" in arm.data.bones else max(arm.dimensions)
    deform = [b.name for b in arm.data.bones if b.use_deform]
    rec = []
    for f in range(a, z + 1):
        sc.frame_set(f)
        rec.append({n: arm.pose.bones[n].matrix.copy() for n in deform})
    warn = []
    if act.use_cyclic:
        gap = max((rec[0][n].translation - rec[-1][n].translation).length for n in deform)
        if gap > 0.002 * H:
            warn.append(f"loop jumps {gap * 100:.1f} cm at the end")
    for n in [n for n in deform if n.startswith("foot.") and "floor" not in act]:
        s = n[5:]
        ln = arm.data.bones[n].length
        toe = [r[n] @ Vector((0, ln, 0)) for r in rec]
        ground = arm.data.bones[n].tail_local.z
        low = min(p.z for p in toe) - ground
        if low < -0.01 * H:
            warn.append(f"{n} sinks {-low * 100:.1f} cm into the ground")
        step = [(toe[i + 1] - toe[i]).xy for i in range(len(toe) - 1)
                if max(toe[i].z, toe[i + 1].z) < ground + 0.006 * H]
        if len(step) > 2 and act.use_cyclic and "library" not in act:
            mean = sum(step, Vector((0, 0))) / len(step)
            slip = max((v - mean).length for v in step)
            if slip > 0.012 * H:
                warn.append(f"{n} slides: planted speed varies by {slip * 100:.1f} cm per frame")
        if f"ik_foot.{s}" in arm.pose.bones:
            miss = 0
            for f in range(a, z + 1):
                sc.frame_set(f)
                miss = max(miss, (arm.pose.bones[n].head - arm.pose.bones[f"ik_foot.{s}"].head).length)
            if miss > 0.01 * H:
                warn.append(f"leg {s} cannot reach its target by {miss * 100:.1f} cm: lower the hips")
    for n in [] if "library" in act else deform:
        q = [r[n].to_quaternion() for r in rec]
        v = [math.degrees(q[i].rotation_difference(q[i + 1]).angle) for i in range(len(q) - 1)]
        v = [min(x, 360 - x) for x in v]
        for i in range(1, len(v) - 1):
            if v[i] > 25 and v[i] > 4 * max(v[i - 1], v[i + 1], 1):
                warn.append(f"{n} pops at frame {a + i} ({v[i]:.0f} degrees in one frame)")
                break
    print("\n".join(f"WARN {act.name}: {w}" for w in warn) if warn else f"ANIM OK {act.name}")
    return warn
