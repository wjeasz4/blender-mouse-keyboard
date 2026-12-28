"""Hair for realistic humans: locks laid over the head one by one, like a hairdresser would.

human.make(hair=("crop", "#3b2a1c")) uses this for every name in STYLES. Each lock is a thin curved
strip with painted strands, so the outline is soft and the hair does not look like a helmet.
"""
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

# length on top, length at the sides (meters), how far it stands up, wildness, locks, width of a lock
STYLES = {
    "crop": dict(top=.042, side=.022, lift=.30, wild=.20, count=900, width=.010, fall=.4),
    "messy": dict(top=.075, side=.040, lift=.50, wild=.42, count=800, width=.012, fall=.5),
    "slick": dict(top=.115, side=.080, lift=.08, wild=.05, count=640, width=.013, fall=1.1),
    "part": dict(top=.095, side=.040, lift=.16, wild=.09, count=760, width=.012, fall=2.2),
    "bob": dict(top=.250, side=.185, lift=.05, wild=.06, count=600, width=.016, fall=3.5),
    "long": dict(top=.480, side=.410, lift=.05, wild=.06, count=620, width=.018, fall=4.0),
    "curly": dict(top=.085, side=.065, lift=.55, wild=.60, count=800, width=.015, fall=.3),
}


def strands(w, h, color, curl=0.0, root=.06, seed=2, thin=.0):
    """Four different locks side by side, root at the top. Returns color+alpha and a height image."""
    rng = np.random.default_rng(seed)
    out, high = np.zeros((h, w, 4), np.float32), np.zeros((h, w), np.float32)
    base = np.array(color, np.float32)
    out[..., :3] = base * .7
    n, cw = 4, w / 4
    x = np.arange(w, dtype=np.float32) + .5
    t = 1 - (np.arange(h, dtype=np.float32) + .5) / h        # 0 at the root (top row), 1 at the tip
    for c in range(n):
        mid = (c + .5) * cw
        shade = (1, .93, 1.05, .97)[c]                       # neighbouring locks never have quite the same color
        for s in range((44 if w > 300 else 22) if thin else 190 if w > 700 else 80):
            u = rng.uniform(-1, 1)
            end = (1 - .62 * rng.random() ** 1.7) * (1 - .18 * abs(u) ** 2)      # no two hairs end at the same height
            gather = 1 - .55 * t ** 1.8                      # locks narrow towards the tip
            path = mid + cw * .43 * (u * gather + .05 * np.sin(t * rng.uniform(3, 8) + rng.uniform(0, 6)) + curl * .16 * np.sin(t * 16 + u * 2) * t)
            thick = (thin or rng.uniform(.004, .010) * (1 if w > 700 else 1.5)) * cw * np.clip((end - t) / .25, 0, 1) ** .6 * (.75 + .25 * np.clip(t / .1, 0, 1))
            tone = shade * rng.uniform(.62, 1.38) * (.82 + .18 * np.clip(t / .3, 0, 1))
            lo, hi = int(max(0, mid - cw / 2)), int(min(w, mid + cw / 2))
            d = np.abs(x[None, lo:hi] - path[:, None]) / np.maximum(thick[:, None], .05)
            a = np.clip((1.3 - d) * 1.8, 0, 1) * ((t < end) * np.clip((t - rng.uniform(-root, root)) / .012, 0, 1))[:, None]
            box, hb = out[:, lo:hi], high[:, lo:hi]
            z = a * rng.uniform(.4, 1) * np.sqrt(np.clip(1 - (d / 1.35) ** 2, 0, 1))
            new = z > hb
            box[..., :3] = np.where(new[..., None], base * tone[:, None, None], box[..., :3])
            hb[new] = z[new]
            box[..., 3] = np.maximum(box[..., 3], a)
    return out, high


def _field(style, p, n, C, R, rng):
    """Combing direction at a root, before it is laid onto the head."""
    x, y, z = (p - C) / R
    x += .035 * math.sin(y * 9) + rng.normal(0, .035)          # nobody parts hair along a ruler
    if style in ("crop", "messy", "curly"):
        crown = Vector((.12, .45, .9))
        d = Vector((x, y, z)) - crown
        if z > .45:
            d = d * .4 + Vector((.25 if style == "crop" else 0, -1, 0))   # forward on top
        d.z -= .55 * (1 - max(z, 0))
    elif style == "slick":
        d = Vector((x * .15, 1, -.35 - .5 * (1 - max(z, 0))))
    elif style == "part":
        side = 1 if x > .32 else -1
        d = Vector((side, .28, -.15)) if z > .3 else Vector((.1 * side, .55, -1))
        if side < 0 and z > .3 and y < -.45:
            d = Vector((-1, -.05, .12))
    else:
        side = 1 if x > .02 else -1
        d = Vector((side * (1 if z > .45 else .25), .22 if y < 0 else .5, -.25 if z > .45 else -1))
    return d.normalized()


def grow(name, skin, w, style, sheet, rect, color, block=(), seed=1, amount=1.0, paint=True, arm=None, fine=False):
    """Fewer, wider locks with amount < 1 (detail levels); paint=False when the sheet is already painted.

    fine: for close-ups: narrower locks, more bends, and loose thin ones on top. arm: gives long styles swinging bones (rig.swing, BlendsmithSway.cs).
    skin: the head mesh; w: scalp weight per vertex; block: other meshes the hair rests on."""
    S = STYLES[style]
    rng = np.random.default_rng(seed)
    me = skin.data
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    faces = [f for f in me.polygons if min(w[i] for i in f.vertices) > .5]
    head = co[w > .5]
    lo, hi = head.min(0), head.max(0)
    C = Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, hi[2] - (hi[0] - lo[0]) * .62))
    R = (hi[0] - lo[0]) / 2
    low = [f for f in me.polygons if max(co[i][2] for i in f.vertices) > lo[2] - .22]
    solid = BVHTree.FromPolygons([Vector(c) for c in co], [tuple(f.vertices) for f in low])
    others = [BVHTree.FromPolygons([v.co.copy() for v in o.data.vertices], [tuple(f.vertices) for f in o.data.polygons]) for o in block]

    # Even spread of roots: from many random points keep the ones farthest apart.
    area = np.array([f.area for f in faces])
    pick = rng.choice(len(faces), int(S["count"] * amount) * 6, p=area / area.sum())
    pts = []
    for i in pick:
        v = [Vector(co[j]) for j in faces[i].vertices]
        a, b = rng.random(2)
        pts.append(((v[0].lerp(v[1], a)).lerp(v[-1].lerp(v[2], a), b), faces[i].normal.copy()))
    loose = [(p, n, True) for p, n in pts[-int(S["count"] * amount * .7):]] if fine else []
    P = np.array([p for p, _ in pts])
    far = np.full(len(P), 1e9)
    keep, i = [], 0
    for _ in range(int(S["count"] * amount)):
        keep.append(i)
        far = np.minimum(far, ((P - P[i]) ** 2).sum(1))
        i = int(far.argmax())
    rim = [e for e in _rim(faces)]
    rim = np.array([co[i] for i in rim])
    roots = sorted([(*pts[i], False) for i in keep] + loose, key=lambda q: q[0].z)     # upper locks lie on lower ones

    seg = 5 if S["top"] < .13 else 10
    # Short first steps: a lock must bend over the skull right from its root, or the root sinks into the skin.
    at = [0, .1, .28, .5, .74, 1] if seg == 5 else [0, .03, .08, .15, .24, .35, .47, .6, .73, .87, 1]
    if amount < .5:
        at = [0, .12, .45, 1] if seg == 5 else [0, .06, .16, .32, .55, 1]
        seg = len(at) - 1
    elif fine and seg == 10:
        at = [0, .02, .05, .09, .13, .18, .24, .31, .39, .48, .6, .73, .87, 1]
        seg = len(at) - 1
    full = at
    if S["top"] > .13:                                           # full rows on both sides of the parting, or the crown looks bald
        top = [(p, n) for p, n in pts if (p.z - C.z) / R > .4]
        ys = np.array([p.y for p, _ in top])
        m = max(9, int(20 * min(1, amount)))
        for sg in (-1, 1):
            for y in np.linspace(ys.min() + .022, ys.max() - .004, m):
                roots.append((*min(top, key=lambda q: abs(q[0].y - y) + 1.5 * abs(q[0].x - C.x - (.02 + sg * .05) * R)), None))
    X, Y, W, H = rect
    verts, quads, uvs, normals = [], [], [], []
    top_z = hi[2]
    for r, (p, n, thin) in enumerate(roots):
        at = full[::2] + full[-1:] * (len(full) % 2 == 0) if thin else full
        seg = len(at) - 1
        k = max(0, min(1, (p.z - C.z) / (top_z - C.z)))
        edge = min(1, math.sqrt(((rim - np.array(p)) ** 2).sum(1).min()) / .022)
        long = (S["side"] + (S["top"] - S["side"]) * k ** .8) * rng.uniform(.72 if S["top"] > .13 else .8, 1.15) * (.62 + .38 * edge)
        d = _field(style, p, n, C, R, rng)
        jitter = Vector(rng.normal(0, S["wild"] * (1.5 if thin else 1), 3))
        d = (d + jitter)
        d = (d - n * d.dot(n)).normalized()
        lift = S["lift"] * (.35 + .65 * edge) * rng.uniform(.6, 1.3)
        q = p + n * .0006 - (d * rng.uniform(0, .010) if style in ("part", "bob", "long") else Vector())      # the parting is a line, not a stripe
        if thin is None:                                         # a lock of the parting
            q, long, edge = p - d * .006, S["top"] * rng.uniform(.8, 1.05), 1
        go = (d + n * lift * 1.6).normalized()
        wide = S["width"] * min(2.4, amount ** -.6) * rng.uniform(.75, 1.2) * ((.30 + .70 * edge) * (.30 if thin else .85) if fine else .45 + .55 * edge)
        u0 = X + W * (int(rng.integers(4)) + .04 + (rng.uniform(.2, .42) if thin else 0)) / 4
        part = W * (.92 if not thin else .30) / 4
        layer = .0025 + .006 * k * rng.random() + (.004 if S["top"] > .12 else 0) * rng.random() + (.0015 if thin else 0)
        s0 = len(verts)
        nr = n
        spin, tight = rng.uniform(0, 6.28), rng.uniform(.8, 1.3)
        for i in range(seg + 1):
            t = at[i]
            hit, hn, _, dist = solid.find_nearest(q)
            if hit is not None:
                out = (q - hit).dot(hn)
                gap = .0008 + layer * min(1, t * 5)
                if out < gap:
                    q = hit + hn * gap
                nr = hn
            for tree in others:
                hit, hn, _, dist = tree.find_nearest(q, .05)
                if hit is not None and (q - hit).dot(hn) < layer:
                    q = hit + hn * layer
                    nr = hn
            across = go.cross(nr)
            across = across.normalized() if across.length > 1e-4 else Vector((1, 0, 0))
            taper = wide * (.8 + .5 * math.sin(math.pi * min(t * .9 + .1, 1))) * (1 - .35 * t)
            if fine:
                taper *= min(1, .4 + 5 * t)
            if thin:                                    # comes to a point at both ends
                taper = wide * 1.2 * min(1, .25 + 3 * t) * max(.04, 1 - t) ** .6
            soft = (nr * 1.0 + (q - C).normalized() * .8).normalized()
            for e, sg in ((0, -1), (1, 1)):
                verts.append(q + across * sg * taper / 2 - nr * abs(sg) * taper * .10)
                normals.append((soft + across * sg * .35).normalized())
                uvs.append((u0 + e * part, Y + H * (.995 - .985 * t)))
            if i == seg:
                break
            step, fall = long * (at[i + 1] - t), S["fall"]
            follow = go - nr * max(0, go.dot(nr)) * .35
            go = (follow + Vector((0, 0, -1)) * fall * step * 9 * (.4 + .6 * min(1, t * 2))).normalized()
            if style == "curly":
                a = spin + t * 7 * tight
                go = (go + (across * math.cos(a) + nr * math.sin(a)) * .9).normalized()
            q = q + go * step
        for i in range(seg):
            a = s0 + 2 * i
            quads.append((a, a + 1, a + 3, a + 2))
    m = bpy.data.meshes.new(name)
    m.from_pydata(verts, [], quads)
    lay = m.uv_layers.new(name="UVMap")
    for li, loop in enumerate(m.loops):
        lay.data[li].uv = uvs[loop.vertex_index]
    m.polygons.foreach_set("use_smooth", [True] * len(m.polygons))
    m.normals_split_custom_set_from_vertices(normals)
    ob = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(ob)

    if paint:
        _paint(sheet, rect, color, style)

    if arm:
        _hang(arm, ob, np.array([tuple(v) for v in verts]), C, R, lo[2])
        return ob
    # Follow the head; long hair rests on the shoulders, so its ends follow the chest.
    neck = lo[2] - .03
    z = np.array([v[2] for v in verts])
    body = np.clip((neck - z) / .10, 0, 1) * .85
    gh, gc = ob.vertex_groups.new(name="head"), ob.vertex_groups.new(name="chest")
    for i, b in enumerate(body):
        gh.add([i], float(1 - b), "REPLACE")
        if b > .01:
            gc.add([i], float(b), "REPLACE")
    return ob


def _hang(arm, ob, V, C, R, nape):
    """Three chains of two bones: back, left and right."""
    z0, z1 = nape + .035, float(np.percentile(V[:, 2], 4))
    if "hair_B_1" not in arm.data.bones:
        bpy.ops.object.select_all(action="DESELECT")
        arm.select_set(True)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode="EDIT")
        E = arm.data.edit_bones
        for tag, x, y in (("B", 0, C.y + R * .98), ("L", R * .98, C.y - R * .05), ("R", -R * .98, C.y - R * .05)):
            near = V[(np.abs(V[:, 2] - z1 - .02) < .03) & (np.hypot(V[:, 0] - x, V[:, 1] - y) < .10)]
            ex, ey = near[:, :2].mean(0) if len(near) > 5 else (x, y)
            up = E["head"]
            for i in (0, 1):
                b = E.new(f"hair_{tag}_{i + 1}")
                b.head = (x + (ex - x) * i / 2, y + (ey - y) * i / 2, z0 + (z1 - z0) * i / 2)
                b.tail = (x + (ex - x) * (i + 1) / 2, y + (ey - y) * (i + 1) / 2, z0 + (z1 - z0) * (i + 1) / 2)
                b.parent, b.use_connect = up, i > 0
                up = b
        bpy.ops.object.mode_set(mode="OBJECT")
        for b in arm.pose.bones:
            if b.name.startswith("hair_"):
                b.rotation_mode = "QUATERNION"
    ease = lambda t: np.clip(t, 0, 1) ** 2 * (3 - 2 * np.clip(t, 0, 1))
    half = (z0 - z1) / 2
    a = np.degrees(np.arctan2(V[:, 0] - C.x, V[:, 1] - C.y))              # 0 = back, 90 = left
    one, two = ease((z0 + .02 - V[:, 2]) / .07), ease((z0 - half * .8 - V[:, 2]) / (half * .6)) * .95
    side = ease((np.abs(a) - 38) / 34)
    W = {"head": 1 - one}
    for tag, s in (("B", 1 - side), ("L", side * (a > 0)), ("R", side * (a <= 0))):
        W[f"hair_{tag}_1"], W[f"hair_{tag}_2"] = one * s * (1 - two), one * s * two
    M = np.stack(list(W.values()), 1)
    M = np.where(M >= np.sort(M, 1)[:, -4][:, None], M, 0)
    M /= M.sum(1, keepdims=True)
    for j, n in enumerate(W):
        g = ob.vertex_groups.new(name=n)
        for i in np.nonzero(M[:, j] > .01)[0]:
            g.add([int(i)], float(M[i, j]), "REPLACE")


def sink(skin, w, deep=.0045):
    """Pull the scalp in under the hair, so that it cannot show through after its mesh is reduced."""
    me = skin.data
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    rim = np.array([co[i] for i in _rim([f for f in me.polygons if min(w[i] for i in f.vertices) > .5])])
    by = [(i, -me.vertices[i].normal * deep * min(1, max(0, float(np.sqrt(((rim - co[i]) ** 2).sum(1).min())) - .006) / .015)) for i in np.nonzero(w > .5)[0]]
    keys = me.shape_keys.key_blocks if me.shape_keys else []
    for i, d in by:
        me.vertices[i].co += d
        for k in keys:
            k.data[i].co += d


def _rim(faces):
    """Vertices on the hairline."""
    count = {}
    for f in faces:
        for e in f.edge_keys:
            count[e] = count.get(e, 0) + 1
    return sorted({i for e, c in count.items() if c == 1 for i in e})


def bumps(high):
    """Normal map of painted strands."""
    dx = (np.roll(high, -1, 1) - np.roll(high, 1, 1)) * 1.1
    nm = np.stack([-dx, np.zeros_like(dx), np.ones_like(dx)], -1)
    nm /= np.linalg.norm(nm, axis=-1, keepdims=True)
    return np.concatenate([nm * .5 + .5, np.ones((*dx.shape, 1), np.float32)], -1)


def _paint(sheet, rect, color, style):
    """Painted strands go into the shared see-through sheet."""
    S, (X, Y, W, H) = STYLES[style], rect
    N = sheet.n
    x, y, ww, hh = round(X * N), round(Y * N), round(W * N), round(H * N)
    img, high = strands(ww, hh, color, 1.0 if style == "curly" else 0, .012 if S["top"] > .13 else .05)
    sheet.c[y:y + hh, x:x + ww] = img
    sheet.nm[y:y + hh, x:x + ww] = bumps(high)
    sheet.m[y:y + hh, x:x + ww, 3] = .46
