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


def lathe(name, profile, loc=(0, 0, 0), rot=(0, 0, 0), m=None, sides=12, bevel=0.0, segs=1, smooth=None):
    """Spin (radius, z) points around Z: towers, bottles, columns, wheels."""
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        if r < 1e-6:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / sides),
                                        r * math.sin(2 * math.pi * i / sides), z))
                          for i in range(sides)])
    for a, b in zip(rings, rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            vs = [a[i % len(a)], a[j % len(a)], b[j % len(b)], b[i % len(b)]]
            vs = list(dict.fromkeys(vs))
            if len(vs) > 2:
                bm.faces.new(vs)
    for ring in (rings[0], rings[-1]):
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

def atlas(obs, png_path, name="Palette"):
    """Replace all flat colors with ONE material and a tiny palette texture.

    Keeps a model at a single draw call in Unity. Emissive materials stay separate.
    Roughness and metallic are averaged away, so call this only for flat-color styles.
    """
    used = []
    for ob in obs:
        for x in ob.data.materials:
            if x and not x.get("emit") and x not in used:
                used.append(x)
    n = max(1, math.ceil(math.sqrt(len(used))))
    px = n * 8
    img = bpy.data.images.new(name, px, px)
    buf = [0.5, 0.5, 0.5, 1.0] * (px * px)
    for i, x in enumerate(used):
        h = x["hex"].lstrip("#")
        rgb = [int(h[k:k + 2], 16) / 255 for k in (0, 2, 4)]
        for yy in range(8):
            for xx in range(8):
                o = 4 * ((i // n * 8 + yy) * px + i % n * 8 + xx)
                buf[o:o + 3] = rgb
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
    for ob in obs:
        me = ob.data
        old = list(me.materials)
        uv = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
        keep = [x for x in old if x and x.get("emit")]
        idx = []
        for p in me.polygons:
            x = old[p.material_index] if old else None
            idx.append(1 + keep.index(x) if x in keep else 0)
            if x in used:
                i = used.index(x)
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


def export_fbx(path, obs=None):
    """FBX with Unity-friendly axes, no leaf bones, one clip per action."""
    bpy.ops.object.select_all(action="DESELECT")
    for ob in obs or [o for o in bpy.context.scene.objects if o.type in {"MESH", "ARMATURE", "EMPTY"}]:
        ob.select_set(True)
    has_rig = any(o.type == "ARMATURE" for o in bpy.context.selected_objects)
    bpy.ops.export_scene.fbx(
        filepath=os.path.abspath(path), use_selection=True, apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z", axis_up="Y", bake_space_transform=not has_rig,
        mesh_smooth_type="FACE", add_leaf_bones=False, use_armature_deform_only=True,
        bake_anim=has_rig, bake_anim_use_all_actions=has_rig, bake_anim_use_nla_strips=False,
        bake_anim_simplify_factor=0.0, path_mode="COPY", embed_textures=True)
    print("EXPORTED", os.path.abspath(path), os.path.getsize(path), "bytes")
