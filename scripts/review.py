"""Render one contact sheet to look at. Never saves the .blend.

blender -b model.blend --python review.py -- --out sheet.png
blender -b anim.blend  --python review.py -- --out walk.png --views side,front --frames 1,5,9,13,17,21,25,29
Options: --views hero,front,side,back,rear,top,clay,silhouette   --size 480   --cols 4
         --action NAME   --focus OBJECT   (zoom on one part)
"""
import argparse
import math
import os
import sys
import tempfile

import bpy
import numpy as np
from mathutils import Vector

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--views", default="hero,front,side,back,rear,top,clay,silhouette")
ap.add_argument("--frames", default="")
ap.add_argument("--size", type=int, default=480)
ap.add_argument("--cols", type=int, default=4)
ap.add_argument("--action", default="")
ap.add_argument("--focus", default="")
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])

DIRS = {"hero": (-0.75, -1, 0.55), "front": (0, -1, 0), "side": (1, 0, 0), "back": (0, 1, 0),
        "rear": (0.75, 1, 0.55), "top": (0, -0.001, 1), "clay": (-0.75, -1, 0.55), "silhouette": (-0.75, -1, 0.55)}
sc = bpy.context.scene
if a.action:
    act = bpy.data.actions[a.action]
    for o in sc.objects:
        if o.type == "ARMATURE":
            o.animation_data_create()
            o.animation_data.action = act
            if act.slots:
                o.animation_data.action_slot = act.slots[0]
frames = [int(f) for f in a.frames.split(",") if f] or [sc.frame_current]
subjects = [o for o in sc.objects if o.type in {"MESH", "CURVE", "FONT", "SURFACE", "META"} and not o.hide_render]
for o in sc.objects:
    if o.type == "LIGHT":
        o.hide_render = True
framed = [bpy.data.objects[a.focus]] if a.focus else subjects

# Same framing for every frame, so motion can be compared between tiles.
pts = []
for f in frames:
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    for o in framed:
        e = o.evaluated_get(dg)
        m = e.to_mesh()
        step = max(1, len(m.vertices) // 1500)
        pts += [e.matrix_world @ m.vertices[i].co for i in range(0, len(m.vertices), step)]
        e.to_mesh_clear()
lo = Vector([min(p[i] for p in pts) for i in range(3)])
hi = Vector([max(p[i] for p in pts) for i in range(3)])
mid, rad = (lo + hi) / 2, max((hi - lo).length / 2, 1e-3)

world = bpy.data.worlds.new("Review")
sc.world = world
if not world.node_tree:
    world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")


def sun(name, d, energy, color, soft):
    l = bpy.data.lights.new(name, "SUN")
    l.energy, l.color, l.angle = energy, color, math.radians(soft)
    o = bpy.data.objects.new(name, l)
    o.rotation_euler = (-Vector(d)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(o)
    return o


suns = [sun("rv_key", (-0.9, -0.6, 1.2), 3.0, (1, 0.95, 0.88), 4),
        sun("rv_fill", (1, -0.5, 0.4), 0.7, (0.8, 0.88, 1), 40),
        sun("rv_back", (0.3, 1, 0.6), 0.9, (0.9, 0.95, 1), 20)]


def flat(name, rgb, emit=False):
    m = bpy.data.materials.new(name)
    if not m.node_tree:
        m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = 0.9
    if emit:
        b.inputs["Specular IOR Level"].default_value = 0
    return m


clay, black = flat("rv_clay", (0.55, 0.55, 0.55)), flat("rv_black", (0, 0, 0), True)
me = bpy.data.meshes.new("rv_floor")
s = rad * 40
me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
me.materials.append(flat("rv_floor", (0.32, 0.33, 0.35)))
floor = bpy.data.objects.new("rv_floor", me)
floor.location = (mid.x, mid.y, min(lo.z, 0) - rad * 0.002)
sc.collection.objects.link(floor)

cam = bpy.data.objects.new("rv_cam", bpy.data.cameras.new("rv_cam"))
sc.collection.objects.link(cam)
sc.camera = cam
r = sc.render
r.engine = "BLENDER_EEVEE"
sc.eevee.taa_render_samples = 16
r.resolution_x = r.resolution_y = a.size
r.resolution_percentage = 100
r.image_settings.file_format = "PNG"
r.film_transparent = False
sc.view_settings.view_transform = "Standard"
sc.use_nodes = False if hasattr(sc, "use_nodes") else None

tiles, views = [], [v.strip() for v in a.views.split(",") if v.strip()]
tmp = tempfile.mkdtemp()
for v in views:
    d = Vector(DIRS[v]).normalized()
    persp = v in {"hero", "rear", "clay", "silhouette"}
    cam.data.type = "PERSP" if persp else "ORTHO"
    cam.data.lens = 60
    rot = (-d).to_track_quat("-Z", "Y")
    local = [rot.inverted() @ (p - mid) for p in pts]
    off = Vector([(max(p[i] for p in local) + min(p[i] for p in local)) / 2 for i in (0, 1)] + [0])
    local = [p - off for p in local]
    t = math.tan(cam.data.angle / 2) * 0.92
    dist = max(max(abs(p.x), abs(p.y)) / t + p.z for p in local) if persp else rad * 6
    cam.data.ortho_scale = 2.12 * max(max(abs(p.x), abs(p.y)) for p in local)
    cam.data.clip_start, cam.data.clip_end = rad * 0.01, rad * 100
    cam.location = mid + rot @ off + d * dist
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sil = v == "silhouette"
    bpy.context.view_layer.material_override = clay if v == "clay" else black if sil else None
    floor.hide_render = sil or v == "top"
    for o in suns:
        o.hide_render = sil
    bg.inputs["Color"].default_value = (1, 1, 1, 1) if sil else (0.55, 0.6, 0.68, 1)
    bg.inputs["Strength"].default_value = 1.0 if sil else 0.4
    for f in frames:
        sc.frame_set(f)
        r.filepath = os.path.join(tmp, f"{len(tiles)}.png")
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(r.filepath)
        buf = np.empty(a.size * a.size * 4, dtype=np.float32)
        im.pixels.foreach_get(buf)
        tiles.append((f"{v}@{f}" if a.frames else v, buf.reshape(a.size, a.size, 4)))

cols = min(a.cols, len(tiles))
rows = math.ceil(len(tiles) / cols)
gap, S = 4, a.size
sheet = np.ones((rows * (S + gap), cols * (S + gap), 4), dtype=np.float32)
for i, (_, t) in enumerate(tiles):
    y, x = (rows - 1 - i // cols) * (S + gap), i % cols * (S + gap)
    sheet[y:y + S, x:x + S] = t
out = bpy.data.images.new("sheet", sheet.shape[1], sheet.shape[0])
out.pixels.foreach_set(sheet.ravel())
out.filepath_raw = os.path.abspath(a.out)
out.file_format = "PNG"
out.save()
for i in range(rows):
    print("ROW", i + 1, "|", "  ".join(n for n, _ in tiles[i * cols:(i + 1) * cols]))
print("SHEET", os.path.abspath(a.out))
