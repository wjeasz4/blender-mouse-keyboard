"""Fantasy clothes for realistic humans, tailored to the body they are put on.

human.make(outfit="knight" | "ranger" | "mage" or one of outfits.py, colors={...}) calls dress(). Cloth is grown from the skin,
plates are wrapped around measured cross sections, so the same outfit fits a thin old woman and a huge man.
"""
import math
import types

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

import kit
import outfits
import textures as x

STYLES = {
    "knight": dict(cloth="#7a2323", pants="#3a3632", metal="#8b9098", trim="#b08a3e", leather="#4a2e1c", cape="#7a1f22"),
    "ranger": dict(cloth="#5d6440", pants="#4a3d2c", metal="#6d6a62", trim="#8a6a35", leather="#5a3a22", cape="#3b4a30"),
    "mage": dict(cloth="#2c3a66", pants="#2b2a33", metal="#8a8172", trim="#b8913f", leather="#4a3020", cape="#26305a"),
}
STYLES |= {n: c for n, (c, _) in outfits.MORE.items()}
TORSO = {"hips", "spine", "chest", "shoulder.L", "shoulder.R"}
HAND = ("hand.", "thumb", "index", "middle", "ring", "pinky")


class Tailor:
    mobile = False

    def __init__(self, base, arm, colors, extra=()):
        self.extra = list(extra)
        self.arm, self.base, self.c = arm, base, colors
        me = base.data
        n = len(me.vertices)
        self.co = np.empty(n * 3, np.float32)
        me.vertices.foreach_get("co", self.co)
        self.co = self.co.reshape(-1, 3)
        self.names = [g.name for g in base.vertex_groups]
        self.W = np.zeros((n, len(self.names)), np.float32)
        for v in me.vertices:
            for g in v.groups:
                self.W[v.index, g.group] = g.weight
        self.bone = np.array(self.names)[self.W.argmax(1)]
        self.faces = [tuple(f.vertices) for f in me.polygons]
        self.near = [[] for _ in range(n)]
        for e in me.edges:
            a, b = e.vertices
            self.near[a].append(b)
            self.near[b].append(a)
        self.H = arm.data.bones["head"].tail_local.z
        self.parts = []
        self.mats = {}

    def at(self, bone, t=0.0):
        b = self.arm.data.bones[bone]
        return b.head_local.lerp(b.tail_local, t)

    def mat(self, name):
        if name not in self.mats:
            c = self.c[name]
            self.mats[name] = {"metal": lambda: x.metal("metal", c, rust=self.c.get("rust", .12), rough=.36), "trim": lambda: x.metal("trim", c, rough=.34),
                               "leather": lambda: x.leather("leather", c), "fur": lambda: x.fur("fur", c)}.get(name, lambda: x.cloth(name, c, 520) if isinstance(c, str) else x.camo(name, c))()
        return self.mats[name]

    def add(self, ob, bones, cloth=False):
        """bones: {name: weight} for a rigid piece, a list for soft bending, or a function vertex -> {name: weight}."""
        B = self.arm.data.bones
        bpy.context.view_layer.update()
        ob.data.transform(ob.matrix_world)
        ob.matrix_world = Matrix.Identity(4)
        for v in ob.data.vertices:
            if callable(bones):
                w = bones(v.co)
            elif isinstance(bones, dict):
                w = bones
            else:
                w = {}
                for b in bones:
                    a, d = B[b].head_local, B[b].tail_local - B[b].head_local
                    t = max(0, min(1, (v.co - a).dot(d) / d.length_squared))
                    w[b] = 1 / ((v.co - a - d * t).length + .004) ** 6
            s = sum(w.values())
            for b, q in sorted(w.items(), key=lambda q: -q[1])[:4]:
                if q / s > .01:
                    (ob.vertex_groups.get(b) or ob.vertex_groups.new(name=b)).add([v.index], q / s, "REPLACE")
        self.parts.append(ob)
        return ob

    # ---- cloth grown from the skin ----
    def shell(self, name, pick, gap, smooth, m, puff=None):
        """pick: bool per vertex, puff: (height, distance) of padded rolls. Returns the vertices whose skin is now hidden."""
        fs = [f for f in self.faces if all(pick[i] for i in f)]
        ids = sorted({i for f in fs for i in f})
        idx = {i: k for k, i in enumerate(ids)}
        near = [[idx[j] for j in self.near[i] if j in idx] for i in ids]
        rim = np.array([len(a) < len(self.near[i]) for a, i in zip(near, ids)])
        W = self.W[ids].copy()
        body = BVHTree.FromPolygons([Vector(c) for c in self.co], self.faces)
        P = self.co[ids].copy()
        big = max(map(len, near))
        pad = np.array([a + [k] * (big - len(a)) for k, a in enumerate(near)])
        for r in range(smooth):
            P = np.where(rim[:, None], P, P * .4 + P[pad].mean(1) * .6)
            if r < 6:
                W = np.where(rim[:, None], W, W * .5 + W[pad].mean(1) * .5)
        out = []
        for p in P:
            p = Vector(p)
            hit, n, _, d = body.find_nearest(p)
            s = (p - hit).dot(n)
            out.append(hit + n * gap if s < gap else p)
        for _ in range(2):
            Q = np.array(out)
            out = [Vector(q) for q in Q * .5 + Q[pad].mean(1) * .5]
        if puff:
            for i, p in enumerate(out):
                b = self.arm.data.bones[self.bone[ids[i]]]
                n = body.find_nearest(p)[1]
                s = (p - b.head_local).dot((b.tail_local - b.head_local).normalized()) if b.name[-2:] in (".L", ".R") else p.z
                out[i] = p + n * puff[0] * (abs(math.sin(math.pi * s / puff[1])) - .5)
        me = bpy.data.meshes.new(name)
        me.from_pydata(out, [], [[idx[i] for i in f] for f in fs])
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.materials.append(self.mat(m))
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        top = np.sort(W, 1)[:, -4][:, None]
        W = np.where(W >= top, W, 0)
        W /= W.sum(1, keepdims=True)
        for j, b in enumerate(self.names):
            hot = np.nonzero(W[:, j] > .004)[0]
            if len(hot):
                g = ob.vertex_groups.new(name=b)
                for i in hot:
                    g.add([int(i)], float(W[i, j]), "REPLACE")
        self.parts.append(ob)
        ring = {i for k, i in enumerate(ids) if rim[k]}
        for _ in range(2):
            ring |= {j for i in ring for j in self.near[i]}
        return [i for i in ids if i not in ring]

    # ---- plates wrapped around measured sections ----
    def tree(self, bones=None):
        """Everything worn so far (and the skin) around some bones."""
        V, F = [Vector(c) for c in self.co], [f for f in self.faces if bones is None or any(self.bone[i] in bones for i in f)]
        for o in self.extra + self.parts:
            names = [g.name for g in o.vertex_groups]
            main = [names[max(v.groups, key=lambda g: g.weight).group] if v.groups else "" for v in o.data.vertices]
            k = len(V)
            V += [v.co.copy() for v in o.data.vertices]
            F += [tuple(i + k for i in f.vertices) for f in o.data.polygons if bones is None or any(main[i] in bones for i in f.vertices)]
        return BVHTree.FromPolygons(V, F)

    @staticmethod
    def section(tree, c, side, front, n, reach, fixed=False):
        """Center and outer radius of a cross section, angle 0 = front, going to the left side."""
        for _ in range(1 if fixed else 3):
            r, D = [], []
            for i in range(n):
                a = 2 * math.pi * i / n
                d = front * math.cos(a) + side * math.sin(a)
                hit = tree.ray_cast(c + d * reach, -d, reach)[0]
                r.append((hit - c).dot(d) if hit else None)
                D.append(d)
            good = [q for q in r if q]
            if not good:
                raise RuntimeError("no body in this section")
            mean = sum(good) / len(good)
            r = [q or mean for q in r]
            c = c if fixed else c + sum((d * q for d, q in zip(D, r)), Vector()) / n
        return c, np.array(r), D

    @staticmethod
    def even(R, rounds, hold=True):
        """Smooth radii around and along, without ever cutting into the body."""
        low = R.copy()
        for _ in range(rounds):
            R = R * .5 + (np.roll(R, 1, 1) + np.roll(R, -1, 1)) * .25
            up = np.vstack([R[:1], R[:-1]])
            dn = np.vstack([R[1:], R[-1:]])
            R = R * .6 + (up + dn) * .2
            if hold:
                R = np.maximum(R, low)
        return R

    def grid(self, name, P, m, closed=True, thick=.004, full=False):
        """P[row][column] points to a sheet with a rolled edge."""
        nv, nu = len(P), len(P[0])
        F = [(j * nu + i, j * nu + (i + 1) % nu, (j + 1) * nu + (i + 1) % nu, (j + 1) * nu + i) for j in range(nv - 1) for i in range(nu if closed else nu - 1)]
        me = bpy.data.meshes.new(name)
        me.from_pydata([p for r in P for p in r], [], F)
        me.materials.append(self.mat(m))
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        mid = sum((p for r in P for p in r), Vector()) / (nv * nu)
        me.update()
        if sum((f.center - mid).dot(f.normal) * f.area for f in me.polygons) < 0:
            me.flip_normals()
        s = ob.modifiers.new("s", "SOLIDIFY")
        s.thickness, s.offset, s.use_rim_only = thick, -1, not full
        kit.apply_modifiers(ob)
        return kit.shade(ob, 50)

    def cord(self, pts, r, m, bones, closed=True):
        """Raised edge along a row of points."""
        n = len(pts)
        P = []
        for i, p in enumerate(pts):
            t = (pts[(i + 1) % n] - pts[i - 1]) if closed else (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)])
            t.normalize()
            a = t.cross(Vector((0, 0, 1)) if abs(t.z) < .9 else Vector((0, 1, 0))).normalized()
            b = t.cross(a)
            P.append([p + (a * math.cos(q) + b * math.sin(q)) * r for q in (math.pi / 3 * k for k in range(6))])
        F = [(j * 6 + i, j * 6 + (i + 1) % 6, ((j + 1) % n) * 6 + (i + 1) % 6, ((j + 1) % n) * 6 + i) for j in range(n if closed else n - 1) for i in range(6)]
        me = bpy.data.meshes.new("cord")
        me.from_pydata([q for r_ in P for q in r_], [], F)
        me.materials.append(self.mat(m))
        ob = bpy.data.objects.new("cord", me)
        bpy.context.scene.collection.objects.link(ob)
        kit.shade(ob, 80)
        me.attributes.new("fine", "BOOLEAN", "FACE").data.foreach_set("value", [True] * len(F))      # left out far away
        return self.add(ob, bones)

    def limb(self, name, bone, t0, t1, gap, m, trim=None, rows=5, n=14, flare=.006, bones=None, shape=None):
        a, b = self.at(bone, t0), self.at(bone, t1)
        ax = (b - a).normalized()
        side = Vector((1, 0, 0))
        front = side.cross(ax).normalized()
        front = front if front.y < 0 else -front
        side = (side - ax * side.dot(ax)).normalized()
        s = bone[-2:]
        T = self.tree({"upper_arm" + s, "forearm" + s} if "arm" in bone else {"thigh" + s, "shin" + s})
        C, R = [], []
        for j in range(rows):
            c, r, D = self.section(T, a.lerp(b, j / (rows - 1)), side, front, n, .16)
            C.append(c)
            R.append(r + gap)
        R = self.even(np.array(R), 3)
        R[0] += flare
        R[-1] += flare * .6
        P = [[C[j] + D[i] * float(R[j, i]) + (ax * shape(i / n, j / (rows - 1)) if shape else Vector()) for i in range(n)] for j in range(rows)]
        bones = bones or {bone: 1}
        self.add(self.grid(name, P, m), bones)
        if trim:
            for r in (P[0], P[-1]):
                self.cord(r, .0032, trim, bones)
        return P

    def dome(self, name, c, axis, R, bands, m, trim, bones, n=14, up=Vector((0, 0, 1)), squash=1.0, drop=1.0):
        """Overlapping round plates: shoulders, knees, elbows. bands = [(from, to) in degrees from the axis]."""
        axis = axis.normalized()
        s = axis.cross(up).normalized()
        u = s.cross(axis)
        for k, (d0, d1) in enumerate(bands):
            r = R * (1 - .035 * k)
            P = []
            for j in range(4):
                d = math.radians(d0 + (d1 - d0) * j / 3)
                q = r * (1.02 if j == 3 else 1)
                P.append([c + axis * math.cos(d) * q * squash + (s * math.cos(a) + u * math.sin(a)) * max(math.sin(d), .02) * q for a in (2 * math.pi * i / n for i in range(n))])
                for q in P[-1]:
                    if q.z < c.z:
                        q.z = c.z + (q.z - c.z) * drop
            self.add(self.grid(name, P, m), bones)
            if trim:
                self.cord(P[-1], .0035, trim, bones)

    def torso(self, name, z0, top, gap, m, trim=None, keel=0.0, rows=9, n=30, flange=.01, bones=("spine", "chest"), hem=True, hides=False):
        """top(angle) gives the height of the upper edge: high at the front and back, low under the arms."""
        T = self.tree(TORSO)
        zs = [z0 + (max(top(0), top(math.pi)) - z0) * j / (rows - 1) for j in range(rows)]
        C, R = [], []
        for z in zs:
            c, r, D = self.section(T, Vector((0, self.at("spine").y, z)), Vector((1, 0, 0)), Vector((0, -1, 0)), n, .45)
            c.x = 0
            C.append(c)
            R.append(r + gap)
        R = np.array(R)
        R = (R + np.roll(R[:, ::-1], 1, 1)) / 2             # the same left and right
        # Above the armpits the arms would widen the plate: keep the chest width there.
        pit = max((j for j in range(rows) if zs[j] < top(math.pi / 2)), default=rows - 1)
        for i in range(n):
            if abs(math.sin(2 * math.pi * i / n)) > .55:
                R[pit:, i] = np.minimum(R[pit:, i], R[pit, i])
        R = self.even(R, 2)
        for i in range(n):
            a = min(i, n - i) * 2 * math.pi / n
            R[:, i] += keel * math.exp(-(a / .28) ** 2) * np.sin(np.linspace(.35, 2.6, rows))
        R[0] += flange
        P = []
        for j in range(rows):
            row = []
            for i in range(n):
                a = 2 * math.pi * i / n
                z = z0 + (top(min(a, 2 * math.pi - a)) - z0) * j / (rows - 1)
                f = np.interp(z, zs, range(rows))
                k = min(int(f), rows - 2)
                q = f - k
                p = C[k].lerp(C[k + 1], q) + D[i] * float(R[k, i] * (1 - q) + R[k + 1, i] * q)
                p.z = z
                row.append(p)
            P.append(row)
        self.tuck(C, zs, R, z0, top, n)
        if hides:
            H = self.H

            def inside(v):
                a = math.atan2(v.x, C[0].y - v.y) % (2 * math.pi)
                a = min(a, 2 * math.pi - a)
                return z0 + .035 * H < v.z < top(a) - .055 * H and abs(v.x) < abs(self.at("upper_arm.L").x) - .012 * H
            self.hide("shirt", inside)
        self.add(self.grid(name, P, m), list(bones))
        if trim and hem:
            self.cord(P[0], .004, trim, list(bones))
            self.cord(P[-1], .004, trim, list(bones))
        return P

    def hide(self, name, inside):
        """Remove cloth that lies completely under another layer: it could only poke through."""
        for o in self.parts:
            if o.name.split(".")[0] != name:
                continue
            bm = bmesh.new()
            bm.from_mesh(o.data)
            gone = [f for f in bm.faces if all(inside(v.co) for v in f.verts)]
            bmesh.ops.delete(bm, geom=gone, context="FACES")
            bm.to_mesh(o.data)
            bm.free()

    def tuck(self, C, zs, R, z0, top, n):
        """Pull the shirt under a plate, so no cloth pokes through it."""
        for o in self.parts:
            if o.name.split(".")[0] != "shirt":
                continue
            names = [g.name for g in o.vertex_groups]
            for v in o.data.vertices:
                if sum(g.weight for g in v.groups if names[g.group].startswith(("upper_arm", "forearm"))) > .85:
                    continue
                f = np.interp(v.co.z, zs, range(len(zs)))
                k = min(int(f), len(zs) - 2)
                c = C[k].lerp(C[k + 1], f - k)
                dx, dy = v.co.x - c.x, v.co.y - c.y
                a = math.atan2(dx, -dy) % (2 * math.pi)
                if not z0 < v.co.z < top(min(a, 2 * math.pi - a)) + .012:
                    continue
                i = a / (2 * math.pi) * n
                i0 = int(i) % n
                w = i - int(i)
                r = (R[k, i0] * (1 - w) + R[k, (i0 + 1) % n] * w) * (1 - f + k) + (R[k + 1, i0] * (1 - w) + R[k + 1, (i0 + 1) % n] * w) * (f - k) - .009
                have = math.hypot(dx, dy)
                if have > r:
                    v.co.x, v.co.y = c.x + dx * r / have, c.y + dy * r / have

    def skirt(self, name, z0, z1, gap, flare, m, trim=None, rows=8, n=48, folds=.012, open_front=0.0, bones=None, hem=.004, live=False):
        """live: real cloth (rig.drape). live=(top, down): that many rows stay on the hips, then one bone every `down` rows."""
        legs = {"hips", "thigh.L", "thigh.R", "shin.L", "shin.R"}
        T = self.tree(legs | {"spine"})
        C, R = [], []
        zs = [z0 + (z1 - z0) * j / (rows - 1) for j in range(rows)]
        for z in zs:
            c, r, D = self.section(T, Vector((0, C[-1].y if C else self.at("hips").y, z)), Vector((1, 0, 0)), Vector((0, -1, 0)), n, .5, fixed=bool(C))
            C.append(Vector((0, c.y, z)))
            R.append(r + gap)
        R = np.array(R)
        R = (R + np.roll(R[:, ::-1], 1, 1)) / 2
        for j in range(1, rows):                              # cloth hangs: never narrower than above
            R[j] = np.maximum(R[j], R[j - 1] * .995)
        R = self.even(R, 14)
        clear = R.copy()                                      # folds may not cut into what is underneath
        t = np.linspace(0, 1, rows)[:, None]
        a = 2 * math.pi * np.arange(n) / n
        R = R * (1 + flare * t) + folds * t ** .7 * (np.sin(a * 9 + .7) + .6 * np.sin(a * 14 + 2) - .3)[None]
        R = np.maximum(R, clear)
        cols = [i for i in range(n)]
        P = [[C[j] + D[i] * float(R[j, i]) for i in cols] for j in range(rows)]
        hx = abs(self.at("thigh.L").x)

        def w(v):
            crotch, knee = self.at("thigh.L").z, self.at("shin.L").z
            k = max(0, min(1, (crotch + .03 * self.H - v.z) / (.12 * self.H)))
            k = k * k * (3 - 2 * k) * .97
            l = max(0, min(1, .5 + v.x / (hx * 1.7)))
            m = max(0, min(.6, (knee + .04 * self.H - v.z) / (.2 * self.H)))      # long robes give way to the calves
            w = {"hips": 1 - k + .001, "thigh.L": k * l * (1 - m), "thigh.R": k * (1 - l) * (1 - m)}
            return w | ({"shin.L": k * l * m, "shin.R": k * (1 - l) * m} if m else {})
        if live:
            top, down = ((rows - 1) % 3, 3) if live is True else live
            bones = cloth(self.arm, P, top, (down, n // (8 if self.mobile else 12)), "skirt")
        self.last = P, bones or w
        self.add(self.grid(name, P, m, thick=.005, full=True), bones or w)
        if trim:
            self.cord(P[-1], .0045, trim, bones or w)
        return P

    def cape(self, length, m, trim, hood=False):
        """Hangs from the shoulders behind the arms and rests on whatever is worn."""
        T = self.tree(TORSO | {"neck", "upper_arm.L", "upper_arm.R", "thigh.L", "thigh.R"})
        nk, H = self.at("neck"), self.H
        n, over, fall = 25, 6, 12
        zend = nk.z - length
        c = Vector((0, nk.y + .012 * H, 0))
        ang = [(2 * i / (n - 1) - 1) * math.radians(78) for i in range(n)]
        out = [Vector((math.sin(a), math.cos(a), 0)) for a in ang]
        R = []
        for d in out:                                          # how far the back, belt and hips stick out
            r = [.07 * H]
            for k in range(14):
                z = nk.z - .05 * H - k * .03 * H
                hit = T.ray_cast(Vector((c.x, c.y, z)) + d * .6, -d, .6)[0]
                if hit:
                    r.append((Vector((hit.x, hit.y, 0)) - c).dot(d))
            R.append(max(r) + .016)
        R = np.array(R)
        R = (R + R[::-1]) / 2
        for _ in range(6):
            q = np.pad(R, 1, mode="edge")
            R = np.maximum(R, (q[:-2] + q[2:] + 2 * q[1:-1]) / 4)
        r0 = .058 * H
        A = np.zeros((over + fall, n, 3))
        for i, d in enumerate(out):
            zs = []
            for j in range(over):
                s = j / (over - 1)
                r = r0 + (R[i] - r0) * math.sin(s * math.pi / 2)
                hit = T.ray_cast(c + d * r + Vector((0, 0, nk.z + .08 * H)), Vector((0, 0, -1)), .30 * H)[0]
                zs.append(hit.z + .014 if hit else None)
                A[j, i, :2] = (c + d * r)[:2]
            z = zs[0] or nk.z
            for j in range(over):
                s = j / (over - 1)
                want = z if j == 0 else A[j - 1, i, 2] - .035 * H * s ** 1.5
                A[j, i, 2] = max(want, zs[j]) if zs[j] and zs[j] > want else want
        for _ in range(3):
            A[1:over, 1:-1, 2] = np.maximum(A[1:over, 1:-1, 2], (A[1:over, 2:, 2] + A[1:over, :-2, 2]) / 2)
        u = np.linspace(-1, 1, n)
        for j in range(fall):
            s = (j + 1) / fall
            fold = s ** .7 * (.022 * H * np.cos(u * 15 + .4) + .010 * H * np.sin(u * 27))
            r = R * (1 + .10 * s) + fold + s ** 1.2 * .05 * H * (1 - .6 * u ** 2)
            for i, d in enumerate(out):
                q = c + d * r[i]
                A[over + j, i] = (q.x, q.y, A[over - 1, i, 2] + (zend - A[over - 1, i, 2]) * s)
        P = [[Vector(q) for q in r] for r in A]
        w = cloth(self.arm, P, over - 1, (3, 4) if self.mobile else (2, 3))
        self.last = P, w
        self.add(self.grid("cape", P, m, closed=False, thick=.005, full=True), w)
        edge = [r[0] for r in P] + P[-1][1:-1] + [r[-1] for r in P[::-1]]
        if trim:
            self.cord(edge, .0045, trim, w, closed=False)
        return P

    def foot(self, s, m, trim, pieces):
        """Plates or one leather upper over the shoe, open at the sole."""
        a, b = self.at(f"foot.{s}"), self.at(f"foot.{s}", 1)
        T = self.tree({f"foot.{s}"})
        d = Vector((b.x - a.x, b.y - a.y, 0)).normalized()
        side = Vector((-d.y, d.x, 0))
        lo = min((v.co.y for o in self.extra for v in o.data.vertices if v.co.x * a.x > 0), default=b.y)
        L = abs(lo - a.y) * 1.0
        n, nv = 11, 13
        G = []
        for j in range(nv):
            c = Vector((a.x, a.y, .012)) + d * (L * (-.29 + 1.275 * j / (nv - 1)))
            row = []
            for i in range(n):
                q = math.pi * i / (n - 1)
                e = side * math.cos(q) + Vector((0, 0, 1)) * math.sin(q)
                hit = T.ray_cast(c + e * .16, -e, .16)[0]
                row.append((hit - c).dot(e) if hit else None)
            good = [r for r in row if r]
            G.append((c, [r or (sum(good) / len(good) if good else .02) for r in row]))
        R = np.array([g[1] for g in G])
        for _ in range(2):
            R = np.maximum(R, R * .5 + np.vstack([R[:1], R[:-1]]) * .25 + np.vstack([R[1:], R[-1:]]) * .25)
        step = (nv - 1) // pieces
        for k in range(pieces):
            P = []
            for j in range(k * step, (k + 1) * step + 1):
                g = .006 + (.004 if j == (k + 1) * step and pieces > 1 else 0)
                P.append([G[j][0] + (side * math.cos(q) + Vector((0, 0, 1)) * math.sin(q)) * (float(R[j, i]) + g) for i, q in enumerate(math.pi * i / (n - 1) for i in range(n))])
            if k == pieces - 1:                                # close the toe
                e = G[-1][0] + d * .012
                P.append([e + (q - G[-1][0]) * .45 for q in P[-1]])
            if k == 0:                                         # and the heel
                e = G[0][0] - d * .010
                P.insert(0, [e + (q - G[0][0]) * .45 for q in P[0]])
            self.add(self.grid("sabaton", P, m, closed=False), {f"foot.{s}": 1})
            if trim:
                self.cord(P[-1], .0028, trim, {f"foot.{s}": 1}, closed=False)

    def bake(self, name, path, size):
        hidden = [o for o in bpy.context.scene.objects if o.type == "MESH" and o not in self.parts and not o.hide_render]
        for o in hidden:
            o.hide_render = True
        ob = x.bake(name, self.parts, path, size=size, samples=16)
        for o in hidden:
            o.hide_render = False
        return ob


def cloth(arm, P, top, every=(2, 3), tag="cape"):
    """A net of bones cape<column>_<row> for a hanging sheet P[row][column]; rows above `top` stay on the chest.

    tag="skirt": a closed ring around the legs that hangs from the hips.

    Returns the function that ties any point near the sheet to the net. rig.drape() moves it as real cloth.
    """
    down, side = every
    ring, base = tag == "skirt", "hips" if tag == "skirt" else "chest"
    flat = np.array([[tuple(q) for q in r] for r in P])
    for _ in range(6):                                                # the net follows the sheet, not its small folds
        if ring:
            flat = (np.roll(flat, 1, 1) + 2 * flat + np.roll(flat, -1, 1)) / 4
        else:
            flat[:, 1:-1] = (flat[:, :-2] + 2 * flat[:, 1:-1] + flat[:, 2:]) / 4
    net = [[Vector(q) for q in r[::side]] for r in flat[top::down]]
    rows, cols = len(net) - 1, len(net[0])
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    E = arm.data.edit_bones
    for c in range(cols):
        up = E[base]
        for r in range(rows):
            b = E.new(f"{tag}{c}_{r + 1}")
            b.head, b.tail = net[r][c], net[r + 1][c]
            b.align_roll((0, -1, 0))
            b.parent, b.use_connect = up, r > 0
            up = b
    bpy.ops.object.mode_set(mode="OBJECT")
    for c in range(cols):
        for r in range(rows):
            arm.pose.bones[f"{tag}{c}_{r + 1}"].rotation_mode = "QUATERNION"
    fine, at = 4, []
    if ring:
        P, cols = [[*r, r[0]] for r in P], cols + 1
    for j in range((len(P) - 1) * fine + 1):
        for i in range((len(P[0]) - 1) * fine + 1):
            y, x = min(j // fine, len(P) - 2), min(i // fine, len(P[0]) - 2)
            v, u = j / fine - y, i / fine - x
            at.append((P[y][x].lerp(P[y][x + 1], u).lerp(P[y + 1][x].lerp(P[y + 1][x + 1], u), v), (j / fine - top) / down, i / fine / side))
    tree = KDTree(len(at))
    for i, q in enumerate(at):
        tree.insert(q[0], i)
    tree.balance()

    def w(v):
        _, t, u = at[tree.find(v)[1]]
        c = min(int(u), cols - 2)
        r = max(-1, min(rows - 1, math.floor(t)))                    # -1: still on the chest
        f = t - r
        k = f - .5                                                    # soft bend around every row of the net
        o = r + (1 if k > 0 else -1)
        k = max(0.0, abs(k) - .1) / .8 if -1 <= o < rows else 0.0
        out = {}
        for b, q in ((r, 1 - k), (o, k)):
            for cc, z in ((c, 1 - u + c), (c + 1, u - c)):
                n = base if b < 0 else f"{tag}{cc % (cols - 1) if ring else cc}_{b + 1}"
                out[n] = out.get(n, 0) + q * z
        return out
    return w


def dress(base, arm, style, colors, path, name, size=2048, extra=(), mobile=False):
    """Build the outfit. Returns (object, skin vertices it hides)."""
    c = dict(STYLES[style], **(colors or {}))
    t = Tailor(base, arm, c, extra)
    t.mobile = mobile                                                 # fewer cloth bones
    H = t.H
    z = t.co[:, 2]
    hip, chest, neck = t.at("hips"), t.at("chest"), t.at("neck")
    waist = hip.z + (neck.z - hip.z) * .22
    hands = np.array([b.startswith(HAND) for b in t.bone])
    feet = np.char.startswith(t.bone.astype(str), "foot")
    head = np.isin(t.bone, ["head", "neck"]) | ((z > neck.z - .012 * H) & (np.abs(t.co[:, 0]) < .044 * H))
    wrist = np.zeros(len(z), bool)
    for s in "LR":
        a, b = t.at(f"forearm.{s}"), t.at(f"hand.{s}")
        d = b - a
        k = (t.co - np.array(a)) @ np.array(d) / d.length_squared
        wrist |= (t.bone == f"forearm.{s}") & (k > .97)
    upper = ~hands & ~feet & ~head & ~wrist & ~np.char.startswith(t.bone.astype(str), "shin") & ~(np.char.startswith(t.bone.astype(str), "thigh") & (z < hip.z - .03 * H))
    lower = ~hands & ~feet & ~np.isin(t.bone, ["head", "neck", "chest", "shoulder.L", "shoulder.R", "upper_arm.L", "upper_arm.R", "forearm.L", "forearm.R"]) & (z < waist + .02 * H)
    gone = set(t.shell("breeches", lower, c.get("loose", .006), 12, "pants", c.get("puff"))) | set(t.shell("shirt", upper, c.get("fit", .010), 14, "cloth", c.get("puff")))

    pit = t.at("upper_arm.L").z - .045 * H

    def top(front, back):
        def f(a):
            side = math.exp(-((a - math.pi / 2) / .62) ** 4)
            return (front if a < math.pi / 2 else back) * (1 - side) + pit * side
        return f
    both = lambda s: {f"upper_arm.{s}": .6, f"shoulder.{s}": .4}

    if style in outfits.MORE:
        z_ = types.SimpleNamespace(H=H, waist=waist, hip=hip.z, neck=neck.z, knee=t.at("shin.L").z, top=top)
        t.cowl, t.gorget = (lambda m: _cowl(t, m)), (lambda m, trim: _gorget(t, m, trim))
        gone |= set(outfits.MORE[style][1](t, z_) or ())
        return t.bake(name, path, size), gone
    if style == "knight":
        for s in "LR":
            t.limb("cuisse", f"thigh.{s}", .60, .88, .012, "metal", "trim")
        t.skirt("tabard", waist, t.at("shin.L").z + .07 * H, .015, .10, "cloth", "trim", rows=9, live=(2, 2))
        hipb = {"hips": 1}
        for i in range(2):
            t.skirt("fauld", waist - .015 * H - i * .035 * H, waist - .065 * H - i * .035 * H, .016 - .004 * i, .05, "metal", "trim", rows=3, n=30, folds=0, bones=hipb)
        P = t.torso("breastplate", waist - .005 * H, top(neck.z - .022 * H, neck.z - .012 * H), .012, "metal", "trim", keel=.016, hem=False, hides=True)
        t.torso("belt", waist - .02 * H, lambda a: waist + .006 * H, .018, "leather", rows=3, n=30, flange=0, bones=("hips", "spine"))
        f = min((p for r in P[:1] for p in r), key=lambda p: p.y)
        t.add(kit.box("buckle", (.05, .012, .045), (0, f.y - .019, waist - .033 * H), m=t.mat("trim"), bevel=.005, segs=2), {"hips": .5, "spine": .5})
        for s, sg in (("L", 1), ("R", -1)):
            t.limb("rerebrace", f"upper_arm.{s}", .42, .86, .010, "metal", "trim", rows=4)
            t.limb("vambrace", f"forearm.{s}", .20, .93, .010, "metal", "trim")
            t.foot(s, "metal", "trim", 4)
            t.limb("greave", f"shin.{s}", .14, .90, .011, "metal", "trim", rows=7)
            a, e, k = t.at(f"upper_arm.{s}"), t.at(f"forearm.{s}"), t.at(f"shin.{s}")
            T = t.tree({f"upper_arm.{s}", f"shoulder.{s}"})
            c0 = a + Vector((-sg * .004 * H, 0, -.012 * H))
            ax = Vector((sg, 0, 1.0)).normalized()
            hit = T.ray_cast(c0 + ax * .25, -ax, .25)[0]
            r = max(.050 * H, (hit - c0).length + .010)
            t.dome("pauldron", c0, ax, r, [(0, 52), (47, 80), (75, 106)], "metal", "trim", both(s), n=18, drop=1.35)
            t.dome("couter", e + Vector((0, .004 * H, 0)), Vector((sg * .35, 1, .1)), .036 * H, [(0, 78)], "metal", "trim", {f"upper_arm.{s}": .5, f"forearm.{s}": .5}, n=12)
            t.dome("poleyn", k + Vector((0, -.008 * H, 0)), Vector((0, -1, .05)), .040 * H, [(0, 50), (45, 82)], "metal", "trim", {f"thigh.{s}": .5, f"shin.{s}": .5}, n=12)
        t.gorget("metal", "trim")
    elif style == "ranger":
        t.skirt("tunic", waist, t.at("shin.L").z + .11 * H, .006, .12, "cloth", None, live=True)
        P = t.torso("jerkin", waist - .045 * H, top(neck.z - .045 * H, neck.z - .02 * H), .010, "leather", None, flange=.012, bones=("hips", "spine", "chest"), hides=True)
        t.cord(P[0], .0035, "trim", ["hips", "spine"])
        t.cord(P[-1], .0035, "leather", ["chest"])
        mid = [r[0] for r in P]
        for q in range(1, 8):
            j = q * (len(mid) - 1) / 8
            p = mid[int(j)].lerp(mid[min(int(j) + 1, len(mid) - 1)], j % 1)
            for sg in (-1, 1):
                t.add(kit.tube("lace", [p + Vector((-.016 * sg, -.007, -.010)), p + Vector((0, -.011, 0)), p + Vector((.016 * sg, -.007, .010))], .0018, t.mat("trim"), 5), ["hips", "spine", "chest"])
        B = t.torso("belt", waist - .012 * H, lambda a: waist + .010 * H, .010, "leather", rows=3, n=30, flange=0, bones=("hips", "spine"))
        t.add(kit.box("buckle", (.042, .010, .044), (0, B[1][0].y - .005, waist - .022), m=t.mat("metal"), bevel=.004, segs=2), {"hips": .5, "spine": .5})
        for i, sz in ((9, .075), (22, .062)):
            p = B[1][i]
            o = Vector((p.x, p.y, 0)).normalized()
            t.add(kit.box("pouch", (sz, .036, sz), (p.x + o.x * .018, p.y + o.y * .018, waist - .05 * H), (0, 0, math.degrees(math.atan2(o.y, o.x)) + 90), t.mat("leather"), .010, 2), {"hips": 1})
        for s, sg in (("L", 1), ("R", -1)):
            t.limb("bracer", f"forearm.{s}", .30, .94, .008, "leather", "trim", rows=6)
            t.foot(s, "leather", None, 1)
            t.limb("boot", f"shin.{s}", .22, .97, .010, "leather", None, rows=7, flare=.010)
    else:
        t.skirt("robe", waist, .035 * H, .008, .30, "cloth", "trim", rows=10, folds=.02, live=True)       # rows - 1 = 3 x 3: hangs from the waist, above the hip joints
        t.hide("breeches", lambda v: v.z > hip.z - .31 * H)
        t.hide("shirt", lambda v: v.z < waist - .02 * H and abs(v.x) < .13 * H)
        t.skirt("sash", waist + .012 * H, waist - .012 * H, .008, 0, "leather", None, rows=3, n=36, folds=0, bones={"hips": .6, "spine": .4})
        P = t.torso("mantle", waist + .02 * H, top(neck.z - .03 * H, neck.z - .012 * H), .009, "cape", "trim", flange=.008)
        for s, sg in (("L", 1), ("R", -1)):
            t.foot(s, "leather", None, 1)
            t.limb("sleeve", f"forearm.{s}", .02, .98, .014, "cloth", None, rows=7, n=18, flare=0, shape=None)
            sl = t.parts[-1]
            a, b = t.at(f"forearm.{s}"), t.at(f"hand.{s}")
            for v in sl.data.vertices:              # opens towards the hand and hangs a little
                k = max(0, min(1, (v.co - a).dot(b - a) / (b - a).length_squared))
                c0 = a.lerp(b, k)
                v.co = c0 + (v.co - c0) * (1 + .75 * k ** 2) + Vector((0, .012, -.03)) * k ** 2
            sl.modifiers.new("s", "SOLIDIFY").thickness = .004
            kit.apply_modifiers(sl)
    if c.get("cape"):
        P = t.cape(neck.z - .10 * H, "cape", "trim" if style != "ranger" else None)
        if style == "knight":
            for i in (0, -1):
                p = P[0][i]
                t.add(kit.ball("clasp", (.045, .030, .045), p + Vector((0, -.006, .002)), m=t.mat("trim"), sides=12), {"chest": 1})
    if style != "knight":
        t.cowl("cape")
    return t.bake(name, path, size), gone


def _gorget(self, m, trim):
    n, nk, H = 22, self.at("neck"), self.H
    T = self.tree(TORSO | {"neck"})
    ax = (self.at("neck", 1) - nk).normalized()
    P = []
    for j, (h, g) in enumerate(((-.026, .046), (-.004, .017), (.016, .012), (.032, .016))):
        c, r, D = self.section(T, nk + ax * h * H, Vector((1, 0, 0)), Vector((0, -1, 0)), n, .11)
        r = self.even(np.array([r]), 5)[0]
        r = np.minimum(r, .080 * H)
        P.append([c + D[i] * float(r[i] + g) + Vector((0, 0, -.010 * H * math.cos(2 * math.pi * i / n) if j == 3 else 0)) for i in range(n)])
    self.add(self.grid("gorget", P, m), {"chest": .75, "neck": .25})
    self.cord(P[-1], .0038, trim, {"chest": .75, "neck": .25})


def _cowl(self, m):
    """A hood lying on the shoulders: soft rolls around the neck and a loose bag behind."""
    n, nk, H = 30, self.at("neck"), self.H
    T = self.tree(TORSO | {"neck", "upper_arm.L", "upper_arm.R"})
    rng = np.random.default_rng(3)
    P = []
    prof = [(.058, .050), (.046, .038), (.048, .022), (.060, .014), (.074, .004), (.088, -.012), (.104, -.034)]
    for j, (r, h) in enumerate(prof):
        row = []
        for i in range(n):
            a = 2 * math.pi * i / n
            back = (1 - math.cos(a)) / 2
            d = Vector((math.sin(a), -math.cos(a), 0))
            q = r * (1 + .10 * back) + .004 * math.sin(a * 5 + j) + .003 * rng.normal()
            p = Vector((0, nk.y + .012 * H * back, nk.z)) + d * q * H + Vector((0, 0, (h - .020 * (1 - back) + .012 * back) * H))
            hit = T.ray_cast(p + Vector((0, 0, .2)), Vector((0, 0, -1)), .5)[0]
            if j > 2 and hit and p.z < hit.z + .012:
                p.z = hit.z + .012
            row.append(p)
        P.append(row)
    A = np.array(P)
    for _ in range(4):
        z = A[..., 2].copy()
        A = A * .5 + (np.roll(A, 1, 1) + np.roll(A, -1, 1)) * .25
        A[..., 2] = np.maximum(A[..., 2], z - .004)
    P = [[Vector(q) for q in r] for r in A]
    self.add(self.grid("cowl", P, m, thick=.006, full=True), {"chest": .85, "neck": .15})


Tailor.gorget, Tailor.cowl = _gorget, _cowl
