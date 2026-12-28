"""Eagle, dragon, skeleton and orc for beasts.py, and riding. Use them through beasts.make() and beasts.ride()."""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

import beasts
import kit as k
import rig as g
from beasts import _bone, _claws, _clip, _eyes, _maw, _merge, kind


# ---------- wings ----------

def _turns(arm, want):
    """want = {bone: (direction, normal)} for the left wing, parents first. Returns rotations for clip() for both wings."""
    B, D, out = arm.data.bones, {}, {}
    for b, (d, n) in want.items():
        def fr(d, n):
            d = Vector(d).normalized()
            n = Vector(n)
            n = (n - d * n.dot(d)).normalized()
            return Matrix((d, n, d.cross(n))).transposed()
        R = fr(d, n) @ fr(B[b].tail_local - B[b].head_local, (0, 0, 1)).inverted()
        par = D.get(B[b].parent.name, Matrix.Identity(3))
        D[b] = R
        e = (par.inverted() @ R).to_euler("XYZ")
        out[b] = tuple(math.degrees(v) for v in e)
    return {**out, **g.mirror(out)}


def _folded(arm):
    if arm["beast"] == "eagle":
        return _turns(arm, {"wing1.L": ((.22, .90, .10), (.9, -.25, .35)), "wing2.L": ((.10, -.90, -.36), (.97, .05, .25)), "wing3.L": ((-.10, .45, -.88), (.97, .10, .05))})
    f = {"wing1.L": ((.42, .62, .66), (-.75, .1, .45)), "wing2.L": ((.22, -.72, .66), (-.96, -.1, .2))}
    for i, d in enumerate(((.16, .93, -.22), (.12, .90, -.36), (.08, .84, -.50))):
        f[f"finger{i + 1}.L"] = (d, (-.98, .1, -.1))
    return _turns(arm, f)


def _fly(arm, what, n):
    B, H = arm.data.bones, arm.data.bones["hips"].head_local.z
    bird = what == "eagle"
    N, A = (20, 40) if bird else (34, 36)
    base = {}
    if bird:
        base = {"hips": (28, 0, 0), "neck": (-10, 0, 0), "head": (-16, 0, 0), "wing1.L": (-24, 0, 0), "wing1.R": (-24, 0, 0), "tail1": (6, 0, 0)}
        for s in "LR":
            base.update({f"thigh.{s}": (38, 0, 0), f"shin.{s}": (18, 0, 0), f"foot.{s}": (50, 0, 0)})
    else:
        up = .75 * H
        base = {"hips@loc": (0, 0, up), "neck": (10, 0, 0), "tail1": (8, 0, 0)}
        for q in ("FL", "FR", "HL", "HR"):
            base[f"ik_foot.{q}@loc"] = (0, (.26 if q[0] == "F" else .42) * H, up + .30 * H)
            base[f"ik_foot.{q}"] = (70, 0, 0)
            base[f"ik_knee.{q}@loc"] = (0, 0, up)
    P = {}
    for i in range(9):
        t = 2 * math.pi * i / 8
        if n == "Glide":
            a, b, c, z, f = -8 + 2 * math.sin(t), 3 * math.sin(t - .8), 0, .01 * math.sin(t), 0
        else:                                                  # down fast, up with half closed wings
            a, b, c, z = A * math.cos(t) - 6, A * .62 * math.cos(t - .75), 26 * max(0, math.sin(t + math.pi)) ** 1.5, -.055 * math.cos(t - .5)
            f = c
        w = {"wing1.L": (0, -a, f * .35), "wing2.L": (0, -b, -f * .9)}
        if bird:
            w["wing3.L"] = (0, -b * .9, f * 1.1)
        else:
            for j in (1, 2, 3):
                w[f"finger{j}.L"] = (0, -b * (.55 + .1 * j), f * (1.1 - .3 * j))
        P[1 + round(N * i / 8)] = _merge(base, w, g.mirror(w), {"hips@loc": (0, 0, z * H * (1 if bird else 1.3)), "neck": (3 * math.sin(t), 0, 0), "tail1": (-5 * math.sin(t - .6), 0, 0), "tail2": (-6 * math.sin(t - 1.2), 0, 0), "tail3": (-7 * math.sin(t - 1.8), 0, 0)} if not bird else {"hips@loc": (0, 0, z * H), "tail1": (-6 * math.sin(t - .5), 0, 0)})
        if n == "Glide" and i < 8:
            pass
    if n == "Glide":
        P = {1 + (f - 1) * 4: p for f, p in P.items()}
    return _clip(arm, n, P, loop=True)


def _idle_eagle(arm, fold):
    look = [(0, 0), (0, 38), (0, 38), (4, -30), (4, -30), (0, 0)]
    fr = [1, 16, 44, 52, 84, 96]
    P = {f: _merge(fold, {"neck": (p, 0, a * .4), "head": (p, 0, a * .6), "chest": (1.2 * (i % 5 % 2), 0, 0), "tail1": (3 * (i % 5 % 2), 0, 0)}) for i, (f, (p, a)) in enumerate(zip(fr, look))}
    return _clip(arm, "Idle", P, loop=True)


def _attack_eagle(arm, fold):
    legs = lambda a, b, c: {f"{q}.{s}": (v, 0, 0) for q, v in (("thigh", a), ("shin", b), ("foot", c)) for s in "LR"}
    w = lambda a, b: {"wing1.L": (0, -a, 0), "wing2.L": (0, -b, 0), "wing3.L": (0, -b, 0), "wing1.R": (0, a, 0), "wing2.R": (0, b, 0), "wing3.R": (0, b, 0)}
    strike = _merge(legs(-48, -26, -20), {"hips": (-22, 0, 0), "hips@loc": (0, -.12, .16), "neck": (14, 0, 0)})
    return _clip(arm, "Attack", {1: fold, 8: _merge(w(52, 18), {"hips@loc": (0, .02, .06)}), 14: _merge(w(-18, -14), strike), 18: _merge(w(-4, -4), strike), 24: _merge(w(46, 16), {"hips@loc": (0, 0, .10)}), 38: fold})


# ---------- eagle ----------

def _feather(b, p, d, n, ln, w, m, curve=.06, name="feather"):
    """Leaf-shaped blade from p along d, with n up."""
    bm, L = bmesh.new(), []
    d = d.normalized()
    n = (n - d * n.dot(d)).normalized()
    s = d.cross(n)
    for t, q in ((0, .30), (.18, .85), (.5, 1.0), (.8, .85), (.95, .42), (1.0, .05)):
        c = p + d * ln * t - n * curve * ln * t * t
        r = w * q / 2
        L.append([bm.verts.new(c + s * r - n * r * .16), bm.verts.new(c + n * w * .05 * (1.05 - t)), bm.verts.new(c - s * r - n * r * .16), bm.verts.new(c - n * w * .035 * (1.05 - t) - n * r * .10)])
    for a, c in zip(L, L[1:]):
        for i in range(4):
            bm.faces.new((a[i], a[(i + 1) % 4], c[(i + 1) % 4], c[i]))
    bm.faces.new(L[0])
    bm.faces.new(L[-1])
    return k._finish(bm, name, (0, 0, 0), (0, 0, 0), b.m(m), smooth=50)


@kind("eagle", coat="#3b2a1e", back="#33241a", belly="#48342a", white="#ece7da", quill="#2a1e16", covert="#4d3828", beak="#e0a52c", foot="#d99a2b", claw="#1b1714", eye="#e8c14a")
def eagle(b, s, tris, size, fur=True):
    """Bald eagle, about .8 m tall with 2 m wings. Other birds: change colors and size."""
    s *= .82
    b.H = .40 * s
    V = lambda x, y, z: Vector((x, y, z)) * s
    data = bpy.data.armatures.new(b.name)
    arm = b.arm = bpy.data.objects.new(b.name, data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")

    def bone(n, a, c, par=None, deform=True):
        e = data.edit_bones.new(n)
        e.head, e.tail, e.use_deform = a, c, deform
        e.parent = data.edit_bones[par] if par else None
    bone("root", V(0, 0, 0), V(0, .2, 0), None, False)
    bone("hips", V(0, .09, .40), V(0, -.02, .53), "root")
    bone("chest", V(0, -.02, .53), V(0, -.10, .66), "hips")
    bone("neck", V(0, -.10, .66), V(0, -.13, .78), "chest")
    bone("head", V(0, -.13, .78), V(0, -.30, .775), "neck")
    bone("tail1", V(0, .16, .34), V(0, .40, .16), "hips")
    W = [V(.075, -.055, .63), V(.27, .02, .66), V(.53, -.07, .665), V(.78, .0, .655)]
    for q, sg in g.SIDES:
        f = lambda v: Vector((v.x * sg, v.y, v.z))
        for i in range(3):
            bone(f"wing{i + 1}.{q}", f(W[i]), f(W[i + 1]), f"wing{i}.{q}" if i else "chest")
        bone(f"thigh.{q}", f(V(.07, .04, .38)), f(V(.085, -.02, .22)), "hips")
        bone(f"shin.{q}", f(V(.085, -.02, .22)), f(V(.085, .025, .045)), f"thigh.{q}")
        bone(f"foot.{q}", f(V(.085, .025, .045)), f(V(.085, -.075, .014)), f"shin.{q}")
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    coat, white = b.m("coat"), b.m("white")
    R = lambda *q: [(*V(x, y, z), r * s) for x, y, z, r in q]
    b.soft += [k.limb("body", R((0, .19, .33, .045), (0, .11, .39, .098), (0, .02, .49, .125), (0, -.055, .58, .118), (0, -.09, .67, .085), (0, -.12, .735, .062)), coat, 16, 14),
               k.limb("chest", R((0, .02, .40, .07), (0, -.055, .50, .085), (0, -.10, .60, .075)), b.m("belly"), 12, 8),
               k.limb("neck", R((0, -.10, .70, .072), (0, -.13, .765, .060), (0, -.165, .795, .058), (0, -.215, .790, .040)), white, 14, 10)]
    for q, sg in g.SIDES:
        f = lambda x, y, z: V(x * sg, y, z)
        b.soft += [k.limb("thigh", [(*f(.065, .045, .40), .072 * s), (*f(.08, .0, .30), .058 * s), (*f(.085, -.018, .215), .034 * s), (*f(.085, -.01, .175), .022 * s)], coat, 12, 9),
                   k.limb("arm", [(*f(.05, -.05, .62), .055 * s), (*f(.10, -.04, .635), .042 * s)], coat, 10, 4)]
        b.add(k.limb("arm", [(*f(.06, -.05, .625), .050 * s), (*f(.15, -.02, .645), .040 * s), (*f(.27, .015, .66), .028 * s), (*f(.40, -.03, .665), .022 * s), (*f(.53, -.07, .665), .018 * s), (*f(.66, -.035, .66), .012 * s)], coat, 10, 14, flat=.9), [f"wing{i}.{q}" for i in (1, 2, 3)])
        sh = f"shin.{q}"
        b.add(k.limb("tarsus", [(*f(.085, -.012, .19), .017 * s), (*f(.085, .012, .10), .0135 * s), (*f(.085, .025, .04), .016 * s)], b.m("foot", .55), 8, 6), sh)
        for a, ln in ((-28, .085), (0, .098), (28, .085), (180, .055)):
            r = math.radians(a)
            d = Vector((math.sin(r) * (1 if a != 180 else 0), -math.cos(r), 0))
            p = f(.085, .02, .026)
            e = p + d * ln * s
            b.add(k.limb("toe", [(*p, .013 * s), (*(p + d * ln * .5 * s + V(0, 0, .010)), .0115 * s), (e.x, e.y, .013 * s, .010 * s)], b.m("foot", .55), 7, 5), f"foot.{q}")
            b.add(k.limb("talon", [(e.x, e.y, .015 * s, .0085 * s), (*(e + d * .020 * s + V(0, 0, .002)), .006 * s), (*(e + d * .030 * s).xy, .002 * s, .001 * s)], b.m("claw", .3), 6, 5), f"foot.{q}")
        # wing feathers: 10 long ones on the hand, 11 on the forearm, 4 near the body, two rows of coverts above
        fold = lambda v: Vector((v.x * sg, v.y, v.z))
        up = Vector((0, 0, 1))
        w1, w2, w3 = (f"wing{i}.{q}" for i in (1, 2, 3))
        for i in range(10):
            t = i / 9
            a = math.radians(8 + 72 * (1 - t) ** 1.0)
            p = W[2].lerp(W[3], t)
            b.add(_feather(b, fold(p) - up * .002 * i * s, fold(Vector((math.cos(a), math.sin(a), 0))), up, (.34 + .12 * math.sin(math.pi * min(1, t * .8 + .1))) * s, .068 * s, "quill"), w3)
        for i in range(11):
            t = (i + .3) / 11
            a = math.radians(88 - 6 * t)
            b.add(_feather(b, fold(W[1].lerp(W[2], t)) + up * (.0011 * (i % 4)) * s, fold(Vector((math.cos(a), math.sin(a), 0))), up, .30 * s, .066 * s, "quill"), w2)
        for i in range(6):
            t = (i + .4) / 6
            b.add(_feather(b, fold(W[0].lerp(W[1], t)) + up * (.0005 + .0011 * (i % 3)) * s, fold(Vector((.10 - .1 * t, 1, -.05))), up, (.23 + .06 * t) * s, .070 * s, "quill"), w1)
        for row, (ln, dz, m, wd) in enumerate(((.17, .014, "covert", .060), (.10, .0285, "coat", .052))):
            for bn, A, B_, n, a0, a1 in ((w1, W[0], W[1], 5, 86, 88), (w2, W[1], W[2], 8, 88, 78), (w3, W[2], W[3], 7, 74, 22)):
                for i in range(n):
                    t = (i + .5) / n
                    a = math.radians(a0 + (a1 - a0) * t)
                    b.add(_feather(b, fold(A.lerp(B_, t)) + up * (dz + .0011 * (i % 3)) * s + Vector((0, -.012 * s, 0)), fold(Vector((math.cos(a), math.sin(a), -.03))), up, ln * s * (1 if bn != w3 else 1.05), wd * s, m, .10), bn)
    d0 = (V(0, .40, .16) - V(0, .16, .34)).normalized()
    nt = Vector((0, .6, .8))
    for i in range(11):
        t = i / 10 * 2 - 1
        b.add(_feather(b, V(.028 * t, .17, .335 + .012 * (1 - abs(t)) + (.0012 if t > 0 else .0035 if abs(t) < .01 else 0)), d0 + Vector((t * .30, 0, 0)), nt, (.31 - .03 * abs(t)) * s, .066 * s, "white", .03), "tail1")
    bk = b.m("beak", .35)
    b.add(k.limb("beak", R((0, -.205, .795, .030), (0, -.245, .797, .026), (0, -.280, .785, .0175), (0, -.296, .760, .008), (0, -.294, .745, .002)), bk, 12, 12, flat=1.1), "head")
    b.add(k.limb("lower", R((0, -.205, .775, .020), (0, -.245, .770, .014), (0, -.272, .764, .005)), bk, 10, 6, flat=.6), "head")
    for sg in (-1, 1):
        b.add(k.ball("nostril", tuple(v * s for v in (.004, .010, .006)), V(.0225 * sg, -.232, .803), m=b.m("#2a1a08"), sides=6), "head")
    H_ = lambda i, x=0.0, z=0.0: V(x * .17, -.13 - .17 * i, .78 + z * .17)
    _eyes(b, H_, .17 * s, (.40, .2, .13), .062, "eye", 32, brow="#b98d2f")
    body = b.finish(b.path, .0085 * s, tris or 3600, size, fine=150, soften=8, blend=2)
    if b.flat or not fur:
        return
    import fur as F_
    F = F_.Coat(body, arm, 5, b.skin_faces)
    nose = -.20 * s

    def length(p, n):
        if abs(p.x) > .30 * s or p.y < nose or p.z < .235 * s or (abs(p.x) > .1 * s and p.z > .60 * s):
            return 0
        return (.030 if p.z > .74 * s else .046) * s
    F.coat(length, lambda p, n: Vector((0, .55, -1)) if p.z < .72 * s else Vector((0, 1, -.6)), 900, lift=.22, wide=.95, wild=.08)
    F.finish(b.name + "_Fur", b.path)


# ---------- dragon ----------

@kind("dragon", coat="#7a2a22", back="#4a1a1a", belly="#c9a066", sock="#4a1a1a", horn="#d8c9a4", claw="#2a211c", spike="#3a1816", mouth="#5e1a1c", tooth="#efe6cf", eye="#f0b52e", web="#b0603a", nose="#1a0d0c")
def dragon(b, s, tris, size, wings=True):
    H = b.H = 1.9 * s
    b.arm = g.quadruped(b.name, H, .95 * H, .30 * H, .95 * H, .40 * H, 1.45 * H, .17 * H, rise=(.62, .72), dip=.42, joint=.44, hock=.09, necks=2)
    h, L = b.head()
    _bone(b.arm, "jaw", h(.20, 0, -.12), h(.92, 0, -.19), "head")
    h, L = b.head()
    hp, sh = b.at("hips"), b.at("chest", 1)
    y = lambda t: hp.y + (sh.y - hp.y) * t
    coat, back, light = b.m("coat"), b.m("back"), b.m("belly")
    n0, n2, n1 = b.at("neck"), b.at("neck2"), b.at("head")
    T = [b.at("tail1"), b.at("tail2"), b.at("tail3"), b.at("tail3", 1)]
    b.soft += [k.limb("trunk", [(0, y(-.18), .92 * H, .13 * H), (0, y(.02), .90 * H, .175 * H), (0, y(.4), .86 * H, .180 * H), (0, y(.75), .84 * H, .215 * H), (0, y(1.0), .88 * H, .195 * H), (0, y(1.15), .97 * H, .14 * H)], coat, 18, 16, flat=1.15),
               k.limb("belly", [(0, y(.0), .77 * H, .09 * H), (0, y(.45), .72 * H, .115 * H), (0, y(.85), .69 * H, .135 * H), (0, y(1.08), .78 * H, .125 * H), (0, y(1.28), .95 * H, .085 * H), (0, n2.y - .035 * H, n2.z - .045 * H, .065 * H), (0, n1.y - .02 * H, n1.z - .06 * H, .050 * H)], light, 14, 18),
               k.limb("neck", [(0, y(.95), .97 * H, .165 * H), (*n0, .150 * H), (*n0.lerp(n2, .55), .118 * H), (*n2, .098 * H), (*n2.lerp(n1, .6), .082 * H), (0, n1.y - .01 * H, n1.z, .080 * H)], coat, 14, 16),
               k.limb("back", [(0, y(-.15), 1.04 * H, .07 * H), (0, y(.4), 1.03 * H, .085 * H), (0, y(.9), 1.07 * H, .085 * H), (0, n0.y, n0.z + .085 * H, .075 * H), (0, n2.y + .035 * H, n2.z + .045 * H, .058 * H), (0, n1.y + .03 * H, n1.z + .045 * H, .045 * H)], back, 12, 16),
               k.limb("tail", [(0, y(-.05), .92 * H, .150 * H), (*T[0].lerp(T[1], .3), .125 * H), (*T[1], .088 * H), (*T[2], .052 * H), (*T[2].lerp(T[3], .6), .028 * H), (*T[3], .012 * H)], coat, 14, 18)]
    P = lambda *q: [(*h(a, 0, u), r * L) for a, u, r in q]
    b.soft += [k.limb("skull", P((-.04, .0, .17), (.14, .04, .215), (.34, .03, .20), (.50, .0, .155)), coat, 14, 10), k.limb("snout", P((.44, -.01, .155), (.68, -.025, .130), (.88, -.02, .125), (.98, -.035, .085)), coat, 14, 9),
               k.limb("bridge", P((.30, .16, .06), (.60, .085, .055), (.86, .075, .045)), back, 10, 6)]
    for sg in (-1, 1):
        b.soft += [k.limb("browridge", [(*h(.52, .10 * sg, .10), .040 * L), (*h(.36, .165 * sg, .165), .060 * L), (*h(.14, .19 * sg, .19), .045 * L)], back, 8, 6),
                   k.limb("cheek", [(*h(.44, .10 * sg, -.06), .085 * L), (*h(.18, .175 * sg, -.05), .10 * L), (*h(-.02, .17 * sg, -.03), .07 * L)], coat, 10, 6),
                   k.ball("nostril", (.07 * L, .10 * L, .07 * L), h(.92, .065 * sg, .075), m=coat, sides=8),
                   k.ball("haunch", (.19 * H, .38 * H, .42 * H), (sg * .125 * H, y(.02), .82 * H), (20, 0, 0), coat, 12), k.ball("shoulder", (.17 * H, .30 * H, .42 * H), (sg * .14 * H, y(.95), .80 * H), (-15, 0, 0), coat, 12)]
        b.add(k.ball("hole", (.025 * L, .05 * L, .03 * L), h(.955, .078 * sg, .085), m=b.m("#120807"), sides=8), "head")
        b.add(k.limb("horn", [(*h(.08, .12 * sg, .16), .062 * L), (*h(-.18, .19 * sg, .30), .048 * L), (*h(-.46, .23 * sg, .36), .030 * L), (*h(-.70, .20 * sg, .50), .004 * L)], b.m("horn", .45), 10, 12), "head")
        for a, u, ln in ((.02, -.02, .26), (.10, -.13, .20)):
            b.add(k.limb("spur", [(*h(a, .19 * sg, u), .035 * L), (*h(a - ln * .6, .26 * sg, u + .02), .022 * L), (*h(a - ln, .29 * sg, u + .07), .003 * L)], b.m("horn", .45), 8, 6), "head")
        for q in ("F", "H"):
            q += "L" if sg > 0 else "R"
            b.leg(q, [(.12, 0, .12), (.5, .0, .088), (.85, .0, .066), (1.0, .0, .064), (1.4, .0, .054), (1.85, .0, .052), (2.0, .0, .055)] if q[0] == "F" else [(.05, -.01, .15), (.4, -.06, .125), (.75, -.045, .082), (1.0, .015, .060), (1.4, .012, .050), (1.85, .0, .050), (2.0, .0, .055)], coat, 1.55)
            f = b.at("foot." + q)
            b.soft += [k.ball("paw", (.14 * H, .20 * H, .10 * H), (f.x, f.y - .045 * H, .05 * H), m=b.m("sock"), sides=12)] + [k.limb("toe", [(f.x + i * .035 * H, f.y - .07 * H, .042 * H, .030 * H), (f.x + i * .055 * H, f.y - .165 * H, .028 * H, .024 * H)], b.m("sock"), 8, 4) for i in (-1, 0, 1)]
            for i in (-1, 0, 1):
                p = Vector((f.x + i * .057 * H, f.y - .180 * H, .032 * H))
                b.add(k.limb("claw", [(*p, .018 * H), (p.x + i * .008 * H, p.y - .045 * H, .034 * H, .013 * H), (p.x + i * .012 * H, p.y - .080 * H, .004 * H, .002 * H)], b.m("claw", .35), 8, 6), "foot." + q)
    _maw(b, h, L, (.44, .97), .092, -.115)
    _eyes(b, h, L, (.40, .15, .075), .050, "eye", 40)
    # spikes from the head to the tail
    spine = [n1 + Vector((0, .05 * H, .06 * H)), n2 + Vector((0, .05 * H, .085 * H)), n0 + Vector((0, .0, .15 * H)), Vector((0, y(.8), 1.10 * H)), Vector((0, y(.3), 1.07 * H)), Vector((0, y(-.1), 1.06 * H)), T[1] + Vector((0, .03 * H, .075 * H)), T[2] + Vector((0, .02 * H, .042 * H)), T[2].lerp(T[3], .8) + Vector((0, 0, .015 * H))]
    curve = k._spline([(*p, 1) for p in spine], 34)
    names = ["neck", "neck2", "chest", "spine", "hips", "tail1", "tail2", "tail3"]
    for i in range(1, 34):
        p, q = Vector(curve[i][:3]), Vector(curve[min(34, i + 1)][:3]) - Vector(curve[i - 1][:3])
        q.normalize()
        up = Vector((0, -q.z, q.y)) if q.y > 0 else Vector((0, q.z, -q.y))
        ln = H * (.050 + .060 * math.sin(math.pi * min(1, i / 26)) ** 2) * (1 if i % 2 else .72)
        near = min(names, key=lambda n: g._seg(p, b.arm.data.bones[n].head_local, b.arm.data.bones[n].tail_local))
        b.add(k.limb("spike", [(*(p - up * .035 * H), ln * .30), (*(p + up * ln * .45 + q * ln * .15), ln * .20), (*(p + up * ln + q * ln * .60), ln * .02)], b.m("spike", .5), 6, 5, flat=2.0), near)
    a = T[3]
    b.add(k.prism("tailblade", [(0, -.10 * H), (.075 * H, .02 * H), (0, .17 * H), (-.075 * H, .02 * H)], .014 * H, (0, a.y + .02 * H, a.z + .007 * H), (-90, 0, 0), b.m("spike", .5), .004 * H), "tail3")
    if wings:
        _wings(b, H, y)
    b.finish(b.path, .021 * s, tris or 7500, size, scales=15 / s, soften=12, blend=4)


def _wings(b, H, y):
    S = Vector((.12 * H, y(.86), 1.05 * H))
    E = S + Vector((.42, .16, .30)) * H
    W = E + Vector((.66, -.30, .20)) * H
    F = [W + Vector(v) * H for v in ((1.05, .42, -.12), (.72, .98, -.22), (.18, 1.22, -.28))]
    root = Vector((.10 * H, y(.10), 1.0 * H))
    mirror = lambda v, sg: Vector((v.x * sg, v.y, v.z))
    for q, sg in g.SIDES:
        m = lambda v: mirror(v, sg)
        _bone(b.arm, f"wing1.{q}", m(S), m(E), "chest")
        _bone(b.arm, f"wing2.{q}", m(E), m(W), f"wing1.{q}")
        for i in range(3):
            _bone(b.arm, f"finger{i + 1}.{q}", m(W), m(F[i]), f"wing2.{q}")
        coat, w1, w2 = b.m("coat"), f"wing1.{q}", f"wing2.{q}"
        b.add(k.limb("upper", [(*m(S - Vector((.05 * H, 0, .03 * H))), .085 * H), (*m(S.lerp(E, .4)), .062 * H), (*m(E), .044 * H)], coat, 12, 8), ["chest", w1])
        b.add(k.limb("fore", [(*m(S.lerp(E, .96)), .043 * H), (*m(E.lerp(W, .3)), .048 * H), (*m(E.lerp(W, .8)), .032 * H), (*m(W), .034 * H)], coat, 12, 8), [w1, w2])
        c = W + Vector((.03, -.13, .10)) * H
        b.add(k.limb("thumb", [(*m(W), .026 * H), (*m(W.lerp(c, .6)), .020 * H), (*m(c + Vector((.03 * H, -.02 * H, -.05 * H))), .002 * H)], b.m("claw", .35), 8, 6), w2)
        for i in range(3):
            mid = W.lerp(F[i], .5) + Vector((0, 0, .06 * H))
            b.add(k.limb("finger", [(*m(W), .026 * H), (*m(mid), .017 * H), (*m(F[i] + (F[i] - W) * .03), .004 * H)], b.m("back"), 8, 9), f"finger{i + 1}.{q}")
        top = lambda i, t: W.lerp(F[i], t) + Vector((0, 0, .06 * H * 4 * t * (1 - t) * .95))
        for i in range(2):                                       # skin between the fingers
            fa, fb = f"finger{i + 1}.{q}", f"finger{i + 2}.{q}"
            rows, ws = [], []
            for j in range(9):
                t = j / 8
                r = []
                for n in range(8):
                    u = n / 7
                    tt = t * (1 - .20 * math.sin(math.pi * u) * t)
                    r.append(m(top(i, tt).lerp(top(i + 1, tt), u) - Vector((0, 0, .035 * H * math.sin(math.pi * u) * t))))
                    ws.append((r[-1], {fa: 1 - u, fb: u}))
                rows.append(r)
            _web(b, rows, ws)
        rows, ws = [], []                                        # skin from the last finger to the body
        f3 = f"finger3.{q}"
        for j in range(9):
            t = j / 8                                            # 0 along the arm, 1 at the free edge
            r = []
            for n in range(11):
                u = n / 10                                       # 0 body, 1 wrist and finger
                arm_ = S.lerp(E, u / .45) if u < .45 else E.lerp(W, (u - .45) / .55)
                edge = root.lerp(F[2], u) + Vector((0, -.26 * H * math.sin(math.pi * u), 0))
                side = top(2, t)
                inner = S.lerp(root, t)
                p = arm_.lerp(edge, t)
                if u > .7:
                    p = p.lerp(side, ((u - .7) / .3) ** 2)
                if u < .2:
                    p = p.lerp(inner, (1 - u / .2) ** 2)
                p = p - Vector((0, 0, .05 * H * math.sin(math.pi * u) * math.sin(math.pi * min(1, t * .8))))
                r.append(m(p))
                body = max(0, 1 - u / .35)
                f = max(0, (u - .45) / .55) * min(1, t * 1.6)
                a2 = max(0, min(1, (u - .25) / .4)) * (1 - f)
                ws.append((r[-1], {("spine" if t > .5 else "chest"): body * (.3 + .7 * t), w1: max(0, 1 - body * (.3 + .7 * t) - f - a2 * (1 - body)), w2: a2 * (1 - body), f3: f}))
            rows.append(r)
        _web(b, rows, ws)


def _web(b, rows, ws):
    """Thin two-sided skin with exact weights."""
    bm = bmesh.new()
    V = [[bm.verts.new(p) for p in r] for r in rows]
    for a, c in zip(V, V[1:]):
        for i in range(len(a) - 1):
            q = (a[i], a[i + 1], c[i + 1], c[i])
            pts = {tuple(round(x, 5) for x in v.co) for v in q}
            if len(pts) > 2:
                bm.faces.new(q)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = k._finish(bm, "web", (0, 0, 0), (0, 0, 0), b.m("web", .6), smooth=70)
    ob.modifiers.new("s", "SOLIDIFY").thickness = .006 * b.H
    ob = k.apply_modifiers(ob)
    tree = KDTree(len(ws))
    for i, (p, _) in enumerate(ws):
        tree.insert(p, i)
    tree.balance()
    b.add(ob, lambda p: ws[tree.find(p)[1]][1])


# ---------- on two legs ----------

@kind("skeleton", bone="#d8cbaa", dark="#1a1410", glow="#58d6ff")
def skeleton(b, s, tris, size, grip="R", glow=False):
    """Bony warrior on the normal human rig: every motion and all gear fit."""
    import character
    H = b.H = 1.75 * s
    arm = b.arm = character.skeleton(b.name, H, .150)
    arm["hands"] = 1.3
    m, dark = b.m("bone", .75), b.m("dark", .9)
    at = b.at
    add = b.add

    def shaft(p, q, r, r0=1.7, r1=1.7, bend=Vector((0, 0, 0)), bone=None):
        d = q - p
        return add(k.limb("bone", [(*p, r * r0), (*(p + d * .10), r * r0 * .92), (*(p + d * .22 + bend * .6), r * 1.02), (*(p + d * .5 + bend), r * .9), (*(p + d * .80 + bend * .6), r * 1.02), (*(p + d * .92), r * r1 * .92), (*q, r * r1)], m, 9, 14), bone)
    hip, chest, neck, chin = at("hips"), at("chest"), at("neck"), at("head")
    h = H - chin.z
    # skull: melted, with real holes for eyes and nose
    c = Vector((0, .02 * h, chin.z))
    Q = lambda x_, y_, z_: c + Vector((x_, y_, z_)) * h
    sk = [k.ball("brain", (.70 * h, .86 * h, .72 * h), Q(0, .05, .64), m=m, sides=18), k.limb("face", [(*Q(0, -.24, .62), .235 * h), (*Q(0, -.30, .42), .175 * h), (*Q(0, -.31, .27), .135 * h)], m, 14, 8)]
    for sg in (-1, 1):
        sk += [k.limb("brow", [(*Q(.03 * sg, -.42, .60), .045 * h), (*Q(.17 * sg, -.40, .63), .055 * h), (*Q(.29 * sg, -.27, .58), .045 * h)], m, 8, 6), k.limb("cheek", [(*Q(.10 * sg, -.36, .36), .055 * h), (*Q(.24 * sg, -.29, .39), .052 * h), (*Q(.31 * sg, -.08, .42), .036 * h), (*Q(.31 * sg, .08, .42), .030 * h)], m, 8, 8)]
    skull = k.fuse("skull", sk, .017 * h / .26, 3, 1500)
    skull.data.materials.append(dark)
    for sz, p in (((.165, .22, .155), (.150, -.40, .495)), ((.165, .22, .155), (-.150, -.40, .495)), ((.075, .2, .13), (0, -.47, .365))):
        cut = k.ball("cut", tuple(v * h for v in sz), Q(*p), m=dark, sides=14)
        md = skull.modifiers.new("b", "BOOLEAN")
        md.operation, md.object, md.solver = "DIFFERENCE", cut, "EXACT"
        skull = k.apply_modifiers(skull)
        bpy.data.objects.remove(cut)
    k.shade(skull, 60)
    add(skull, "head")
    for sg in (-1, 1):
        if glow:
            add(k.ball("glow", (.055 * h,) * 3, Q(.150 * sg, -.35, .495), m=k.mat("glow", b.c["glow"], .3, 0, 3), sides=10), "head")
    _bone(arm, "jaw", Q(0, .0, .34), Q(0, -.40, .08), "head")
    jp = [(.27, .04, .40, .034), (.265, .0, .22, .042), (.20, -.20, .10, .045), (.09, -.385, .06, .050), (0, -.41, .06, .052)]
    add(k.limb("jaw", [(*Q(-a, b_, z), r * h) for a, b_, z, r in jp] + [(*Q(a, b_, z), r * h) for a, b_, z, r in jp[-2::-1]], m, 9, 22), "jaw")
    for i in range(10):
        a = math.radians((i - 4.5) * 15)
        for z, dz, bn in ((.200, .075, "head"), (.150, -.070, "jaw")):
            p = Q(.17 * math.sin(a), -.24 - .19 * math.cos(a), z)
            add(k.box("tooth", (.040 * h, .035 * h, .085 * h), p - Vector((0, 0, .0425 * h - dz * h * .3)), (0, 0, math.degrees(a)), b.m("bone", .75), .010 * h), bn)
    # spine
    path = [hip + Vector((0, .010 * H, .0)), at("spine") + Vector((0, .020 * H, 0)), chest + Vector((0, .035 * H, 0)), neck + Vector((0, .022 * H, 0)), chin + Vector((0, .015 * H, .02 * H))]
    pts = k._spline([(*p, 1) for p in path], 19)
    for i, q in enumerate(pts):
        p = Vector(q[:3])
        bn = "hips" if p.z < at("spine").z else "spine" if p.z < chest.z else "chest" if p.z < neck.z - .002 else "neck" if p.z < chin.z - .01 else "head"
        r = .0165 * H * (1 - .35 * i / 19)
        add(k.lathe("disc", [(0, 0), (r, 0), (r * .82, r * .55), (r, r * 1.1), (0, r * 1.1)], p - Vector((0, 0, r * .55)), m=m, sides=10, smooth=50), bn)
        add(k.limb("spur", [(p.x, p.y + r * .5, p.z, r * .42), (p.x, p.y + r * 1.9, p.z - r * .5, r * .18)], m, 6, 3), bn)
        if i < 14:
            add(k.limb("side", [(-r * 1.7, p.y + r * .5, p.z, r * .18), (0, p.y + r * .4, p.z, r * .4), (r * 1.7, p.y + r * .5, p.z, r * .18)], m, 6, 5), bn)
    # ribs
    top, low = neck.z - .012 * H, at("spine").z + (chest.z - at("spine").z) * .35
    sx = at("upper_arm.L").x
    for i in range(9):
        t = i / 8
        z = top + (low - top) * t
        w, d = sx * (.50 + .52 * math.sin(math.pi * (.15 + .62 * t))), H * (.048 + .034 * math.sin(math.pi * (.15 + .6 * t)))
        yc, reach = .008 * H, 166 if i < 6 else 142 if i == 6 else 100 - 22 * (i - 7)
        for sg in (-1, 1):
            R = []
            for j in range(9):
                a = math.radians(6 + (reach - 6) * j / 8)
                R.append((sg * w * math.sin(a), yc + .018 * H + d * math.cos(a) * (1.0 if math.cos(a) > 0 else 1.28), z + .018 * H - .060 * H * (j / 8) ** 1.1 + (.022 * H * max(0, j / 8 - .72) / .28 if i > 2 else 0), .0066 * H * (1 - .25 * abs(j / 4 - 1))))
            add(k.limb("rib", R, m, 7, 14, flat=1.0), "chest")
    fy = yc = .008 * H - .075 * H
    add(k.limb("sternum", [(0, fy - .002 * H, top - .020 * H, .017 * H), (0, fy - .022 * H, top - .075 * H, .013 * H), (0, fy - .030 * H, top - .125 * H, .012 * H), (0, fy - .026 * H, top - .150 * H, .004 * H)], m, 9, 9, flat=.55), "chest")
    # pelvis
    hx = at("thigh.L").x
    for sg in (-1, 1):
        add(k.limb("ilium", [(sg * .016 * H, .040 * H, hip.z + .010 * H, .018 * H), (sg * hx * .95, .028 * H, hip.z + .038 * H, .026 * H), (sg * hx * 1.42, -.012 * H, hip.z + .026 * H, .021 * H), (sg * hx * 1.12, -.034 * H, hip.z - .010 * H, .017 * H), (sg * hx * .85, -.022 * H, hip.z - .040 * H, .019 * H), (sg * hx * .40, -.034 * H, hip.z - .058 * H, .012 * H), (0, -.036 * H, hip.z - .058 * H, .011 * H)], m, 9, 20, flat=.72), "hips")
        add(k.limb("ischium", [(sg * hx * .85, -.010 * H, hip.z - .040 * H, .016 * H), (sg * hx * .72, .018 * H, hip.z - .078 * H, .013 * H), (sg * hx * .35, -.022 * H, hip.z - .076 * H, .009 * H), (sg * .010 * H, -.034 * H, hip.z - .062 * H, .008 * H)], m, 8, 10), "hips")
    add(k.limb("sacrum", [(0, .032 * H, hip.z + .018 * H, .024 * H), (0, .042 * H, hip.z - .020 * H, .017 * H), (0, .034 * H, hip.z - .055 * H, .005 * H)], m, 9, 6, flat=.6), "hips")
    for q, sg in g.SIDES:
        a, e, w = at("upper_arm." + q), at("forearm." + q), at("hand." + q)
        add(k.limb("clavicle", [(sg * .014 * H, fy + .006 * H, top - .012 * H, .010 * H), (sg * sx * .5, fy + .012 * H, top + .004 * H, .0075 * H), (a.x - sg * .004 * H, a.y + .006 * H, a.z + .020 * H, .011 * H)], m, 8, 8), "shoulder." + q if "shoulder." + q in arm.data.bones else "chest")
        add(k.prism("scapula", [(0, .030 * H), (sg * .052 * H, .036 * H), (sg * .030 * H, -.022 * H), (sg * .010 * H, -.078 * H)][::sg], .008 * H, (sg * sx * .42, .066 * H, a.z - .008 * H), (96, 0, sg * -14), m, .003 * H, 2), "chest")
        shaft(a, e, .0115 * H, 1.95, 1.55, bone="upper_arm." + q)
        side = Vector((0, -1, 0))
        shaft(e + side * .006 * H, w + side * .010 * H, .0074 * H, 1.5, 1.55, Vector((0, -.004 * H, 0)), "forearm." + q)
        shaft(e - side * .008 * H, w - side * .008 * H, .0068 * H, 1.9, 1.2, Vector((0, .004 * H, 0)), "forearm." + q)
        _bones_hand(b, arm, q, sg, q in grip, m)
        t, kn, an = at("thigh." + q), at("shin." + q), at("foot." + q)
        add(k.ball("joint", (.042 * H,) * 3, t + Vector((-sg * .008 * H, 0, .012 * H)), m=m, sides=12), "thigh." + q)
        shaft(t + Vector((sg * .016 * H, 0, .004 * H)), kn + Vector((0, 0, .012 * H)), .0138 * H, 1.45, 2.05, Vector((sg * .004 * H, -.007 * H, 0)), "thigh." + q)
        add(k.ball("patella", (.030 * H, .016 * H, .032 * H), kn + Vector((0, -.030 * H, .010 * H)), m=m, sides=10), "shin." + q)
        shaft(kn - Vector((0, 0, .014 * H)), an + Vector((0, 0, .006 * H)), .0125 * H, 2.1, 1.6, bone="shin." + q)
        shaft(kn + Vector((sg * .022 * H, .010 * H, -.022 * H)), an + Vector((sg * .018 * H, .006 * H, -.004 * H)), .0055 * H, 1.8, 1.9, bone="shin." + q)
        toe = at("foot." + q, 1)
        add(k.limb("heel", [(an.x, an.y + .038 * H, .016 * H, .016 * H), (an.x, an.y + .010 * H, .026 * H, .019 * H), (an.x, an.y - .022 * H, .034 * H, .020 * H), (an.x, an.y - .048 * H, .026 * H, .017 * H)], m, 10, 8), "foot." + q)
        for i in range(5):
            o = (i - 2) * .0125 * H * -sg
            ln = (1.0 - .055 * i if i else 1.0) * (abs(toe.y - an.y) - .048 * H + .012 * H)
            p0, p1 = Vector((an.x + o * .7, an.y - .050 * H, .024 * H)), Vector((an.x + o * 1.25, an.y - .050 * H - ln * .62, .013 * H))
            r = (.0085 if i == 0 else .0060) * H
            shaft(p0, p1, r * .8, 1.3, 1.35, bone="foot." + q)
            shaft(p1 - Vector((0, .003 * H, 0)), Vector((an.x + o * 1.35, an.y - .050 * H - ln, .008 * H)), r * .7, 1.25, .9, bone="foot." + q)
    b.eyes = None
    if b.flat:
        g.bind_soft(arm, b.hard, b.name)
        return
    from textures import bake
    for n, col in (("bone", b.c["bone"]), ("dark", b.c["dark"])):
        _boney(n, col)
    keep = [q for q in b.hard if not q[0].name.startswith("glow")]
    body = g.bind_soft(arm, keep, b.name)
    bake(b.name, [body], b.path, size)
    glows = [q for q in b.hard if q not in keep]
    if glows:
        ob = g.bind_soft(arm, glows, b.name + "_Glow")
        ob["layered"] = True


def _boney(name, color):
    import textures
    q = textures._Nodes(name, color)
    a, c = q.noise(26, 8, .7, .5, (1, 1, .35)), q.noise(9, 4, .6)
    col = q.mix(q.remap(a, .35, .7), q.tone(.62, .10), q.tone(1.08))
    col = q.mix(q.math("MULTIPLY", q.remap(c, .5, .75), .5), col, q.tone(.42, .18))
    return q.done(col, q.remap(a, .3, .7, .85, .62), 0.0, a, .003, .95, (.035, .022, .012, 1))


def _bones_hand(b, arm, q, sg, fist, m):
    w, tip = b.at("hand." + q), b.at("hand." + q, 1)
    d = (tip - w).normalized()
    L, fw = (tip - w).length * 1.3, Vector((0, -1, 0))
    out = d.cross(fw) * sg
    P = lambda a, f, o: w + d * L * a + fw * L * f + out * L * o
    bn = "hand." + q
    for a, f in ((.02, -.10), (.02, .08), (.12, -.14), (.12, .0), (.12, .13)):
        b.add(k.ball("carpal", (.17 * L, .17 * L, .15 * L), P(a, f, 0), m=m, sides=8), bn)

    def chain(pts, r):
        for i, (p, e) in enumerate(zip(pts, pts[1:])):
            u = (e - p) * .04
            b.add(k.limb("phalanx", [(*(p + u), r * 1.35), (*p.lerp(e, .25), r * .85), (*p.lerp(e, .7), r * .8), (*(e - u), r * (1.25 if i < len(pts) - 2 else .7))], m, 7, 7), bn)
    for i, f in enumerate((-.19, -.065, .065, .19)):
        ln = 1 - abs(f - .03) * .6
        if fist:
            pts = [P(.18, f * .75, 0), P(.60, f, -.0), P(.88, f, -.12), P(.82, f, -.42), P(.58, f, -.46)]
        else:
            pts = [P(.18, f * .75, 0), P(.55, f, 0), P(.55 + .24 * ln, f * 1.06, -.03), P(.55 + .40 * ln, f * 1.05, -.09), P(.55 + .52 * ln, f * 1.03, -.17)]
        chain(pts, .048 * L)
    chain([P(.08, .14, -.03), P(.30, .30, -.14), P(.50, .31, -.34), P(.62, .20, -.48)] if fist else [P(.08, .14, -.03), P(.32, .31, -.07), P(.48, .36, -.11), P(.62, .36, -.16)], .052 * L)


@kind("orc", skin="#5c6e3c", cloth="#5a4632", metal="#5d5a55", leather="#3f2a1c", pants="#3a3128", cape="#4a2a22", tusk="#e6dcc0", eye="#c94a1e", hair="#17120f")
def orc(b, s, tris, size, grip="R", outfit="knight"):
    """Realistic (needs setup_human.py) or, with flat=True, stylized. Human rig: every motion and all gear fit."""
    H = b.H = 1.98 * s
    if b.flat:
        import character
        c = b.c

        def extra(arm, P):
            z = g.at(arm, "head").z
            h = H - z
            sk, tk = k.mat("skin", c["skin"], .75), k.mat("tusk", c["tusk"], .4)
            for sg in (-1, 1):
                P.append((k.limb("tusk", [(sg * .115 * h, -.50 * h, z + .13 * h, .036 * h), (sg * .15 * h, -.56 * h, z + .22 * h, .030 * h), (sg * .165 * h, -.53 * h, z + .33 * h, .004 * h)], tk, 8, 6), "head"))
                P.append((k.limb("ear", [(sg * .40 * h, .02 * h, z + .46 * h, .10 * h), (sg * .60 * h, .10 * h, z + .56 * h, .085 * h), (sg * .82 * h, .20 * h, z + .66 * h, .01 * h)], sk, 8, 6, flat=.45), "head"))
            P.append((k.limb("jaw", [(-.27 * h, -.20 * h, z + .10 * h, .11 * h), (0, -.42 * h, z + .06 * h, .13 * h), (.27 * h, -.20 * h, z + .10 * h, .11 * h)], sk, 10, 8), "head"))
        arm, _ = character.make(b.name, H, .165, build="strong", skin=c["skin"], eyes=c["eye"], hair=("ponytail", c["hair"]), outfit="armor" if outfit == "knight" else "tunic",
                                colors=dict(top=c["cloth"], top2=c["leather"], pants=c["pants"], boots=c["leather"], metal=c["metal"], gold=c["metal"]), face=dict(brow_angle=22, smile=-.03, mouth=.14, nose=1.5, eye_size=.8, mouth_color="#3f4a26"), extra=extra, grip=grip)
        return arm
    import human
    face = {"l-ear-shape-pointed": 1, "l-ear-scale-incr": .9, "l-ear-wing-incr": .8, "nose-scale-horiz-incr": .9, "nose-flaring-incr": .8, "nose-hump-incr": .5, "nose-scale-vert-decr": .5, "chin-width-incr": 1, "chin-prominent-incr": .9, "chin-bones-incr": .9, "chin-jaw-drop-incr": .5,
            "forehead-scale-vert-decr": .7, "forehead-nubian-incr": .6, "eyebrows-trans-down": .9, "eyebrows-angle-down": .8, "mouth-scale-horiz-incr": .7, "mouth-lowerlip-volume-incr": .6, "head-square": .6}
    face = {n: v for n, v in face.items() if n in human._mpfb()["targets"]}
    arm = human.make(b.name, age=38, height=H, muscle=1.0, weight=.72, race="caucasian", face=face, seed=41, hair=("slick", b.c["hair"]), brows=None, outfit=outfit, eyes="brown",
                     colors={n: b.c[n] for n in ("cloth", "metal", "leather", "pants", "cape")} | {"trim": b.c["leather"]}, path=b.path, size=size, mobile=True)
    _tint(b.path + "_Skin_color", b.c["skin"])
    _tusks(b, arm)
    return arm


def _tint(name, color):
    """Give a human skin another color but keep pores, lips and shadows."""
    import human
    im = next(i for i in bpy.data.images if i.filepath_raw and i.filepath_raw.replace("\\", "/").endswith(name.replace("\\", "/").split("/")[-1] + ".png"))
    n = im.size[0]
    px = np.empty(n * n * 4, np.float32)
    im.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    lum = px[:, :3] @ np.array([.3, .59, .11], np.float32)
    ok = lum > .05
    red = (px[:, 0] - px[:, 1])[:, None]
    mid = np.median(lum[ok])
    warm = np.median(red[ok])
    px[:, :3] = np.clip(human._rgb(color) * (lum / mid)[:, None] ** 1.25 + (red - warm) * np.array([.55, -.15, -.05], np.float32), 0, 1)
    im.pixels.foreach_set(px.ravel())
    im.update()
    im.save()


def _tusks(b, arm):
    """Tusks that grow from the corners of the lower lip and follow the jaw."""
    head = next(o for o in arm.children if o.type == "MESH" and o.data.shape_keys)
    ks = head.data.shape_keys
    base = ks.reference_key.data
    key = ks.key_blocks.get("jawOpen")
    mv = [(base[i].co - key.data[i].co).length for i in range(len(base))]
    ez = arm.data.bones["head"].tail_local.z
    lips = [i for i in range(len(base)) if mv[i] > .35 * max(mv) and abs(base[i].co.x) < .035]
    y0 = min(base[i].co.y for i in lips)
    front = [base[i].co for i in lips if base[i].co.y < y0 + .012]
    z = max(p.z for p in front)
    P = []
    for sg in (-1, 1):
        near = [p for p in front if abs(p.x - sg * .020) < .006] or front
        p = max(near, key=lambda q: q.z)
        P.append(k.limb("tusk", [(sg * .019, p.y + .012, z - .012, .0050), (sg * .021, p.y - .001, z - .004, .0050), (sg * .0235, p.y - .003, z + .006, .0036), (sg * .025, p.y - .000, z + .015, .0006)], k.mat("tusk", b.c["tusk"], .35), 9, 8))
    ob = k.join(b.name + "_Tusks", P)
    ob.vertex_groups.new(name="head").add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")
    ob["layered"] = True
    return g._parent(arm, ob)


# ---------- riding ----------

def ride(rider, horse, *names):
    """Clips for a person on that horse, one for each clip of the horse: Ride_Idle, Ride_Walk, ...

    The rider's origin is the seat. In the game make the rider a child of the horse's "saddle" bone, at position 0, and play
    the clips together: same length, same rhythm. Legs hold the stirrups, hands hold the reins. For the picture the rider sits on the horse.
    """
    import combat
    B, HB = rider.data.bones, horse.data.bones
    seat = Vector(horse["seat"])
    to = lambda p: Vector(p) - seat
    hipz, H = B["hips"].head_local.z, B["head"].tail_local.z
    ank = {s: B[f"foot.{s}"].head_local.copy() for s in "LR"}
    sole = ank["L"].z
    thick = .052 * H
    out = []
    sc = bpy.context.scene
    todo = [bpy.data.actions[n] for n in names] if names else [a for a in bpy.data.actions if a.name in ("Idle", "Walk", "Trot", "Run")]
    for src in todo:
        horse.animation_data.action = src
        horse.animation_data.action_slot = src.slots[0]
        a, z = (int(round(v)) for v in src.frame_range)
        bob = []
        for f in range(a, z + 1):
            sc.frame_set(f)
            S = horse.pose.bones["saddle"].matrix @ HB["saddle"].matrix_local.inverted()
            nk = horse.pose.bones["head"].matrix @ HB["head"].matrix_local.inverted()
            bob.append((S @ seat - seat, S.to_euler("XYZ"), nk.to_euler("XYZ").x - S.to_euler("XYZ").x))
        mean = sum((q[0].z for q in bob)) / len(bob)
        n = len(bob) - 1
        name = "Ride_" + src.name
        act = g._start(rider, name)
        lean = {"Idle": 2, "Walk": 3, "Trot": 9, "Run": 24}.get(src.name, 4)
        lift = {"Trot": .020, "Run": .035}.get(src.name, 0) * H
        for i in range(n + 1):
            late = bob[(i - max(1, n // 10)) % n if n else 0]
            now = bob[i % n if n else 0]
            up = -(late[0].z - mean) * .45 + lift
            pitch = -math.degrees(now[1].x)                             # keep the upper body level while the horse rocks
            pose = {"hips@loc": (0, -.25 * lift, -hipz + thick + up), "hips": (pitch * .5 + lean * .35, 0, 0), "spine": (pitch * .3 + lean * .35, 0, 0), "chest": (pitch * .2 + lean * .30, 0, 0), "neck": (-lean * .4, 0, 0), "head": (-lean * .45, 0, 0)}
            for s, sg in g.SIDES:
                t = to(horse["stirrup"])
                ft = Vector((t.x * sg, t.y - .005 * H, t.z + sole))
                pose[f"ik_foot.{s}@loc"] = ft - ank[s]
                pose[f"ik_foot.{s}"] = (-9, 0, 14 * sg)
                kn = Vector((sg * .30 * H, -.75 * H, -.05 * H))
                pose[f"ik_knee.{s}@loc"] = kn - B[f"ik_knee.{s}"].head_local
            g._key(rider, i + 1, pose)
        act["library"], act["floor"] = True, HB["hips"].head_local.z * .985 - seat.z      # the cape lies on the back of the horse
        g._finish(rider, act, n + 1, src.use_cyclic)
        for i in range(n + 1):
            sc.frame_set(i + 1)
            now = bob[i % n if n else 0]
            for s, sg in g.SIDES:
                r = to(horse["rein"])
                p = Vector((r.x * sg, r.y - .02 * H - .35 * now[2] * .2, r.z))
                miss = combat.grip_at(rider, s, p, (0.05 * sg, -.25, 1), (-.35 * sg, -1, -.1), Vector((sg * .8, .5, -1)), i + 1)
        if miss > .03:
            print(f"WARN {name}: hands miss the reins by {miss * 100:.0f} cm")
        out.append(act)
    # picture: the rider sits on the saddle
    rider.parent, rider.parent_type, rider.parent_bone = horse, "BONE", "saddle"
    bpy.context.view_layer.update()
    b = HB["saddle"]
    rider.matrix_parent_inverse = (b.matrix_local @ Matrix.Translation((0, b.length, 0))).inverted()
    rider.location = seat
    return out
