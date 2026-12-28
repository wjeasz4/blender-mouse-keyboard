"""Realistic adult humans with face shapes, built on the free MPFB extension (run setup_human.py once).

    import kit as k, rig as g, human as h
    k.reset()
    arm = h.make("Guard", gender="male", age=42, height=1.84, muscle=.7, weight=.6, beard="short",
                 hair=("short02", "#3b2a1c"), outfit="male_casualsuit04", shoes="shoes02", seed=3)
    g.walk(arm); g.idle(arm)

Same skeleton as rig.humanoid (plus fingers), so every clip, check and the Unity importer work.
Meshes: <name>_LOD0 (skin, eyes, teeth, brows, beard; holds the 52 ARKit face shapes),
<name>_Outfit_LOD0 (clothes, shoes, hair) and optional lighter _LOD1/_LOD2 copies of both.
"""
import glob
import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

import hair as hairdo
import kit
import rig
import textures
import wardrobe

_M = {}
RACES = ("caucasian", "african", "asian")
# Hair grown on the skin itself: (length in meters, layers, how dark the skin under it is)
FUR = {"stubble": (0, 0, .42), "short": (.006, 5, .8), "full": (.02, 8, .9), "moustache": (.007, 5, .8), "buzz": (.004, 4, .85),
       "roots": (0, 0, .94)}
# Pairs that make faces different from each other: (decrease, increase, how far a random face may go)
FACE = [("head-oval", "head-square", .6), ("head-round", "head-rectangular", .5), ("head-triangular", "head-invertedtriangular", .4),
        ("nose-scale-horiz-decr", "nose-scale-horiz-incr", .6), ("nose-scale-vert-decr", "nose-scale-vert-incr", .5),
        ("nose-hump-decr", "nose-hump-incr", .6), ("nose-point-down", "nose-point-up", .5), ("nose-volume-decr", "nose-volume-incr", .4),
        ("mouth-scale-horiz-decr", "mouth-scale-horiz-incr", .5), ("mouth-upperlip-volume-decr", "mouth-upperlip-volume-incr", .6),
        ("mouth-lowerlip-volume-decr", "mouth-lowerlip-volume-incr", .6), ("chin-width-decr", "chin-width-incr", .6),
        ("chin-prominent-decr", "chin-prominent-incr", .5), ("chin-height-decr", "chin-height-incr", .4),
        ("l-cheek-bones-decr", "l-cheek-bones-incr", .7), ("l-cheek-volume-decr", "l-cheek-volume-incr", .5),
        ("l-eye-scale-decr", "l-eye-scale-incr", .35), ("eyebrows-trans-down", "eyebrows-trans-up", .5),
        ("eyebrows-angle-down", "eyebrows-angle-up", .5), ("forehead-scale-vert-decr", "forehead-scale-vert-incr", .4)]


def _mpfb():
    """Load the installed extension into this background session."""
    if _M:
        return _M
    import addon_utils
    import importlib
    for repo in ("blender_org", "user_default"):
        base = f"bl_ext.{repo}.mpfb"
        try:
            if not addon_utils.enable(base, default_set=True):
                continue
            for mod, cls in (("human", "Human"), ("target", "Target"), ("asset", "Asset"), ("face", "Face"), ("location", "Location")):
                _M[mod] = getattr(importlib.import_module(f"{base}.services.{mod}service"), cls + "Service")
            _M["data"] = _M["location"].get_user_data()
            _M["targets"] = {os.path.basename(p).split(".target")[0]: p for p in
                             glob.glob(os.path.join(_M["location"].get_mpfb_data("targets"), "**", "*.target*"), recursive=True)}
            break
        except ImportError:
            continue
    if not _M or not os.path.isdir(os.path.join(_M["data"], "targets", "faceunits")):
        _M.clear()
        raise SystemExit("REALISTIC HUMANS NOT INSTALLED. Run once: python setup_human.py (about 490 MB from the official sites)")
    return _M


def options():
    """Print what can be worn. Names go straight into make()."""
    d = _mpfb()["data"]
    for kind in ("clothes", "hair", "skins", "eyebrows"):
        print("OPTIONS", kind, " ".join(sorted(x for x in os.listdir(os.path.join(d, kind)) if os.path.isdir(os.path.join(d, kind, x)))))
    print("OPTIONS grown hair buzz", " ".join(hairdo.STYLES))
    print("OPTIONS eyes", " ".join(sorted(os.path.basename(p)[:-6] for p in glob.glob(os.path.join(d, "eyes", "materials", "*.mhmat")))))
    print("OPTIONS face", " ".join(sorted(t for t in _M["targets"] if t.split("-")[0] in {"head", "nose", "mouth", "chin", "eyebrows", "forehead", "neck", "l"})))


# ---------- images ----------

def _mhmat(path):
    out = {}
    for ln in open(path, encoding="utf-8", errors="replace"):
        p = ln.split(None, 1)
        if len(p) == 2 and p[0].lower().endswith("texture"):
            f = os.path.join(os.path.dirname(path), p[1].strip())
            if os.path.exists(f):
                out[p[0].lower()] = f
    return out


def _load(path, w, h):
    i = bpy.data.images.load(path)
    i.colorspace_settings.name = "Non-Color"
    i.alpha_mode = "CHANNEL_PACKED"
    if tuple(i.size) != (w, h):
        i.scale(w, h)
    px = np.empty(w * h * 4, np.float32)
    i.pixels.foreach_get(px)
    bpy.data.images.remove(i)
    return px.reshape(h, w, 4)


def _blur(a, r):
    for ax in (0, 1):
        c = np.cumsum(np.concatenate([np.take(a, range(-r - 1, 0), ax), a, np.take(a, range(r), ax)], ax), ax)
        n = a.shape[ax]
        a = (np.take(c, range(2 * r + 1, 2 * r + 1 + n), ax) - np.take(c, range(n), ax)) / (2 * r + 1)
    return a


def _relief(height, strength):
    """Tangent-space normal map from a height image."""
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength
    n = np.stack([-dx, -dy, np.ones_like(dx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return np.concatenate([n * .5 + .5, np.ones((*dx.shape, 1), np.float32)], -1)


def _write(px, path, tag, alpha=False, data=False):
    h, w = px.shape[:2]
    i = bpy.data.images.new(os.path.basename(path) + tag, w, h, alpha=alpha, is_data=data)
    i.alpha_mode = "CHANNEL_PACKED"
    px = np.clip(px, 0, 1).astype(np.float32)
    if not alpha:
        px[..., 3] = 1
    i.pixels.foreach_set(px.ravel())
    i.filepath_raw, i.file_format = path + tag + ".png", "PNG"
    i.save()
    return i


def _rgb(hex_color):
    c = hex_color.lstrip("#")
    return np.array([int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)


class _Sheet:
    """Several assets share one texture set, so a character needs three materials."""

    def __init__(self, size):
        self.n = size
        self.c = np.zeros((size, size, 4), np.float32)
        self.nm = np.tile(np.array([.5, .5, 1, 1], np.float32), (size, size, 1))
        self.m = np.tile(np.array([0, 1, 0, .2], np.float32), (size, size, 1))

    def put(self, ob, mhmat, rect, smooth, tint=None, cut=False, lift=1.0, warm=None, calm=0):
        x, y, w, h = [round(v * self.n) for v in rect]
        tex = _mhmat(mhmat)
        px = _load(tex["diffusetexture"], w, h)
        if "aotexture" in tex or "aomaptexture" in tex:
            px[..., :3] *= .35 + .65 * _load(tex.get("aotexture") or tex["aomaptexture"], w, h)[..., :1]
        px[..., :3] **= lift
        if calm:
            grey = px[..., :3] @ np.array([.3, .59, .11], np.float32)
            px[..., :3] += (grey[..., None] * (1.08, 1, .92) - px[..., :3]) * calm
        if warm:
            px[..., :3] *= np.array(warm, np.float32)
        if tint:
            a = px[..., 3] > .3
            lum = px[..., :3] @ np.array([.3, .59, .11], np.float32)
            px[..., :3] = _rgb(tint) * np.clip(lum / max(lum[a].mean(), .02), .25, 2.2)[..., None] ** .8
        if cut:
            # Color behind transparent pixels bleeds into thin strands when the texture shrinks.
            a = px[..., 3:]
            px[..., :3] = np.where(a > .05, px[..., :3], (px[..., :3] * a).sum((0, 1)) / max(a.sum(), 1))
        self.c[y:y + h, x:x + w] = px
        f = tex.get("normalmaptexture")
        if f:
            self.nm[y:y + h, x:x + w] = _load(f, w, h)
        self.m[y:y + h, x:x + w, 3] = smooth
        me, uv = ob.data, ob.data.uv_layers.active
        co = np.empty(len(me.loops) * 2, np.float32)
        uv.data.foreach_get("uv", co)
        co = co.reshape(-1, 2)
        if co.min() < -.01 or co.max() > 1.01:
            for p in me.polygons:
                s = slice(p.loop_start, p.loop_start + p.loop_total)
                co[s] -= np.floor(co[s].mean(0))
        co = np.clip(co, .002, .998)
        if not cut and (px[..., 3] < .5).any():
            # Glass-clear faces (the cornea) would hide the iris in an opaque material.
            clear = []
            for p in me.polygons:
                u, v = co[p.loop_start:p.loop_start + p.loop_total].mean(0)
                if px[min(int(v * h), h - 1), min(int(u * w), w - 1), 3] < .5:
                    clear.append(p.index)
            if len(clear) < len(me.polygons):
                uv.data.foreach_set("uv", (co * (rect[2], rect[3]) + (rect[0], rect[1])).astype(np.float32).ravel())
                _drop(ob, clear)
                return
        uv.data.foreach_set("uv", (co * (rect[2], rect[3]) + (rect[0], rect[1])).astype(np.float32).ravel())

    def material(self, name, path, cut=False):
        im = _write(self.c, path, "_color", alpha=cut), _write(self.nm, path, "_normal", data=True), _write(self.m, path, "_mask", True, True)
        q = textures.textured(name + ("_hair" if cut else "_baked"), im)
        if cut:
            t = q.node_tree
            b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
            t.links.new(next(n for n in t.nodes if n.type == "TEX_IMAGE" and n.image == im[0]).outputs["Alpha"], b.inputs["Alpha"])
        return q


def _skin(name, mhmat, path, size, base, grown, region):
    tex = _mhmat(mhmat)
    col = _load(tex["diffusetexture"], size, size)
    dots = np.random.default_rng(4).random((size, size), np.float32)
    dots = np.clip((_blur(dots, 1) - .5) * 7 + .5, 0, 1)
    skin_tone = col[..., :3].reshape(-1, 3)[::97]
    skin_tone = float((skin_tone[skin_tone.max(1) > .1] @ np.array([.3, .59, .11], np.float32)).mean())
    zone = {k: _blur(_paint(base, region[k], size), max(1, size // 256)) for k in ("flush", "oil", "pores", "face")}
    zone["lips"] = _blur(_paint(base, region["lips"], size), max(1, size // 1024))
    # Blood and pigment are never even: broad patches, small blotches, and redder cheeks, nose, ears and chin.
    rng = np.random.default_rng(11)
    cloud = lambda cell: _blur(_blur(np.repeat(np.repeat(rng.random((size // cell + 1,) * 2, np.float32), cell, 0), cell, 1)[:size, :size], cell // 2), cell // 2) - .5
    f = max(1, size // 1024)
    red = zone["flush"] * .15 + cloud(16 * f) * .10 + cloud(5 * f) * .07 * (.4 + zone["face"])
    brown = cloud(24 * f) * .06 + cloud(3 * f) * .05
    col[..., :3] *= 1 - (red[..., None] * np.array([.10, .95, .85], np.float32) + brown[..., None] * np.array([.6, .9, 1.2], np.float32))
    for w, style, color in grown:
        dark = FUR[style][2]
        if style == "roots" and _rgb(color) @ np.array([.3, .59, .11], np.float32) > skin_tone * .8:
            dark, color = .5, [min(1, c * 1.35) for c in _rgb(color)]      # light hair does not darken the scalp, it would look like dust
        a = _paint(base, w, size)
        a = _blur(a * a * (3 - 2 * a), max(1, size // 700))[..., None] * dark * ((.65 + .35 * dots[..., None]) if style != "roots" else (.93 + .07 * dots[..., None]))
        col[..., :3] = col[..., :3] * (1 - a) + ((_rgb(color) if isinstance(color, str) else np.array(color, np.float32)) * .85 + col[..., :3] * .1) * a
    lum = col[..., :3] @ np.array([.3, .59, .11], np.float32)
    r = max(2, size // 512)
    fine = lum - _blur(lum, r)
    if "normalmaptexture" in tex:
        nm = _load(tex["normalmaptexture"], size, size)
    else:
        # Wrinkles are painted into the color; turn them into relief, then add pits, the fine net between them and lip lines.
        rng = np.random.default_rng(1)
        n0 = rng.random((size, size), np.float32) - .5
        fx = max(1, round(size / 2048))
        pit = _blur(n0, fx) - _blur(n0, 3 * fx)
        pit = np.minimum(0, pit / pit.std() + .55)
        n1 = rng.random((size, size), np.float32) - .5
        line = lambda a, r: np.take(c := np.cumsum(np.concatenate([np.take(n1, range(-r, 0), a), n1], a), a), range(r, r + size), a) - np.take(c, range(size), a)
        net = line(0, 5 * fx) + line(1, 5 * fx)
        net = net / net.std()
        ridge = line(0, 14 * fx)
        ridge = _blur(ridge / ridge.std(), fx)
        skinny = 1 - zone["lips"]
        height = np.clip(fine, -.06, .06) * 1.1 + (pit * (.0035 + .012 * zone["pores"]) + net * .0028) * skinny + ridge * .016 * zone["lips"]
        nm = _relief(height, 4 * size / 2048)
        fine = fine + (pit * .035 * (.4 + zone["pores"])) * skinny
    mask = np.zeros_like(col)
    mask[..., 1] = 1
    mask[..., 3] = np.clip(.37 + .15 * zone["oil"] + .22 * zone["lips"] + cloud(8 * f) * .10 + fine * 1.5, .22, .68)
    q = textures.textured(name + "_baked", (_write(col, path, "_color"), _write(nm, path, "_normal", data=True), _write(mask, path, "_mask", True, True)))
    b = next(n for n in q.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Subsurface Weight"].default_value = .2
    b.inputs["Subsurface Radius"].default_value = (1, .3, .15)
    b.inputs["Subsurface Scale"].default_value = .012
    return q


def _paint(ob, value, size):
    """Per-vertex values drawn into the UV layout as an image."""
    me = ob.data
    me.calc_loop_triangles()
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers.active.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2) * size - .5
    out = np.zeros((size, size), np.float32)
    for tri in me.loop_triangles:
        v = value[list(tri.vertices)]
        if v.max() <= 0:
            continue
        a, b, c = uv[list(tri.loops)]
        x0, y0 = np.maximum(np.floor(np.minimum(np.minimum(a, b), c)).astype(int) - 1, 0)
        x1, y1 = np.minimum(np.ceil(np.maximum(np.maximum(a, b), c)).astype(int) + 2, size)
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-9 or x1 <= x0 or y1 <= y0:
            continue
        y, x = np.mgrid[y0:y1, x0:x1]
        p = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / d
        q = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / d
        r = 1 - p - q
        edge = -1.5 / max(abs(d) ** .5, 1)
        hit = (p >= edge) & (q >= edge) & (r >= edge)
        box = out[y0:y1, x0:x1]
        box[hit] = np.maximum(box[hit], (p * v[0] + q * v[1] + r * v[2])[hit])
    return np.clip(out, 0, 1)


def _regions(base):
    """Where beard, moustache and scalp hair grow. The base mesh always has the same vertices, so
    its untouched shape (first shape key, before any target) works for every face."""
    c = _co(base.data.shape_keys.key_blocks[0].data)
    x, y, z = np.abs(c[:, 0]), c[:, 1], c[:, 2]

    def ramp(v, a, b):
        return np.clip((v - a) / (b - a), 0, 1)

    def group(n):
        g = base.vertex_groups[n].index
        return np.array([any(e.group == g and e.weight > .5 for e in v.groups) for v in base.data.vertices])
    lips, ears, scalp = group("lips"), group("ears"), group("scalp")
    outside = ~((x < .034) & (z > 1.464) & (z < 1.503) & (y > -.139 + .35 * np.maximum(0, x - .015))) & (z > 1.40) & ~ears & ~lips
    side = ramp(y, -.135, -.07)
    top = 1.485 + .063 * side ** 1.6
    beard = ramp(top - z, -.004, .010) * ramp(z, 1.418, 1.436) * ramp(-y, .050, .062) * outside
    tache = ramp(z, 1.482, 1.488) * ramp(1.5015 - z, 0, .004) * ramp(.036 - x, 0, .010) * (y < -.138) * outside
    corner = ramp(x, .026, .030) * ramp(.052 - x, 0, .012) * ramp(1.500 - z, 0, .008) * ramp(z, 1.45, 1.46) * ramp(-y, .108, .118) * outside

    def spot(p, r):
        return np.exp(-((x - p[0]) ** 2 + (y - p[1]) ** 2 + (z - p[2]) ** 2) / r ** 2)
    flush = np.clip(.75 * spot((.042, -.118, 1.512), .021) + .9 * spot((.0, -.166, 1.511), .013) + .9 * spot((.013, -.150, 1.507), .009) + .55 * ears + .35 * spot((0, -.150, 1.448), .016) + .30 * spot((.031, -.135, 1.560), .012), 0, 1)
    oil = np.clip(spot((0, -.146, 1.600), .034) + 1.1 * spot((0, -.160, 1.525), .020) + .6 * spot((.031, -.137, 1.562), .012) + .7 * spot((0, -.150, 1.450), .014) + .4 * spot((.043, -.120, 1.525), .016), 0, 1)
    pores = np.clip(spot((.018, -.150, 1.512), .024) + .8 * spot((.040, -.125, 1.505), .026) + .5 * spot((0, -.146, 1.600), .040) + .5 * spot((0, -.150, 1.450), .020), 0, 1)
    face = ramp(z, 1.40, 1.44)
    return {"beard": np.maximum(np.maximum(beard, tache), corner), "moustache": tache, "scalp": scalp * 1.0,
            "flush": flush, "oil": oil, "pores": pores, "lips": lips * 1.0, "face": face, "chin": ramp(1.505 - z, 0, .055)}


def _strands(size, layer, layers, color, seed=5):
    """One layer of hair tips seen from above; higher layers keep fewer and thinner hairs."""
    rng = np.random.default_rng(seed)
    n = 26
    cell = size / n
    gx, gy = np.meshgrid(np.arange(n), np.arange(n))
    px = (gx + .15 + .7 * rng.random((n, n))) * cell
    py = (gy + .15 + .7 * rng.random((n, n))) * cell
    tall, tone = rng.random((n, n)), .7 + .6 * rng.random((n, n))
    out = np.zeros((size, size, 4), np.float32)
    t = (layer + 1) / layers
    out[..., :3] = _rgb(color) * (.5 + .5 * t)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    for i in range(n):
        for j in range(n):
            if tall[i, j] < t * .75:
                continue
            r = cell * (.46 - .2 * t)
            x0, x1 = max(0, int(px[i, j] - cell)), min(size, int(px[i, j] + cell) + 1)
            y0, y1 = max(0, int(py[i, j] - 2 * cell)), min(size, int(py[i, j] + 2 * cell) + 1)
            d = np.hypot((x[y0:y1, x0:x1] - px[i, j]) / r, (y[y0:y1, x0:x1] - py[i, j]) / (r * 1.9))
            a = np.clip((1.25 - d) * 2, 0, 1)
            box = out[y0:y1, x0:x1]
            new = a > box[..., 3]
            box[new, :3] = _rgb(color) * (.5 + .5 * t) * tone[i, j]
            box[..., 3] = np.maximum(box[..., 3], a)
    return out


def _fur(name, base, w, style, color, sheet, rect):
    """Short hair as a few see-through layers that copy the skin's motion, bones and face shapes."""
    length, layers, _ = FUR[style]
    me = base.data
    faces = [q for q in me.polygons if max(w[i] for i in q.vertices) > .1]
    ids = sorted({i for q in faces for i in q.vertices})
    if not layers or not faces:
        return None
    at = {i: n for n, i in enumerate(ids)}
    co = _co(me.vertices)
    nr = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("normal", nr)
    nr = nr.reshape(-1, 3)[ids]
    # Below zero at the border: the layers sink into the skin there, which draws a clean, soft edge.
    grow = np.clip(w[ids] * 1.6 - .3, -.3, 1)[:, None]
    long = length * np.sign(grow) * np.abs(grow) ** .7
    uvl = me.uv_layers.active.data
    e = [(np.linalg.norm(co[q.vertices[0]] - co[q.vertices[1]]), (uvl[q.loop_start].uv - uvl[q.loop_start + 1].uv).length) for q in faces]
    scale = sum(b for b, _ in e) / sum(a for _, a in e) / .03      # one texture tile covers 3 cm
    vs, fs, us = [], [], []
    X, Y, WW, HH = rect
    for l in range(layers):
        t = (l + 1) / layers
        o = nr * long * t + np.array([0, 0, -1], np.float32) * np.maximum(long, 0) * .55 * t ** 2
        k = len(vs)
        vs += (co[ids] + o).tolist()
        tw, th = WW / 2, HH / 4
        tx, ty = X + (l % 2) * tw, Y + (l // 2) * th
        for q in faces:
            fs.append([at[i] + k for i in q.vertices])
            for li in q.loop_indices:
                u = [abs((c * scale) % 2 - 1) for c in uvl[li].uv]      # mirrored tiling
                us += [tx + tw * (.01 + .98 * u[0]), ty + th * (.01 + .98 * u[1])]
        n = sheet.n
        s = round(tw * n)
        a, b = round(tx * n), round(ty * n)
        sheet.c[b:b + s, a:a + s] = _strands(s, l, layers, color)
        sheet.m[b:b + s, a:a + s, 3] = .3
    m = bpy.data.meshes.new(name)
    m.from_pydata(vs, [], fs)
    m.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(us, np.float32))
    ob = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(ob)
    vs = np.array(vs, np.float32)
    off = vs - np.tile(co[ids], (layers, 1))
    _set_shapes(ob, vs, {k: np.tile(c[ids], (layers, 1)) + off for k, c in _shapes(base).items()})
    names = [g.name for g in base.vertex_groups]
    for i in ids:
        for g in me.vertices[i].groups:
            (ob.vertex_groups.get(names[g.group]) or ob.vertex_groups.new(name=names[g.group])).add([at[i] + l * len(ids) for l in range(layers)], g.weight, "REPLACE")
    return ob


# ---------- geometry ----------

def _beard(name, base, w, style, color, sheet, rect, region, few=1.0):
    """A long beard, lock by lock. Every lock moves with the skin under it, so it follows jaw and lips."""
    me, rng = base.data, np.random.default_rng(3)
    co = _co(me.vertices)
    faces = [q for q in me.polygons if min(w[i] for i in q.vertices) > .12]
    if not faces:
        return None
    H = co[:, 2].max() / 1.78
    nr = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("normal", nr)
    nr = nr.reshape(-1, 3)
    solid = BVHTree.FromPolygons([Vector(c) for c in co], [tuple(q.vertices) for q in me.polygons if co[q.vertices[0]][2] > co[:, 2].max() * .75])
    area = np.array([q.area for q in faces])
    count = int(1500 * few)
    at = [0, .22, .55, 1] if few >= 1 else [0, .4, 1]
    X, Y, W, Hh = rect
    vs, fs, us, ns, roots = [], [], [], [], []
    for f in rng.choice(len(faces), count, p=area / area.sum()):
        ids = list(faces[f].vertices)
        b = rng.dirichlet([1] * len(ids))
        p, n = Vector((b @ co[ids]).tolist()), Vector((b @ nr[ids]).tolist()).normalized()
        thick, tache, low = float(b @ w[ids]), float(b @ region["moustache"][ids]), float(b @ region["chin"][ids])
        side = 1 if p.x > 0 else -1
        d = Vector((side * 1.3, -.25, -.55)) if tache > .3 else Vector((-side * .12 * low, -.30 * low, -1))
        d = d + Vector(rng.normal(0, .16, 3))
        long = (.0105 if tache > .3 else .010 + .026 * low ** 1.3) * (.45 + .55 * min(1, thick * 1.3)) * rng.uniform(.75, 1.2) * H
        go = (d.normalized() + n * rng.uniform(.25, .6)).normalized()
        wide = rng.uniform(.0045, .0075) * H * few ** -.4 * (.75 if tache > .3 else 1)
        u0 = X + W * (int(rng.integers(4)) + .04) / 4
        q, s0 = p - n * .0004, len(vs)
        for i, t in enumerate(at):
            hit, hn, _, _ = solid.find_nearest(q)
            if i and hit is not None and (q - hit).dot(hn) < .0012 + .003 * t:
                q = hit + hn * (.0012 + .003 * t)
            across = go.cross(n)
            across = across.normalized() if across.length > 1e-4 else Vector((1, 0, 0))
            for e, sg in ((0, -1), (1, 1)):
                vs.append(q + across * sg * wide * (1 - .35 * t) / 2)
                ns.append((n + across * sg * .4 + Vector((0, 0, .25))).normalized())
                us.append((u0 + e * W * .92 / 4, Y + Hh * (.99 - .97 * t)))
                roots.append((ids, b))
            if i < len(at) - 1:
                q = q + go * long * (at[i + 1] - t)
                go = (go + Vector((0, 0, -.55)) + Vector(rng.normal(0, .10, 3))).normalized()
        fs += [(a, a + 1, a + 3, a + 2) for a in range(s0, s0 + 2 * len(at) - 2, 2)]
    m = bpy.data.meshes.new(name)
    m.from_pydata(vs, [], fs)
    lay = m.uv_layers.new(name="UVMap")
    for li, loop in enumerate(m.loops):
        lay.data[li].uv = us[loop.vertex_index]
    m.polygons.foreach_set("use_smooth", [True] * len(m.polygons))
    m.normals_split_custom_set_from_vertices(ns)
    ob = bpy.data.objects.new(name, m)
    ob["locks"] = True
    bpy.context.scene.collection.objects.link(ob)
    n = max(len(r[0]) for r in roots)
    I = np.array([r[0] + [r[0][0]] * (n - len(r[0])) for r in roots])
    B = np.array([list(r[1]) + [0] * (n - len(r[1])) for r in roots], np.float32)[..., None]
    vs = np.array([tuple(v) for v in vs], np.float32)
    _set_shapes(ob, vs, {k: vs + ((c - co)[I] * B).sum(1) for k, c in _shapes(base).items()})
    names = [g.name for g in base.vertex_groups]
    for i, (ids, b) in enumerate(roots):
        for j, q in zip(ids, b):
            for g in me.vertices[j].groups:
                (ob.vertex_groups.get(names[g.group]) or ob.vertex_groups.new(name=names[g.group])).add([i], float(g.weight * q), "ADD")
    N = sheet.n
    x, y, ww, hh = round(X * N), round(Y * N), round(W * N), round(Hh * N)
    img, high = hairdo.strands(ww, hh, _rgb(color), .35, .03, 7, .016 if hh > 300 else .024)
    sheet.c[y:y + hh, x:x + ww] = img
    sheet.nm[y:y + hh, x:x + ww] = hairdo.bumps(high)
    sheet.m[y:y + hh, x:x + ww, 3] = .34
    return ob


def _eyes(ob, sheet=None, rect=None):
    """Shade under the upper lid, a dark ring around the iris, warm whites, and a cornea that catches the light.

    Without a sheet only the shading of the surface is set: do that again after removing triangles."""
    c = _co(ob.data.vertices)
    n = len(c)
    nr, dark, ring, white = np.zeros((n, 3)), np.zeros(n, np.float32), np.zeros(n, np.float32), np.zeros(n, np.float32)
    for sg in (-1, 1):
        s = c[:, 0] * sg > 0
        lo, hi = c[s].min(0), c[s].max(0)
        mid, r = (lo + hi) / 2, (hi[0] - lo[0]) / 2
        mid[1] = hi[1] - r                                        # the front bulges, so measure from the back
        d = (c[s] - mid) / r
        side = np.hypot(d[:, 0], d[:, 2])                         # distance from the pupil, seen from the front
        front = d[:, 1] < 0
        dark[s] = np.clip((d[:, 2] - .10) / .38, 0, 1) * front + ~front
        ring[s] = np.exp(-((side - .47) / .055) ** 2) * front
        white[s] = np.clip((side - .47) / .08, 0, 1)
        v = d / np.linalg.norm(d, axis=1, keepdims=True)
        lens = np.stack([d[:, 0] * 1.55, -np.ones(len(d)), d[:, 2] * 1.55], 1)
        lens /= np.linalg.norm(lens, axis=1, keepdims=True)
        k = (np.clip((.56 - side) / .10, 0, 1) * front)[:, None]
        v = v * (1 - k) + lens * k
        nr[s] = v / np.linalg.norm(v, axis=1, keepdims=True)
    ob.data.polygons.foreach_set("use_smooth", [True] * len(ob.data.polygons))
    ob.data.normals_split_custom_set_from_vertices([tuple(v) for v in nr])
    if not sheet:
        return
    N = sheet.n
    x, y, w, h = [round(v * N) for v in rect]
    draw = lambda v: _blur(_paint(ob, v, N)[y:y + h, x:x + w], max(1, N // 512))[..., None]
    sheet.nm[y:y + h, x:x + w, :3] = (.5, .5, 1)                  # a wet eye is smooth: one clean highlight
    px = sheet.c[y:y + h, x:x + w]
    px[..., :3] *= 1 - draw(white) * np.array([.05, .13, .15], np.float32)
    px[..., :3] *= (1 - .55 * draw(dark) * np.array([.85, 1, 1], np.float32)) * (1 - .45 * draw(ring))


def _only(ob):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def _drop(ob, faces=None, verts=None):
    """Delete in edit mode, which keeps face shapes, weights and UVs. Returns the old numbers of the vertices that stay."""
    if not faces and not verts:
        return np.arange(len(ob.data.vertices))
    if "was" in ob.data.attributes:
        ob.data.attributes.remove(ob.data.attributes["was"])
    ob.data.attributes.new("was", "INT", "POINT").data.foreach_set("value", np.arange(len(ob.data.vertices), dtype=np.int32))
    _only(ob)
    me = ob.data
    for coll in (me.vertices, me.edges, me.polygons):
        coll.foreach_set("select", [False] * len(coll))
    for i in faces or ():
        me.polygons[i].select = True
    for i in verts or ():
        me.vertices[i].select = True
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE" if faces else "VERT")
    bpy.ops.mesh.delete(type="FACE" if faces else "VERT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.delete_loose()
    bpy.ops.object.mode_set(mode="OBJECT")
    was = np.empty(len(me.vertices), np.int32)
    me.attributes["was"].data.foreach_get("value", was)
    me.attributes.remove(me.attributes["was"])
    return was


def _co(data):
    a = np.empty(len(data) * 3, np.float32)
    data.foreach_get("co", a)
    return a.reshape(-1, 3)


def _shapes(ob):
    k = ob.data.shape_keys
    return {b.name: _co(b.data) for b in k.key_blocks[1:]} if k else {}


def _set_shapes(ob, base, shapes):
    if ob.data.shape_keys:
        ob.shape_key_clear()
    ob.data.vertices.foreach_set("co", base.astype(np.float32).ravel())
    if shapes:
        ob.shape_key_add(name="Basis", from_mix=False)
        for n, c in shapes.items():
            ob.shape_key_add(name=n, from_mix=False).data.foreach_set("co", c.astype(np.float32).ravel())
            ob.data.shape_keys.key_blocks[n].value = 0
    ob.data.update()


def _reduce(ob, tris):
    """Fewer triangles, face shapes carried over from the nearest old vertices."""
    have = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    if have <= tris:
        return ob
    base, shapes = _co(ob.data.vertices), _shapes(ob)
    if shapes:
        ob.shape_key_clear()
    _only(ob)
    m = ob.modifiers.new("Reduce", "DECIMATE")
    m.ratio = tris / have
    bpy.ops.object.modifier_move_to_index(modifier=m.name, index=0)
    bpy.ops.object.modifier_apply(modifier=m.name)
    if shapes:
        t = KDTree(len(base))
        for i, c in enumerate(base):
            t.insert(c, i)
        t.balance()
        new = _co(ob.data.vertices)
        near = [t.find_n(c, 3) for c in new]
        idx = np.array([[x[1] for x in n] for n in near])
        w = 1 / (np.array([[x[2] for x in n] for n in near]) + 1e-5)
        w /= w.sum(1, keepdims=True)
        _set_shapes(ob, new, {n: new + ((c - base)[idx] * w[..., None]).sum(1) for n, c in shapes.items()})
    return ob


BONES = {"pelvis": "hips", "spine_01": "spine", "spine_02": "chest", "spine_03": "chest", "neck_01": "neck", "head": "head", "Root": "hips"}
for _s in "lr":
    BONES |= {f"{a}_{_s}": f"{b}.{_s.upper()}" for a, b in (("clavicle", "shoulder"), ("upperarm", "upper_arm"), ("lowerarm", "forearm"),
                                                           ("hand", "hand"), ("thigh", "thigh"), ("calf", "shin"), ("foot", "foot"), ("ball", "foot"))}
    BONES |= {f"{f}_0{i}_{_s}": f"{f}{i}.{_s.upper()}" for f in ("thumb", "index", "middle", "ring", "pinky") for i in (1, 2, 3)}


def _stand(src):
    """Arms down, legs straight: where every joint goes and the transform that takes the skin there."""
    J = {b.name: (b.head_local.copy(), b.tail_local.copy()) for b in src.data.bones}
    T = {n: Matrix.Identity(4) for n in J}

    def turn(bone, rot, parent):
        new = T[parent] @ J[bone][0]
        T[bone] = Matrix.Translation(new) @ rot.to_matrix().to_4x4() @ Matrix.Translation(-J[bone][0])

    for s, k in (("l", 1), ("r", -1)):
        def aim(bone, end, d, parent):
            v = J[end][0] - J[bone][0]
            turn(bone, v.rotation_difference(Vector(d)), parent)
        aim(f"upperarm_{s}", f"lowerarm_{s}", (.19 * k, .03, -1), f"clavicle_{s}")
        aim(f"lowerarm_{s}", f"hand_{s}", (.07 * k, -.16, -1), f"upperarm_{s}")
        fore = T[f"lowerarm_{s}"].to_quaternion()
        turn(f"hand_{s}", fore, f"lowerarm_{s}")
        # Relaxed fingers: closer together and slightly curled towards the palm.
        def way(b, e=None):
            return (J[e or b][1] - J[b][0]).normalized()
        mid = way(f"middle_01_{s}", f"middle_03_{s}")
        palm = (J[f"index_01_{s}"][0] - J[f"pinky_01_{s}"][0]).cross(mid).normalized()
        if palm.dot(way(f"middle_03_{s}") - way(f"middle_01_{s}")) < 0:
            palm.negate()
        for f, curl in (("thumb", 6), ("index", 10), ("middle", 13), ("ring", 16), ("pinky", 18)):
            up, rot = f"hand_{s}", fore
            for i in (1, 2, 3):
                b = f"{f}_0{i}_{s}"
                d = way(b)
                near = d if f == "thumb" else d - (d - palm * d.dot(palm) - mid * d.dot(mid)) * .6
                close = d.rotation_difference(near) if i == 1 else Matrix.Identity(3).to_quaternion()
                rot = rot @ Quaternion(d.cross(palm).normalized(), math.radians(curl)) @ close
                turn(b, rot, up)
                up = b
        aim(f"thigh_{s}", f"calf_{s}", (.02 * k, -.02, -1), "pelvis")
        aim(f"calf_{s}", f"foot_{s}", (.02 * k, .03, -1), f"thigh_{s}")
        turn(f"foot_{s}", Matrix.Rotation(math.radians(5 * k), 3, "Z").to_quaternion(), f"calf_{s}")
        T[f"ball_{s}"] = T[f"foot_{s}"]
    return J, T


def _pose(ob, T):
    """Move skin and all its face shapes with the joints, and give the weights our bone names."""
    names = [g.name for g in ob.vertex_groups]
    n = len(ob.data.vertices)
    W = np.zeros((n, len(names)), np.float32)
    for v in ob.data.vertices:
        for g in v.groups:
            if names[g.group] in T:
                W[v.index, g.group] = g.weight
    total = W.sum(1, keepdims=True)
    if (total < 1e-4).any():
        print(f"WARN {ob.name}: {int((total < 1e-4).sum())} vertices have no weight")
    W /= np.maximum(total, 1e-4)
    M = np.array([T.get(x, Matrix.Identity(4)) for x in names], np.float32)
    V = np.einsum("vb,bij->vij", W, M)

    def go(c):
        return np.einsum("vij,vj->vi", V[:, :3, :3], c) + V[:, :3, 3]
    shapes = _shapes(ob)
    base = go(_co(ob.data.vertices))
    _set_shapes(ob, base, {k: go(c) for k, c in shapes.items()})
    new = {}
    for j, x in enumerate(names):
        if x in BONES and W[:, j].any():
            new[BONES[x]] = new.get(BONES[x], 0) + W[:, j]
    top = np.sort(np.array(list(new.values())), 0)[-4:][0]   # phones use four bones per vertex
    total = sum(np.where(w >= top, w, 0) for w in new.values())
    ob.vertex_groups.clear()
    for b, w in new.items():
        w = np.where(w >= top, w, 0) / np.maximum(total, 1e-6)
        g = ob.vertex_groups.new(name=b)
        for i in np.nonzero(w > .004)[0]:
            g.add([int(i)], float(w[i]), "REPLACE")
    return base


def _age(years):
    y = max(18, min(90, years))
    return .5 + (y - 25) / 130 if y >= 25 else .1875 + (y - 10) / 48


def _under(inner, outer, gap=.004):
    """Push socks and boot shafts back under the trousers where they poke through."""
    t = BVHTree.FromPolygons([v.co.copy() for v in outer.data.vertices], [tuple(q.vertices) for q in outer.data.polygons])
    low = min(v.co.z for v in outer.data.vertices)
    for v in inner.data.vertices:
        if v.co.z < low + .008:
            continue
        hit, n, _, d = t.find_nearest(v.co, .03)
        if hit is not None and (v.co - hit).dot(n) > -gap:
            v.co = hit - n * gap
    bm = bmesh.new()
    bm.from_mesh(inner.data)
    bmesh.ops.dissolve_degenerate(bm, dist=2e-4, edges=bm.edges)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_area() < 1e-9], context="FACES_ONLY")
    bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context="EDGES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(inner.data)
    bm.free()


def _join(ob, *more):
    """Add meshes to ob, which keeps its name, parent and modifiers."""
    bpy.ops.object.select_all(action="DESELECT")
    for o in (ob, *more):
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.join()
    return ob


# ---------- the character ----------

def make(name="Human", gender="male", age=30, height=None, muscle=.5, weight=.5, race="caucasian", face=None, seed=None,
         skin=None, eyes="brown", hair=("crop", "#3a281b"), beard=None, brows=None, outfit=None, shoes=None, colors=None,
         path=None, size=2048, lods=True, mobile=False):
    """Build one clothed adult and return the armature.

    age 18-90 years, height in meters, muscle/weight 0-1 (0.5 is average).
    race: one of RACES or a mix such as {"asian": .5, "caucasian": .5}.
    face: {"nose-hump-incr": .5, ...}, see options(). seed: a random but repeatable face on top.
    hair and beard: None, a name, or (name, "#color"). beard: "stubble", "short", "full", "moustache".
    hair styles: buzz, crop, messy, part, slick, curly, bob, long (grown lock by lock); options() lists the ready-made ones.
    path: start of the texture file names, default <name>.
    """
    size = min(size, 1024) if mobile else size
    P = _mpfb()
    H, T, A = P["human"], P["target"], P["asset"]
    man = gender in ("male", "man", 1, 1.0)
    height = height or (1.78 if man else 1.66)
    outfit = outfit or ("male_casualsuit05" if man else "female_casualsuit01")
    fantasy = outfit if outfit in wardrobe.STYLES else None
    shoes = shoes or ("shoes03" if fantasy else "shoes02")
    mix = race if isinstance(race, dict) else {race: 1}
    path = os.path.abspath(path or name)
    tag = os.path.basename(path)      # materials and texture files share this name, Unity links them by it
    os.makedirs(os.path.dirname(path), exist_ok=True)
    before = set(bpy.data.objects)
    base = H.create_human(macro_detail_dict=dict(
        gender=1.0 if man else 0.0, age=_age(age), muscle=muscle, weight=weight, proportions=.65, cupsize=.45, firmness=.6,
        height=max(.2, min(.8, .5 + (height - (1.74 if man else 1.62)) * 1.2)), race={r: float(mix.get(r, 0)) for r in RACES}))

    region = _regions(base)
    want = {}
    if seed is not None:
        rng = random.Random(seed)
        for lo, hi, far in FACE:
            v = max(-1, min(1, rng.gauss(0, .55))) * far
            want[hi if v > 0 else lo] = abs(v)
    want |= face or {}
    for t, v in list(want.items()):
        if t.startswith("l-"):
            want.setdefault("r-" + t[2:], v)
    for t, v in want.items():
        if t not in P["targets"]:
            print(f"WARN unknown face setting {t}, see human.options()")
            continue
        T.load_target(base, P["targets"][t], weight=v)
    T.bake_targets(base)
    src = H.add_builtin_rig(base, "game_engine")

    parts = {}

    def wear(kind, item, sub, typ):
        f = A.find_asset_absolute_path(f"{item}/{item}.mhclo", sub)
        if not f:
            raise SystemExit(f"'{item}' is not in {sub}. human.options() lists the names.")
        parts[kind] = H.add_mhclo_asset(f, base, typ, subdiv_levels=0, material_type="NONE")
        found = glob.glob(os.path.join(os.path.dirname(f), "*.mhmat"))
        return found[0] if found else None

    def pair(v, default):
        return (v, default) if isinstance(v, str) else v
    mats = {} if fantasy else {"outfit": wear("outfit", outfit, "clothes", "Clothes")}
    mats["shoes"] = wear("shoes", shoes, "clothes", "Clothes")
    color, grown, cut = "#3a281b", [], None
    if hair:
        hair, color = pair(hair, color)
        if hair in FUR:
            grown.append((region["scalp"], hair, color))
            hair = None
        elif hair in hairdo.STYLES:
            cut, hair = hair, None
            grown.append((region["scalp"], "roots", "#" + "".join(f"{int(int(color[i:i + 2], 16) * .62):02x}" for i in (1, 3, 5))))
        else:
            mats["hair"] = wear("hair", hair, "hair", "Hair")
    if beard:
        beard, bcolor = pair(beard, color)
        if beard in FUR:
            grown.append((region["moustache" if beard == "moustache" else "beard"], beard, bcolor))
            beard = None
        else:
            mats["beard"] = wear("beard", beard, "clothes", "Clothes")
    wear("eyes", "high-poly", "eyes", "Eyes")
    mats["eyes"] = os.path.join(P["data"], "eyes", "materials", eyes + ".mhmat")
    mats["brows"] = wear("brows", brows or ("eyebrow012" if man else "eyebrow001"), "eyebrows", "Eyebrows")
    mats["lashes"] = wear("lashes", "eyelashes01" if man else "eyelashes02", "eyelashes", "Eyelashes")
    mats["teeth"] = wear("teeth", "teeth_base", "teeth", "Teeth")
    mats["tongue"] = wear("tongue", "tongue01", "tongue", "Tongue")

    P["face"].load_targets(base, load_microsoft_visemes=False, load_arkit_faceunits=True)
    hold = {k: parts[k].parent for k in ("outfit", "shoes", "hair") if k in parts}
    for k in hold:
        parts[k].parent = None      # only parts of the face need face shapes
    P["face"].interpolate_targets(base)

    # Remove helper geometry and everything the clothes hide.
    gone = set()
    for m in [m for m in base.modifiers if m.type == "MASK"]:
        g = base.vertex_groups[m.vertex_group].index
        inside = {v.index for v in base.data.vertices if any(x.group == g and x.weight > .01 for x in v.groups)}
        gone |= inside if m.invert_vertex_group else set(range(len(base.data.vertices))) - inside
    parts["skin"] = base
    J, Tm = _stand(src)
    for ob in parts.values():
        ob.parent = None
        ob.matrix_world = Matrix.Identity(4)
        ob.modifiers.clear()
        ob.data.materials.clear()
    left = _drop(base, verts=gone)
    grown = [(w[left], s, c) for w, s, c in grown]
    region = {k: v[left] for k, v in region.items()}

    lo, hi = 1e9, 0
    for k, ob in parts.items():
        c = _pose(ob, Tm)
        lo = min(lo, c[:, 2].min())
        if k == "skin":
            hi = c[:, 2].max()
    s = height / (hi - lo)
    fit = Matrix.Scale(s, 4) @ Matrix.Translation((0, 0, -lo))
    f3 = np.array(fit, np.float32)
    for ob in parts.values():
        _set_shapes(ob, _co(ob.data.vertices) @ f3[:3, :3].T + f3[:3, 3],
                    {k: c @ f3[:3, :3].T + f3[:3, 3] for k, c in _shapes(ob).items()})

    def p(bone, end=0):
        return fit @ Tm[bone] @ J[bone][end]
    joints = {"hips": (p("pelvis"), p("spine_01")), "spine": (p("spine_01"), p("spine_02")), "chest": (p("spine_02"), p("neck_01")),
              "neck": (p("neck_01"), p("head")), "head": (p("head"), Vector((0, p("head").y, height)))}
    for a, S in (("l", "L"), ("r", "R")):
        toe = p(f"ball_{a}")
        toe.z = height * .01
        foot = (p(f"foot_{a}"), toe)
        knee = p(f"calf_{a}")
        kn = Vector((knee.x, knee.y - height * .6, knee.z))
        joints |= {f"shoulder.{S}": (p(f"clavicle_{a}"), p(f"upperarm_{a}")), f"upper_arm.{S}": (p(f"upperarm_{a}"), p(f"lowerarm_{a}")),
                   f"forearm.{S}": (p(f"lowerarm_{a}"), p(f"hand_{a}")), f"hand.{S}": (p(f"hand_{a}"), p(f"middle_01_{a}")),
                   f"thigh.{S}": (p(f"thigh_{a}"), knee), f"shin.{S}": (knee, foot[0]), f"foot.{S}": foot, f"ik_foot.{S}": foot,
                   f"ik_knee.{S}": (kn, kn + Vector((0, -height * .05, 0)))}
        for f in ("thumb", "index", "middle", "ring", "pinky"):
            for i in (1, 2, 3):
                joints[f"{f}{i}.{S}"] = (p(f"{f}_0{i}_{a}"), p(f"{f}_0{i}_{a}", 1), f"{f}{i - 1}.{S}" if i > 1 else f"hand.{S}")
    arm = rig.humanoid(name + "_Rig", height, joints=joints)

    if fantasy:
        parts["outfit"], cover = wardrobe.dress(base, arm, fantasy, colors, path + "_Armor", tag + "_Armor", size, [parts["shoes"]], mobile)
        left = _drop(base, verts=cover)
        grown = [(w[left], s_, c_) for w, s_, c_ in grown]
        region = {k: v[left] for k, v in region.items()}

    # Textures: skin, one opaque sheet, one see-through sheet.
    if not skin:
        r = max(mix, key=mix.get)
        skin = f"{'young' if age < 35 else 'middleage' if age < 58 else 'old'}_{r}_{'male' if man else 'female'}"
    found = glob.glob(os.path.join(P["data"], "skins", skin, "*.mhmat"))
    if not found:
        raise SystemExit(f"Skin '{skin}' not found. human.options() lists the names.")
    skin_mat = _skin(tag + "_Skin", found[0], path + "_Skin", size, base, grown, region)
    solid, thin = _Sheet(size), _Sheet(size)
    if not fantasy:
        solid.put(parts["outfit"], mats["outfit"], (0, 0, .75, 1), .18)
    solid.put(parts["shoes"], mats["shoes"], (.75, .5, .25, .5), .42)
    solid.put(parts["eyes"], mats["eyes"], (.75, .25, .25, .25), .95, lift=.9, calm=.5)
    _eyes(parts["eyes"], solid, (.75, .25, .25, .25))
    solid.put(parts["teeth"], mats["teeth"], (.75, 0, .125, .25), .6, warm=(1, .95, .85))
    solid.put(parts["tongue"], mats["tongue"], (.875, 0, .125, .25), .6)
    if hair:
        thin.put(parts["hair"], mats["hair"], (0, 0, .75, 1), .3, color, True)
    if beard:
        thin.put(parts["beard"], mats["beard"], (.75, 0, .25, .5), .3, bcolor, True)
    if cut:
        roots = next(w for w, s, _ in grown if s == "roots")

        def locks(amount, first=False):
            return hairdo.grow("hair", base, roots, cut, thin, (0, 0, .75, 1), _rgb(color), [parts["outfit"]] if cut == "long" else (), seed or 1, amount, first, arm if cut in ("bob", "long") else None, first and not mobile)
        full = .5 if mobile else 1.35
        parts["hair"] = locks(full, True)
        thinner = [locks(full * q) for q in (.45, .18)] if lods else []
        hairdo.sink(base, roots)
    for i, (w, style, c) in enumerate(sorted(grown, key=lambda q: q[1] in ("stubble", "roots"))):
        r = (.75, 0, .25, .5) if i == 0 else (.5, 0, .25, .5)
        ob = _beard(f"fur{i}", base, w, style, c, thin, r, region, .5 if mobile else 1) if style == "full" else _fur(f"fur{i}", base, w, style, c, thin, r)
        if ob:
            parts[f"fur{i}"] = ob
    thin.put(parts["brows"], mats["brows"], (.75, .5, .25, .25), .3, color, True)
    thin.put(parts["lashes"], mats["lashes"], (.75, .75, .25, .25), .3, "#140e0a", True)
    for i, ob in enumerate(thinner if cut else ()):
        parts[f"hair{i + 1}"] = ob
    solid = solid.material(tag + "_Outfit", path + "_Outfit")
    thin = thin.material(tag + "_Hair", path + "_Hair", True)
    for k, ob in parts.items():
        if k == "outfit" and fantasy:
            continue
        ob.data.materials.append(skin_mat if k == "skin" else solid if k in ("outfit", "shoes", "eyes", "teeth", "tongue") else thin)
        for q in ob.data.polygons:
            q.use_smooth, q.material_index = True, 0
        for a in [a for a in ob.data.uv_layers if a != ob.data.uv_layers.active]:
            ob.data.uv_layers.remove(a)
        ob.data.uv_layers.active.name = "UVMap"
    _reduce(parts["teeth"], 2000 if mobile else 3000)
    if mobile:
        for k, most in (("skin", 8500), ("outfit", 7000), ("shoes", 1000), ("eyes", 700), ("tongue", 150), ("hair", 3200), ("fur0", 2200), ("fur1", 1500)):
            if k in parts and not (k == "hair" and cut) and not parts[k].get("locks"):
                _reduce(parts[k], most)
        _eyes(parts["eyes"])

    if not fantasy:
        _under(parts["shoes"], parts["outfit"])

    def merge(new, keys):
        obs = [parts[k] for k in keys if k in parts]
        bpy.ops.object.select_all(action="DESELECT")
        for ob in obs:
            ob.select_set(True)
        bpy.context.view_layer.objects.active = obs[0]
        bpy.ops.object.join()
        obs[0].name = obs[0].data.name = new
        used = {i for f in obs[0].data.polygons for i in f.vertices}
        if len(used) < len(obs[0].data.vertices):
            _drop(obs[0], verts=[i for i in range(len(obs[0].data.vertices)) if i not in used])
        obs[0]["layered"] = True      # check.py: thin hair layers are meant to be open and stacked
        return rig._parent(arm, obs[0])
    tail = "_LOD0" if lods else ""
    whole = [merge(name + tail, ("skin", "eyes", "teeth", "tongue", "brows", "lashes", "beard", "fur0", "fur1")),
             merge(name + "_Outfit" + tail, ("outfit", "shoes") if cut else ("outfit", "shoes", "hair"))]
    keep = {parts[k] for k in ("hair", "hair1", "hair2") if k in parts} if cut else set()
    for ob in set(bpy.data.objects) - before - set(whole) - keep - {arm}:
        bpy.data.objects.remove(ob)
    tris = [sum(len(q.vertices) - 2 for q in ob.data.polygons) for ob in whole]
    out = [sum(tris)]
    for n, ratio in ((1, .4), (2, .13)) if lods else ():
        total = 0
        for ob, t in zip(whole, tris):
            c = ob.copy()
            c.data = ob.data.copy()
            bpy.context.scene.collection.objects.link(c)
            c.name = c.data.name = ob.name.replace("_LOD0", f"_LOD{n}")
            if c.data.shape_keys:
                c.shape_key_clear()
            if fantasy and ob is whole[1]:
                if n == 2 or mobile:
                    fine = c.data.attributes.get("fine")
                    _drop(c, faces=[i for i, d in enumerate(fine.data) if d.value] if fine else None)
                _reduce(c, max(t * ratio, 2600 if n == 1 else 1900))
            else:
                _reduce(c, max(t * ratio, 1500))
            if cut and ob is whole[1]:
                c = _join(c, parts[f"hair{n}"])
            c["layered"] = True
            c.hide_render = True
            c.hide_set(False)
            total += sum(len(q.vertices) - 2 for q in c.data.polygons)
        out.append(total)
    if cut:
        out[0] += sum(len(q.vertices) - 2 for q in parts["hair"].data.polygons)
        whole[1] = _join(whole[1], parts["hair"])
    k = whole[0].data.shape_keys
    print(f"HUMAN {name}: {height:.2f} m, skin {skin}, triangles per level {out}, {len(k.key_blocks) - 1 if k else 0} face shapes")
    return arm


FACES = {
    "smile": {"mouthSmileLeft": .8, "mouthSmileRight": .8, "cheekSquintLeft": .5, "cheekSquintRight": .5, "eyeSquintLeft": .25, "eyeSquintRight": .25},
    "angry": {"browDownLeft": 1, "browDownRight": 1, "noseSneerLeft": .5, "noseSneerRight": .5, "mouthPressLeft": .5, "mouthPressRight": .5,
              "eyeSquintLeft": .4, "eyeSquintRight": .4},
    "sad": {"browInnerUp": .9, "mouthFrownLeft": .8, "mouthFrownRight": .8, "eyeSquintLeft": .2, "eyeSquintRight": .2},
    "surprised": {"browInnerUp": .8, "browOuterUpLeft": .8, "browOuterUpRight": .8, "eyeWideLeft": .8, "eyeWideRight": .8, "jawOpen": .45},
    "blink": {"eyeBlinkLeft": 1, "eyeBlinkRight": 1},
    "talk": {"jawOpen": .4, "mouthFunnel": .25, "mouthLowerDownLeft": .3, "mouthLowerDownRight": .3},
}


def expression(arm, face):
    """Set the face for a picture: a name from FACES, {} for neutral, or your own {shape: 0-1}."""
    face = FACES[face] if isinstance(face, str) else face
    for ob in arm.children:
        if ob.type == "MESH" and ob.data.shape_keys:
            for k in ob.data.shape_keys.key_blocks[1:]:
                k.value = face.get(k.name, 0)
