"""Animals and creatures, rigged, furred and animated: horse, wolf, bear, eagle, dragon, skeleton, orc.

    import beasts
    arm = beasts.make("wolf", path="wolf")                                  # textured, with fur
    arm = beasts.make("horse", colors={"coat": "#2a1d17"}, tack=True)       # saddle and bridle
    arm = beasts.make("dragon", flat=True)                                  # plain colors, for stylized mobile games
    beasts.acts(arm, "Idle", "Walk", "Run", "Attack", "Death")              # clips; beasts.CLIPS lists them
    beasts.ride(rider, horse)                                               # clips for a person on that horse

Scale with size=1.2. Every animal is one body mesh, plus one mesh of fur or mane if it has any.
"""
import math
import os

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

import kit as k
import rig as g
import textures as x

KINDS = {}
CLIPS = {"horse": ("Idle", "Walk", "Trot", "Run", "Eat", "Rear", "Hit", "Death"), "wolf": ("Idle", "Walk", "Trot", "Run", "Attack", "Howl", "Hit", "Death"),
         "bear": ("Idle", "Walk", "Run", "Attack", "Stand", "Eat", "Hit", "Death"), "eagle": ("Idle", "Fly", "Glide", "Attack"),
         "dragon": ("Idle", "Walk", "Run", "Fly", "Attack", "Roar", "Hit", "Death")}


def kind(name, **colors):
    def add(fn):
        KINDS[name] = (colors, fn)
        return fn
    return add


class Beast:
    def __init__(self, name, colors, flat):
        self.name, self.c, self.flat, self.soft, self.hard, self.eyes = name, colors, flat, [], [], None

    def m(self, n, rough=.8, metal=0.0):
        return k.mat(n, self.c.get(n, n if n[0] == "#" else "#888888"), rough, metal)

    def at(self, bone, t=0.0):
        return g.at(self.arm, bone, t)

    def head(self, bone="head"):
        """Frame of the head: H(along, side, up) in head lengths. along 0 = back of the skull, 1 = nose."""
        a, b = self.at(bone), self.at(bone, 1)
        d = b - a
        u = d.cross(Vector((-1, 0, 0))).normalized() * d.length
        if u.z < 0:
            u = -u
        L = d.length
        return (lambda i, s=0.0, h=0.0: a + d * i + Vector((s * L, 0, 0)) + u * h), L

    def add(self, ob, bones):
        """Hard part on one or several bones."""
        self.hard.append((ob, bones))
        return ob

    def leg(self, q, rows, m, sock=None):
        """rows: (t along the leg, 0 hip - 1 knee - 2 ankle, y shift, radius) in shoulder heights."""
        A = [self.at("thigh." + q), self.at("shin." + q), self.at("foot." + q)]
        H = self.H
        P = []
        for t, y, r in rows:
            p = A[int(min(t, 1.999))].lerp(A[int(min(t, 1.999)) + 1], t - int(min(t, 1.999)))
            P.append((p.x * (1 - max(0, .3 - t) * .8), p.y + y * H, p.z, r * H))
        cut = next((i for i, r in enumerate(rows) if sock and r[0] >= sock), len(P))
        self.soft.append(k.limb("leg", P[:cut + 1], m, 12, 12))
        if cut < len(P):
            self.soft.append(k.limb("sock", [(*p[:3], p[3] * 1.01) for p in P[cut:]], self.m("sock"), 12, 6))

    def finish(self, path, voxel, tris, size, smooth=5, scales=0.0, fine=90.0, soften=14, blend=5, sharp=5):
        """Melt the soft parts, bind, paint. Returns the body object."""
        skin = k.fuse("skin", self.soft, voxel, smooth, tris)
        self.skin_faces = len(skin.data.polygons)
        bones = [b.name for b in self.arm.data.bones if b.use_deform and not b.name.startswith(("wing", "finger", "jaw", "saddle"))]
        if self.eyes:
            _set_eyes(self, skin)
        if self.flat:
            return g.bind_soft(self.arm, [(skin, bones)] + self.hard, self.name, sharp=sharp, soften=soften)
        tone(skin, blend)
        for ob, _ in self.hard:
            tone(ob, 0)
        skin.data.materials.clear()
        skin.data.materials.append(x.skin("hide", fine, scales))
        skin.data.polygons.foreach_set("material_index", [0] * len(skin.data.polygons))
        for ob, _ in self.hard:
            for i, m in enumerate(ob.data.materials):
                if m and m.name in ("coat", "back", "belly", "sock"):
                    ob.data.materials[i] = bpy.data.materials["hide"]
        body = g.bind_soft(self.arm, [(skin, bones)] + self.hard, self.name, sharp=sharp, soften=soften)
        body = x.bake(self.name, [body], path, size)
        body.data.color_attributes.active_color = body.data.color_attributes["tone"]
        return body


def tone(ob, rounds):
    """Face colors become soft vertex colors, like the shading of a real coat."""
    me = ob.data
    n = len(me.vertices)
    col, cnt = np.zeros((n, 4)), np.zeros(n)
    for f in me.polygons:
        m = me.materials[f.material_index] if me.materials else None
        c = np.array(m.diffuse_color if m else (1, 1, 1, 1))
        for i in f.vertices:
            col[i] += c
            cnt[i] += 1
    col /= np.maximum(cnt, 1)[:, None]
    e = np.array([q.vertices[:] for q in me.edges])
    deg = np.bincount(e.ravel(), minlength=n)[:, None]
    for _ in range(rounds):
        s = np.zeros_like(col)
        np.add.at(s, e[:, 0], col[e[:, 1]])
        np.add.at(s, e[:, 1], col[e[:, 0]])
        col = col * .4 + s / np.maximum(deg, 1) * .6
    a = me.color_attributes.new("tone", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", col.astype(np.float32).ravel())


def make(what, name=None, path=None, colors=None, size=1.0, flat=False, tris=None, texture=2048, **options):
    """Build one animal and return its armature. options: tack (horse), see KINDS."""
    pal, fn = KINDS[what]
    b = Beast(name or what.title(), {**pal, **(colors or {})}, flat)
    b.path = os.path.abspath(path or b.name.lower())
    out = fn(b, size, tris, texture, **options)
    arm = out if out is not None else b.arm
    arm["beast"], arm["size"] = what, size
    arm.name = arm.data.name = b.name + "_Rig"
    if flat:                                                         # one material, one tiny texture
        k.atlas([o for o in arm.children_recursive if o.type == "MESH"], b.path + "_palette.png", gloss=True)
    return arm


def _eyes(b, H, L, at, r, color, spread=26, bone="head", brow=None):
    """Eyes looking sideways by spread degrees. They are set into the surface once the head is melted."""
    b.eyes = (H, L, at, r, color, spread, bone, brow)


def _set_eyes(b, skin):
    from mathutils.bvhtree import BVHTree
    H, L, at, r, color, spread, bone, brow = b.eyes
    T = BVHTree.FromPolygons([v.co for v in skin.data.vertices], [tuple(f.vertices) for f in skin.data.polygons])
    for s in (-1, 1):
        a = math.radians(spread)
        o = (H(math.sin(-a) * -1, math.cos(a) * s, .10) - H(0)).normalized()
        c = H(at[0], 0, at[2])
        hit = T.ray_cast(c + o * L * 1.5 + Vector((s * at[1] * L * .3, 0, 0)), -o)[0] or H(*at)
        p = hit - o * r * L * .42
        b.add(k.ball("eye", (r * 2 * L,) * 3, p, m=b.m(color, .12), sides=14), bone)
        b.add(k.ball("pupil", (r * 1.10 * L,) * 3, p + o * r * L * .60, m=b.m("#0b0908", .05), sides=10), bone)
        up = (H(0, 0, 1) - H(0)).normalized()
        fw = (H(1) - H(0)).normalized()
        side = up.cross(o).normalized()
        for z, w, m in ((.95, .36, brow or "back"), (-.92, .26, brow or "back")):       # lids
            pts = [p + side * r * L * 1.25 * q + up * r * L * z * (1 - .55 * q * q) + o * r * L * (.62 - .5 * q * q) for q in (-1, -.5, 0, .5, 1)]
            b.add(k.limb("lid", [(*q, r * L * w * (1 - .5 * abs(i - 2) / 2)) for i, q in enumerate(pts)], b.m(m if m in b.c else "coat"), 7, 8), bone)


def _teeth(b, H, L, n, a0, a1, half, up, size, bone, down, fang=1.8):
    for s in (-1, 1):
        for i in range(n):
            t = i / max(1, n - 1)
            z = size * (fang if i == n - 1 else 1 - .35 * abs(2 * t - 1))
            p = H(a0 + (a1 - a0) * t, half * (1 - .45 * t ** 2) * s, up)
            q = H(a0 + (a1 - a0) * t - .01, half * (1 - .45 * t ** 2) * s * .96, up + (-z if down else z))
            b.add(k.limb("tooth", [(*p, .30 * size * L), (*p.lerp(q, .5), .22 * size * L), (*q, .03 * size * L)], b.m("tooth", .35), 6, 3), bone)


def _claws(b, q, n, wide, ln, r, z):
    a = b.at("foot." + q)
    toe = b.at("foot." + q, 1)
    for i in range(n):
        s = (i / (n - 1) - .5) * 2
        p = Vector((a.x + s * wide, toe.y + abs(s) * wide * .45, z))
        b.add(k.limb("claw", [(*p, r), (p.x + s * ln * .15, p.y - ln * .6, p.z + ln * .02, r * .75), (p.x + s * ln * .2, p.y - ln, p.z - z * .85, r * .1)], b.m("claw", .4), 7, 5), "foot." + q)


# ---------- four legs ----------

@kind("horse", coat="#6b3f24", belly="#7d5131", sock="#241813", muzzle="#3a2a24", mane="#1b1310", hoof="#2b241f", eye="#1c1009", saddle="#5a3320", cloth="#7a2430", metal="#a9a49a")
def horse(b, s, tris, size, tack=False, mane=True):
    H = b.H = 1.5 * s
    ex = [("saddle", (0, -.10 * H, 1.15 * H), (0, -.10 * H, 1.30 * H), "spine")] if tack else []
    b.arm = g.quadruped(b.name, H, .76 * H, .20 * H, .54 * H, .40 * H, .50 * H, .10 * H, rise=(.66, .75), dip=1.05, joint=.40, hock=.075, droop=2.5, extra=ex)
    hp, sh = b.at("hips"), b.at("chest", 1)
    y = lambda t: hp.y + (sh.y - hp.y) * t
    coat, belly = b.m("coat"), b.m("belly")
    b.soft += [k.limb("trunk", [(0, y(-.20), .90 * H, .075 * H), (0, y(-.05), .915 * H, .150 * H), (0, y(.18), .90 * H, .155 * H), (0, y(.5), .865 * H, .158 * H), (0, y(.82), .85 * H, .165 * H), (0, y(1.03), .84 * H, .145 * H), (0, y(1.14), .83 * H, .09 * H)], coat, 18, 18, flat=1.18),
               k.limb("back", [(0, y(-.1), .985 * H, .07 * H), (0, y(.4), .965 * H, .07 * H), (0, y(.8), 1.0 * H, .055 * H), (0, y(1.0), 1.0 * H, .06 * H)], coat, 12, 10),
               k.limb("belly", [(0, y(.15), .775 * H, .07 * H), (0, y(.5), .735 * H, .09 * H), (0, y(.85), .73 * H, .09 * H)], belly, 12, 8)]
    n1 = b.at("head")
    b.soft.append(k.limb("neck", [(0, y(.90), .90 * H, .135 * H), (0, y(1.13), 1.02 * H, .115 * H), (0, (sh.y + n1.y) / 2, (sh.z + n1.z) / 2 + .01 * H, .088 * H), (0, n1.y + .02 * H, n1.z - .02 * H, .068 * H)], coat, 16, 12, flat=1.35))
    h, L = b.head()
    P = lambda *q: [(*h(a, 0, u), r * L) for a, u, r in q]
    b.soft += [k.limb("skull", P((-.02, -.02, .13), (.15, .0, .165), (.38, .0, .145), (.62, -.02, .105), (.82, -.03, .095)), coat, 14, 12),
               k.limb("muzzle", P((.78, -.035, .098), (.92, -.04, .100), (1.0, -.05, .078)), b.m("muzzle"), 14, 6),
               k.limb("jaw", P((.10, -.17, .115), (.28, -.18, .11), (.5, -.14, .075), (.78, -.11, .055)), coat, 12, 8),
               k.limb("lip", P((.80, -.11, .055), (.94, -.12, .050)), b.m("muzzle"), 10, 4)]
    for sg in (-1, 1):
        b.soft += [k.ball("cheek", (.12 * L, .34 * L, .30 * L), h(.17, .085 * sg, -.10), (0, 0, 0), coat, 12), k.ball("brow", (.08 * L, .14 * L, .09 * L), h(.27, .105 * sg, .085), m=coat, sides=10)]
        b.soft.append(k.ball("haunch", (.17 * H, .32 * H, .36 * H), (sg * .075 * H, y(.03), .87 * H), (18, 0, 0), coat, 12))
        b.soft.append(k.ball("shoulder", (.14 * H, .24 * H, .36 * H), (sg * .085 * H, y(.93), .84 * H), (-16, 0, 0), coat, 12))
        e = [h(.02, .085 * sg, .10), h(-.03, .115 * sg, .24), h(-.02, .10 * sg, .38)]
        b.add(k.limb("ear", [(*e[0], .062 * L), (*e[1], .058 * L), (*e[2], .008 * L)], coat, 10, 7, flat=.55), "head")
        b.add(k.limb("inner", [(*(e[0] + (h(.04, 0, .02) - h(0))), .036 * L), (*(e[1] + (h(.045, 0, 0) - h(0))), .034 * L), (*(e[2] + (h(.02, 0, -.03) - h(0))), .005 * L)], b.m("muzzle"), 8, 5, flat=.4), "head")
        b.add(k.ball("nostril", (.028 * L, .075 * L, .055 * L), h(.96, .080 * sg, -.01), (40, 0, 20 * sg), b.m("#0d0908"), 10), "head")
        for q in ("F", "H"):
            q += "L" if sg > 0 else "R"
            rows = [(.12, 0, .085), (.45, .0, .062), (.8, .0, .040), (1.0, -.004, .040), (1.2, .0, .029), (1.75, .0, .026), (1.95, .0, .034), (2.0, -.012, .030)] if q[0] == "F" else \
                   [(.05, -.01, .125), (.35, -.045, .105), (.7, -.035, .062), (1.0, .012, .042), (1.2, .004, .031), (1.75, .0, .027), (1.95, .0, .035), (2.0, -.012, .031)]
            b.leg(q, rows, coat, 1.1)
            f = b.at("foot." + q)
            b.soft.append(k.limb("pastern", [(f.x, f.y, f.z, .030 * H), (f.x, f.y - .025 * H, f.z - .034 * H, .031 * H)], b.m("sock"), 10, 4))
            b.add(k.loft("hoof", [(f.x, f.y - .040 * H, 0, .043 * H, .050 * H), (f.x, f.y - .030 * H, .042 * H, .034 * H, .038 * H)], b.m("hoof", .45), 16, 2.1, smooth=50), "foot." + q)
    _eyes(b, h, L, (.29, .118, .035), .048, "eye", 12)
    if tack:
        _tack(b, h, L, H, y)
    if b.flat and mane:                                              # solid mane and tail instead of strands
        from mathutils.bvhtree import BVHTree
        m, trees = b.m("mane"), [BVHTree.FromPolygons([v.co for v in o.data.vertices], [tuple(f.vertices) for f in o.data.polygons]) for o in b.soft if o.name.split(".")[0] in ("neck", "back", "skull")]
        lo_, d = Vector((0, y(.98), 1.10 * H)), Vector((0, .72, .69))
        for i in range(10):
            q = lo_.lerp(h(.02, 0, .13), i / 9)
            hits = [c for c in (T.ray_cast(q + d * .4 * H, -d)[0] for T in trees) if c]
            q = max(hits, key=lambda c: c.dot(d)) if hits else q
            r = .034 * H * (.75 + .25 * math.sin(math.pi * i / 9))
            b.add(k.limb("lock", [(-.008 * H, q.y - .03 * H, q.z + .004 * H, r * .7), (.012 * H, q.y, q.z + .004 * H, r), (.062 * H, q.y + .012 * H, q.z - .055 * H, r * .9), (.080 * H, q.y + .020 * H, q.z - .125 * H, r * .15)], m, 8, 8), ["neck"] if i > 1 else ["chest", "neck"])
        b.add(k.limb("forelock", [(*h(-.06, 0, .15), .06 * L), (*h(.10, 0, .20), .07 * L), (*h(.34, 0, .165), .015 * L)], m, 8, 6), "head")
        T = [b.at("tail1"), b.at("tail2"), b.at("tail3"), b.at("tail3", 1) + Vector((0, .01, -.05 * H))]
        b.add(k.limb("tail", [(*T[0], .022 * H), (*T[0].lerp(T[1], .6), .034 * H), (*T[1].lerp(T[2], .4), .052 * H), (*T[2], .055 * H), (*T[2].lerp(T[3], .6), .040 * H), (*T[3], .006 * H)], m, 10, 14), ["tail1", "tail2", "tail3"])
    body = b.finish(b.path, .013 * s, tris or 7000, size, fine=130)
    if b.flat or not mane:
        return
    import fur
    F, c = fur.Coat(body, b.arm, 3, b.skin_faces), b.c["mane"]
    n0, nh = Vector((0, y(1.02), 1.055 * H)), h(.02, 0, .13)
    for i in range(110):                                             # mane falls to the left side
        t = (i + F.rng.random()) / 110
        p = n0.lerp(nh, t)
        crest = Vector((0, .72, .69)) if t < .8 else Vector((0, .5, .85))
        hit = F.tree.ray_cast(p + crest * .25 * H + Vector((F.rng.uniform(-.008, .008) * H, 0, 0)), -crest)[0] or p
        sd = 1 if F.rng.random() < .88 else -1
        q, ln = hit + Vector((sd * .002, 0, -.004 * H)), F.rng.uniform(.13, .20) * H
        pts, go = [q], Vector((sd * 1.0, .18, .18))
        for j in range(5):
            q = q + go.normalized() * ln / 5
            c0, n0_, _, d = F.tree.find_nearest(q)
            if (q - c0).dot(n0_) < .008 * H or d > .02 * H:
                q = c0 + n0_ * F.rng.uniform(.006, .014) * H
            pts.append(q)
            go = go * .35 + Vector((0, .15 + F.rng.normal(0, .12), -1.1))
        F.strip(pts, Vector((sd, 0, .5)).normalized(), .030 * H, c)
    for i in range(16):                                              # forelock
        sx = F.rng.uniform(-.05, .05)
        q = [h(-.02, sx, .15), h(.10, sx * 1.3, .20), h(.26, sx * 1.5, .185), h(.40, sx * 1.4, .16)]
        F.strip(q, (h(0, 0, 1) - h(0)).normalized(), .030 * H, c)
    a, d = b.at("tail1"), (b.at("tail1", 1) - b.at("tail1")).normalized()
    T = [b.at("tail1"), b.at("tail2"), b.at("tail3"), b.at("tail3", 1) + Vector((0, .01, -.06 * H))]
    b_ = lambda t: {"tail1": max(0, 1 - t), "tail2": max(0, 1 - abs(t - 1)), "tail3": max(0, min(1, t - 1))}
    for i in range(90):
        t0, an = F.rng.uniform(0, .9), F.rng.uniform(0, 2 * math.pi)
        o = Vector((math.cos(an), math.sin(an) * .7, 0))
        root = T[0].lerp(T[1], t0)
        end = F.rng.uniform(.75, 1.1)
        pts = [root] + [T[0].lerp(T[1], t0 + .25) + o * .018 * H, T[1].lerp(T[2], .3) + o * .035 * H, T[2] + o * .042 * H, T[2].lerp(T[3], end) + o * .030 * H]
        F.strip(pts, o, .045 * H, c, {"tail1": .35, "tail2": .65} if t0 < .5 else {"tail2": .8, "tail3": .2})
    fo = F.finish(b.name + "_Fur", b.path)
    _tail_weights(fo, b.arm)


def _tail_weights(ob, arm):
    """Long tail locks bend along the tail bones instead of staying stiff."""
    B = arm.data.bones
    ids = {i: ob.vertex_groups[i].name for i in range(len(ob.vertex_groups))}
    z = [B["tail1"].head_local, B["tail2"].head_local, B["tail3"].head_local, B["tail3"].tail_local]
    for v in ob.data.vertices:
        if v.groups and all(ids[q.group].startswith("tail") for q in v.groups):
            ln, t = 0, 0
            best = min(range(3), key=lambda i: g._seg(v.co, z[i], z[i + 1]))
            d = z[best + 1] - z[best]
            t = best + max(0, min(1, (v.co - z[best]).dot(d) / d.length_squared))
            w = {"tail1": max(0, min(1, 1.5 - t)), "tail2": max(0, min(1, min(t - .5, 2.5 - t))), "tail3": max(0, min(1, t - 1.5))}
            for n, q in w.items():
                (ob.vertex_groups.get(n) or ob.vertex_groups.new(name=n)).add([v.index], q, "REPLACE")


def _tack(b, h, L, H, y):
    """Saddle, blanket, girth, bridle and reins."""
    sad, met, cl = b.m("saddle", .55), b.m("metal", .35, .9), b.m("cloth")
    ys = b.at("saddle").y
    def arch(y0, y1, out, low, m, n=11, thick=.012, name="arch"):
        import bmesh
        bm, rows = bmesh.new(), []
        for yy in (y0, (y0 * 2 + y1) / 3, (y0 + y1 * 2) / 3, y1):
            r = []
            for i in range(n):
                a = (i / (n - 1) - .5) * 2 * low
                r.append(bm.verts.new((math.sin(a) * (.172 * H + out), yy, .868 * H + math.cos(a) * (.196 * H + out))))
            rows.append(r)
        for p, q in zip(rows, rows[1:]):
            for i in range(n - 1):
                bm.faces.new((p[i], p[i + 1], q[i + 1], q[i]))
        ob = k._finish(bm, name, (0, 0, 0), (0, 0, 0), m, smooth=60)
        ob.modifiers.new("s", "SOLIDIFY").thickness = thick
        return k.apply_modifiers(ob)
    bones = ["spine", "chest"]
    b.add(arch(ys - .15 * H, ys + .20 * H, .010 * H, 1.75, cl, 15, .010 * H, "blanket"), "spine")
    b.add(arch(ys - .11 * H, ys + .15 * H, .022 * H, 1.35, sad, 13, .012 * H, "flap"), "saddle")
    top = 1.095 * H
    b.add(k.limb("seat", [(0, ys - .125 * H, top + .058 * H, .030 * H), (0, ys - .06 * H, top + .012 * H, .062 * H), (0, ys + .05 * H, top + .010 * H, .085 * H), (0, ys + .14 * H, top + .040 * H, .085 * H), (0, ys + .175 * H, top + .075 * H, .055 * H)], sad, 14, 12, flat=.38), "saddle")
    b.add(k.limb("horn", [(0, ys - .125 * H, top + .05 * H, .018 * H), (0, ys - .145 * H, top + .10 * H, .014 * H), (0, ys - .150 * H, top + .115 * H, .022 * H)], sad, 10, 5), "saddle")
    belt = [(math.sin(a) * .178 * H, ys - .02 * H, .868 * H + math.cos(a) * (.200 if math.cos(a) > 0 else .222) * H) for a in (2 * math.pi * i / 26 for i in range(27))]
    b.add(k.tube("girth", belt, .010 * H, sad, 6), "spine")
    for sg in (-1, 1):
        t0, t1 = Vector((sg * .185 * H, ys - .01 * H, .93 * H)), Vector((sg * .200 * H, ys - .03 * H, .685 * H))
        b.add(k.tube("strap", [t0, t0.lerp(t1, .5) + Vector((sg * .008 * H, 0, 0)), t1], .007 * H, sad, 6), "saddle")
        st = [t1 + Vector((0, math.sin(a) * .042 * H, -.045 * H + math.cos(a) * .045 * H)) for a in (2 * math.pi * i / 12 for i in range(13))]
        b.add(k.tube("stirrup", st, .0055 * H, met, 6), "saddle")
        b.add(k.box("tread", (.045 * H, .075 * H, .010 * H), t1 + Vector((0, 0, -.092 * H)), m=met, bevel=.002 * H), "saddle")
    ring = lambda a, w, up, dn, r, m: b.add(k.tube("band", [h(a, w * math.sin(q), (up if math.cos(q) > 0 else dn) * math.cos(q)) for q in (2 * math.pi * i / 18 for i in range(19))], r * H, m, 6), "head")
    ring(.70, .108, .098, .165, .0055, sad)
    ring(.16, .178, .175, .285, .0055, sad)
    for sg in (-1, 1):
        b.add(k.tube("cheekstrap", [h(.16, .165 * sg, .05), h(.42, .150 * sg, -.04), h(.72, .112 * sg, -.07)], .005 * H, sad, 6), "head")
        bit = h(.74, .118 * sg, -.085)
        b.add(k.tube("bit", [bit + (h(math.cos(q) * .035, 0, math.sin(q) * .035) - h(0)) for q in (2 * math.pi * i / 12 for i in range(13))], .0045 * H, met, 6), "head")
        hand = Vector((sg * .045 * H, ys - .165 * H, top + .125 * H))
        mid = b.at("neck", .5)
        pts = [bit, bit.lerp(hand, .35) + Vector((sg * .055 * H, 0, -.07 * H)), Vector((sg * .115 * H, mid.y + .05 * H, mid.z + .0 * H)), hand]
        b.add(k.limb("rein", [(*p, .0055 * H) for p in pts], sad, 6, 18, cap=.1), ["head", "neck", "chest", "saddle"])
    b.arm["rein"] = tuple(Vector((.045 * H, ys - .165 * H, top + .125 * H)))
    b.arm["stirrup"] = tuple(Vector((.200 * H, ys - .03 * H, .685 * H - .087 * H)))
    b.arm["seat"] = tuple(Vector((0, ys + .045 * H, top + .040 * H)))


@kind("wolf", coat="#6f6a64", back="#35322f", belly="#c9bfae", sock="#a39a8b", mouth="#5e2422", nose="#141110", eye="#c98a1e", tooth="#e9e2cf", claw="#1d1916", inner="#5b4a42")
def wolf(b, s, tris, size, fur=True):
    H = b.H = .82 * s
    b.arm = g.quadruped(b.name, H, .88 * H, .22 * H, .36 * H, .315 * H, .56 * H, .11 * H, rise=(.80, .60), dip=.24, joint=.44, hock=.10)
    h, L = b.head()
    _bone(b.arm, "jaw", h(.22, 0, -.10), h(.88, 0, -.17), "head")
    h, L = b.head()
    hp, sh = b.at("hips"), b.at("chest", 1)
    y = lambda t: hp.y + (sh.y - hp.y) * t
    coat, back, light = b.m("coat"), b.m("back"), b.m("belly")
    b.soft += [k.limb("trunk", [(0, y(-.12), .90 * H, .09 * H), (0, y(.05), .885 * H, .135 * H), (0, y(.35), .85 * H, .128 * H), (0, y(.7), .80 * H, .165 * H), (0, y(.95), .81 * H, .160 * H), (0, y(1.12), .86 * H, .10 * H)], coat, 16, 16, flat=1.22),
               k.limb("back", [(0, y(-.12), .965 * H, .06 * H), (0, y(.3), .955 * H, .075 * H), (0, y(.75), .955 * H, .085 * H), (0, y(1.05), 1.0 * H, .085 * H), (0, y(1.25), 1.12 * H, .06 * H)], back, 12, 12),
               k.limb("belly", [(0, y(.2), .765 * H, .06 * H), (0, y(.6), .675 * H, .08 * H), (0, y(.95), .69 * H, .09 * H), (0, y(1.17), .82 * H, .085 * H), (0, y(1.3), .96 * H, .07 * H)], light, 12, 12)]
    n1 = b.at("head")
    b.soft.append(k.limb("neck", [(0, y(.9), .89 * H, .135 * H), (0, y(1.12), 1.0 * H, .125 * H), (0, n1.y + .05 * H, n1.z - .02 * H, .105 * H), (0, n1.y - .03 * H, n1.z, .09 * H)], coat, 14, 10, flat=1.15))
    P = lambda *q: [(*h(a, 0, u), r * L) for a, u, r in q]
    b.soft += [k.limb("skull", P((-.02, .02, .235), (.16, .045, .262), (.34, .02, .225), (.48, -.01, .15)), coat, 14, 10), k.limb("snout", P((.40, -.02, .175), (.66, -.045, .142), (.88, -.055, .118), (.975, -.06, .090)), coat, 14, 8),
               k.limb("bridge", P((.40, .085, .085), (.65, .03, .06), (.9, .0, .045)), back, 10, 6)]
    for sg in (-1, 1):
        b.soft += [k.limb("cheek", [(*h(.36, .10 * sg, -.07), .13 * L), (*h(.16, .20 * sg, -.09), .13 * L), (*h(-.03, .27 * sg, -.13), .055 * L)], light, 10, 6),
                   k.limb("lipside", [(*h(.45, .085 * sg, -.09), .075 * L), (*h(.72, .06 * sg, -.10), .06 * L), (*h(.92, .03 * sg, -.09), .045 * L)], light, 8, 5),
                   k.ball("haunch", (.14 * H, .30 * H, .34 * H), (sg * .085 * H, y(.02), .80 * H), (20, 0, 0), coat, 12), k.ball("shoulder", (.12 * H, .24 * H, .36 * H), (sg * .10 * H, y(.92), .78 * H), (-15, 0, 0), coat, 12)]
        e = [h(.02, .15 * sg, .20), h(-.02, .185 * sg, .36), h(.0, .205 * sg, .53)]
        b.add(k.limb("ear", [(*e[0], .115 * L), (*e[1], .088 * L), (*e[2], .012 * L)], back, 10, 7, flat=.42), "head")
        o = h(.05, 0, 0) - h(0)
        b.add(k.limb("inner", [(*(e[0] + o * 1.1), .068 * L), (*(e[1] + o * .95), .052 * L), (*(e[2] + o * .3 - (h(0, 0, .06) - h(0))), .008 * L)], b.m("inner"), 8, 5, flat=.35), "head")
        for q in ("F", "H"):
            q += "L" if sg > 0 else "R"
            b.leg(q, [(.12, 0, .09), (.5, .0, .066), (.85, .0, .050), (1.0, .0, .048), (1.4, .0, .039), (1.85, .0, .036), (2.0, .0, .038)] if q[0] == "F" else [(.05, -.01, .115), (.4, -.055, .095), (.75, -.045, .060), (1.0, .015, .042), (1.3, .012, .031), (1.8, .0, .031), (2.0, .0, .034)], coat, 1.15)
            f = b.at("foot." + q)
            b.soft += [k.ball("paw", (.105 * H, .15 * H, .072 * H), (f.x, f.y - .042 * H, .036 * H), m=b.m("sock"), sides=12)] + [k.ball("toe", (.040 * H, .06 * H, .044 * H), (f.x + i * .031 * H, f.y - .105 * H + abs(i) * .016 * H, .024 * H), m=b.m("sock"), sides=8) for i in (-1.2, -.4, .4, 1.2)]
            _claws(b, q, 4, .038 * H, .032 * H, .0075 * H, .018 * H)
    T = [b.at("tail1"), b.at("tail2"), b.at("tail3"), b.at("tail3", 1)]
    b.soft += [k.limb("tail", [(*T[0], .045 * H), (*T[1], .058 * H), (*T[2], .060 * H), (*T[2].lerp(T[3], .7), .035 * H)], coat, 10, 10), k.limb("tailtip", [(*T[2].lerp(T[3], .5), .045 * H), (*T[3], .012 * H)], back, 10, 4)]
    _maw(b, h, L, (.46, .97), .085, -.135)
    b.add(k.ball("nose", (.12 * L, .10 * L, .085 * L), h(1.02, 0, -.015), m=b.m("nose", .3), sides=12), "head")
    _eyes(b, h, L, (.41, .118, .075), .052, "eye", 52)
    body = b.finish(b.path, .0105 * s, tris or 6500, size, fine=110)
    if b.flat or not fur:
        return
    _coat(b, body, h, L, 1700, .066 * H, {"neck": 1.75, "tail": 2.0, "leg": .55, "head": .50}, y)


def _maw(b, h, L, span, half, up, teeth=True):
    """Dark roof of the mouth, lower jaw with tongue, teeth."""
    a0, a1 = span
    m, light = b.m("mouth", .5), b.m("belly")
    b.add(k.limb("roof", [(*h(a0 - .1, 0, up + .02), half * .95 * L), (*h((a0 + a1) / 2, 0, up + .015), half * .80 * L), (*h(a1 - .05, 0, up + .015), half * .45 * L)], m, 10, 6, flat=.30), "head")
    jaw = [k.limb("jawbone", [(*h(a0 - .22, 0, up - .06), half * 1.05 * L), (*h(a0 + .05, 0, up - .060), half * .92 * L), (*h((a0 + a1) / 2, 0, up - .055), half * .72 * L), (*h(a1 - .06, 0, up - .045), half * .48 * L)], light, 12, 8, flat=.62)]
    b.add(jaw[0], "jaw")
    b.add(k.limb("tongue", [(*h(a0 - .12, 0, up - .022), half * .62 * L), (*h((a0 + a1) / 2, 0, up - .018), half * .55 * L), (*h(a1 - .12, 0, up - .012), half * .32 * L)], b.m("tongue", .4) if "tongue" in b.c else k.mat("tongue", "#a8484a", .4), 10, 6, flat=.28), "jaw")
    if teeth:
        _teeth(b, h, L, 6, a0 + .02, a1 - .05, half * .80, up + .02, .055, "head", True)
        _teeth(b, h, L, 6, a0 + .02, a1 - .09, half * .66, up - .035, .048, "jaw", False)


def _bone(arm, name, a, b, parent, deform=True):
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    e = arm.data.edit_bones.new(name)
    e.head, e.tail, e.use_deform, e.parent = a, b, deform, arm.data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    arm.pose.bones[name].rotation_mode = "QUATERNION"


def _coat(b, body, h, L, count, ln, k_, y):
    """Fur over the whole body: k_ gives factors for neck, tail, leg and head."""
    import fur
    F = fur.Coat(body, b.arm, 3, b.skin_faces)
    H, n0, ch, t0 = b.H, b.at("head"), b.at("chest", 1), b.at("tail1")
    nose = h(1)
    d = (h(1) - h(0)).normalized()
    tail = (b.at("tail3", 1) - t0).normalized()

    def zone(p):
        a = (p - h(0)).dot(d) / L
        if a > -.05 and p.y < n0.y + .1 * L:
            return "head"
        if p.y > t0.y + .03 * H and (p - t0).dot(tail) > .04 * H and abs(p.x) < .09 * H and k_["tail"]:
            return "tail"
        if p.z < .58 * H:
            return "leg"
        return "neck" if p.y < ch.y + .10 * H else "body"

    def length(p, n):
        z = zone(p)
        if z == "head":
            a = (p - h(0)).dot(d) / L
            return ln * k_["head"] * max(0, 1 - a * 1.75) if a < .42 else 0
        if z == "leg":
            return ln * k_["leg"] * max(0, min(1, (p.z / H - .14) / .25))
        return ln * k_.get(z, 1)

    def flow(p, n):
        z = zone(p)
        if z == "tail":
            return tail
        if z == "head":
            return -d + Vector((p.x * 3, 0, -.15))
        if z == "leg":
            return Vector((0, .35, -1))
        return Vector((0, .75, -1)) if z == "neck" else Vector((0, 1, -.45))
    F.coat(length, flow, count)
    return F.finish(b.name + "_Fur", b.path)


@kind("bear", coat="#4a3121", back="#3a2518", belly="#5a3d29", sock="#2e1e15", muzzle="#8a6a4a", mouth="#5e2422", nose="#141110", eye="#2a1608", tooth="#e6dcc4", claw="#2a2320", inner="#2e1e15")
def bear(b, s, tris, size, fur=True):
    H = b.H = 1.08 * s
    b.arm = g.quadruped(b.name, H, .98 * H, .40 * H, .30 * H, .36 * H, .13 * H, .19 * H, rise=(.92, .34), dip=.30, joint=.42, hock=.07)
    h, L = b.head()
    _bone(b.arm, "jaw", h(.25, 0, -.14), h(.90, 0, -.20), "head")
    h, L = b.head()
    hp, sh = b.at("hips"), b.at("chest", 1)
    y = lambda t: hp.y + (sh.y - hp.y) * t
    coat, back, light = b.m("coat"), b.m("back"), b.m("belly")
    b.soft += [k.limb("trunk", [(0, y(-.18), .82 * H, .14 * H), (0, y(-.02), .80 * H, .225 * H), (0, y(.35), .74 * H, .255 * H), (0, y(.7), .74 * H, .250 * H), (0, y(.98), .79 * H, .230 * H), (0, y(1.15), .84 * H, .15 * H)], coat, 18, 16, flat=1.08),
               k.limb("back", [(0, y(-.1), .97 * H, .09 * H), (0, y(.35), .94 * H, .11 * H), (0, y(.85), 1.02 * H, .115 * H), (0, y(1.1), 1.02 * H, .10 * H)], back, 12, 10),
               k.limb("belly", [(0, y(.1), .60 * H, .12 * H), (0, y(.5), .54 * H, .15 * H), (0, y(.9), .60 * H, .14 * H)], light, 12, 8)]
    n1 = b.at("head")
    b.soft.append(k.limb("neck", [(0, y(.95), .88 * H, .20 * H), (0, y(1.15), .95 * H, .19 * H), (0, n1.y + .02 * H, n1.z - .02 * H, .165 * H)], coat, 14, 8))
    P = lambda *q: [(*h(a, 0, u), r * L) for a, u, r in q]
    b.soft += [k.limb("skull", P((-.05, .04, .40), (.18, .08, .45), (.40, .07, .37), (.56, .0, .24)), coat, 14, 10), k.limb("snout", P((.48, -.02, .235), (.70, -.04, .200), (.88, -.045, .165), (.95, -.05, .125)), b.m("muzzle"), 14, 8)]
    for sg in (-1, 1):
        b.soft += [k.limb("cheek", [(*h(.40, .13 * sg, -.08), .15 * L), (*h(.15, .26 * sg, -.10), .17 * L), (*h(-.05, .28 * sg, -.12), .10 * L)], coat, 10, 6),
                   k.limb("lipside", [(*h(.52, .10 * sg, -.11), .085 * L), (*h(.75, .075 * sg, -.12), .07 * L), (*h(.90, .04 * sg, -.11), .05 * L)], b.m("muzzle"), 8, 5),
                   k.ball("haunch", (.24 * H, .42 * H, .48 * H), (sg * .155 * H, y(.0), .70 * H), (12, 0, 0), coat, 12), k.ball("shoulder", (.20 * H, .34 * H, .50 * H), (sg * .165 * H, y(.96), .74 * H), (-10, 0, 0), coat, 12),
                   k.ball("ear", (.27 * L, .13 * L, .29 * L), h(.02, .34 * sg, .46), (0, 14 * sg, 0), coat, 12)]
        b.add(k.ball("inner", (.16 * L, .05 * L, .17 * L), h(.085, .342 * sg, .47), (10, 14 * sg, 0), b.m("inner"), 10), "head")
        for q in ("F", "H"):
            q += "L" if sg > 0 else "R"
            b.leg(q, [(.12, 0, .135), (.5, .0, .110), (.9, .0, .092), (1.3, .0, .083), (1.8, .0, .076), (2.0, .0, .070)] if q[0] == "F" else [(.05, -.02, .175), (.45, -.05, .135), (.9, -.01, .098), (1.3, .01, .080), (1.8, .0, .073), (2.0, .0, .070)], coat, 1.35)
            f = b.at("foot." + q)
            b.soft += [k.ball("paw", (.175 * H, .27 * H, .12 * H), (f.x, f.y - .065 * H, .058 * H), m=b.m("sock"), sides=14)] + [k.ball("toe", (.052 * H, .08 * H, .062 * H), (f.x + i * .036 * H, f.y - .180 * H + abs(i) * .013 * H, .034 * H), m=b.m("sock"), sides=8) for i in (-2, -1, 0, 1, 2)]
            _claws(b, q, 5, .072 * H, .075 * H, .011 * H, .030 * H)
    b.soft.append(k.limb("tail", [(*b.at("tail1"), .055 * H), (*b.at("tail3"), .045 * H), (*b.at("tail3", 1), .02 * H)], coat, 10, 5))
    _maw(b, h, L, (.52, .96), .115, -.155)
    b.add(k.ball("nose", (.15 * L, .11 * L, .10 * L), h(1.0, 0, .0), m=b.m("nose", .3), sides=12), "head")
    _eyes(b, h, L, (.52, .150, .16), .040, "eye", 58)
    body = b.finish(b.path, .0155 * s, tris or 6500, size, fine=80)
    if b.flat or not fur:
        return
    _coat(b, body, h, L, 1900, .078 * H, {"neck": 1.2, "tail": 0, "leg": .62, "head": .42}, y)


# ---------- clips ----------

def acts(arm, *names):
    """Clips by name; without names every clip this animal has. Returns the actions."""
    what = arm["beast"]
    if what in ("skeleton", "orc"):
        import motions
        return [motions.play(arm, n) for n in names or ("Idle_Loop", "Walk_Loop", "Jog_Fwd_Loop")]
    out = [_act(arm, what, n) for n in names or CLIPS[what]]
    for a in out:
        g.check(arm, a)
    return out


def _merge(*D):
    out = {}
    for d in D:
        for q, v in d.items():
            o = out.get(q, (0, 0, 0))
            out[q] = tuple(a + c for a, c in zip(o, v))
    return out


def _clip(arm, n, P, loop=False):
    if "neck2" in arm.data.bones:                          # long necks share the bend
        for f, p in P.items():
            v = p.get("neck", (0, 0, 0))
            P[f] = {**p, "neck": tuple(a * .55 for a in v), "neck2": tuple(a * .55 + b for a, b in zip(v, p.get("neck2", (0, 0, 0))))}
    return g.clip(arm, n, P, loop=loop)


def _act(arm, what, n):
    B = arm.data.bones
    H = B["hips"].head_local.z
    has = lambda b: b in B
    legs = ("FL", "FR", "HL", "HR")
    big = {"horse": 1.25, "bear": 1.15, "dragon": 1.6}.get(what, 1.0)
    jaw = lambda a: {"jaw": (-a, 0, 0)} if has("jaw") else {}      # negative x opens downwards
    fold = _folded(arm) if has("wing1.L") else {}
    if what == "eagle" and n in ("Idle", "Attack"):
        return (_idle_eagle if n == "Idle" else _attack_eagle)(arm, fold)
    if n in ("Walk", "Trot", "Run"):
        fr, kd, kw = {"Walk": (round(34 * (big if what != "horse" else 1)), "walk", {}), "Trot": (round(19 * big ** .5), "trot", {}), "Run": (round(15 * big ** .5), "gallop", {})}[n]
        kw = dict(tail_wag=7 if what == "horse" else 12, head_nod=7 if what == "horse" else 4, lift=.11 if n == "Walk" else .16)
        if what == "bear":
            kw.update(sway=6, stride=None, tail_wag=0)
        if what == "horse":
            kw["sway"] = 2
        if what == "dragon":
            kd = "trot" if n == "Run" else kd
        act = g.gait(arm, n, fr, kd, **kw)
        if fold:
            _hold(arm, act, fold)
        return act
    if n == "Idle":
        P = {}
        for i in range(9):
            t = 2 * math.pi * i / 8
            s, c, s2 = math.sin(t), math.cos(t), math.sin(2 * t)
            P[1 + 15 * i] = _merge(fold, {"hips@loc": (.004 * H * s, 0, -.006 * H - .004 * H * s2), "chest": (.8 * s2, 0, 0), "spine": (-.6 * s2, 0, 0), "neck": (2.5 * s + 1.0 * s2, 0, 3 * c), "head": (-1.5 * s, 2 * s, 5 * c),
                                          "tail1": (2 * s2, 0, 5 * s), "tail2": (2 * s2, 0, 7 * math.sin(t - .7)), "tail3": (2 * s2, 0, 9 * math.sin(t - 1.4))})
        return _clip(arm, n, P, loop=True)
    if n == "Eat":
        nk = {"horse": (84, 40), "bear": (46, 26)}.get(what, (52, 30))
        base = {"hips@loc": (0, 0, -.03 * H), "chest": (4, 0, 0), "spine": (2, 0, 0), "neck": (nk[0], 0, 0), "head": (-nk[1] if what == "horse" else nk[1] * .4, 0, 0)}
        P = {1 + 12 * i: _merge(base, jaw(8 if i % 2 else 0), {"head": (4 * (i % 2), 0, 4 * math.sin(math.pi * i / 3)), "tail1": (0, 0, 9 * math.sin(math.pi * i / 3))}) for i in range(7)}
        return _clip(arm, n, P, loop=True)
    if n == "Attack":
        wind = {"hips@loc": (0, .10 * H, -.12 * H), "chest": (4, 0, 0), "neck": (-14, 0, 0), "head": (8, 0, 0), "tail1": (-14, 0, 0)}
        hit = {"hips@loc": (0, -.16 * H, -.07 * H), "chest": (-5, 0, 0), "neck": (20, 0, 0), "head": (-12, 0, 0), "tail1": (12, 0, 0)}
        if what == "bear":                                                        # paw swipe
            up = {"ik_foot.FR@loc": (-.10 * H, -.20 * H, .62 * H), "chest": (-6, 0, 12), "neck": (-6, 0, -10), "spine": (-4, 0, 0), "hips@loc": (.03 * H, .03 * H, -.12 * H)}
            dn = {"ik_foot.FR@loc": (.22 * H, -.42 * H, .28 * H), "chest": (6, 0, -14), "neck": (8, 0, 8), "hips@loc": (0, -.10 * H, -.10 * H)}
            return _clip(arm, n, {1: {}, 11: _merge(up, jaw(14)), 16: _merge(dn, jaw(26)), 20: _merge(dn, jaw(20)), 34: {}})
        return _clip(arm, n, _with(fold, {1: {}, 9: _merge(wind, jaw(6)), 14: _merge(hit, jaw(32)), 17: _merge(hit, jaw(0), {"head": (6, 0, 9)}), 21: _merge(hit, jaw(0), {"head": (6, 0, -9)}), 32: {}}))
    if n in ("Howl", "Roar"):
        up = {"neck": (-34, 0, 0), "head": (-30, 0, 0), "chest": (-6, 0, 0), "hips@loc": (0, .03 * H, -.05 * H), "tail1": (10, 0, 0)} if n == "Howl" else {"neck": (-16, 0, 0), "head": (6, 0, 0), "chest": (-9, 0, 0), "hips@loc": (0, .08 * H, -.08 * H), "tail1": (12, 0, 0)}
        sh = lambda a: _merge(up, jaw(24 if n == "Howl" else 34), {"head": (0, 0, a), "neck": (0, 0, -a * .5)})
        w = {q: tuple(a * .55 for a in v) for q, v in fold.items()} if n == "Roar" else fold
        return _clip(arm, n, {1: fold, 14: _merge(fold, {"neck": (12, 0, 0), "hips@loc": (0, 0, -.06 * H)}), 28: _merge(w, sh(0)), 40: _merge(w, sh(5)), 52: _merge(w, sh(-5)), 64: _merge(w, sh(0)), 84: fold})
    if n in ("Rear", "Stand"):
        a = 42 if n == "Rear" else 58
        r = math.radians(a)
        y1 = B["hips"].head_local.y
        up = {"hips": (-a, 0, 0), "hips@loc": (0, .10 * H if n == "Rear" else .05 * H, -.07 * H), "spine": (-4, 0, 0), "chest": (-5, 0, 0), "neck": (22, 0, 0), "head": (14 if n == "Rear" else 30, 0, 0), "tail1": (a * .7, 0, 0)}
        def paws(d, e):
            out = {}
            for q, w in (("FL", d), ("FR", e)):
                p = B[f"thigh.{q}"].head_local - B["hips"].head_local
                R = Matrix.Rotation(-r * 1.12, 3, "X")
                s = B["hips"].head_local + Vector((0, up["hips@loc"][1], up["hips@loc"][2])) + R @ p
                t = s + Vector((0, -.30 * H - .05 * H * w, -.36 * H + .16 * H * w))
                out[f"ik_foot.{q}@loc"] = tuple(t - B[f"ik_foot.{q}"].head_local)
                out[f"ik_foot.{q}"] = (50 if n == "Rear" else 10, 0, 0)
                out[f"ik_knee.{q}@loc"] = tuple((s + t) / 2 + R @ Vector((0, -.9 * H, 0)) - B[f"ik_knee.{q}"].head_local)
            return out
        half = {q: tuple(v * .5 for v in w) for q, w in _merge(up, paws(0, .6)).items()}
        half["hips@loc"] = (0, .08 * H, -.10 * H)
        return _clip(arm, n, {1: {}, 8: {"hips@loc": (0, .06 * H, -.12 * H), "neck": (8, 0, 0)}, 17: half, 26: _merge(up, paws(1, 0), jaw(26)), 36: _merge(up, paws(0, 1), jaw(26)), 46: _merge(up, paws(1, .2), jaw(10)), 60: half, 70: {"hips@loc": (0, 0, -.10 * H), "neck": (10, 0, 0)}, 82: {}})
    if n == "Hit":
        return _clip(arm, n, _with(fold, {1: {}, 4: _merge({"hips@loc": (.02 * H, .06 * H, -.07 * H), "chest": (0, 0, -9), "neck": (-12, 0, -14), "head": (-8, 8, -10), "tail1": (16, 0, 0)}, jaw(16)), 18: {}}))
    if n == "Death":
        w = max(abs(B[f"thigh.{q}"].head_local.x) for q in legs)
        side = 84
        P = {1: {}, 8: {"hips@loc": (.02 * H, 0, -.12 * H), "neck": (16, 0, 0), "head": (6, 0, 0)}, 20: {"root": (0, side * .45, 0), "root@loc": (.25 * H, 0, w * .75), "hips@loc": (0, 0, -.22 * H), "neck": (10, 0, -8)}}
        end = {"root": (0, side, 0), "root@loc": (.40 * H, 0, w * .95), "hips@loc": (0, 0, -.10 * H), "neck": (12, 0, 12), "head": (4, 0, 12), "tail1": (12, 0, 10)}
        for i, q in enumerate(legs):
            f = 1 if q[1] == "L" else -1
            end[f"ik_foot.{q}@loc"] = (-.09 * H if f > 0 else .03 * H, (-.10 if q[0] == "F" else .10) * H, .10 * H)
        P[27], P[31], P[46] = _merge(end, {"neck": (0, 0, -9)}), _merge(end, {"root": (0, -3, 0)}), end
        act = _clip(arm, n, _with(fold, P))
        return act
    if n in ("Fly", "Glide"):
        return _fly(arm, what, n)
    raise ValueError(f"{what} has no clip {n}; it has {CLIPS[what]}")


def _with(fold, P):
    return {f: _merge(fold, p) for f, p in P.items()} if fold else P


def _hold(arm, act, pose):
    for b, v in pose.items():
        g.rotate(arm, b, v)
        for f in (act.frame_start, act.frame_end):
            arm.pose.bones[b].keyframe_insert("rotation_quaternion", frame=int(f), group=b)


from creatures import _attack_eagle, _fly, _folded, _idle_eagle, ride  # noqa: E402,F401  (registers eagle, dragon, skeleton, orc)
