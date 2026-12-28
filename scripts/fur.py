"""Fur, manes and feathers of hair: thin strips with painted strands on any skinned body.

    import fur
    F = fur.Coat(body, arm)
    F.coat(length=lambda p, n: .06, flow=lambda p, n: Vector((0, 1, -.4)), count=1200)
    F.strip([p0, p1, p2], normal, width=.05, color="#1c1512")            # single locks: mane, tail
    F.finish("WolfFur", "wolf")

The strips follow the bones of the skin below them. They take the color of the skin at their root, so spots,
dark backs and white bellies carry on into the fur. One extra material per animal: <Name>_Fur_hair.
"""
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import hair
import kit


class Coat:
    """Collects strips; finish() paints the sheet and makes one object of them."""

    def __init__(self, body, arm, seed=1, faces=None):
        """faces: only the first so many faces grow hair (leaves out eyes, teeth, saddles)."""
        self.body, self.arm, self.rng = body, arm, np.random.default_rng(seed)
        me = body.data
        self.co = [v.co.copy() for v in me.vertices]
        self.faces = [tuple(f.vertices) for f in me.polygons][:faces]
        self.tree = BVHTree.FromPolygons(self.co, self.faces)
        a = me.color_attributes.get("tone")
        self.tone = np.ones((len(self.co), 4), np.float32)
        if a:
            buf = np.empty(len(self.co) * 4, np.float32)
            a.data.foreach_get("color", buf)
            self.tone = buf.reshape(-1, 4)
        self.names = [g.name for g in body.vertex_groups]
        self.strips = []            # (points, across, normals, widths, color, weights)

    def spread(self, count, want):
        """Evenly spread roots where want(p, n) > 0. Returns [(point, normal, want)]."""
        me = self.body.data
        area = np.array([f.area * (want(f.center, f.normal) > 0) for f in me.polygons[:len(self.faces)]])
        pick = self.rng.choice(len(area), count * 5, p=area / area.sum())
        pts = []
        for i in pick:
            v = [self.co[j] for j in self.faces[i]]
            a, b = self.rng.random(2)
            p = v[0].lerp(v[1], a).lerp(v[-1].lerp(v[2], a) if len(v) > 3 else v[2], b if len(v) > 3 else 1 - math.sqrt(1 - b))
            pts.append((p, me.polygons[i].normal.copy()))
        P = np.array([p for p, _ in pts])
        far, i, out = np.full(len(P), 1e9), 0, []
        for _ in range(count):
            out.append((*pts[i], want(*pts[i])))
            far = np.minimum(far, ((P - P[i]) ** 2).sum(1))
            i = int(far.argmax())
        return [q for q in out if q[2] > 0]

    def skin(self, p):
        """Color and bone weights of the skin nearest to p."""
        _, _, f, _ = self.tree.find_nearest(p)
        ids = self.faces[f]
        w = np.array([1 / ((self.co[i] - p).length + 1e-4) for i in ids])
        w /= w.sum()
        ws = {}
        for i, k in zip(ids, w):
            for g in self.body.data.vertices[i].groups:
                n = self.names[g.group]
                ws[n] = ws.get(n, 0) + g.weight * k
        return self.tone[list(ids)].T @ w, ws

    def strip(self, points, normal, width, color=None, weights=None):
        """One lock through points. width: at the root; it narrows to the tip."""
        c, w = self.skin(points[0]) if color is None or weights is None else (None, None)
        color = c if color is None else np.array([*(kit._linear(int(color[i:i + 2], 16) / 255) for i in (1, 3, 5)), 1])
        self.strips.append(([Vector(p) for p in points], normal, width, color, weights or w))

    def coat(self, length, flow, count, lift=.35, wide=.75, wild=.15, drop=.5):
        for p, n, ln in self.spread(count, length):
            d = flow(p, n) + Vector(self.rng.normal(0, wild, 3))
            d = (d - n * d.dot(n)).normalized()
            ln *= self.rng.uniform(.8, 1.2)
            up = lift * self.rng.uniform(.6, 1.3)
            a = p - n * .003
            b = a + (d + n * up * 1.5).normalized() * ln * .5
            c = b + (d + n * up * .3 - Vector((0, 0, 1)) * drop * .3).normalized() * ln * .5
            self.strip([a, b, c], n, ln * wide * self.rng.uniform(.8, 1.2))
        return self

    def finish(self, name, path, size=1024):
        import human
        S = self.strips
        C = np.array([s[3][:3] for s in S])
        K = C[self.rng.choice(len(C), 4, replace=len(C) < 4)].copy()       # four hair colors, found from the skin
        for i in range(1, 4):
            K[i] = C[np.min([((C - K[j]) ** 2).sum(1) for j in range(i)], 0).argmax()]
        for _ in range(12):
            near = ((C[:, None] - K[None]) ** 2).sum(2).argmin(1)
            for i in range(4):
                if (near == i).any():
                    K[i] = C[near == i].mean(0)
        sheet = human._Sheet(size)
        srgb = lambda v: np.where(v <= .0031308, v * 12.92, 1.055 * np.maximum(v, 1e-6) ** (1 / 2.4) - .055)
        h = size // 2
        for i in range(4):
            x, y = i % 2 * h, i // 2 * h
            img, high = hair.strands(h, h, srgb(K[i]), 0, .05, 3 + i)
            sheet.c[y:y + h, x:x + h] = img
            dx = (np.roll(high, -1, 1) - np.roll(high, 1, 1)) * 1.0
            nm = np.stack([-dx, np.zeros_like(dx), np.ones_like(dx)], -1)
            sheet.nm[y:y + h, x:x + h, :3] = nm / np.linalg.norm(nm, axis=-1, keepdims=True) * .5 + .5
            sheet.m[y:y + h, x:x + h, 3] = .22
        vs, fs, uv, ns, W = [], [], [], [], {}
        for (P, n, wd, _, ws), k in zip(S, near):
            s0, m = len(vs), len(P) - 1
            u0 = k % 2 / 2 + (int(self.rng.integers(4)) + .04) / 8
            ws = sorted(ws.items(), key=lambda q: -q[1])[:4]
            t = sum(v for _, v in ws)
            for i, p in enumerate(P):
                go = (P[min(i + 1, m)] - P[max(i - 1, 0)]).normalized()
                a = go.cross(n)
                a = a.normalized() if a.length > 1e-4 else Vector((1, 0, 0))
                q = i / m
                r = wd * (.8 + .4 * math.sin(math.pi * min(1, q + .1))) * (1 - .3 * q) / 2
                for e, sg in ((0, -1), (1, 1)):
                    vs.append(p + a * sg * r)
                    ns.append((n + a * sg * .3 + Vector((0, 0, .15))).normalized())
                    uv.append((u0 + e * .92 / 8, k // 2 / 2 + .5 * (.995 - .985 * q)))
            for i in range(m):
                a = s0 + 2 * i
                fs.append((a, a + 1, a + 3, a + 2))
            for b, v in ws:
                W.setdefault(b, []).extend((i, v / t) for i in range(s0, len(vs)))
        me = bpy.data.meshes.new(name)
        me.from_pydata(vs, [], fs)
        lay = me.uv_layers.new(name="UVMap")
        for i, l in enumerate(me.loops):
            lay.data[i].uv = uv[l.vertex_index]
        me.polygons.foreach_set("use_smooth", [True] * len(fs))
        me.normals_split_custom_set_from_vertices(ns)
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        for b, q in W.items():
            g = ob.vertex_groups.new(name=b)
            for i, v in q:
                g.add([i], float(v), "REPLACE")
        me.materials.append(sheet.material(name, path + "_Fur", True))
        ob["layered"] = True
        import rig
        return rig._parent(self.arm, ob)
