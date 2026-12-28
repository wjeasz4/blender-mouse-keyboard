"""Rigging and animation helpers for headless Blender. Import next to kit.

All angles are degrees around the CHARACTER's axes, whatever the bone roll is:
    X: + leans the torso forward, + swings hanging arms and legs BACK (- = forward)
    Y: + tips the top of the torso toward the character's left
    Z: + turns toward the character's left
The character faces -Y and its left side (.L) is +X.
"""
import math

import bpy
from mathutils import Euler, Quaternion, Vector

import kit

SIDES = (("L", 1), ("R", -1))


def humanoid(name="Rig", height=1.75, hip_width=None, shoulder_width=None, leg=0.5, head=0.13):
    """Unity-ready humanoid with foot IK. leg and head are fractions of the height.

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

    def bone(n, a, b, parent=None, deform=True):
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
        b = b[:-1] + {"L": "R", "R": "L"}[b[-1]] if b[-2:] in (".L", ".R") else b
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
    print(f"CLIP {act.name} frames=1-{last} loop={loop}")
    return act


def clip(arm, name, poses, loop=False, delay=None):
    """Key poses to an action. poses = {frame: {bone: (x, y, z), "hips@loc": (x, y, z)}}.

    Bones left out of a pose go to rest. For loops the last frame must repeat the first.
    delay = {bone: frames} makes a bone trail behind (follow-through), e.g. {"head": 2}.
    """
    act = _start(arm, name)
    used = {k for p in poses.values() for k in p}
    used |= {b.name for b in arm.pose.bones} | {"hips@loc", "ik_foot.L@loc", "ik_foot.R@loc"} & \
        ({b.name + "@loc" for b in arm.pose.bones})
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


def _smooth(t):
    return t * t * (3 - 2 * t)


def walk(arm, name="Walk", frames=32, stride=None, stance=0.6, lift=0.07, bob=None, lean=4,
         arm_swing=26, elbow=18, hip_turn=6, chest_turn=8, sway=0.012, foot_gap=1.0):
    """In-place locomotion loop. Planted feet move at a constant speed, so they cannot slide.

    Distances are fractions of the rig height except stride (meters). frames is one full cycle.
    Run: frames=20, stance=0.36, lift=0.16, lean=12, arm_swing=45, elbow=80.
    Heavy: frames=44, lean=9, sway=0.03, foot_gap=1.4. Sneak: lift=0.1, lean=20.
    """
    b = arm.data.bones
    H = b["head"].tail_local.z
    L = b["thigh.L"].length + b["shin.L"].length
    fl = abs(b["foot.L"].tail_local.y - b["foot.L"].head_local.y)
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
            y = stride / 2 - stride * _smooth(t)
            z = lift * H * math.sin(math.pi * t) ** 1.2
            pitch = 32 * (1 - t) ** 1.5 * (1.4 if run else 1) - (0 if run else 18) * t ** 3
        if pitch > 0:   # roll over the toe
            z += fl * math.sin(math.radians(pitch))
            y -= fl * (1 - math.cos(math.radians(pitch)))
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
        _key(arm, round(1 + p * frames), {
            "hips@loc": (sway * H * math.sin(2 * math.pi * p), 0, -drop + up * bob * H),
            "hips": (lean * 0.4, 2.5 * math.sin(2 * math.pi * p), -hip_turn * c),
            "spine": (lean * 0.3, -1.5 * math.sin(2 * math.pi * p), hip_turn * 0.6 * c),
            "chest": (lean * 0.3, -1.5 * math.sin(2 * math.pi * p), (hip_turn * 0.4 + chest_turn) * late),
            "neck": (-lean * 0.4, 0, -chest_turn * 0.5 * late),
            "head": (-lean * 0.4 + 1.5 * wave(2 * p, 3), 0, -chest_turn * 0.5 * late),
            "upper_arm.L": (arm_swing * late, 0, 0), "upper_arm.R": (-arm_swing * late, 0, 0),
            "forearm.L": (-elbow + elbow * 0.6 * wave(p, 3), 0, 0),
            "forearm.R": (-elbow - elbow * 0.6 * wave(p, 3), 0, 0),
            "hand.L": (6 * wave(p, 5), 0, 0), "hand.R": (-6 * wave(p, 5), 0, 0)})
    _finish(arm, act, frames + 1, True)
    fps = bpy.context.scene.render.fps
    print(f"SPEED {name}: move the character at {stride / (stance * frames / fps):.2f} m/s in the game")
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
    for s, _ in SIDES:
        n = f"foot.{s}"
        if n not in deform:
            continue
        ln = arm.data.bones[n].length
        toe = [r[n] @ Vector((0, ln, 0)) for r in rec]
        ground = arm.data.bones[n].tail_local.z
        low = min(p.z for p in toe) - ground
        if low < -0.01 * H:
            warn.append(f"{n} sinks {-low * 100:.1f} cm into the ground")
        step = [(toe[i + 1] - toe[i]).xy for i in range(len(toe) - 1)
                if max(toe[i].z, toe[i + 1].z) < ground + 0.006 * H]
        if len(step) > 2:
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
    for n in deform:
        q = [r[n].to_quaternion() for r in rec]
        v = [math.degrees(q[i].rotation_difference(q[i + 1]).angle) for i in range(len(q) - 1)]
        v = [min(x, 360 - x) for x in v]
        for i in range(1, len(v) - 1):
            if v[i] > 25 and v[i] > 4 * max(v[i - 1], v[i + 1], 1):
                warn.append(f"{n} pops at frame {a + i} ({v[i]:.0f} degrees in one frame)")
                break
    print("\n".join(f"WARN {act.name}: {w}" for w in warn) if warn else f"ANIM OK {act.name}")
    return warn
