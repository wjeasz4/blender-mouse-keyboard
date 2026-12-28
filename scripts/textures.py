"""Realistic materials: procedural wood, stone, metal, cloth and leather, baked to game textures.

    import textures as x
    oak = x.wood("oak", "#7a4f2c");  iron = x.metal("iron", "#6a6d72", rust=.4)
    chest = x.bake("Chest", parts, "chest", size=1024)     # instead of kit.join + kit.atlas

bake() writes chest_color.png, chest_normal.png and chest_mask.png (R metallic, G occlusion,
A smoothness, the layout Unity Standard and URP Lit use) and returns one object with one material.
Give parts real bevels (bevel=..., segs=2) and smooth shading; edge wear and dirt follow the shape.
"""
import math
import os
import random

import bpy
import numpy as np
from mathutils import Matrix, Vector

import kit


class _Nodes:
    def __init__(self, name, color):
        self.m = kit.mat(name, color)
        self.t = self.m.node_tree
        self.bsdf = next(n for n in self.t.nodes if n.type == "BSDF_PRINCIPLED")
        self.at = self.n("ShaderNodeAttribute", attribute_name="part_co").outputs["Vector"]
        self.rnd = self.n("ShaderNodeAttribute", attribute_name="part_rnd").outputs["Fac"]
        self.rgb = tuple(self.bsdf.inputs["Base Color"].default_value)

    def n(self, kind, inp=None, **kw):
        n = self.t.nodes.new(kind)
        for k, v in kw.items():
            setattr(n, k, v)
        for k, v in (inp or {}).items():
            if isinstance(v, bpy.types.NodeSocket):
                self.t.links.new(v, n.inputs[k])
            else:
                n.inputs[k].default_value = v
        return n

    def noise(self, scale, detail=6, rough=.6, distort=0.0, stretch=(1, 1, 1)):
        v = self.n("ShaderNodeMapping", {"Vector": self.at, "Scale": stretch}).outputs[0]
        return self.n("ShaderNodeTexNoise", {"Vector": v, "Scale": scale, "Detail": detail, "Roughness": rough, "Distortion": distort}).outputs["Fac"]

    def math(self, op, a, b=0.5, clamp=False):
        return self.n("ShaderNodeMath", {0: a, 1: b}, operation=op, use_clamp=clamp).outputs[0]

    def remap(self, v, a, b, c=0.0, d=1.0):
        return self.n("ShaderNodeMapRange", {"Value": v, "From Min": a, "From Max": b, "To Min": c, "To Max": d}).outputs[0]

    def mix(self, f, a, b, mode="MIX"):
        n = self.n("ShaderNodeMix", data_type="RGBA", blend_type=mode)
        fi, ai, bi = n.inputs[0], n.inputs[6], n.inputs[7]
        for s, v in ((fi, f), (ai, a), (bi, b)):
            if isinstance(v, bpy.types.NodeSocket):
                self.t.links.new(v, s)
            else:
                s.default_value = v
        return n.outputs[2]

    def tone(self, k, warm=0.0):
        """Base color made lighter (k > 1) or darker (k < 1)."""
        r, g, b, _ = self.rgb
        return (min(1, r * k * (1 + warm)), min(1, g * k), min(1, b * k * (1 - warm)), 1)

    def edges(self, radius=.012):
        """1 on convex edges, broken up by noise, 0 elsewhere."""
        bev = self.n("ShaderNodeBevel", {"Radius": radius}, samples=8).outputs[0]
        geo = self.n("ShaderNodeNewGeometry").outputs["Normal"]
        dot = self.n("ShaderNodeVectorMath", {0: bev, 1: geo}, operation="DOT_PRODUCT").outputs["Value"]
        e = self.remap(dot, .995, .9)
        occ = self.n("ShaderNodeAmbientOcclusion", {"Distance": .03}, samples=8).outputs["AO"]
        return self.math("MULTIPLY", self.math("MULTIPLY", e, self.remap(occ, .55, .9)), self.remap(self.noise(28), .38, .6))

    def dirt(self, dist=.12):
        """1 in corners and gaps."""
        ao = self.n("ShaderNodeAmbientOcclusion", {"Distance": dist}, samples=16).outputs["AO"]
        return self.math("MULTIPLY", self.remap(ao, .85, .25), self.remap(self.noise(9), .25, .6, .55, 1))

    def done(self, color, rough, metal, height, bump, dirt=.65, dirt_color=(.022, .016, .011, 1)):
        if dirt:
            d = self.math("MULTIPLY", self.dirt(), dirt)
            color = self.mix(d, color, dirt_color)
            rough = self.math("ADD", rough, self.math("MULTIPLY", d, .3), True)
        b = self.n("ShaderNodeBump", {"Height": height, "Distance": bump, "Strength": .9}).outputs[0]
        L = self.t.links
        L.new(color, self.bsdf.inputs["Base Color"])
        for s, v in (("Roughness", rough), ("Metallic", metal)):
            if isinstance(v, bpy.types.NodeSocket):
                L.new(v, self.bsdf.inputs[s])
            else:
                self.bsdf.inputs[s].default_value = v
        L.new(b, self.bsdf.inputs["Normal"])
        self.m["pbr"] = 1
        return self.m


def wood(name="wood", color="#7a4f2c", worn=.6, grain=1.0):
    """Planks and beams. Grain follows the longest side of each part."""
    q = _Nodes(name, color)
    g = q.noise(26 * grain, 8, .65, .6, (1, 1, .07))
    fine = q.noise(120 * grain, 4, .6, 0, (1, 1, .03))
    big = q.noise(3, 3, .5, 0, (1, 1, .3))
    c = q.mix(q.remap(g, .32, .68), q.tone(.38, .08), q.tone(1.25, .04))
    c = q.mix(q.remap(fine, .42, .58, .0, .45), c, q.tone(.3))
    c = q.mix(q.remap(big, .3, .7, 0, .4), c, q.tone(.55, -.05))
    c = q.mix(q.remap(q.rnd, 0, 1, 0, .4), c, q.tone(.5))
    e = q.math("MULTIPLY", q.edges(), worn)
    c = q.mix(e, c, q.tone(2.4, -.12))
    h = q.math("ADD", q.math("MULTIPLY", q.remap(g, .3, .55), .7), q.math("MULTIPLY", fine, .4))
    return q.done(c, q.remap(g, .3, .7, .85, .58), 0.0, h, .0035)


def stone(name="stone", color="#8a8780", moss=0.0, rough=1.0):
    """Cut or natural rock. moss 0..1 grows on upward faces and in gaps."""
    q = _Nodes(name, color)
    a, b, s = q.noise(4, 8, .62), q.noise(22, 8, .7), q.noise(90, 3, .7)
    cr = q.n("ShaderNodeTexVoronoi", {"Vector": q.at, "Scale": 5.0}, feature="DISTANCE_TO_EDGE").outputs["Distance"]
    crack = q.math("MULTIPLY", q.remap(cr, .025, .0), q.remap(q.noise(3), .5, .62))
    c = q.mix(q.remap(a, .3, .7), q.tone(.6), q.tone(1.3, .03))
    c = q.mix(q.remap(b, .35, .65, 0, .55), c, q.tone(.45, -.03))
    c = q.mix(q.remap(s, .6, .72, 0, .5), c, q.tone(1.8))
    c = q.mix(q.remap(q.rnd, 0, 1, 0, .45), c, q.tone(.55, .06))
    c = q.mix(crack, c, q.tone(.15))
    c = q.mix(q.math("MULTIPLY", q.edges(.02), .55), c, q.tone(1.9))
    if moss:
        up = q.n("ShaderNodeSeparateXYZ", {0: q.n("ShaderNodeNewGeometry").outputs["Normal"]}).outputs[2]
        k = q.math("MULTIPLY", q.remap(q.math("ADD", q.math("MULTIPLY", up, .3), q.noise(6, 8, .7)), .82 - .35 * moss, .95 - .35 * moss), 1.0, True)
        c = q.mix(k, c, q.mix(q.remap(s, .4, .6), (.035, .06, .012, 1), (.13, .19, .035, 1)))
    h = q.math("SUBTRACT", q.math("ADD", q.math("MULTIPLY", a, 1.2 * rough), q.math("MULTIPLY", b, .8 * rough)), q.math("MULTIPLY", crack, .8))
    return q.done(c, q.remap(b, .3, .7, .95, .74), 0.0, h, .016)


def metal(name="iron", color="#6a6d72", rust=0.0, worn=.8, rough=.42):
    """Forged iron, steel, brass or gold. rust 0..1 gathers in corners."""
    q = _Nodes(name, color)
    a, b = q.noise(7, 8, .65), q.noise(60, 5, .7)
    dent = q.n("ShaderNodeTexVoronoi", {"Vector": q.at, "Scale": 38.0}, feature="SMOOTH_F1").outputs["Distance"]
    c = q.mix(q.remap(a, .3, .7), q.tone(.6), q.tone(1.15))
    c = q.mix(q.math("MULTIPLY", q.edges(.008), worn), c, q.tone(2.1))
    r = q.math("ADD", q.remap(a, .3, .7, rough + .14, rough - .1), q.remap(b, .4, .6, 0, .1))
    m = 1.0
    if rust:
        ru = q.math("MULTIPLY", q.remap(q.math("ADD", a, q.math("MULTIPLY", q.dirt(.08), .3)), .8 - .4 * rust, .9 - .4 * rust), 1.0, True)
        c = q.mix(ru, c, q.mix(q.remap(b, .35, .65), (.05, .016, .006, 1), (.24, .075, .02, 1)))
        r = q.math("ADD", r, q.math("MULTIPLY", ru, .45), True)
        m = q.math("SUBTRACT", 1.0, ru, True)
    return q.done(c, r, m, q.math("ADD", q.math("MULTIPLY", dent, .7), q.math("MULTIPLY", b, .25)), .003, .5)


def leather(name="leather", color="#5a3520"):
    q = _Nodes(name, color)
    v = q.n("ShaderNodeTexVoronoi", {"Vector": q.at, "Scale": 170.0}).outputs["Distance"]
    a = q.noise(8, 6)
    c = q.mix(q.remap(a, .3, .7), q.tone(.55), q.tone(1.25))
    c = q.mix(q.math("MULTIPLY", q.edges(.01), .7), c, q.tone(2.2, .05))
    return q.done(c, q.remap(a, .3, .7, .68, .46), 0.0, q.math("ADD", q.math("MULTIPLY", v, -.5), a), .0018)


def cloth(name="cloth", color="#7d2f2b", weave=260.0):
    q = _Nodes(name, color)
    w = [q.n("ShaderNodeTexWave", {"Vector": q.at, "Scale": weave / 6.28, "Distortion": .4}, bands_direction=d).outputs["Fac"] for d in ("X", "Z")]
    h, a = q.math("MULTIPLY", *w), q.noise(5, 6)
    c = q.mix(q.remap(a, .3, .7), q.tone(.65), q.tone(1.2))
    c = q.mix(q.math("MULTIPLY", h, .35), c, q.tone(1.7))
    return q.done(c, .92, 0.0, h, .0012, .5)


def camo(name, colors, scale=7.0):
    """Printed cloth with soft patches: camouflage, or animal spots with other colors."""
    q = _Nodes(name, colors[0])
    c = q.tone(1.0)
    for i, h in enumerate(colors[1:]):
        r, g, b = (kit._linear(int(h[1 + 2 * j:3 + 2 * j], 16) / 255) for j in range(3))
        a = q.noise(scale * (1 + .35 * i), 3, .5, .6, (1 + i * .3, 1.3, 1 - i * .12))
        c = q.mix(q.remap(a, .53 + .02 * i, .55 + .02 * i), c, (r, g, b, 1))
    w = [q.n("ShaderNodeTexWave", {"Vector": q.at, "Scale": 80.0, "Distortion": .4}, bands_direction=d).outputs["Fac"] for d in ("X", "Z")]
    h = q.math("MULTIPLY", *w)
    return q.done(c, .92, 0.0, h, .0012, .5)


def fur(name="fur", color="#efeae0", spots="#17130f"):
    """Short dense fur. spots gives the black tails of ermine; None leaves them out."""
    q = _Nodes(name, color)
    a = q.noise(120, 6, .75, 0, (1, 1, .18))
    c = q.mix(q.remap(a, .35, .65), q.tone(.72), q.tone(1.12))
    if spots:
        v = q.n("ShaderNodeTexVoronoi", {"Vector": q.n("ShaderNodeMapping", {"Vector": q.at, "Scale": (1, 1, .55)}).outputs[0], "Scale": 17.0, "Randomness": .55}).outputs["Distance"]
        r, g, b = (kit._linear(int(spots[1 + 2 * j:3 + 2 * j], 16) / 255) for j in range(3))
        c = q.mix(q.remap(q.math("ADD", v, q.math("MULTIPLY", a, .12)), .22, .18), c, (r, g, b, 1))
    return q.done(c, .95, 0.0, a, .006, .4)


def skin(name="skin", fine=90.0, scales=0.0, rough=.85, contrast=.35, streak=(1, 1, .2)):
    """Animal skin that takes its color from the painted "tone" attribute (beasts.tone). scales > 0: reptile, size per meter."""
    q = _Nodes(name, "#ffffff")
    t = q.n("ShaderNodeVertexColor", layer_name="tone").outputs["Color"]
    a = q.noise(fine, 6, .7, .3, streak)
    if scales:
        at = q.n("ShaderNodeMapping", {"Vector": q.at, "Scale": (1, 1, .7)}).outputs[0]
        v = q.n("ShaderNodeTexVoronoi", {"Vector": at, "Scale": scales, "Randomness": .75}, feature="DISTANCE_TO_EDGE").outputs["Distance"]
        c = q.n("ShaderNodeTexVoronoi", {"Vector": at, "Scale": scales, "Randomness": .75}).outputs["Color"]
        h = q.remap(v, .0, .16)
        k = q.math("MULTIPLY", q.remap(h, 0, 1, .45, 1.08), q.remap(c, 0, 1, .82, 1.15))
        bump, dist = h, .010
    else:
        k = q.remap(a, .3, .7, 1 - contrast, 1 + contrast)
        bump, dist = a, .004
    col = q.n("ShaderNodeVectorMath", {0: t}, operation="SCALE")
    q.t.links.new(k, col.inputs["Scale"])
    return q.done(col.outputs[0], rough, 0.0, bump, dist, .45)


def _prepare(parts, seed):
    rnd = random.Random(seed)
    bpy.context.view_layer.update()
    for ob in parts:
        me = ob.data = ob.data.copy()
        vs = [v.co.copy() for v in me.vertices]
        size = [max(v[i] for v in vs) - min(v[i] for v in vs) for i in range(3)]
        o = sorted(range(3), key=lambda i: size[i])  # longest axis last: grain runs along it
        off = [rnd.uniform(-20, 20) for _ in range(3)]
        co = me.attributes.new("part_co", "FLOAT_VECTOR", "POINT")
        rn = me.attributes.new("part_rnd", "FLOAT", "POINT")
        r = rnd.random()
        for i, v in enumerate(vs):
            co.data[i].vector = [v[o[k]] + off[k] for k in range(3)]
            rn.data[i].value = r
        me.transform(ob.matrix_world)
        if ob.matrix_world.determinant() < 0:
            me.flip_normals()
        ob.matrix_world = Matrix.Identity(4)


def textured(name, im):
    """Material from (color, normal, mask) images. Name it <texture file>_baked: Unity links the mask by that."""
    q = kit.mat(name, "#ffffff")
    t = q.node_tree
    b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    tx = []
    for i in im:
        n = t.nodes.new("ShaderNodeTexImage")
        n.image = i
        tx.append(n)
    nm, sp, inv = t.nodes.new("ShaderNodeNormalMap"), t.nodes.new("ShaderNodeSeparateColor"), t.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1
    for a, z in ((tx[0].outputs[0], b.inputs["Base Color"]), (tx[1].outputs[0], nm.inputs["Color"]), (nm.outputs[0], b.inputs["Normal"]),
                 (tx[2].outputs[0], sp.inputs[0]), (sp.outputs[0], b.inputs["Metallic"]), (tx[2].outputs["Alpha"], inv.inputs[1]), (inv.outputs[0], b.inputs["Roughness"])):
        t.links.new(a, z)
    return q


def bake(name, parts, path, size=1024, samples=24, seed=1, join=True):
    """Join parts, unwrap, bake color/normal/mask and switch to one textured material."""
    parts = list(parts)
    _prepare(parts, seed)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in parts:
        ob.select_set(True)
    ob = bpy.context.view_layer.objects.active = parts[0]
    if len(parts) > 1:
        bpy.ops.object.join()
    ob.name = ob.data.name = name
    while ob.data.uv_layers:
        ob.data.uv_layers.remove(ob.data.uv_layers[0])
    ob.data.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=2.5 / size, area_weight=0.2)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(margin=2.5 / size, rotate=True)
    bpy.ops.object.mode_set(mode="OBJECT")

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    pref = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            pref.compute_device_type = kind
            pref.refresh_devices()
            if any(d.type == kind for d in pref.devices):
                for d in pref.devices:
                    d.use = d.type == kind
                sc.cycles.device = "GPU"
                break
        except TypeError:
            continue
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    sc.render.bake.margin = 6
    mats = [m for m in ob.data.materials if m]
    path = os.path.abspath(path)

    def run(kind, tag, prop=None):
        img = bpy.data.images.new(tag, size, size, alpha=False, float_buffer=True, is_data=True)
        undo = []
        for m in mats:
            t = m.node_tree
            n = t.nodes.new("ShaderNodeTexImage")
            n.image = img
            t.nodes.active = n
            undo.append((t, [n], None))
            if prop:
                b = next(k for k in t.nodes if k.type == "BSDF_PRINCIPLED")
                out = next(k for k in t.nodes if k.type == "OUTPUT_MATERIAL")
                em = t.nodes.new("ShaderNodeEmission")
                s = b.inputs[prop]
                if s.links:
                    t.links.new(s.links[0].from_socket, em.inputs["Color"])
                else:
                    v = s.default_value
                    em.inputs["Color"].default_value = tuple(v) if hasattr(v, "__len__") else (v, v, v, 1)
                t.links.new(em.outputs[0], out.inputs["Surface"])
                undo[-1] = (t, [n, em], (b, out))
        bpy.ops.object.bake(type=kind, use_clear=True)
        for t, ns, back in undo:
            for n in ns:
                t.nodes.remove(n)
            if back:
                t.links.new(back[0].outputs[0], back[1].inputs["Surface"])
        px = np.empty(size * size * 4, np.float32)
        img.pixels.foreach_get(px)
        return px.reshape(-1, 4)

    col, rgh, met = run("EMIT", "c", "Base Color"), run("EMIT", "r", "Roughness"), run("EMIT", "m", "Metallic")
    sc.cycles.samples = 16
    nrm = run("NORMAL", "n")
    lin = np.clip(col[:, :3], 0, 1)
    col[:, :3] = np.where(lin <= .0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - .055)
    mask = np.ones_like(col)
    mask[:, 0], mask[:, 2], mask[:, 3] = met[:, 0], 0, 1 - rgh[:, 0]

    def write(px, tag, alpha=False, data=False):
        i = bpy.data.images.new(os.path.basename(path) + tag, size, size, alpha=alpha, is_data=data)
        i.alpha_mode = "CHANNEL_PACKED"
        if not alpha:
            px[:, 3] = 1
        i.pixels.foreach_set(np.clip(px, 0, 1).ravel())
        i.filepath_raw, i.file_format = path + tag + ".png", "PNG"
        i.save()
        return i
    im = write(col, "_color"), write(nrm, "_normal", data=True), write(mask, "_mask", True, True)

    q = textured(name + "_baked", im)
    ob.data.materials.clear()
    ob.data.materials.append(q)
    ob.data.polygons.foreach_set("material_index", [0] * len(ob.data.polygons))
    for n in ("part_co", "part_rnd"):
        if n in ob.data.attributes:
            ob.data.attributes.remove(ob.data.attributes[n])
    print(f"INFO baked {name}: {size}px color, normal, mask")
    return ob
