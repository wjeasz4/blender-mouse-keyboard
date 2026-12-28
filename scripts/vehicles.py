"""Cars, trucks, ships and planes with parts that move on their own.

    import vehicles
    root = vehicles.make("car", colors={"paint": "#b3261e"})       # car, truck, ship, plane
    vehicles.finish(root, "car")                                   # palette with gloss, .blend and FBX

Every moving part is its own object with the pivot at its hub or hinge: Wheel_FL, Door_L, Steering, Propeller, Rudder ...
unity/BlendsmithVehicle.cs turns the wheels with the speed, steers and opens the doors by these names.
Front is -Y, meters. Sizes are real, so put length=5.0 or similar through size=.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

import kit as k

KINDS = {}


def kind(name, **colors):
    def add(fn):
        KINDS[name] = (colors, fn)
        return fn
    return add


class Shop:
    def __init__(self, name, colors):
        self.name, self.c = name, colors

    def m(self, n):
        look = {"paint": (.22, .35), "paint2": (.25, .3), "chrome": (.18, 1.0), "steel": (.45, .85), "rubber": (.9, 0), "dark": (.6, 0), "seat": (.75, 0), "wood": (.75, 0), "wood2": (.8, 0), "gold": (.3, .9)}.get(n, (.8, 0))
        return k.mat(n, self.c.get(n, "#808080"), *look)

    def light(self, n, e=1.5):
        return k.mat(n, self.c[n], .3, 0, e)

    @property
    def glass(self):
        return k.glass("glass", self.c.get("glass", "#8fb0ba"), .38)


def make(what, name=None, colors=None, size=1.0, **options):
    """Returns the body object; the moving parts are its children."""
    pal, fn = KINDS[what]
    s = Shop(name or what.title(), {**pal, **(colors or {})})
    root = fn(s, **options)
    if size != 1:
        for ob in (root, *root.children_recursive):
            ob.data.transform(Matrix.Scale(size, 4))
            ob.location *= size
    bpy.context.view_layer.update()
    n = sum(len(f.vertices) - 2 for o in (root, *root.children_recursive) for f in o.data.polygons)
    print(f"INFO {s.name}: {n} triangles, moving parts: {', '.join(sorted(o.name for o in root.children_recursive))}")
    return root


def finish(root, path):
    """One shiny palette material (plus glass and lights), then .blend and FBX."""
    obs = [root, *root.children_recursive]
    k.save(path + ".blend")
    k.atlas(obs, path + "_palette.png", root.name, gloss=True)
    k.export_fbx(path + ".fbx", obs)


def hull(name, stations, m, sides=20, smooth=45, tumble=0.0):
    """Closed body through sections along Y: (y, half width, z low, z high, squareness 2 round - 8 boxy)."""
    bm, L = bmesh.new(), []
    for y, w, a, b, p in stations:
        r = []
        for i in range(sides):
            t = 2 * math.pi * (i + .5) / sides
            c, s = math.cos(t), math.sin(t)
            z = (a + b) / 2 + (b - a) / 2 * math.copysign(abs(s) ** (2 / p), s)
            x = w * math.copysign(abs(c) ** (2 / p), c)
            r.append(bm.verts.new((x * (1 - tumble * max(0, (z - a) / (b - a) - .5) * 2), y, z)))
        L.append(r)
    for a, b in zip(L, L[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            bm.faces.new((a[i], b[i], b[j], a[j]))
    bm.faces.new(L[0])
    bm.faces.new(L[-1])
    return k._finish(bm, name, (0, 0, 0), (0, 0, 0), m, smooth=smooth)


def slab(name, outline, x0, x1, m, bevel=0.0):
    """Side view outline (y, z) pushed out from x0 to x1."""
    ob = k.prism(name, outline, abs(x1 - x0), (0, 0, 0), (0, 0, 0), m, bevel)
    ob.data.transform(Matrix(((0, 1, 0, (x0 + x1) / 2), (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))))
    ob.data.flip_normals()
    return ob


def grown(outline, d):
    """Outline made larger by d all round."""
    cx, cz = sum(p[0] for p in outline) / len(outline), sum(p[1] for p in outline) / len(outline)
    out = []
    n = len(outline)
    area = sum(outline[i][0] * outline[(i + 1) % n][1] - outline[(i + 1) % n][0] * outline[i][1] for i in range(n))
    sg = 1 if area > 0 else -1
    for i in range(n):
        a, b, c = Vector(outline[i - 1]), Vector(outline[i]), Vector(outline[(i + 1) % n])
        u, v = (b - a).normalized(), (c - b).normalized()
        n1, n2 = Vector((u.y, -u.x)) * sg, Vector((v.y, -v.x)) * sg
        q = (n1 + n2).normalized()
        out.append(tuple(b + q * d / max(.3, q.dot(n1))))
    return out


def wheel(s, r, w, side, spokes=5, rim="chrome", style="car"):
    """Wheel around the X axis at the origin; side +1 = outer face to the left (+X)."""
    P, t = [], w / 2
    rr = r * (.66 if style == "car" else .60)
    P.append(k.lathe("tire", [(rr * .97, -t * .72), (rr * 1.04, -t * .95), (r * .90, -t), (r * .98, -t * .80), (r, -t * .62), *[(r * q, t * z) for c in (-.38, 0, .38) for z, q in ((c - .07, 1), (c - .05, .965), (c + .05, .965), (c + .07, 1))], (r, t * .62), (r * .98, t * .80), (r * .90, t), (rr * 1.04, t * .95), (rr * .97, t * .72)], m=s.m("rubber"), sides=28, smooth=40))
    P.append(k.lathe("well", [(0, t * .02), (rr * .86, t * .02), (rr * .93, t * .62), (rr, t * .78), (rr, -t * .74), (rr * .9, -t * .60), (0, -t * .55)], m=s.m(rim), sides=28, smooth=40))
    P.append(k.lathe("disc", [(0, t * .05), (rr * .85, t * .05), (rr * .85, t * .025), (0, t * .025)], m=s.m("dark"), sides=24))
    if style == "car":
        for i in range(spokes):
            for d in (-.16, .16):
                a = 2 * math.pi * i / spokes
                p, q = Vector((math.cos(a + d * .4) * rr * .16, math.sin(a + d * .4) * rr * .16, t * .58)), Vector((math.cos(a + d) * rr * .93, math.sin(a + d) * rr * .93, t * .60))
                P.append(k.limb("spoke", [(*p, rr * .085), (*(p.lerp(q, .5) + Vector((0, 0, t * .05))), rr * .062), (*q, rr * .070)], s.m(rim), 6, 3, cap=.2))
        P.append(k.lathe("hub", [(0, t * .40), (rr * .24, t * .42), (rr * .20, t * .68), (rr * .10, t * .74), (0, t * .74)], m=s.m(rim), sides=16, smooth=40))
    else:
        P.append(k.lathe("dish", [(0, t * .06), (rr * .92, t * .06), (rr * .92, t * .30), (rr * .62, t * .12), (rr * .40, t * .45), (rr * .30, t * .75), (0, t * .78)], m=s.m(rim), sides=20, smooth=40))
        P += [k.cyl("bolt", rr * .055, t * .16, (math.cos(a) * rr * .50, math.sin(a) * rr * .50, t * .26), m=s.m("steel"), sides=6) for a in (2 * math.pi * i / 8 for i in range(8))]
    ob = k.join("wheel", P)
    ob.data.transform(Matrix.Rotation(math.radians(90 * side), 4, "Y"))
    return ob


def seat(s, x, y, z, w=.50, back=.62, tilt=14, d=.50, head=True):
    m = s.m("seat")
    a = math.radians(tilt)
    return [k.box("cushion", (w, d, .15), (x, y, z), (-5, 0, 0), m, .045, 3), k.box("back", (w * .94, .13, back), (x, y + d * .50, z + .08), (-tilt, 0, 0), m, .05, 3, .88),
            k.box("headrest", (w * .46, .10, .15), (x, y + d * .5 + math.sin(a) * (back + .10), z + .08 + math.cos(a) * (back + .03)), (-tilt, 0, 0), m, .035, 3)][:3 if head else 2]


def steering(s, p, r=.18, tilt=62):
    """Steering wheel; turns around its own shaft (local Z)."""
    P = [k.tube("ring", [(math.cos(a) * r, math.sin(a) * r, 0) for a in (2 * math.pi * i / 24 for i in range(25))], r * .085, s.m("dark"), 8), k.lathe("boss", [(0, -.03), (r * .30, -.025), (r * .26, .012), (0, .018)], m=s.m("dark"), sides=14, smooth=40)]
    P += [k.limb("arm", [(math.cos(a) * r * .2, math.sin(a) * r * .2, 0, r * .10), (math.cos(a) * r * .97, math.sin(a) * r * .97, 0, r * .075)], s.m("dark"), 6, 2, flat=.5) for a in map(math.radians, (0, 180, 270))]
    return P, Vector(p), tilt


def _steer(s, root, p, r=.18, tilt=62):
    P, p, t = steering(s, p, r)
    ob = k.part("Steering", P, (0, 0, 0), None)
    ob.parent, ob.location = root, p
    ob.rotation_euler = (math.radians(t), 0, 0)
    ob["pivot"] = tuple(p)
    return ob


# ---------- car ----------

@kind("car", paint="#b0241c", chrome="#c9ccd0", steel="#777b80", rubber="#1b1b1d", dark="#17181a", seat="#3a2c24", trim="#26272a", lamp="#fff6dd", tail="#d81f1a", amber="#f08a1c", glass="#7f9aa3", plate="#e9e9e4")
def car(s, taxi=False):
    """Four-door size family car, two doors open. Length 4.2 m."""
    paint, trim, dark = s.m("paint"), s.m("trim"), s.m("dark")
    ax, r, tw = (-1.30, 1.28), .335, .215
    low = hull("low", [(-2.12, .60, .34, .60, 4), (-2.08, .72, .27, .67, 4.5), (-1.95, .81, .22, .735, 5), (-1.6, .865, .20, .80, 5.5), (-1.15, .885, .19, .865, 6), (-.80, .89, .19, .905, 6), (0, .89, .19, .92, 6), (.9, .89, .19, .94, 6), (1.45, .88, .20, .955, 6), (1.85, .845, .23, .95, 5.5), (2.05, .77, .29, .90, 5), (2.11, .66, .36, .82, 4)], paint, 28, 40)
    top_rows = lambda d: [(0, .345, .80, .800 - d, 1.330 - d), (0, .345, .93, .785 - d, 1.240 - d), (0, .365, 1.12, .725 - d, 1.000 - d), (0, .385, 1.30, .655 - d, .760 - d), (0, .395, 1.385 - d * .6, .600 - d, .640 - d), (0, .40, 1.43 - d, .46 - d, .47 - d)]
    body = k.cut(low, k.loft("top", top_rows(0), paint, 28, 5.5, smooth=40), "UNION")
    # hollow cabin
    inner = k.cut(k.box("in", (1.56, 2.35, .62), (0, .30, .34), m=trim, bevel=.05, segs=2), k.loft("in2", top_rows(.045), trim, 28, 5.5), "UNION")
    body = k.cut(body, inner)
    # wheel arches
    for y in ax:
        for sg in (-1, 1):
            body = k.cut(body, k.cyl("arch", r * 1.16, .36, (sg * .56 if sg > 0 else -.92, y, r), (0, 90, 0), dark, 28))
    # window openings: side front, side rear, windscreen, rear window
    F = [(-.52, .965), (.355, .975), (.345, 1.315), (-.155, 1.315), (-.30, 1.225)]
    B = [(.445, .975), (1.18, .985), (1.02, 1.19), (.86, 1.305), (.445, 1.315)]
    for w in (F, B):
        for sg in (-1, 1):
            body = k.cut(body, slab("w", w, sg * .45, sg * 1.0, trim))
    ws = [(-.66, .975), (.66, .975), (.545, 1.325), (-.545, 1.325)]
    body = k.cut(body, k.prism("ws", ws, 1.0, (0, -.75, 0), m=trim))
    body = k.cut(body, k.prism("rw", [(-.62, 1.02), (.62, 1.02), (.53, 1.315), (-.53, 1.315)], .9, (0, 1.42, 0), m=trim))
    # doors
    D = [(-.735, .285), (.385, .285), (.402, .93), (.392, 1.350), (-.175, 1.350), (-.345, 1.255), (-.66, .945), (-.745, .87)]
    glass = k.loft("glass", top_rows(.018)[1:5], s.glass, 28, 5.5, hollow=.008, smooth=40)
    doors = []
    for sg in (-1, 1):
        d = k.cut(k.copy(body, name="door"), slab("d", D, sg * .62, sg * 1.0, trim), "INTERSECT")
        body = k.cut(body, slab("d", grown(D, .007), sg * .61, sg * 1.0, trim))
        g = k.cut(k.copy(glass, name="g"), slab("d", grown(D, -.003), sg * .3, sg * 1.0, s.glass), "INTERSECT")
        glass = k.cut(glass, slab("d", grown(D, .004), sg * .3, sg * 1.0, s.glass))
        x = sg * .892
        doors.append((sg, [d, g, k.box("handle", (.022, .17, .030), (x, .22, .80), m=s.m("chrome"), bevel=.009, segs=2), k.box("panel", (.03, .95, .42), (sg * .775, -.16, .42), m=s.m("seat"), bevel=.012),
                           k.limb("mirrorarm", [(sg * .80, -.52, .965, .022), (sg * .93, -.56, .985, .020)], paint, 8, 2), k.loft("mirror", [(sg * .985, -.575, .93, .085, .045), (sg * .985, -.575, .95, .105, .060), (sg * .985, -.575, 1.04, .105, .060), (sg * .985, -.575, 1.06, .085, .045)], paint, 14, 4), k.box("mirrorglass", (.17, .006, .085), (sg * .985, -.516, .953), m=s.m("chrome"), bevel=.002)]))
    P = [body, glass]
    # face and back
    P += [k.box("grille", (.86, .06, .125), (0, -2.095, .435), m=dark, bevel=.02, segs=2), k.box("bumper", (1.24, .12, .09), (0, -2.09, .285), m=trim, bevel=.03, segs=2), k.box("rbumper", (1.36, .16, .13), (0, 2.06, .33), m=trim, bevel=.03, segs=2)]
    P += [k.box("bar", (.82, .062, .012), (0, -2.104, .455 + .032 * i), m=s.m("chrome"), bevel=.003) for i in range(3)]
    for sg in (-1, 1):
        P += [k.ball("lampcase", (.36, .26, .155), (sg * .60, -1.965, .605), (0, 0, sg * 16), dark, 18), k.ball("lamp", (.31, .26, .115), (sg * .60, -1.985, .607), (0, 0, sg * 16), s.light("lamp"), 16),
              k.box("tail", (.34, .14, .12), (sg * .565, 2.045, .645), (0, 0, sg * 17), s.light("tail", 1.0), .03, 2), k.box("amber", (.10, .09, .05), (sg * .61, -2.035, .385), (0, 0, sg * -14), s.light("amber", .6), .015, 2),
              k.lathe("exhaust", [(.026, 0), (.034, 0), (.034, .55), (.026, .55), (.026, .02)], (sg * .50, 2.16, .262), (90, 0, 0), s.m("chrome"), 14, smooth=40)]
        P.append(k.tube("sill", [(sg * .845, -.90, .235), (sg * .850, 0, .230), (sg * .845, .88, .235)], .036, trim, 8))
        P.append(k.limb("wiper", [(sg * .10 - .18, -.895, .965, .008), (sg * .10 + .16, -.735, 1.075, .006)], dark, 5, 2))
    P += [k.box("plate", (.42, .012, .10), (0, -2.128, .275), m=s.m("plate"), bevel=.003), k.box("rplate", (.42, .012, .10), (0, 2.108, .50), m=s.m("plate"), bevel=.003), k.lathe("badge", [(0, 0), (.036, 0), (.030, .010), (0, .013)], (0, -2.128, .60), (90, 0, 0), s.m("chrome"), 16, smooth=40)]
    # cabin
    P += [k.box("floor", (1.54, 2.3, .03), (0, .30, .335), m=dark), k.box("dash", (1.50, .34, .24), (0, -.72, .68), m=trim, bevel=.05, segs=3), k.box("cluster", (.34, .10, .09), (.36, -.60, .90), (12, 0, 0), dark, .025, 2), k.box("console", (.22, .95, .20), (0, -.10, .36), m=trim, bevel=.03, segs=2),
          k.limb("lever", [(0, -.20, .54, .010), (0, -.23, .68, .010), (0, -.23, .69, .024)], s.m("chrome"), 8, 4), k.box("screen", (.24, .02, .13), (0, -.565, .84), (12, 0, 0), s.m("steel"), .006)]
    P += seat(s, .37, .02, .44) + seat(s, -.37, .02, .44) + seat(s, 0, .80, .44, 1.32, .50, 16, head=False)
    if taxi:
        P.append(k.box("sign", (.40, .16, .12), (0, .35, 1.425), m=s.light("lamp"), bevel=.02, segs=2))
    root = k.part(s.name, P)
    for sg, obs in doors:
        k.part(f"Door_{'L' if sg > 0 else 'R'}", obs, (sg * .86, -.735, .60), root)
    for q, y in zip("FR", ax):
        for sg in (-1, 1):
            w = wheel(s, r, tw, sg)
            w.data.transform(Matrix.Translation((sg * (.885 - tw / 2), y, r)))
            k.part(f"Wheel_{q}{'L' if sg > 0 else 'R'}", w, (sg * (.885 - tw / 2), y, r), root)
    _steer(s, root, (.37, -.50, .90))
    return root


# ---------- truck ----------

@kind("truck", paint="#2f5f8f", paint2="#d9d5c8", chrome="#c9ccd0", steel="#5d6166", rubber="#1b1b1d", dark="#17181a", seat="#4a3a2c", trim="#2a2b2e", lamp="#fff6dd", tail="#d81f1a", amber="#f08a1c", glass="#7f9aa3", wood="#8a6238", plate="#e9e9e4")
def truck(s, box=False):
    """Cargo truck with an open wooden bed and a tailgate; box=True gives a closed box with two rear doors. 6.6 m."""
    paint, trim, dark, steel = s.m("paint"), s.m("trim"), s.m("dark"), s.m("steel")
    r, tw, ax = .48, .30, (-2.30, 1.75)
    cab = hull("cab", [(-3.30, 1.00, .62, 1.52, 9), (-3.26, 1.06, .56, 1.60, 9), (-2.98, 1.09, .55, 2.36, 9), (-2.88, 1.10, .55, 2.48, 9), (-2.72, 1.10, .55, 2.55, 9), (-1.62, 1.10, .55, 2.57, 9), (-1.56, 1.06, .59, 2.52, 9)], paint, 28, 38, tumble=.07)
    cab = k.cut(cab, hull("in", [(-3.16, .98, .92, 1.50, 9), (-2.90, 1.02, .92, 2.32, 9), (-2.70, 1.03, .92, 2.47, 9), (-1.66, 1.03, .92, 2.48, 9)], trim, 28, 38, tumble=.07))
    for sg in (-1, 1):
        cab = k.cut(cab, k.cyl("arch", r * 1.18, .50, (.70 if sg > 0 else -1.20, ax[0], r), (0, 90, 0), dark, 28))
    cab = k.cut(cab, k.prism("ws", [(-.90, 1.58), (.90, 1.58), (.82, 2.28), (-.82, 2.28)], .9, (0, -3.1, 0), m=trim))
    cab = k.cut(cab, k.prism("rw", [(-.55, 1.70), (.55, 1.70), (.55, 2.15), (-.55, 2.15)], .4, (0, -1.55, 0), m=trim))
    W = [(-2.90, 1.58), (-1.93, 1.58), (-1.93, 2.24), (-2.66, 2.24)]
    D = [(-2.955, 1.12), (-2.72, 1.12), (-2.52, 1.08), (-1.85, 1.08), (-1.85, 2.32), (-2.70, 2.32), (-2.965, 1.56)]
    glass = hull("glass", [(-3.225, 1.02, 1.45, 1.62, 9), (-2.965, 1.055, 1.40, 2.36, 9), (-2.75, 1.065, 1.40, 2.40, 9), (-1.60, 1.065, 1.40, 2.40, 9)], s.glass, 28, 38, tumble=.09)
    glass = k.cut(glass, hull("gi", [(-3.215, 1.01, 1.40, 1.61, 9), (-2.955, 1.047, 1.30, 2.352, 9), (-2.75, 1.057, 1.30, 2.39, 9), (-1.61, 1.057, 1.30, 2.39, 9)], s.glass, 28, 38, tumble=.09))
    glass = k.cut(glass, k.box("b", (3, 4, 1.5), (0, -2.4, .06), m=s.glass))
    glass = k.cut(glass, k.box("b", (3, 4, 1.0), (0, -2.4, 2.30), m=s.glass))
    doors = []
    for sg in (-1, 1):
        cab = k.cut(cab, slab("w", W, sg * .6, sg * 1.3, trim))
        d = k.cut(k.copy(cab, name="door"), slab("d", D, sg * .85, sg * 1.3, trim), "INTERSECT")
        cab = k.cut(cab, slab("d", grown(D, .009), sg * .84, sg * 1.3, trim))
        g = k.cut(k.copy(glass, name="g"), slab("d", grown(D, -.003), sg * .6, sg * 1.3, s.glass), "INTERSECT")
        glass = k.cut(glass, slab("d", grown(D, .005), sg * .6, sg * 1.3, s.glass))
        doors.append((sg, [d, g, k.box("handle", (.03, .20, .035), (sg * 1.105, -2.05, 1.36), m=s.m("chrome"), bevel=.01, segs=2)] +
                      [k.tube("mirrorarm", [(sg * 1.06, -2.86, z), (sg * 1.30, -2.98, z)], .012, dark, 6) for z in (1.72, 2.12)] + [k.box("mirror", (.20, .06, .46), (sg * 1.32, -2.985, 1.69), m=dark, bevel=.02, segs=2), k.box("mirrorglass", (.165, .006, .40), (sg * 1.32, -2.95, 1.72), m=s.m("chrome"))]))
    P = [cab, glass, k.box("grille", (1.35, .07, .52), (0, -3.300, .92), m=dark, bevel=.03, segs=2), k.box("bumper", (2.22, .26, .28), (0, -3.30, .48), m=s.m("chrome"), bevel=.05, segs=2), k.box("step", (2.16, .40, .06), (0, -3.10, .42), m=steel)]
    P += [k.box("bar", (1.30, .08, .035), (0, -3.312, .97 + .10 * i), m=s.m("chrome"), bevel=.01) for i in range(5)]
    for sg in (-1, 1):
        P += [k.lathe("lampring", [(.125, 0), (.135, .02), (.125, .06), (.10, .06)], (sg * .86, -3.265, 1.06), (90, 0, 0), s.m("chrome"), 20, smooth=40), k.ball("lamp", (.21, .10, .21), (sg * .86, -3.305, 1.06), m=s.light("lamp"), sides=16), k.box("amber", (.16, .06, .07), (sg * .86, -3.29, 1.25), m=s.light("amber", .6), bevel=.015),
              k.box("rail", (.12, 6.0, .28), (sg * .40, .10, .69), m=dark), k.box("stepside", (.34, .46, .05), (sg * .97, -1.72, .50), m=steel, bevel=.01), k.box("tank", (.42, .85, .42), (sg * .80, -.55, .42), m=s.m("steel"), bevel=.09, segs=3),
              k.box("tail", (.26, .06, .11), (sg * .85, 3.24, .72), m=s.light("tail", 1.0), bevel=.015), k.box("flap", (.52, .02, .42), (sg * .86, 2.42, .24), m=dark)]
        for y in (ax[1],):
            P.append(k.prism("guard", [(math.cos(a) * q, math.sin(a) * q) for q, rng in ((.545, range(13)), (.525, range(12, -1, -1))) for a in (math.radians(15 + 150 * i / 12) for i in rng)], .56, (sg * .84, y, r), (0, 0, 90), dark))
    for y in ax:
        P.append(k.cyl("axle", .07, 1.7, (-.85, y, r), (0, 90, 0), dark, 10))
    P += [k.lathe("stack", [(.05, 0), (.05, 1.75), (.065, 1.78), (.055, 1.95), (.045, 1.95), (.04, 1.8)], (-.98, -1.42, .75), m=s.m("chrome"), sides=14, smooth=40), k.box("plate", (.50, .012, .12), (0, -3.436, .56), m=s.m("plate")), k.box("beam", (2.0, .10, .12), (0, 3.16, .60), m=dark)]
    P += seat(s, .52, -2.28, 1.12, .56, .70) + seat(s, -.42, -2.28, 1.12, .95, .70) + [k.box("dash", (1.96, .36, .30), (0, -2.94, 1.28), m=trim, bevel=.05, segs=3), k.box("floor", (2.0, 1.45, .03), (0, -2.38, .915), m=dark)]
    # bed
    y0, y1, z = -1.32, 3.22, 1.08
    gates = []
    if box:
        L = y1 - y0
        P += [k.box("base", (2.24, L, .10), (0, (y0 + y1) / 2, z), m=steel)]
        P += [k.box("wall", (.05, L, 2.2), (sg * 1.10, (y0 + y1) / 2, z + .10), m=s.m("paint2")) for sg in (-1, 1)] + [k.box("front", (2.2, .05, 2.2), (0, y0 + .025, z + .10), m=s.m("paint2")), k.box("roof", (2.26, L, .06), (0, (y0 + y1) / 2, z + 2.30), m=s.m("paint2"), bevel=.02)]
        P += [k.box("rib", (.05, .05, 2.2), (sg * 1.135, y0 + .30 + i * (L - .6) / 6, z + .10), m=s.m("paint2"), bevel=.012) for sg in (-1, 1) for i in range(7)]
        P += [k.box("frame", (.07, .07, 2.3), (sg * 1.10, y1, z + .05), m=steel) for sg in (-1, 1)]
        for sg in (-1, 1):
            q = [k.box("leaf", (1.05, .045, 2.14), (sg * .532, y1 + .012, z + .13), m=s.m("paint2"), bevel=.01), k.cyl("bar", .018, 2.1, (sg * .16, y1 + .055, z + .15), m=steel, sides=8), k.box("grip", (.20, .03, .04), (sg * .24, y1 + .075, z + .95), m=steel, bevel=.008)]
            gates.append((f"BackDoor_{'L' if sg > 0 else 'R'}", q, (sg * 1.06, y1 + .02, z + 1.2)))
    else:
        wood = s.m("wood")
        P += [k.box("plank", (.218, y1 - y0, .06), (-1.0 + .2225 * i, (y0 + y1) / 2, z), m=wood, bevel=.008) for i in range(10)]
        P += [k.box("cross", (2.2, .10, .12), (0, y0 + .3 + i * .78, z - .12), m=dark) for i in range(6)]
        for sg in (-1, 1):
            P += [k.box("side", (.045, y1 - y0, .19), (sg * 1.12, (y0 + y1) / 2, z + .04 + .215 * i), m=wood, bevel=.008) for i in range(3)]
            P += [k.box("post", (.06, .08, .76), (sg * 1.165, y0 + .10 + i * (y1 - y0 - .2) / 4, z - .06), m=steel, bevel=.008) for i in range(5)]
        P += [k.box("head", (2.24, .05, .30), (0, y0, z + .04 + .33 * i), m=wood, bevel=.008) for i in range(3)] + [k.box("hpost", (.07, .07, 1.12), (x, y0 - .05, z - .06), m=steel) for x in (-.9, 0, .9)]
        q = [k.box("gate", (2.18, .045, .19), (0, y1 + .01, z + .04 + .215 * i), m=wood, bevel=.008) for i in range(3)] + [k.box("strap", (.07, .06, .68), (x, y1 + .04, z + .02), m=steel, bevel=.008) for x in (-.8, 0, .8)]
        gates.append(("Tailgate", q, (0, y1 + .02, z + .03)))
    root = k.part(s.name, P)
    for sg, obs in doors:
        k.part(f"Door_{'L' if sg > 0 else 'R'}", obs, (sg * 1.08, -2.955, 1.6), root)
    for n, q, p in gates:
        k.part(n, q, p, root)
    for q, y in zip("FR", ax):
        for sg in (-1, 1):
            c = Vector((sg * .93, y, r))
            w = [wheel(s, r, tw, sg, rim="steel", style="truck")]
            w[0].data.transform(Matrix.Translation(c))
            if q == "R":
                w.append(wheel(s, r, tw, sg, rim="steel", style="truck"))
                w[1].data.transform(Matrix.Translation(c - Vector((sg * .33, 0, 0))))
            k.part(f"Wheel_{q}{'L' if sg > 0 else 'R'}", w, c, root)
    _steer(s, root, (.52, -2.72, 1.62), .23, 48)
    return root


# ---------- plane ----------

@kind("plane", paint="#d8d2c2", paint2="#a8322a", chrome="#c9ccd0", steel="#5d6166", rubber="#1b1b1d", dark="#17181a", seat="#5a3a26", trim="#33343a", glass="#8fb0ba", lamp="#fff6dd", red="#e02a20", green="#25c04a")
def plane(s):
    """Propeller plane, wingspan 9 m. Propeller, Rudder, Elevator, Aileron_L/R, Canopy and wheels move."""
    paint, red, dark = s.m("paint"), s.m("paint2"), s.m("dark")
    F = [(-3.05, .40, .98, 1.86, 2.2), (-2.95, .47, .90, 1.93, 2.3), (-2.4, .54, .82, 2.02, 2.5), (-1.7, .57, .80, 2.08, 2.6), (-.9, .58, .80, 2.10, 2.6), (.1, .56, .83, 2.10, 2.5), (1.0, .46, .98, 2.02, 2.4), (2.2, .29, 1.22, 1.90, 2.3), (3.2, .15, 1.42, 1.80, 2.2), (3.55, .07, 1.52, 1.74, 2)]
    body = hull("body", F, paint, 26, 50)
    body = k.cut(body, k.loft("pit", [(0, -.42, 1.30, .40, .82), (0, -.42, 2.4, .42, .84)], dark, 20, 3.5))
    P = [body, k.lathe("cowl", [(.36, 0), (.50, -.03), (.60, .12), (.655, .45), (.65, .70), (.60, .72)], (0, -3.12, 1.42), (-90, 0, 0), red, 28, smooth=50), k.lathe("intake", [(0, 0), (.37, 0), (.38, -.02)], (0, -3.135, 1.42), (-90, 0, 0), dark, 24)]
    P += [k.box("cyl", (.10, .06, .22), (math.cos(a) * .26, -3.13, 1.42 + math.sin(a) * .26 - .11), (0, 0, 0), s.m("steel"), .02) for a in (2 * math.pi * i / 7 for i in range(7))]
    P += [k.lathe("exhaust", [(.03, 0), (.04, 0), (.04, .34), (.03, .34)], (sg * .50, -2.30, 1.06), (-80, 0, sg * 8), s.m("steel"), 10) for sg in (-1, 1)]

    def foil(rows, m, name="wing", n=14):
        """Wing through sections (x, y front, chord, z, thickness): rounded nose, sharp tail edge."""
        bm, L = bmesh.new(), []
        for x, y, c, z, t in rows:
            r = []
            for i in range(n):
                a = 2 * math.pi * i / n
                u = .5 - .5 * math.cos(a)
                h = t * c * (2.6 * (math.sqrt(u) * .5 - .19 * u - .31 * u * u)) if u < .999 else 0
                r.append(bm.verts.new((x, y + u * c, z + (h * 1.25 if a < math.pi else -h * .75))))
            L.append(r)
        for a, b in zip(L, L[1:]):
            for i in range(n):
                j = (i + 1) % n
                bm.faces.new((a[i], a[j], b[j], b[i]))
        bm.faces.new(L[0])
        bm.faces.new(L[-1])
        return k._finish(bm, name, (0, 0, 0), (0, 0, 0), m, smooth=50)
    move = []
    for sg in (-1, 1):
        w = foil([(sg * x, y, c, z, t) for x, y, c, z, t in ((.25, -1.65, 1.62, 1.04, .15), (1.5, -1.62, 1.50, 1.13, .14), (3.4, -1.52, 1.20, 1.27, .12), (4.15, -1.42, .98, 1.325, .11), (4.42, -1.22, .60, 1.345, .09), (4.50, -1.02, .22, 1.35, .06))], paint)
        A = lambda d: k.box("cut", (1.60 + d, .60, .6), (sg * 3.05, -.30 - d / 2, 1.0), (0, 0, sg * -5.0), red)
        ail = k.cut(k.copy(w, name="ail"), A(0), "INTERSECT")
        P.append(k.cut(w, A(.024)))
        ail.data.materials.clear()
        ail.data.materials.append(red)
        for q in ail.data.polygons:
            q.material_index = 0
        move.append((f"Aileron_{'L' if sg > 0 else 'R'}", [ail], (sg * 3.05, -.59, 1.25)))
        P += [k.lathe("round", [(.155, 0), (.155, .003)], (sg * 3.4, -.98, 1.355), (0, sg * -4, 0), red, 24), k.ball("tip", (.07, .12, .07), (sg * 4.50, -.98, 1.36), m=s.light("red" if sg > 0 else "green", 2), sides=10)]
        P.append(foil([(sg * x, y, c, 1.66, .10) for x, y, c in ((.04, 2.66, .52), (1.1, 2.80, .40), (1.38, 2.94, .24))], paint, "tailplane"))
        move.append(("Elevator", [foil([(sg * x, y, c, 1.66, .07) for x, y, c in ((.13, 3.20, .30), (1.1, 3.215, .24), (1.36, 3.195, .14))], red, "elev")], (0, 3.20, 1.665)))
        # gear
        P += [k.limb("leg", [(sg * 1.02, -1.35, 1.08, .055), (sg * 1.10, -1.42, .62, .045), (sg * 1.10, -1.44, .34, .040)], s.m("steel"), 10, 5), k.loft("spat", [(sg * 1.10, -1.38, .20, .12, .30), (sg * 1.10, -1.40, .34, .135, .36), (sg * 1.10, -1.42, .50, .10, .26), (sg * 1.10, -1.42, .60, .05, .10)], red, 16, 2.2)]
    fin = foil([(x, y, c, 0, .10) for x, y, c in ((0, 2.55, .74), (.75, 2.93, .46), (.98, 3.10, .28))], paint, "fin")
    fin.data.transform(Matrix.Translation((0, 0, 1.70)) @ Matrix.Rotation(math.radians(-90), 4, "Y"))
    rud = foil([(x, y, c, 0, .08) for x, y, c in ((-.18, 3.31, .34), (.70, 3.41, .30), (.96, 3.40, .16))], red, "rud")
    rud.data.transform(Matrix.Translation((0, 0, 1.70)) @ Matrix.Rotation(math.radians(-90), 4, "Y"))
    move.append(("Rudder", [rud], (0, 3.32, 1.9)))
    P.append(fin)
    P += [k.limb("tailleg", [(0, 3.12, 1.48, .03), (0, 3.22, 1.28, .024)], s.m("steel"), 8, 2)]
    P += seat(s, 0, -.32, 1.36, .50, .60, 12, .46) + [k.box("dash", (.74, .16, .26), (0, -1.08, 1.82), m=s.m("trim"), bevel=.03, segs=2), k.limb("stick", [(0, -.72, 1.36, .014), (0, -.70, 1.70, .014), (0, -.70, 1.72, .026)], dark, 8, 4)]
    P += [k.lathe("dial", [(0, 0), (.05, 0), (.055, .012), (.045, .016), (0, .010)], (x, -.998, 1.95), (-90, 0, 0), s.m("chrome"), 14) for x in (-.20, 0, .20)]
    wind = k.loft("wind", [(0, -.92, 2.02, .40, .34), (0, -.80, 2.20, .33, .25), (0, -.70, 2.36, .22, .14)], s.glass, 20, 2.6, hollow=.012, smooth=50)
    P.append(k.cut(wind, k.box("half", (1.2, 1.0, 1.0), (0, -.80 + .56, 1.9), m=s.glass)))
    can = k.loft("canopy", [(0, -.18, 2.02, .42, .56), (0, -.16, 2.25, .36, .50), (0, -.14, 2.40, .24, .40), (0, -.12, 2.44, .10, .26)], s.glass, 22, 2.6, hollow=.012, smooth=50)
    rib = lambda y, q: k.tube("rib", [(math.sin(a) * .425 * q, y, 2.03 + math.cos(a) * .415 * q) for a in (math.radians(-88 + 176 * i / 14) for i in range(15))], .014, s.m("steel"), 6)
    move.append(("Canopy", [can, rib(-.62, .90), rib(-.10, 1.0), rib(.30, .86)], (0, .35, 2.04)))
    # propeller
    pr = [k.lathe("spinner", [(.17, 0), (.165, .08), (.12, .22), (.05, .32), (0, .35)], (0, -3.14, 1.42), (90, 0, 0), red, 20, smooth=60)]
    for i in range(3):
        b = foil([(.10, -.05, .13, 0, .30), (.30, -.10, .20, 0, .16), (.70, -.10, .21, 0, .09), (1.02, -.075, .15, 0, .07), (1.10, -.04, .06, 0, .05)], dark, "blade", 10)
        b.data.transform(Matrix.Translation((0, -3.24, 1.42)) @ Matrix.Rotation(math.radians(90 + 120 * i), 4, "Y") @ Matrix.Rotation(math.radians(58), 4, "X"))
        pr.append(b)
    move.append(("Propeller", pr, (0, -3.24, 1.42)))
    root = k.part(s.name, P)
    done = {}
    for n, q, p in move:
        done.setdefault(n, ([], p))[0].extend(q)
    for n, (q, p) in done.items():
        k.part(n, q, p, root)
    for n, x, y, r, w in (("Wheel_L", 1.10, -1.44, .24, .13), ("Wheel_R", -1.10, -1.44, .24, .13), ("Wheel_Tail", 0, 3.24, .13, .07)):
        q = wheel(s, r, w, 1 if x >= 0 else -1, rim="steel", style="truck")
        c = Vector((x, y, r if n != "Wheel_Tail" else 1.20))
        q.data.transform(Matrix.Translation(c))
        k.part(n, q, c, root)
    return root


# ---------- ship ----------

@kind("ship", wood="#7a5230", wood2="#4f3421", deck="#a8814f", paint="#8c2f2b", gold="#c79a3c", sail="#e9e0c8", rope="#5a4632", iron="#2c2d30", lamp="#ffd27a", flag="#1c1c20")
def ship(s, sails=True, guns=4):
    """Two-masted sailing ship, hull 14 m, waterline at z = 0. Helm, Rudder, Anchor, Hatch and every Sail and Cannon are separate."""
    wood, dark, deck, gold, iron, rope = (s.m(n) for n in ("wood", "wood2", "deck", "gold", "iron", "rope"))
    # sections: y, half width at the rail, rail height, keel depth
    S = [(-6.6, .10, 2.55, .30), (-6.1, .62, 2.40, -.55), (-5.2, 1.25, 2.20, -1.05), (-3.8, 1.78, 2.00, -1.25), (-2.0, 2.05, 1.85, -1.30), (0, 2.12, 1.80, -1.30), (2.2, 2.08, 1.85, -1.28), (4.0, 1.95, 2.0, -1.15), (5.4, 1.75, 2.15, -.85), (6.3, 1.58, 2.25, -.25)]
    curve = [k._spline([(q[0], q[i], 0, 0) for q in S], 26) for i in (1, 2, 3)]
    secs = [(a[0], max(.06, a[1]), b[1], c[1]) for a, b, c in zip(*curve)]
    prof = [(1.0, 1.0), (1.015, .80), (1.03, .60), (1.0, .42), (.90, .27), (.70, .14), (.42, .055), (.0, .0)]           # (width, height 0 keel - 1 rail)

    def shell(d, top, m, z_top=None, name="hull"):
        bm, L = bmesh.new(), []
        for y, w, zr, zk in secs:
            w, zk = max(.02, w - d), zk + d
            z1 = (zr if z_top is None else min(zr, z_top(y))) + top
            half = [(w * a, zk + (z1 - zk) * b) for a, b in prof]
            r = [bm.verts.new((x, y, z)) for x, z in half] + [bm.verts.new((-x, y, z)) for x, z in half[-2::-1]]
            L.append(r)
        for a, b in zip(L, L[1:]):
            for i in range(len(a) - 1):
                bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
            bm.faces.new((a[-1], a[0], b[0], b[-1]))
        bm.faces.new(L[0])
        bm.faces.new(L[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return k._finish(bm, name, (0, 0, 0), (0, 0, 0), m, smooth=40)
    dz = lambda y: 1.05 + .012 * y * y * (.6 if y > 0 else .9)
    hull_ = k.cut(shell(0, 0, wood), shell(.10, .5, dark, name="in"))
    bm = bmesh.new()
    bm.from_mesh(hull_.data)
    bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=(0, 0, 0), plane_no=(0, 0, 1))      # a straight waterline
    bm.to_mesh(hull_.data)
    bm.free()
    me = hull_.data
    me.materials.append(s.m("paint"))
    me.materials.append(dark)
    names = [m.name for m in me.materials]
    for f in me.polygons:
        c = f.center
        if c.z < 0 and abs(f.normal.y) < .95:
            f.material_index = names.index("wood2")
    at = lambda y: next((tuple(a[i] + (b[i] - a[i]) * (y - a[0]) / (b[0] - a[0]) for i in range(4)) for a, b in zip(secs, secs[1:]) if a[0] <= y <= b[0]), secs[-1])

    def wide(y, z):
        """Half width of the hull at height z."""
        _, w, zr, zk = at(y)
        t = (z - zk) / (zr - zk)
        for (w0, h0), (w1, h1) in zip(prof, prof[1:]):
            if h1 <= t <= h0:
                return w * (w1 + (w0 - w1) * (t - h1) / (h0 - h1))
        return w
    P = [hull_]
    # deck planks follow the hull
    n = 9
    for i in range(-n, n + 1):
        ys = [-5.6 + 11.6 * j / 14 for j in range(15)]
        rows = [(y, (wide(y, dz(y)) - .06)) for y in ys]
        bm, L = bmesh.new(), []
        for y, w in rows:
            a, b = (i - .47) / (n + .5) * w, (i + .47) / (n + .5) * w
            z = dz(y)
            L.append([bm.verts.new(p) for p in ((a, y, z), (b, y, z), (b, y, z - .05), (a, y, z - .05))])
        for a, b in zip(L, L[1:]):
            for q in range(4):
                bm.faces.new((a[q], a[(q + 1) % 4], b[(q + 1) % 4], b[q]))
        bm.faces.new(L[0])
        bm.faces.new(L[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        P.append(k._finish(bm, "plank", (0, 0, 0), (0, 0, 0), deck))
    for sg in (-1, 1):
        rail = lambda dz_, dx, rr, m, y0=-6.4, y1=6.25: k.limb("rail", [(sg * (wide(y, at(y)[2] + dz_ if dz_ < 0 else at(y)[2]) + dx), y, at(y)[2] + dz_, rr) for y in (y0 + (y1 - y0) * i / 12 for i in range(13))], m, 8, 30, cap=.2)
        P += [rail(.03, -.04, .085, dark), rail(-.42, .02, .055, s.m("gold")), rail(-.80, .025, .075, dark), rail(-1.35, .02, .06, dark)]
        for i in range(17):
            y = -5.6 + 11.4 * i / 16
            w = wide(y, at(y)[2] - .1)
            P.append(k.box("rib", (.09, .13, at(y)[2] - dz(y) + .02), (sg * (w - .12), y, dz(y) - .01), m=dark, bevel=.015))
    P += [k.limb("stem", [(0, -6.62, 2.75, .13), (0, -6.62, 1.6, .13), (0, -6.35, .5, .12), (0, -5.6, -.75, .12), (0, -4.0, -1.28, .10), (0, 0, -1.36, .10), (0, 5.6, -1.30, .10), (0, 6.30, -1.18, .10), (0, 6.42, -.4, .10), (0, 6.42, 1.3, .10)], dark, 8, 34), k.prism("deadwood", [(4.4, -1.30), (6.40, -1.18), (6.42, .4), (5.9, -.2)], .14, (0, 0, 0), (0, 0, 90), dark, .02), k.limb("sprit", [(0, -5.4, 2.45, .15), (0, -7.4, 3.15, .115), (0, -9.4, 3.9, .06)], wood, 10, 8)]
    P += [k.limb("figure", [(0, -6.70, 2.35, .12), (0, -6.95, 2.62, .15), (0, -7.02, 2.90, .11), (0, -7.12, 3.0, .10)], gold, 10, 8)]
    # stern cabin with windows, raised deck
    zc = 2.55
    P += [k.box("cabin", (3.0, 1.95, zc - 1.0), (0, 5.15, 1.05), m=wood, bevel=.05, taper=1.02), k.box("poop", (3.36, 2.35, .10), (0, 5.15, zc), m=deck, bevel=.03), k.box("cornice", (3.46, .16, .16), (0, 4.02, zc - .04), m=dark, bevel=.03), k.box("doorframe", (.98, .10, 1.42), (0, 4.17, 1.10), m=dark, bevel=.02)]
    stern = k.prism("stern", [(-1.60, .85), (1.60, .85), (1.68, 2.3), (1.55, 3.15), (.7, 3.42), (-.7, 3.42), (-1.55, 3.15), (-1.68, 2.3)], .16, (0, 6.32, 0), m=wood, bevel=.04)
    P += [stern, k.tube("scroll", [(-1.55, 6.36, 3.18), (-.7, 6.36, 3.46), (.7, 6.36, 3.46), (1.55, 6.36, 3.18)], .07, gold, 8), k.box("ledge", (3.3, .18, .12), (0, 6.42, 1.28), m=gold, bevel=.03), k.box("ledge2", (3.3, .18, .10), (0, 6.42, 2.34), m=gold, bevel=.03)]
    for x in (-1.08, -.36, .36, 1.08):
        P += [k.frame("wf", [(-.30, 0), (.30, 0), (.30, .84), (-.30, .84)], [(-.235, .065), (.235, .065), (.235, .775), (-.235, .775)], .16, (x, 6.42, 1.43), m=gold, bevel=.015), k.box("pane", (.48, .06, .72), (x, 6.42, 1.49), m=s.light("lamp", 1.2)), k.box("mull", (.03, .12, .74), (x, 6.43, 1.48), m=dark), k.box("mull", (.50, .11, .03), (x, 6.43, 1.84), m=dark)]
    for sg in (-1, 1):
        P += [k.lathe("lantern", [(0, 0), (.10, .03), (.13, .10), (.15, .36), (.17, .40), (.05, .52), (0, .60)], (sg * 1.35, 6.45, 3.28), m=s.light("lamp", 2.0), sides=8), k.cyl("post", .035, .36, (sg * 1.35, 6.45, 2.98), m=iron, sides=8)]
        for i in range(5):
            P.append(k.lathe("baluster", [(.05, 0), (.03, .10), (.055, .30), (.03, .50), (.05, .62)], (sg * 1.58, 4.12 + .46 * i, zc + .10), m=wood, sides=8, smooth=50))
        P.append(k.limb("handrail", [(sg * 1.58, 4.0, zc + .74, .06), (sg * 1.58, 6.28, zc + .80, .06)], dark, 8, 3))
        P += [k.box("stair", (.62, .24, .07), (sg * 1.18, 3.95 - .24 * i, zc - .16 - .24 * i), m=deck, bevel=.012) for i in range(6)]
        P += [k.box("string", (.06, 1.92, .16), (sg * 1.18 + d, 3.36, 1.68), (45, 0, 0), dark, .01) for d in (-.33, .33)]
    P += [k.lathe("baluster", [(.05, 0), (.03, .10), (.055, .30), (.03, .50), (.05, .62)], (-.66 + .33 * i, 4.04, zc + .10), m=wood, sides=8, smooth=50) for i in range(5)] + [k.limb("handrail", [(-.76, 4.04, zc + .74, .055), (.76, 4.04, zc + .74, .055)], dark, 8, 2)]
    # masts and rigging
    move = []
    masts = ((-2.6, 9.2, 2.05), (1.9, 10.4, 2.35))
    for mi, (y, top, hw) in enumerate(masts):
        z0 = dz(y)
        P += [k.limb("mast", [(0, y, z0 - .1, .19), (0, y, z0 + (top - z0) * .5, .15), (0, y, top, .07)], wood, 12, 10), k.lathe("collar", [(.30, 0), (.30, .10), (.22, .16)], (0, y, z0), m=dark, sides=12), k.lathe("nest", [(.18, 0), (.50, .10), (.56, .52), (.50, .52), (.44, .14), (.1, .12)], (0, y, z0 + (top - z0) * .60), m=dark, sides=14, smooth=40)]
        yards = ((z0 + (top - z0) * .30, z0 + (top - z0) * .575, hw * 1.05, hw * .92), (z0 + (top - z0) * .665, z0 + (top - z0) * .93, hw * .80, hw * .62))
        for si, (lo, hi, a, b) in enumerate(yards):
            P.append(k.limb("yard", [(-b * 1.12, y - .22, hi, .045), (0, y - .22, hi, .085), (b * 1.12, y - .22, hi, .045)], wood, 8, 8))
            if sails:
                bm, L = bmesh.new(), []
                for j in range(9):
                    t = j / 8
                    r = []
                    for i in range(13):
                        u = i / 12 * 2 - 1
                        belly = (1 - u * u) * math.sin(math.pi * min(1, t * .85 + .12)) * .72
                        r.append(bm.verts.new((u * (b + (a - b) * t) * (1 - .05 * math.sin(math.pi * t)), y - .30 - belly, hi - .04 - (hi - lo) * t + .22 * t * (1 - u * u))))
                    L.append(r)
                for q, w in zip(L, L[1:]):
                    for i in range(12):
                        bm.faces.new((q[i], w[i], w[i + 1], q[i + 1]))
                sail = k._finish(bm, "sail", (0, 0, 0), (0, 0, 0), s.m("sail"), smooth=70)
                sail.modifiers.new("s", "SOLIDIFY").thickness = .025
                move.append((f"Sail_{mi + 1}{'AB'[si]}", [k.apply_modifiers(sail)], (0, y - .22, hi)))
        for sg in (-1, 1):                                       # rope ladders
            feet = [Vector((sg * (wide(y + d, at(y + d)[2]) - .02), y + d, at(y + d)[2])) for d in (.05, .50, .95)]
            head = Vector((sg * .12, y + .10, z0 + (top - z0) * .60))
            P += [k.tube("shroud", [f, head], .020, rope, 5) for f in feet]
            P += [k.tube("ratline", [f.lerp(head, i / 13) for f in feet], .012, rope, 4) for i in range(1, 12)]
        P.append(k.tube("stay", [(0, y, top - .2), (0, (-9.2, -2.6)[mi], (3.85, 7.4)[mi])], .018, rope, 5))
    P.append(k.tube("stay", [(0, masts[1][0], 10.2), (0, 6.3, 3.4)], .018, rope, 5))
    fl, L = bmesh.new(), []
    for i in range(9):
        t = i / 8
        L.append([fl.verts.new((.10 * math.sin(t * 7) * t, masts[1][0] + .06 + 1.25 * t, 10.38 - q * .70 - .08 * t)) for q in (0, .5, 1)])
    for a, b in zip(L, L[1:]):
        for i in range(2):
            fl.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    f = k._finish(fl, "flag", (0, 0, 0), (0, 0, 0), s.m("flag"), smooth=70)
    f.modifiers.new("s", "SOLIDIFY").thickness = .012
    move.append(("Flag", [k.apply_modifiers(f)], (0, masts[1][0] + .06, 10.05)))
    # deck things
    P += [k.box("coaming", (1.36, 1.36, .16), (0, -.35, dz(0) - .01), m=dark, bevel=.02)]
    move.append(("Hatch", [k.box("lid", (1.24, .20, .05), (0, -.93 + .232 * i, dz(0) + .15), m=wood, bevel=.01) for i in range(6)] + [k.box("batten", (.08, 1.30, .05), (x, -.35, dz(0) + .20), m=dark, bevel=.01) for x in (-.45, .45)], (.66, -.35, dz(0) + .15)))
    P += [k.lathe("barrel", [(.20, 0), (.26, .18), (.27, .34), (.26, .50), (.20, .68), (0, .68)], (x, y, dz(y)), m=wood, sides=12, smooth=50) for x, y in ((1.25, -3.6), (.72, -3.95), (-1.2, -3.75))] + [k.lathe("hoop", [(.262, 0), (.272, .02), (.262, .05)], (x, y, dz(y) + h), m=iron, sides=12) for x, y in ((1.25, -3.6), (.72, -3.95), (-1.2, -3.75)) for h in (.12, .50)]
    P += [k.box("crate", (.62, .62, .56), (-1.15, -4.45, dz(-4.4)), (0, 0, 14), wood, .03)]
    ys = [-1.3 + 3.0 * i / max(1, guns - 1) - .2 for i in range(guns)]
    for gi, y in enumerate(ys):
        for sg in (-1, 1):
            z = dz(y)
            x = sg * (wide(y, z + .4) - .72)
            q = [k.lathe("gun", [(0, -.42), (.07, -.40), (.05, -.34), (.135, -.30), (.125, .10), (.105, .12), (.095, .62), (.12, .66), (.12, .72), (.06, .72), (.055, .40), (0, .40)], (x, y, z + .42), (0, 90 * sg, 0), iron, 14, smooth=40), k.box("bed", (.72, .34, .20), (x - sg * .10, y, z + .12), m=dark, bevel=.02)]
            q += [k.cyl("truck", .10, .06, (x - sg * .10 + dx, y + dy, z + .10), (90, 0, 0), dark, 12) for dx in (-.24, .24) for dy in (-.17, .23)]
            move.append((f"Cannon_{'L' if sg > 0 else 'R'}{gi + 1}", q, (x, y, z)))
            zz = z + .42
            P.append(k.box("port", (.10, .44, .40), (sg * (wide(y, zz) - .02), y, zz - .20), m=dark, bevel=.015))
            P.append(k.box("lid", (.05, .46, .40), (sg * (wide(y, zz + .28) + .14), y, zz + .16), (0, sg * -62, 0), s.m("paint"), .012))
    # helm
    c = Vector((0, 4.62, zc + 1.02))
    P += [k.box("stand", (.16, .22, .95), (0, 4.78, zc + .10), m=dark, bevel=.03), k.box("binnacle", (.36, .30, .70), (0, 5.45, zc + .10), m=wood, bevel=.03), k.ball("compass", (.26, .22, .20), (0, 5.45, zc + .82), m=gold, sides=12)]
    q = [k.tube("ring", [c + Vector((math.cos(a) * .40, 0, math.sin(a) * .40)) for a in (2 * math.pi * i / 24 for i in range(25))], .035, wood, 8), k.cyl("hub", .09, .14, c + Vector((0, .07, 0)), (90, 0, 0), gold, 14)]
    q += [k.limb("spoke", [(*c, .022), (*(c + Vector((math.cos(a) * .40, 0, math.sin(a) * .40))), .020), (*(c + Vector((math.cos(a) * .50, 0, math.sin(a) * .50))), .030), (*(c + Vector((math.cos(a) * .60, 0, math.sin(a) * .60))), .018)], wood, 7, 6) for a in (2 * math.pi * i / 8 for i in range(8))]
    move.append(("Helm", q, c))
    move.append(("Rudder", [k.prism("rudder", [(0, -1.05), (.62, -.95), (.55, .2), (.28, 1.2), (0, 1.25)], .12, (0, 6.52, 0), (0, 0, 90), dark, .02)], (0, 6.52, 0)))
    a = Vector((1.72, -5.15, 1.15))
    move.append(("Anchor", [k.limb("shank", [(a.x, a.y, a.z + .55, .045), (a.x, a.y, a.z - .45, .055)], iron, 8, 3), k.limb("flukes", [(a.x, a.y - .42, a.z - .10, .03), (a.x, a.y - .28, a.z - .38, .055), (a.x, a.y, a.z - .50, .07), (a.x, a.y + .28, a.z - .38, .055), (a.x, a.y + .42, a.z - .10, .03)], iron, 8, 14), k.limb("stock", [(a.x, a.y - .32, a.z + .38, .04), (a.x, a.y + .32, a.z + .38, .04)], wood, 8, 2), k.tube("ring", [a + Vector((0, math.cos(t) * .09, .64 + math.sin(t) * .09)) for t in (2 * math.pi * i / 12 for i in range(13))], .018, iron, 6)], a + Vector((0, 0, .64))))
    P.append(k.tube("cable", [a + Vector((0, 0, .72)), a + Vector((-.05, -.02, 1.02)), (a.x - .32, a.y, 2.16)], .03, rope, 6))
    root = k.part(s.name, P)
    k.part("Door_Cabin", [k.box("door", (.78, .07, 1.28), (0, 4.13, 1.13), m=wood, bevel=.015)] + [k.box("hinge", (.60, .09, .07), (-.06, 4.13, z), m=iron, bevel=.01) for z in (1.35, 2.05)] + [k.ball("knob", (.07, .07, .07), (.28, 4.07, 1.72), m=gold, sides=8)], (-.39, 4.13, 1.13), root)
    for n_, q, p in move:
        k.part(n_, q, p, root)
    return root
