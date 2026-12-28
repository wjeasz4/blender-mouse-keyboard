"""Building blocks for headless Blender modeling.

Import from a build script:
    import sys; sys.path.insert(0, r"<skill>/scripts"); import kit

Conventions: meters, Z up, the front faces -Y.
`loc` is the centre of the BASE of a part, so stacking is loc.z = previous top.
Geometry is real (bevels are baked in, scale is always 1).
"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def reset(fps=30):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.fps = fps
    s.unit_settings.system = "METRIC"


# ---------- materials ----------

def _linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def mat(name, hex_color, rough=0.8, metal=0.0, emit=0.0):
    """Material from an sRGB hex color such as '#8a5a3b'."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if not m.node_tree:
        m.use_nodes = True
    h = hex_color.lstrip("#")
    rgb = [_linear(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)] + [1.0]
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = rgb
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = rgb
        b.inputs["Emission Strength"].default_value = emit
    m.diffuse_color = rgb
    m["hex"] = "#" + h
    m["emit"] = emit
    return m


def glass(name="glass", hex_color="#9fc3cc", alpha=.32):
    """See-through material. Name ends in _glass, so the Unity importer makes it transparent."""
    m = mat(name if name.endswith("_glass") else name + "_glass", hex_color, .05)
    next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Alpha"].default_value = alpha
    m.surface_render_method = "BLENDED"
    m["clear"] = 1
    return m


def cut(ob, tools, op="DIFFERENCE", keep=False):
    """Boolean: DIFFERENCE cuts tools out of ob, INTERSECT keeps the common part, UNION welds. Closed shapes only."""
    for t in tools if isinstance(tools, (list, tuple)) else [tools]:
        for x in t.data.materials:                      # cut faces keep the material of the tool
            if x and x.name not in ob.data.materials:
                ob.data.materials.append(x)
        before = ob.data
        for solver in ("MANIFOLD", "EXACT"):            # the first is sturdier, the second also takes open shapes
            q = ob.modifiers.new("b", "BOOLEAN")
            try:
                q.operation, q.object, q.solver = op, t, solver
            except TypeError:                           # older Blender
                ob.modifiers.clear()
                continue
            ob = apply_modifiers(ob)
            if len(ob.data.polygons):
                break
            ob.data = before
        else:
            print(f"WARN cut: {ob.name} {op} {t.name} left nothing, do they touch?")
        if not keep:
            bpy.data.objects.remove(t)
    return ob


def part(name, obs, pivot=(0, 0, 0), parent=None):
    """Join obs into a part that moves on its own: a wheel, a door, a lid. pivot: the hub or hinge."""
    ob = join(name, obs if isinstance(obs, (list, tuple)) else [obs])
    p = Vector(pivot)
    ob.data.transform(Matrix.Translation(-p))
    if parent:
        ob.parent = parent
        ob.location = p - Vector(parent.get("pivot", (0, 0, 0)))
    else:
        ob.location = p
    ob["pivot"] = tuple(p)
    bpy.context.view_layer.update()
    return ob


# ---------- parts ----------

def _finish(bm, name, loc, rot, material, bevel=0.0, segs=1, smooth=None):
    if bevel > 0:
        edges = [e for e in bm.edges
                 if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(30)]
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=segs,
                        profile=0.5, affect="EDGES", clamp_overlap=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = Euler([math.radians(a) for a in rot])
    if material:
        me.materials.append(material)
    if smooth:
        shade(ob, smooth)
    return ob


def shade(ob, angle=35):
    """Smooth shading that keeps edges sharper than `angle` degrees crisp."""
    me = ob.data
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(angle))
    me.update()
    return ob


def box(name, size, loc=(0, 0, 0), rot=(0, 0, 0), m=None, bevel=0.0, segs=1, taper=1.0):
    """Box standing on `loc`. taper scales the top (0.8 = narrower top)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        k = taper if v.co.z > 0 else 1.0
        v.co = Vector((v.co.x * size[0] * k, v.co.y * size[1] * k, (v.co.z + 0.5) * size[2]))
    return _finish(bm, name, loc, rot, m, bevel, segs)


def lathe(name, profile, loc=(0, 0, 0), rot=(0, 0, 0), m=None, sides=12, bevel=0.0, segs=1, smooth=None, hole=False):
    """Spin (radius, z) points around Z: towers, bottles, columns. hole=True closes the outline on itself: rings, tyres, rims."""
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        if r < 1e-6:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / sides),
                                        r * math.sin(2 * math.pi * i / sides), z))
                          for i in range(sides)])
    for a, b in zip(rings, rings[1:] + rings[:1] if hole else rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            vs = [a[i % len(a)], a[j % len(a)], b[j % len(b)], b[i % len(b)]]
            vs = list(dict.fromkeys(vs))
            if len(vs) > 2:
                bm.faces.new(vs)
    for ring in () if hole else (rings[0], rings[-1]):
        if len(ring) > 2:
            bm.faces.new(ring)
    return _finish(bm, name, loc, rot, m, bevel, segs, smooth)


def cyl(name, r, h, loc=(0, 0, 0), rot=(0, 0, 0), m=None, sides=12, r_top=None, bevel=0.0, segs=1, smooth=None):
    top = r if r_top is None else r_top
    return lathe(name, [(r, 0), (top, h)], loc, rot, m, sides, bevel, segs, smooth)


def prism(name, outline, depth, loc=(0, 0, 0), rot=(0, 0, 0), m=None, bevel=0.0, segs=1):
    """Extrude an (x, z) outline along Y, centred on Y: gables, arches, blades, signs."""
    bm = bmesh.new()
    a = [bm.verts.new((x, -depth / 2, z)) for x, z in outline]
    b = [bm.verts.new((x, depth / 2, z)) for x, z in outline]
    bm.faces.new(a)
    bm.faces.new(b[::-1])
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    return _finish(bm, name, loc, rot, m, bevel, segs)


def frame(name, outer, inner, depth, loc=(0, 0, 0), rot=(0, 0, 0), m=None, bevel=0.0):
    """Hollow frame between two (x, z) outlines with the same point count.

    Use for window and door surrounds, so the glass or door can sit recessed inside.
    """
    bm = bmesh.new()
    loops = [[bm.verts.new((x, y, z)) for x, z in o]
             for o, y in ((outer, -depth / 2), (inner, -depth / 2), (inner, depth / 2), (outer, depth / 2))]
    n = len(outer)
    for a, b in zip(loops, loops[1:] + loops[:1]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    return _finish(bm, name, loc, rot, m, bevel)


def arch_outline(width, height, steps=6):
    """Door or window outline with a round top; use with prism()."""
    r = width / 2
    pts = [(-r, 0), (r, 0)]
    # The arc starts above the base, so no point is repeated.
    pts += [(r * math.cos(math.pi * i / steps), height - r + r * math.sin(math.pi * i / steps))
            for i in range(steps + 1)]
    return pts


def tube(name, points, r, m=None, sides=8, r_end=None, smooth=40):
    """Round tube through 3D points: rope, pipe, branch, handle, limb."""
    pts = [Vector(p) for p in points]
    bm = bmesh.new()
    rings, up = [], None
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        if up is None:
            up = d.orthogonal().normalized()
        up = (up - d * up.dot(d)).normalized()
        side = d.cross(up)
        k = r + ((r if r_end is None else r_end) - r) * i / (len(pts) - 1)
        rings.append([bm.verts.new(p + (up * math.cos(t) + side * math.sin(t)) * k)
                      for t in (2 * math.pi * s / sides for s in range(sides))])
    for a, b in zip(rings, rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    return _finish(bm, name, (0, 0, 0), (0, 0, 0), m, 0, 1, smooth)


def blob(name, size, loc=(0, 0, 0), rot=(0, 0, 0), m=None, detail=2, rough=0.12, seed=0, flat=True):
    """Irregular lump standing on `loc`: rocks, bushes, foliage, clouds."""
    rnd = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=0.5)
    for v in bm.verts:
        v.co *= 1 + rnd.uniform(-rough, rough)
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], (v.co.z + 0.5) * size[2]))
    return _finish(bm, name, loc, rot, m, smooth=None if flat else 60)


def _spline(pts, n):
    """Smooth curve through (x, y, z, r) points, resampled to n + 1 points."""
    p = [Vector(q) for q in pts]
    p = [p[0] * 2 - p[1]] + p + [p[-1] * 2 - p[-2]]
    out = []
    for i in range(n + 1):
        t = i / n * (len(pts) - 1)
        k = min(int(t), len(pts) - 2)
        t -= k
        a, b, c, d = p[k:k + 4]
        out.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out


def limb(name, points, m=None, sides=8, rings=8, flat=1.0, cap=0.5, smooth=60):
    """Organic tube through (x, y, z, radius) points with rounded ends.

    Arms, legs, tails, necks, horns, hair locks, roots. flat < 1 squashes the section.
    """
    pts = [Vector(q) for q in (_spline([(*p[:3], p[3]) if len(p) == 4 else p for p in map(tuple, points)], rings))]
    bm = bmesh.new()
    loops, up = [], None
    P = [Vector(p[:3]) for p in pts]
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        if up is None:
            up = Vector((0, 1, 0)) if abs(d.y) < 0.9 else Vector((0, 0, 1))
        up = (up - d * up.dot(d)).normalized()
        side = d.cross(up)
        r = max(pts[i][3], 1e-4)

        def loop(c, r):
            return [bm.verts.new(c + (up * math.cos(t) * flat + side * math.sin(t)) * r)
                    for t in (2 * math.pi * (s + 0.5) / sides for s in range(sides))]
        if i == 0 and cap:
            loops.append(loop(p - d * r * cap * 0.8, r * 0.55))
        loops.append(loop(p, r))
        if i == len(P) - 1 and cap:
            loops.append(loop(p + d * r * cap * 0.8, r * 0.55))
    for a, b in zip(loops, loops[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(loops[0])
    bm.faces.new(loops[-1])
    return _finish(bm, name, (0, 0, 0), (0, 0, 0), m, smooth=smooth)


def loft(name, rings, m=None, sides=12, power=2.4, loc=(0, 0, 0), rot=(0, 0, 0), smooth=50, hollow=0.0):
    """Stack of rounded sections: rings = [(x, y, z, half_width, half_depth), ...] bottom to top.

    Heads, torsos, skirts, boots, helmets, vases, cushions. power 2 = ellipse, 4 = almost a box.
    hollow > 0 leaves the ends open and gives the wall that thickness (skirts, hoods, cuffs).
    """
    bm = bmesh.new()

    def loop(x, y, z, a, b):
        out = []
        for s in range(sides):
            t = 2 * math.pi * (s + 0.5) / sides
            c, d = math.cos(t), math.sin(t)
            out.append(bm.verts.new((x + a * math.copysign(abs(c) ** (2 / power), c),
                                     y + b * math.copysign(abs(d) ** (2 / power), d), z)))
        return out
    loops = [loop(*r) for r in rings]
    if hollow:
        loops += [loop(x, y, z, max(a - hollow, 1e-3), max(b - hollow, 1e-3)) for x, y, z, a, b in reversed(rings)]
        loops.append(loops[0])
    for a, b in zip(loops, loops[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if not hollow:
        bm.faces.new(loops[0])
        bm.faces.new(loops[-1])
    return _finish(bm, name, loc, rot, m, smooth=smooth)


def ball(name, size, loc=(0, 0, 0), rot=(0, 0, 0), m=None, sides=10, smooth=60):
    """Smooth ellipsoid. Unlike other parts, loc is its CENTRE."""
    n = max(4, sides // 2 + 1)
    prof = [(0.5 * math.sin(math.pi * i / n), -0.5 * math.cos(math.pi * i / n)) for i in range(n + 1)]
    ob = lathe(name, [(max(r, 0), z) for r, z in prof], loc, rot, m, sides, smooth=smooth)
    ob.data.transform(Matrix.Diagonal((*size, 1)))
    if smooth:
        shade(ob, smooth)
    return ob


def apply_modifiers(ob):
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    ob.modifiers.clear()
    ob.data = me
    return ob


def _calm_borders(me, rounds):
    """Let faces adopt the material of their neighbourhood, which turns jagged color edges into lines."""
    at = {}
    for p in me.polygons:
        for v in p.vertices:
            at.setdefault(v, []).append(p.index)
    near = [{q for v in p.vertices for q in at[v]} for p in me.polygons]
    area = [p.area for p in me.polygons]
    idx = [p.material_index for p in me.polygons]
    for _ in range(rounds):
        new = []
        for i, ns in enumerate(near):
            score = {}
            for q in ns:
                score[idx[q]] = score.get(idx[q], 0) + area[q]
            best = max(score, key=score.get)
            new.append(best if score[best] > 1.15 * score.get(idx[i], 0) else idx[i])
        idx = new
    me.polygons.foreach_set("material_index", idx)


def _smooth_borders(me, rounds=12):
    """Slide the vertices between two colors along the surface until the border is a clean curve."""
    from mathutils.bvhtree import BVHTree
    side = {}
    for p in me.polygons:
        for e in p.edge_keys:
            side.setdefault(e, set()).add(p.material_index)
    near = {}
    for (a, b), s in side.items():
        if len(s) > 1:
            near.setdefault(a, []).append(b)
            near.setdefault(b, []).append(a)
    tree = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
    for _ in range(rounds):
        new = {i: me.vertices[i].co * .4 + (me.vertices[n[0]].co + me.vertices[n[1]].co) * .3 for i, n in near.items() if len(n) == 2}
        for i, co in new.items():
            me.vertices[i].co = tree.find_nearest(co)[0]


def fuse(name, obs, voxel=0.03, smooth=6, tris=2000, facet=False):
    """Melt overlapping parts into ONE organic surface, keeping each part's color.

    Build animals, creatures, faces, rocks or tree trunks from ball() and limb(), then fuse.
    voxel: detail size in meters. smooth: how softly parts flow together. tris: target count.
    """
    from mathutils.bvhtree import BVHTree
    src = join(name + "_src", obs)
    ref = src.data
    tree = BVHTree.FromPolygons([v.co for v in ref.vertices], [tuple(p.vertices) for p in ref.polygons])
    ob = bpy.data.objects.new(name, ref.copy())
    bpy.context.scene.collection.objects.link(ob)
    r = ob.modifiers.new("r", "REMESH")
    r.mode, r.voxel_size = "VOXEL", voxel
    s = ob.modifiers.new("s", "SMOOTH")
    s.factor, s.iterations = 0.5, smooth
    apply_modifiers(ob)
    n = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    if n > tris:
        d = ob.modifiers.new("d", "DECIMATE")
        d.ratio = tris / n
        apply_modifiers(ob)
    me = ob.data
    me.materials.clear()
    for x in ref.materials:
        me.materials.append(x)
    for p in me.polygons:
        _, _, i, _ = tree.find_nearest(p.center)
        p.material_index = ref.polygons[i].material_index
    _calm_borders(me, 4)
    _smooth_borders(me)
    if facet:
        me.polygons.foreach_set("use_smooth", [False] * len(me.polygons))
    else:
        shade(ob, 80)
    bpy.data.objects.remove(src)
    return ob


def shade_top(ob, materials, noise=0.12, seed=0):
    """Color faces dark to light by height and facing, like painted light. Great for foliage and rocks."""
    rnd = random.Random(seed)
    me = ob.data
    me.materials.clear()
    for x in materials:
        me.materials.append(x)
    zs = [v.co.z for v in me.vertices]
    lo, h = min(zs), max(max(zs) - min(zs), 1e-6)
    for p in me.polygons:
        k = 0.55 * (p.center.z - lo) / h + 0.45 * (p.normal.z * 0.5 + 0.5) + rnd.uniform(-noise, noise)
        p.material_index = min(len(materials) - 1, max(0, int(k * len(materials))))
    return ob


def foliage(name, size, loc=(0, 0, 0), materials=(), lumps=7, detail=2, seed=0):
    """Full, irregular crown or bush standing on loc, shaded from dark below to light on top."""
    rnd = random.Random(seed)
    parts = [blob("f", (size[0] * .8, size[1] * .8, size[2] * .85), (0, 0, size[2] * .08), detail=detail, rough=.09, seed=seed)]
    for i in range(lumps):
        a = 2 * math.pi * i / lumps + rnd.uniform(-.3, .3)
        k, z = rnd.uniform(.38, .55), rnd.uniform(.02, .5)
        q = rnd.uniform(.24, .33) * (1.1 - z * .5)
        parts.append(blob("f", (size[0] * k, size[1] * k, size[2] * k), (size[0] * q * math.cos(a), size[1] * q * math.sin(a), size[2] * z),
                          (0, 0, i * 47), detail=max(1, detail - 1), rough=.1, seed=seed + i))
    ob = join(name, parts)
    ob.data.transform(Matrix.Translation(Vector(loc)))
    return shade_top(ob, list(materials), seed=seed) if materials else ob


# ---------- arranging ----------

def jitter(ob, amount, seed=0):
    """Nudge vertices so hand-made or natural things are not machine-perfect."""
    rnd = random.Random(seed)
    for v in ob.data.vertices:
        v.co += Vector([rnd.uniform(-amount, amount) for _ in range(3)])
    return ob


def copy(ob, loc=None, rot=None, name=None):
    c = ob.copy()
    c.data = ob.data.copy()
    c.name = name or ob.name
    bpy.context.scene.collection.objects.link(c)
    if loc is not None:
        c.location = loc
    if rot is not None:
        c.rotation_euler = Euler([math.radians(a) for a in rot])
    return c


def ring(ob, count, radius, z=None, start=0.0):
    """Copies of ob around the Z axis, each turned to face outward. Removes the original."""
    out = []
    for i in range(count):
        a = math.radians(start) + 2 * math.pi * i / count
        c = copy(ob)
        c.location = (radius * math.cos(a), radius * math.sin(a), ob.location.z if z is None else z)
        c.rotation_euler = (Matrix.Rotation(a + math.pi / 2, 4, "Z") @ ob.rotation_euler.to_matrix().to_4x4()).to_euler()
        out.append(c)
    bpy.data.objects.remove(ob)
    return out


def mirror_x(ob, name=None):
    """Mirrored copy across the X = 0 plane."""
    c = copy(ob, name=name)
    bpy.context.view_layer.update()
    c.data.transform(Matrix.Scale(-1, 4, (1, 0, 0)) @ ob.matrix_world)
    c.data.flip_normals()
    c.matrix_world = Matrix.Identity(4)
    return c


def join(name, obs):
    """Merge parts into one object with its origin at the world origin."""
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    mats = []
    for ob in obs:
        tmp = ob.data.copy()
        tmp.transform(ob.matrix_world)
        if ob.matrix_world.determinant() < 0:
            tmp.flip_normals()
        first = len(bm.faces)
        bm.from_mesh(tmp)
        bm.faces.ensure_lookup_table()
        slots = list(ob.data.materials) or [None]
        for f in bm.faces[first:]:
            x = slots[min(f.material_index, len(slots) - 1)]
            if x not in mats:
                mats.append(x)
            f.material_index = mats.index(x)
        bpy.data.meshes.remove(tmp)
    bm.to_mesh(me)
    bm.free()
    for x in mats:
        me.materials.append(x)
    out = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(out)
    for ob in list(obs):
        bpy.data.objects.remove(ob)
    return out


def vary(ob, materials, seed=0, by="island"):
    """Randomly assign similar shades per connected piece (or per face)."""
    rnd = random.Random(seed)
    me = ob.data
    me.materials.clear()
    for x in materials:
        me.materials.append(x)
    bm = bmesh.new()
    bm.from_mesh(me)
    if by == "face":
        for f in bm.faces:
            f.material_index = rnd.randrange(len(materials))
    else:
        seen = set()
        for f in bm.faces:
            if f in seen:
                continue
            k, stack = rnd.randrange(len(materials)), [f]
            seen.add(f)
            while stack:
                g = stack.pop()
                g.material_index = k
                for e in g.edges:
                    for h in e.link_faces:
                        if h not in seen:
                            seen.add(h)
                            stack.append(h)
    bm.to_mesh(me)
    bm.free()
    return ob


# ---------- game output ----------

def atlas(obs, png_path, name="Palette", gloss=False):
    """Replace all flat colors with ONE material and a tiny palette texture.

    Keeps a model at a single draw call in Unity. Emissive materials stay separate.
    Roughness and metallic are averaged away, so call this only for flat-color styles, or use gloss=True:
    then <png_path without _palette>_mask.png carries them (paint, chrome, rubber). Transparent materials stay separate.
    """
    used = []
    for ob in obs:
        for x in ob.data.materials:
            if x and not x.get("emit") and not x.get("clear") and x not in used:
                used.append(x)
    look = lambda x: tuple(round(next(n for n in x.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs[s].default_value, 2) for s in ("Roughness", "Metallic")) if gloss else ()
    key = lambda x: (x["hex"].lower(), *look(x))
    tones = list(dict.fromkeys(key(x) for x in used))                  # the same color needs only one field
    n = max(1, math.ceil(math.sqrt(len(tones))))
    px = n * 8
    img = bpy.data.images.new(name, px, px)
    buf = [0.5, 0.5, 0.5, 1.0] * (px * px)
    glossy = [0.0, 1.0, 0.0, .2] * (px * px)
    for i, (h, *rm) in enumerate(tones):
        h = h.lstrip("#")
        rgb = [int(h[k:k + 2], 16) / 255 for k in (0, 2, 4)]
        for yy in range(8):
            for xx in range(8):
                o = 4 * ((i // n * 8 + yy) * px + i % n * 8 + xx)
                buf[o:o + 3] = rgb
                if rm:
                    glossy[o:o + 4] = rm[1], 1.0, 0.0, 1 - rm[0]
    img.pixels[:] = buf
    img.filepath_raw = os.path.abspath(png_path)
    img.file_format = "PNG"
    img.save()
    pal = bpy.data.materials.new(name)
    if not pal.node_tree:
        pal.use_nodes = True
    nodes, links = pal.node_tree.nodes, pal.node_tree.links
    bsdf = next(k for k in nodes if k.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = 0.8
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Closest"
    links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if gloss:
        stem = os.path.splitext(os.path.abspath(png_path))[0].removesuffix("_palette")
        pal.name = os.path.basename(stem) + "_baked"                   # the Unity importer finds the mask by this name
        mk = bpy.data.images.new(name + "_mask", px, px, alpha=True, is_data=True)
        mk.alpha_mode = "CHANNEL_PACKED"
        mk.pixels[:] = glossy
        mk.filepath_raw, mk.file_format = stem + "_mask.png", "PNG"
        mk.save()
        t2, sep, inv = nodes.new("ShaderNodeTexImage"), nodes.new("ShaderNodeSeparateColor"), nodes.new("ShaderNodeMath")
        t2.image, t2.interpolation, inv.operation = mk, "Closest", "SUBTRACT"
        inv.inputs[0].default_value = 1
        for a, z in ((t2.outputs[0], sep.inputs[0]), (sep.outputs[0], bsdf.inputs["Metallic"]), (t2.outputs["Alpha"], inv.inputs[1]), (inv.outputs[0], bsdf.inputs["Roughness"])):
            links.new(a, z)
    for ob in obs:
        me = ob.data
        old = list(me.materials)
        uv = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
        keep = [x for x in old if x and (x.get("emit") or x.get("clear"))]
        idx = []
        for p in me.polygons:
            x = old[p.material_index] if old else None
            idx.append(1 + keep.index(x) if x in keep else 0)
            if x in used:
                i = tones.index(key(x))
                for li in p.loop_indices:
                    uv.data[li].uv = ((i % n + 0.5) / n, (i // n + 0.5) / n)
        me.materials.clear()
        for x in [pal] + keep:
            me.materials.append(x)
        me.polygons.foreach_set("material_index", idx)
        me.update()
    return pal


def save(path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(path))
    print("SAVED", os.path.abspath(path))


def _strip_paths(path):
    """Overwrite the absolute folder the exporter stores in the file (it can contain a user name)."""
    raw = open(path, "rb").read()
    folder = os.path.dirname(os.path.abspath(path))
    for f in {folder, folder.replace("\\", "/"), folder.replace("/", "\\")}:
        b = f.encode("utf-8")
        raw = raw.replace(b, (b"./" * len(b))[:len(b) - 1] + b".")
    open(path, "wb").write(raw)


def export_fbx(path, obs=None, clips=True):
    """clips=False leaves the animations out: a character that borrows the clips of another one.

    FBX with Unity-friendly axes, no leaf bones, one clip per action.

    Textures stay separate files next to the FBX: Unity links them by name when both are
    copied into the same folder, but leaves embedded textures unassigned. Stripped paths also
    keep the user's folder names out of the file.
    """
    # Export the rest pose, otherwise the model stands in whatever frame was last shown.
    for o in bpy.context.scene.objects:
        if o.type == "ARMATURE":
            if o.animation_data:
                o.animation_data.action = None
            for pb in o.pose.bones:
                pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    for ob in obs or [o for o in bpy.context.scene.objects if o.type in {"MESH", "ARMATURE", "EMPTY"}]:
        ob.select_set(True)
    has_rig = any(o.type == "ARMATURE" for o in bpy.context.selected_objects)
    if has_rig:
        names = {b.name for o in bpy.context.selected_objects if o.type == "ARMATURE" for b in o.data.bones}
        with open(os.path.splitext(os.path.abspath(path))[0] + "_clips.txt", "w") as f:
            f.write("humanoid\n" if {"upper_arm.L", "thigh.L"} <= names else "generic\n")
            f.writelines(f"{x.name} {'loop' if x.use_cyclic else 'once'}\n" for x in bpy.data.actions if clips)
        # Unity shows the first clip as the model's default pose, so make that the rest pose.
        arm = next(o for o in bpy.context.selected_objects if o.type == "ARMATURE")
        rest = bpy.data.actions.new("0_Rest")
        arm.animation_data_create()
        arm.animation_data.action = rest
        for pb in arm.pose.bones:
            for ch in ("location", "rotation_quaternion"):
                pb.keyframe_insert(ch, frame=1)
                pb.keyframe_insert(ch, frame=2)
    bpy.ops.export_scene.fbx(
        filepath=os.path.abspath(path), use_selection=True, apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z", axis_up="Y", bake_space_transform=not has_rig,
        mesh_smooth_type="FACE", add_leaf_bones=False, use_armature_deform_only=True,
        bake_anim=has_rig, bake_anim_use_all_actions=has_rig and clips, bake_anim_use_nla_strips=False,
        bake_anim_simplify_factor=0.0, path_mode="STRIP", embed_textures=False)
    if has_rig:
        arm.animation_data.action = None
        bpy.data.actions.remove(rest)
    _strip_paths(path)
    print("EXPORTED", os.path.abspath(path), os.path.getsize(path), "bytes")
