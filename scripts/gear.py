"""Weapons, shields and helmets that fit the hand and head of any humanoid of this skill.

    import gear
    G = gear.equip(arm, {"R": "sword", "L": "shield", "head": "visor"}, path="knight")      # realistic, baked
    G = gear.equip(arm, {"R": "axe", "head": "horned"}, flat=True)                         # flat colors: put G.values() in k.atlas()
    gear.hold(arm, clips, "RL")                                                             # close the hands in every clip

Every piece becomes its own object that follows one bone, so a game can switch it on and off, and with export=True
it is also written as a separate <path>_<piece>.fbx for pick-ups and shops. The grip is the origin of that file.

Drawn upright: the grip is at (0, 0, 0), a blade points up (+Z), its edge and an arrow point forward (-Y).
Your own piece: @gear.piece("name", "hand" | "arm" | "head") on a function that returns a list of kit parts.
"""
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

import kit as k

COLORS = {"steel": "#b9bec6", "dark": "#53575f", "gold": "#c79a3e", "wood": "#6b4527", "leather": "#4a2c1b", "paint": "#8f2320", "paint2": "#e2d9c4",
          "string": "#d8ccb0", "cloth": "#3d3470", "bone": "#d9ceb4", "glow": "#69d6f0", "fire": "#ff9a2e", "feather": "#e9e4d8",
          "cover": "#4f563a", "strap": "#3b3a2e", "white": "#e6e7e5", "straw": "#c9a95c"}
PIECES = {}


def piece(name, place):
    def add(fn):
        PIECES[name] = (fn, place)
        return fn
    return add


class _Mats:
    """m.steel, m.wood ...: flat colors or baked materials, from the same names."""
    def __init__(self, colors, flat, rust):
        self.c, self.flat, self.rust, self.made = dict(COLORS, **(colors or {})), flat, rust, {}

    def __getattr__(self, n):
        if n in self.__dict__.get("made", {}):
            return self.made[n]
        if n not in self.c:
            raise AttributeError(n)
        c = self.c[n]
        if self.flat or n in ("glow", "fire"):
            metal = n in ("steel", "dark", "gold")
            m = k.mat("gear_" + n, c, .35 if metal else .75, .7 if metal else 0, emit=2 if n in ("glow", "fire") else 0)
        else:
            import textures as x
            m = {"steel": lambda: x.metal("gear_steel", c, self.rust, .7, .3), "dark": lambda: x.metal("gear_dark", c, self.rust, .8, .45),
                 "gold": lambda: x.metal("gear_gold", c, 0, .8, .32), "wood": lambda: x.wood("gear_wood", c, .5, 1.6),
                 "leather": lambda: x.leather("gear_leather", c), "cloth": lambda: x.cloth("gear_cloth", c, 420)}.get(n, lambda: _painted(x, n, c))()
        self.made[n] = m
        return m


def _painted(x, n, c):
    q = x._Nodes("gear_" + n, c)
    a = q.noise(9, 7, .65)
    col = q.mix(q.remap(a, .3, .7), q.tone(.72), q.tone(1.1))
    col = q.mix(q.math("MULTIPLY", q.edges(.008), .9), col, (.20, .13, .08, 1))
    return q.done(col, q.remap(a, .3, .7, .75, .5), 0.0, a, .0015)


# ---------- building blocks ----------

def blade(name, rows, thick, m, fuller=0.0):
    """Double-edged blade. rows = [(z, half width, shift along y)], thick = half thickness at the ridge."""
    bm = bmesh.new()
    R = []
    w0 = max(r[1] for r in rows)
    for z, w, *s in rows:
        s = s[0] if s else 0
        t = thick * max(.12, min(1, w / w0)) ** .6
        e, g = min(.0012, t * .4), fuller
        half = [(e, -w), (t, -w * .45), (t - g * t, 0), (t, w * .45), (e, w)] if fuller else [(e, -w), (t * .9, -w * .3), (t * .9, w * .3), (e, w)]
        R.append([bm.verts.new((x, y + s, z)) for x, y in half] + [bm.verts.new((-x, y + s, z)) for x, y in reversed(half)])
    n = len(R[0])
    for a, b in zip(R, R[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(R[0])
    bm.faces.new(R[-1])
    return k._finish(bm, name, (0, 0, 0), (0, 0, 0), m, smooth=18)


def grip(z0, z1, r, m, wrap=True, sides=10):
    """Handle with a wound strap."""
    n = max(3, int((z1 - z0) / (r * 1.15))) if wrap else 1
    prof = []
    for i in range(n):
        a, b = z0 + (z1 - z0) * i / n, z0 + (z1 - z0) * (i + 1) / n
        prof += [(r * .9, a), (r * 1.04, (a + b) / 2)] if wrap else [(r, a)]
    return k.lathe("grip", prof + [(r * .9, z1)], m=m, sides=sides, smooth=70)


def _y(ob, deg=90):
    """Shapes drawn in the x-z plane become shapes in the y-z plane (edge forward)."""
    ob.data.transform(Matrix.Rotation(math.radians(deg), 4, "Z"))
    return ob


# ---------- weapons ----------

@piece("sword", "hand")
def sword(m, length=.78, guard=.105):
    return [blade("blade", [(.062, .025), (.09, .024), (length * .55, .0215), (length * .86, .017), (length * .96, .010), (length, .001)], .0042, m.steel, .45),
            _y(k.limb("guard", [(-guard, 0, .062, .0065), (-guard * .6, 0, .055, .0085), (0, 0, .053, .011), (guard * .6, 0, .055, .0085), (guard, 0, .062, .0065)], m.gold, 8, 10)),
            k.ball("collar", (.030, .038, .026), (0, 0, .054), m=m.gold, sides=10), grip(-.068, .046, .0135, m.leather),
            k.lathe("pommel", [(0, -.108), (.014, -.105), (.0235, -.092), (.0225, -.078), (.012, -.066), (0, -.066)], m=m.gold, sides=12, smooth=40)]


@piece("greatsword", "hand")
def greatsword(m):
    P = sword(m, 1.12, .15)
    for o in P[:3]:
        o.data.transform(Matrix.Translation((0, 0, .03)))
    k.bpy.data.objects.remove(P[3])
    P[3] = grip(-.17, .075, .0145, m.leather)
    P[4].data.transform(Matrix.Translation((0, 0, -.10)))
    P[0].data.transform(Matrix.Diagonal((1.25, 1.35, 1, 1)))
    return P


@piece("dagger", "hand")
def dagger(m):
    return [blade("blade", [(.052, .018), (.075, .0175), (.19, .013), (.255, .007), (.285, .001)], .0036, m.steel, .4),
            _y(k.limb("guard", [(-.05, 0, .055, .005), (0, 0, .049, .009), (.05, 0, .055, .005)], m.dark, 8, 6)), grip(-.055, .046, .0125, m.leather),
            k.ball("pommel", (.03, .03, .024), (0, 0, -.064), m=m.dark, sides=10)]


def _haft(m, z0, z1, r=.0145):
    n = 7
    return k.limb("haft", [(.0015 * math.sin(i * 2.1), .0015 * math.cos(i * 1.7), z0 + (z1 - z0) * i / n, r * (1 + .06 * math.sin(i * 2.7))) for i in range(n + 1)], m.wood, 10, 10, cap=.3)


def _axe(m, z, w, h, s=1, thick=.011):
    """Bearded axe head reaching forward (-Y)."""
    out = [(0, h * .20), (w * .45, h * .30), (w, h * .62), (w * 1.09, h * .25), (w * 1.12, -h * .05), (w * 1.05, -h * .42), (w * .88, -h * .72), (w * .52, -h * .32), (0, -h * .20)]
    bm = bmesh.new()
    L = []
    for sx in (-1, 1):
        L.append([bm.verts.new((sx * (thick * (1 - .92 * min(1, max(0, d / w - .1) / .85))), -s * d, z + q)) for d, q in out])
    n = len(out)
    bm.faces.new(L[0])
    bm.faces.new(L[1][::-1])
    for i in range(n):
        bm.faces.new((L[0][i], L[0][(i + 1) % n], L[1][(i + 1) % n], L[1][i]))
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    return k._finish(bm, "axe", (0, 0, 0), (0, 0, 0), m.steel, smooth=25)


@piece("axe", "hand")
def axe(m):
    return [_haft(m, -.10, .50), _axe(m, .43, .125, .14), k.cyl("eye", .021, .062, (0, 0, .398), m=m.steel, sides=10, bevel=.003, smooth=40),
            k.box("poll", (.026, .034, .036), (0, .024, .411), m=m.steel, bevel=.005, segs=2), grip(-.075, .05, .0165, m.leather)]


@piece("battleaxe", "hand")
def battleaxe(m):
    return [_haft(m, -.34, .72, .016), _axe(m, .60, .17, .22, 1, .013), _axe(m, .60, .17, .22, -1, .013), k.cyl("eye", .026, .11, (0, 0, .545), m=m.dark, sides=10, bevel=.004, smooth=40),
            k.lathe("spike", [(.018, .70), (.014, .73), (0, .84)], m=m.steel, sides=8), grip(-.07, .06, .0185, m.leather), grip(-.27, -.16, .0185, m.leather)]


@piece("mace", "hand")
def mace(m):
    P = [_haft(m, -.09, .40, .0135), grip(-.075, .05, .016, m.leather), k.ball("pommel", (.036, .036, .03), (0, 0, -.095), m=m.dark, sides=10),
         k.lathe("core", [(.018, .37), (.026, .385), (.026, .50), (.012, .525), (0, .545)], m=m.dark, sides=10, smooth=40)]
    for i in range(7):
        P.append(k.prism("flange", [(.02, .39), (.046, .41), (.062, .445), (.046, .485), (.02, .505)], .008, rot=(0, 0, 360 * i / 7), m=m.steel, bevel=.002))
    return P


@piece("hammer", "hand")
def hammer(m):
    head = k.box("head", (.095, .19, .095), (0, 0, .47), m=m.dark, bevel=.014, segs=2)
    return [_haft(m, -.24, .56, .0165), head, k.box("band", (.103, .045, .103), (0, 0, .466), m=m.gold, bevel=.006, segs=2), grip(-.07, .06, .019, m.leather), grip(-.21, -.12, .019, m.leather),
            *[k.box("face", (.082, .022, .082), (0, s * .100, .4765), m=m.steel, bevel=.008, segs=2) for s in (-1, 1)], k.ball("pommel", (.046, .046, .036), (0, 0, -.245), m=m.dark, sides=10)]


@piece("spear", "hand")
def spear(m):
    return [_haft(m, -.85, .95, .0135), blade("point", [(.99, .010), (1.03, .024), (1.07, .027), (1.16, .015), (1.23, .001)], .006, m.steel),
            k.lathe("socket", [(.0165, .90), (.0165, .93), (.013, .99), (.009, 1.03)], m=m.steel, sides=10, smooth=40), grip(-.09, .09, .0155, m.leather),
            k.lathe("butt", [(0, -.92), (.012, -.89), (.0165, -.85), (.0165, -.82)], m=m.dark, sides=10, smooth=40)]


@piece("staff", "hand")
def staff(m):
    pts = [(0, 0, -.98, .013), (.004, .003, -.6, .0155), (-.004, 0, -.2, .0165), (.003, -.002, .2, .0165), (0, .004, .5, .018), (0, .035, .62, .019), (0, .055, .72, .016)]
    P = [k.limb("staff", pts, m.wood, 10, 18), grip(-.08, .08, .0185, m.leather), k.ball("orb", (.082,) * 3, (0, 0, .715), m=m.glow, sides=16)]
    for i in range(3):
        a = 2 * math.pi * i / 3 + .5
        c, s = math.cos(a), math.sin(a)
        P.append(k.limb("claw", [(0, .02, .60, .013), (.05 * c, .015 + .045 * s, .655, .010), (.054 * c, .052 * s, .72, .0075), (.026 * c, .028 * s, .785, .003)], m.wood, 7, 8))
    P.append(k.lathe("ring", [(.020, .545), (.0245, .55), (.0245, .575), (.020, .58)], m=m.gold, sides=12, smooth=40, loc=(0, .013, 0)))
    return P


@piece("torch", "hand")
def torch(m):
    P = [_haft(m, -.16, .30, .015), k.lathe("bowl", [(.017, .25), (.034, .30), (.040, .345), (.034, .352), (.028, .32)], m=m.dark, sides=10, smooth=40)]
    for i, (x, y, s, z) in enumerate(((0, 0, .062, .33), (.014, .012, .04, .35), (-.016, .004, .036, .345), (.002, -.018, .036, .34))):
        P.append(k.limb("flame", [(x, y, z - .01, s * .42), (x * 1.3, y * 1.3, z + s * .7, s * .55), (x, y, z + s * 1.6, s * .3), (x * .4, y * .4 + .006, z + s * 2.5, .002)], m.fire, 8, 8))
    return P


@piece("bow", "hand")
def bow(m, h=.72):
    P = []
    for s in (-1, 1):
        P.append(k.limb("limb", [(0, 0, 0, .015), (0, -.012, s * .10, .0145), (0, .012, s * .30, .012), (0, .085, s * .52, .009), (0, .118, s * .64, .0068), (0, .108, s * h, .0045)], m.wood, 8, 14, flat=.72))
        P.append(k.ball("nock", (.014, .016, .02), (0, .110, s * (h - .018)), m=m.bone, sides=8))
    P += [grip(-.055, .055, .0185, m.leather), k.tube("string", [(0, .110, -h + .02), (0, .112, 0), (0, .110, h - .02)], .0016, m.string, 5)]
    return P


@piece("arrow", "hand")
def arrow(m):
    P = [k.tube("shaft", [(0, .02, 0), (0, -.69, 0)], .0036, m.wood, 6), k.lathe("tip", [(.0045, 0), (.010, .008), (0, .05)], (0, -.685, 0), (90, 0, 0), m.steel, 4)]
    for i in range(3):
        P.append(k.prism("feather", [(.003, 0), (.017, .012), (.017, .06), (.003, .085)], .0012, (0, .012, 0), (90, 120 * i, 0), m.feather))
    return P


# ---------- shields: the front is -Y, the forearm lies behind them ----------

def _plate(name, outline, bulge, thick, m, rings=5, y=0.0):
    """Curved board from an (x, z) outline around (0, 0)."""
    bm = bmesh.new()
    n = len(outline)
    size = max(math.hypot(*p) for p in outline)

    def layer(off):
        R = [[bm.verts.new((0, -bulge - off + y, 0))]]
        for r in range(1, rings + 1):
            q = r / rings
            R.append([bm.verts.new((x * q, -bulge * (1 - (x * q / size) ** 2 * 1.35 - (z * q / size) ** 2 * .35) - off + y, z * q)) for x, z in outline])
        return R
    A, B = layer(0), layer(-thick)
    for R, flip in ((A, 1), (B, -1)):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((R[0][0], R[1][i], R[1][j])[::flip])
            for a, b in zip(R[1:], R[2:]):
                bm.faces.new((a[i], b[i], b[j], a[j])[::flip])
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((A[-1][i], B[-1][i], B[-1][j], A[-1][j]))
    ob = k._finish(bm, name, (0, 0, 0), (0, 0, 0), m, smooth=50)
    return ob, [(x, -bulge * (1 - (x / size) ** 2 * 1.35 - (z / size) ** 2 * .35) + y + thick / 2, z) for x, z in outline]


def _rim(pts, r, m):
    pts = [Vector(p) for p in pts]
    return k.tube("rim", pts + pts[:2], r, m, 6)


def _straps(m, y):
    return [k.limb("strap", [(x, y, -.055, .008), (x, y + .05, -.06, .009), (x, y + .085, 0, .010), (x, y + .05, .06, .009), (x, y, .055, .008)], m.leather, 6, 10, flat=.5) for x in (-.09, .07)]


@piece("shield", "arm")
def shield(m, w=.27, h=.36):
    """Heater shield with a painted cross."""
    half = [(0, .30), (.14, .302), (w, .31), (w * 1.0, .12), (w * .93, -.06), (w * .74, -.22), (w * .42, -.35), (0, -.46)]
    out = half + [(-x, z) for x, z in reversed(half[1:-1])]
    out = [(x, z * h / .36) for x, z in out]
    fine = []
    for p, q in zip(out, out[1:] + out[:1]):
        n = max(1, round(math.hypot(q[0] - p[0], q[1] - p[1]) / .06))
        fine += [(p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n) for i in range(n)]
    body, edge = _plate("board", fine, .055, .014, m.paint)
    size = max(math.hypot(*p) for p in fine)

    def strip(x0, x1, z0, z1):                     # painted bar that follows the curve
        nx, nz = max(2, round((x1 - x0) / .035)), max(2, round((z1 - z0) / .05))
        bm = bmesh.new()

        def at(i, j, d):
            x, z = x0 + (x1 - x0) * i / nx, (z0 + (z1 - z0) * j / nz) * h / .36
            return bm.verts.new((x, -.055 * (1 - (x / size) ** 2 * 1.35 - (z / size) ** 2 * .35) - d, z))
        F, G = ([[at(i, j, d) for j in range(nz + 1)] for i in range(nx + 1)] for d in (.004, -.004))
        for i in range(nx):
            for j in range(nz):
                bm.faces.new((F[i][j], F[i + 1][j], F[i + 1][j + 1], F[i][j + 1]))
                bm.faces.new((G[i][j], G[i][j + 1], G[i + 1][j + 1], G[i + 1][j]))
        ring = [(i, 0) for i in range(nx)] + [(nx, j) for j in range(nz)] + [(i, nz) for i in range(nx, 0, -1)] + [(0, j) for j in range(nz, 0, -1)]
        for p, q in zip(ring, ring[1:] + ring[:1]):
            bm.faces.new((F[p[0]][p[1]], G[p[0]][p[1]], G[q[0]][q[1]], F[q[0]][q[1]]))
        return k._finish(bm, "cross", (0, 0, 0), (0, 0, 0), m.paint2, smooth=50)
    P = [body, _rim(edge, .011, m.steel), strip(-.030, .030, -.37, .265), strip(-.222, -.031, .055, .115), strip(.031, .222, .055, .115)]
    edge = edge[::3]
    P += [k.ball("rivet", (.018, .012, .018), (x * .93, y - .012, z * .93), m=m.steel, sides=8) for x, y, z in edge[1::2]]
    return P + _straps(m, -.03)


@piece("roundshield", "arm")
def roundshield(m, r=.33):
    """Planked round shield with an iron boss."""
    P = []
    n = 7
    for i in range(n):
        a, b = -r + 2 * r * i / n, -r + 2 * r * (i + 1) / n
        q = [a + (b - a) * j / 4 for j in range(5)]
        up = [(x, math.sqrt(max(r * r - x * x, 0))) for x in q]
        o = [(x + (.0012 if j == 0 else -.0012 if j == 4 else 0), z) for j, (x, z) in enumerate(up)]
        o = [p for p in o] + [(x, -z) for x, z in reversed(o)]
        seen = []
        for p in o:
            if not any(math.hypot(p[0] - s[0], p[1] - s[1]) < 1e-4 for s in seen):
                seen.append(p)
        P.append(k.prism("plank", seen, .014, m=m.wood if i % 2 else m.paint, bevel=.002))
    c = [(r * math.cos(t), -.002, r * math.sin(t)) for t in (2 * math.pi * i / 32 for i in range(32))]
    P += [_rim(c, .012, m.dark), k.lathe("boss", [(.095, 0), (.095, .006), (.070, .010), (.058, .035), (.032, .052), (0, .058)], (0, -.006, 0), (90, 0, 0), m.steel, 18, smooth=40)]
    P += [k.ball("rivet", (.016, .010, .016), (.083 * math.cos(t), -.014, .083 * math.sin(t)), m=m.dark, sides=8) for t in (math.pi * i / 3 for i in range(6))]
    P += [k.ball("rivet", (.018, .012, .018), ((r - .001) * math.cos(t), -.014, (r - .001) * math.sin(t)), m=m.steel, sides=8) for t in (math.pi * i / 4 + .2 for i in range(8))]
    return P + _straps(m, .004)


# ---------- helmets: drawn around a head of half width w, half depth d, centre (0, 0, 0) at eye height, crown at t, chin at -c ----------

def _shell(name, s, rows, m, thick=.0035, n=32, power=2.2):
    """Closed shell around the head. rows = [(height as part of the crown, or negative of the chin), grow]."""
    bm = bmesh.new()

    def layer(q):
        R = []
        for z, g in rows:
            zz = z * (s.t if z > 0 else s.c)
            R.append([bm.verts.new(((s.w * g - q) * math.copysign(abs(math.sin(a)) ** (2 / power), math.sin(a)), -(s.d * g - q) * math.copysign(abs(math.cos(a)) ** (2 / power), math.cos(a)), zz))
                      for a in (2 * math.pi * i / n for i in range(n))])
        return R
    A, B = layer(0), layer(thick)
    for v in B[-1]:
        v.co.z -= thick
    for R, flip in ((A, 1), (B, -1)):
        for a, b in zip(R, R[1:]):
            for i in range(n):
                j = (i + 1) % n
                bm.faces.new((a[i], a[j], b[j], b[i])[::flip])
        bm.faces.new(R[-1][::flip])
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((A[0][i], B[0][i], B[0][j], A[0][j]))
    return k._finish(bm, name, (0, 0, 0), (0, 0, 0), m, smooth=40)


DOME = [(.30, 1.0), (.55, .955), (.76, .84), (.90, .66), (.985, .42), (1.03, .16)]


def _cut(ob, *cutters):
    """Clean openings: subtract closed shapes."""
    for c in cutters:
        b = ob.modifiers.new("c", "BOOLEAN")
        b.operation, b.object, b.solver = "DIFFERENCE", c, "EXACT"
        k.apply_modifiers(ob)
        bpy.data.objects.remove(c)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=2e-4)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bm.to_mesh(ob.data)
    bm.free()
    return k.shade(ob, 40)


def _band(s, z0, z1, g, m, r=.0045, n=32, power=2.2):
    """Raised strip around the shell."""
    def pt(a, q, z):
        return ((s.w * g + q) * math.copysign(abs(math.sin(a)) ** (2 / power), math.sin(a)), -(s.d * g + q) * math.copysign(abs(math.cos(a)) ** (2 / power), math.cos(a)), z)
    bm = bmesh.new()
    L = [[bm.verts.new(pt(2 * math.pi * i / n, q, z)) for i in range(n)] for q, z in ((-.001, z0), (r, z0 + .001), (r, z1 - .001), (-.001, z1))]
    for a, b in zip(L, L[1:] + L[:1]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    return k._finish(bm, "band", (0, 0, 0), (0, 0, 0), m, smooth=40)


def _comb(s, m, g=1.0, r=.006, a0=-10, a1=170):
    """Ridge from the brow over the crown to the neck."""
    pts = []
    for i in range(15):
        a = math.radians(a0 + (a1 - a0) * i / 14)
        q = max(math.sin(a), 0)
        pts.append((0, -s.d * g * math.copysign(abs(math.cos(a)) ** .9, math.cos(a)), s.t * 1.03 * q ** .8 if q > 0 else -.02 * i))
    return k.tube("comb", pts, r, m, 6)


@piece("greathelm", "head")
def greathelm(m, s):
    """Crusader bucket helmet."""
    body = _shell("helm", s, [(-1.12, 1.03), (-.5, 1.05), (.12, 1.05), (.16, 1.05), (.62, 1.0), (.93, .90), (1.05, .72), (1.10, .3)], m.steel)
    cut = [k.box("c", (s.w * .78, .3, .011), (sg * s.w * .47, -s.d, -.006)) for sg in (-1, 1)]
    cut += [k.cyl("c", .0032, .3, (sg * s.w * (.28 + .2 * i), -s.d + .15, -s.c * (.42 + .15 * j)), (90, 0, 0), sides=6) for sg in (-1, 1) for i in range(3) for j in range(3)]
    f = s.d * 1.05
    return [_cut(body, *cut), k.box("bar", (.022, .012, s.c * 1.5 + s.t * .5), (0, -f - .001, -s.c * 1.06), m=m.gold, bevel=.003, segs=2),
            *[k.box("bar", (s.w * .95, .0115, .018), (sg * s.w * .42, -f + .008, .012), (0, 0, sg * 17), m=m.gold, bevel=.003, segs=2) for sg in (-1, 1)],
            _band(s, s.t * .60, s.t * .60 + .013, 1.005, m.steel), _band(s, -s.c * 1.12, -s.c * 1.12 + .012, 1.032, m.steel)]


@piece("visor", "head")
def visor(m, s):
    """Closed knight helmet with a pointed visor and a plume holder."""
    P = [_cut(_shell("helm", s, [(-1.10, .86), (-.75, .93), (-.3, 1.0), (.1, 1.03)] + [(z, g * 1.03) for z, g in DOME], m.steel),
              k.box("c", (s.w * 1.75, s.d, s.c * .92 + s.t * .30), (0, -s.d * 1.12, -s.c * .92)))]
    n, g, rows = 18, 1.075, [(-s.c * 1.0, .02), (-s.c * .55, .042), (-s.c * .12, .030), (s.t * .16, .006), (s.t * .42, .001)]
    bm = bmesh.new()

    def layer(q):
        R = []
        for z, beak in rows:
            row = []
            for i in range(n + 1):
                a = math.radians(-92 + 184 * i / n)
                front = max(0, math.cos(a)) ** 5
                row.append(bm.verts.new(((s.w * g - q) * math.sin(a), -(s.d * g - q) * math.cos(a) - beak * front, z)))
            R.append(row)
        return R
    A, B = layer(0), layer(.0035)
    for R, fl in ((A, 1), (B, -1)):
        for a, b in zip(R, R[1:]):
            for i in range(n):
                bm.faces.new((a[i], a[i + 1], b[i + 1], b[i])[::fl])
    for i in range(n):
        bm.faces.new((A[0][i], B[0][i], B[0][i + 1], A[0][i + 1]))
        bm.faces.new((A[-1][i], A[-1][i + 1], B[-1][i + 1], B[-1][i]))
    for j in range(len(rows) - 1):
        bm.faces.new((A[j][0], A[j + 1][0], B[j + 1][0], B[j][0]))
        bm.faces.new((A[j][-1], B[j][-1], B[j + 1][-1], A[j + 1][-1]))
    vis = k._finish(bm, "visor", (0, 0, 0), (0, 0, 0), m.steel, smooth=32)
    cut = [k.box("c", (s.w * .82, .4, .009), (sg * s.w * .50, -s.d, .001), (0, sg * 4, 0)) for sg in (-1, 1)]
    cut += [k.box("c", (.0045, .4, .03), (sg * s.w * (.2 + .17 * i), -s.d, -s.c * .72), (0, 0, 0)) for sg in (-1, 1) for i in range(3)]
    P += [_cut(vis, *cut), _comb(s, m.steel, 1.03, .0065, 28, 172)]
    P += [k.lathe("pivot", [(.017, 0), (.017, .005), (.010, .011), (0, .012)], (sg * s.w * 1.07, 0, s.t * .16), (0, sg * 90, 0), m.gold, 12, smooth=40) for sg in (-1, 1)]
    P.append(_band(s, -s.c * 1.10, -s.c * 1.10 + .012, .865, m.gold))
    for i in range(7):         # plume
        a, x = i / 6, .010 * math.sin(i * 2.4)
        P.append(k.limb("plume", [(x * .3, s.d * .62, s.t * .98, .007), (x, s.d * (.9 + .15 * a), s.t * 1.22 + .035 * (1 - a), .016), (x * 1.6, s.d * (1.38 + .15 * a), s.t * (1.10 - .25 * a), .016),
                                  (x * 2, s.d * (1.62 + .1 * a), s.t * (.62 - .8 * a), .003)], m.paint, 6, 9, flat=.6))
    return P


@piece("nasal", "head")
def nasal(m, s):
    """Pointed helmet with a nose guard."""
    P = [_shell("helm", s, [(.18, 1.04), (.45, 1.0), (.75, .84), (1.0, .60), (1.2, .33), (1.36, .05)], m.steel), _band(s, s.t * .16, s.t * .16 + .024, 1.04, m.gold)]
    P.append(k.prism("nose", [(-.012, -s.c * .42), (.012, -s.c * .42), (.009, s.t * .05), (.012, s.t * .32), (-.012, s.t * .32), (-.009, s.t * .05)], .010, (0, -s.d * 1.045 - .006, 0), m=m.steel, bevel=.0025, segs=2))
    P += [k.limb("rib", [(s.w * 1.045 * math.sin(a), -s.d * 1.045 * math.cos(a), s.t * .28, .006), (s.w * .87 * math.sin(a), -s.d * .87 * math.cos(a), s.t * .75, .0055),
                         (s.w * .36 * math.sin(a), -s.d * .36 * math.cos(a), s.t * 1.19, .005), (0, 0, s.t * 1.37, .004)], m.dark, 6, 9) for a in (0, math.pi / 2, math.pi, -math.pi / 2)]
    return P + [k.ball("tip", (.022, .022, .026), (0, 0, s.t * 1.38), m=m.gold, sides=8)]


@piece("horned", "head")
def horned(m, s):
    P = [_shell("helm", s, [(.14, 1.05)] + [(z, g * 1.05) for z, g in DOME], m.dark), _band(s, s.t * .13, s.t * .13 + .026, 1.05, m.gold), _comb(s, m.gold, 1.05, .007, 18, 162)]
    for sg in (-1, 1):
        w = s.w * 1.0
        P += [k.limb("horn", [(sg * w * .92, 0, s.t * .52, .025), (sg * w * 1.55, -.004, s.t * .60, .0225), (sg * w * 2.0, -.012, s.t * 1.02, .016), (sg * w * 1.98, -.03, s.t * 1.55, .003)], m.bone, 10, 14),
              k.limb("ring", [(sg * w * 1.02, 0, s.t * .53, .029), (sg * w * 1.12, 0, s.t * .54, .028)], m.gold, 12, 2, cap=.1)]
        P += [k.ball("rivet", (.012,) * 3, (s.w * 1.09 * math.sin(a), -s.d * 1.09 * math.cos(a), s.t * .13 + .013), m=m.steel, sides=8) for a in (sg * .5, sg * 1.1, sg * 2.0, sg * 2.7)]
    return P


@piece("crown", "head")
def crown(m, s):
    n, z = 40, s.t * .34
    P = [_band(s, z, z + .030, 1.02, m.gold, .004), _band(s, z - .003, z + .004, 1.017, m.gold, .007), _band(s, z + .027, z + .034, 1.017, m.gold, .007)]
    for i in range(8):
        a = 2 * math.pi * i / 8
        p, big = ((s.w * 1.02 + .0010) * math.sin(a), -(s.d * 1.02 + .0010) * math.cos(a), z + .0315), i % 2 == 0
        P.append(k.prism("point", [(-.019, 0), (.019, 0), (.012, .016), (0, .048 if big else .034), (-.012, .016)], .004, p, (0, 0, -math.degrees(math.pi - a) + 180), m.gold, .001))
        P.append(k.ball("gem", (.015, .015, .017), (s.w * 1.07 * math.sin(a), -s.d * 1.07 * math.cos(a), z + .015), m=m.paint if big else m.cloth, sides=8))
        P.append(k.ball("pearl", (.011,) * 3, (p[0], p[1], p[2] + (.050 if big else .036)), m=m.bone, sides=8))
    return P


@piece("wizardhat", "head")
def wizardhat(m, s):
    n, z, bm = 36, s.t * .36, bmesh.new()
    rows = [(2.05, -.018), (1.6, .004), (1.12, .012), (1.06, .03)]
    L = [[bm.verts.new((s.w * r * math.sin(a) * 1.02, -s.d * r * math.cos(a), z + h * (1 + .9 * math.cos(2 * a) * (r > 1.3)) + .012 * math.sin(3 * a + 1) * (r > 1.3))) for a in (2 * math.pi * i / n for i in range(n))] for r, h in rows]
    L += [[bm.verts.new(v.co - Vector((0, 0, .005))) for v in R] for R in L[2::-1]]
    for a, b in zip(L, L[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    for i in range(n):
        bm.faces.new((L[-1][i], L[-1][(i + 1) % n], L[0][(i + 1) % n], L[0][i]))
    r = max(s.w, s.d)
    cone = k.limb("cone", [(0, 0, z, r * 1.05), (0, .004, z + .09, r * .82), (.006, .018, z + .19, r * .52), (.02, .06, z + .28, r * .27), (.035, .125, z + .315, r * .10), (.04, .165, z + .30, .003)], m.cloth, 20, 18, cap=0)
    for v in cone.data.vertices:
        v.co.x *= 1 - (1 - s.w / r) * max(0, 1 - (v.co.z - z) / .1)
    return [k._finish(bm, "brim", (0, 0, 0), (0, 0, 0), m.cloth, smooth=70), cone, _band(s, z + .010, z + .036, 1.045, m.leather, .006),
            k.box("buckle", (.036, .010, .034), (0, -s.d * 1.05 - .006, z + .006), m=m.gold, bevel=.003, segs=2)]


@piece("combathelm", "head")
def combathelm(m, s):
    """Modern soldier's helmet with cover, rail and strap."""
    rows = [(-.22, 1.10), (.05, 1.11), (.3, 1.09), (.55, 1.03), (.76, .92), (.92, .72), (1.03, .45), (1.08, .15)]
    ob = _shell("helm", s, rows, m.cover, .008)
    for v in ob.data.vertices:                              # higher over the face, lower at the ears
        if v.co.z < s.t * .32:
            f = max(0, -v.co.y / s.d) ** 2
            v.co.z += (s.t * .34 - v.co.z) * min(1, f * 1.15) * .95 if f > .1 else 0
    P = [ob, k.box("mount", (.034, .016, .036), (0, -s.d * 1.085, s.t * .50), (-14, 0, 0), m.dark, .004, 2)]
    for sg in (-1, 1):
        P.append(k.box("rail", (.010, .085, .018), (sg * s.w * 1.13, .01, s.t * .20), m=m.dark, bevel=.003, segs=2))
        P.append(k.tube("strap", [(sg * s.w * 1.06, -.012, s.t * .02), (sg * s.w * 1.04, -.02, -s.c * .5), (sg * s.w * .62, -s.d * .55, -s.c * .98), (0, -s.d * .78, -s.c * 1.10)], .0045, m.strap, 6))
    return P


@piece("spacehelm", "head")
def spacehelm(m, s):
    """Round helmet with a golden visor. It hides the whole head."""
    r = max(s.w, s.d) * 1.42
    c = (0, .006, (s.t - s.c) * .30)
    P = [k.ball("dome", (2 * r, 2 * r, 2 * r * 1.02), c, m=m.white, sides=28)]
    bm, n, nv = bmesh.new(), 22, 12
    L = []
    for j in range(nv + 1):
        e = math.radians(-34 + 66 * j / nv)
        w = 62 * (1 - .32 * abs(2 * j / nv - 1) ** 3)
        L.append([bm.verts.new((r * 1.028 * math.cos(e) * math.sin(math.radians(w * (2 * i / n - 1))), c[1] - r * 1.028 * math.cos(e) * math.cos(math.radians(w * (2 * i / n - 1))), c[2] + r * 1.05 * math.sin(e))) for i in range(n + 1)])
    for a, b in zip(L, L[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    edge = [v.co.copy() for v in L[0]] + [R[-1].co.copy() for R in L[1:]] + [v.co.copy() for v in L[-1][-2::-1]] + [R[0].co.copy() for R in L[-2:0:-1]]
    vis = k._finish(bm, "visor", (0, 0, 0), (0, 0, 0), m.gold, smooth=70)
    vis.modifiers.new("s", "SOLIDIFY").thickness = .008
    P += [k.apply_modifiers(vis), k.tube("frame", edge + edge[:2], .0085, m.dark, 8)]
    for sg in (-1, 1):
        P.append(k.lathe("ear", [(.040, 0), (.040, .012), (.030, .022), (0, .024)], (sg * r * .955, .01, c[2]), (0, sg * 90, 0), m.dark, 16, smooth=40))
        P.append(k.box("lamp", (.034, .05, .034), (sg * r * .78, -r * .45, c[2] + r * .60), (0, 0, 0), m.dark, .006, 2))
        P.append(k.cyl("light", .012, .006, (sg * r * .78, -r * .45 - .024, c[2] + r * .60 + .017), (90, 0, 0), m.glow, 12))
    return P


@piece("strawhat", "head")
def strawhat(m, s):
    rows, n = [(2.15, -.012), (1.7, .0), (1.12, .006), (1.05, .05), (.98, .085), (.80, .108), (.4, .116), (.05, .118)], 32
    z, bm = s.t * .42, bmesh.new()
    wide = 1 + min(1.15, .115 / s.w)
    rows = [(1 + (q - 1) * (wide - 1) / 1.15 if q > 1.2 else q, h) for q, h in rows]
    L = [[bm.verts.new((s.w * q * math.sin(a), -s.d * (q if q < 1.2 else q * .92) * math.cos(a), z + h + (.010 * math.cos(2 * a) + .004 * math.sin(5 * a)) * max(0, q - 1.1))) for a in (2 * math.pi * i / n for i in range(n))] for q, h in rows]
    for a, b in zip(L, L[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(L[-1])
    ob = k._finish(bm, "straw", (0, 0, 0), (0, 0, 0), m.straw, smooth=60)
    ob.modifiers.new("s", "SOLIDIFY").thickness = .005
    return [k.apply_modifiers(ob), _band(s, z + .010, z + .030, 1.075, m.cloth, .003)]


# ---------- wearing it ----------

class _Head:
    pass


def head_size(arm, body=None, gap=.010):
    """Measure the skull (not the hair) for helmets."""
    H = arm.data.bones["head"]
    obs = [body] if body else [o for o in arm.children if o.type == "MESH" and "_LOD1" not in o.name and "_LOD2" not in o.name]
    real = any("_LOD0" in o.name or o.data.shape_keys for o in obs)
    if real:
        obs = [next(o for o in obs if o.data.shape_keys)]
    P = []
    for o in obs:
        g = o.vertex_groups.get("head")
        if g:
            P += [o.matrix_world @ v.co for v in o.data.vertices if any(q.group == g.index and q.weight > .6 for q in v.groups)]
    P = np.array(P)
    top = P[:, 2].max()
    low = H.head_local.z
    eyes = low + (top - low) * (.50 if real else .47)
    if real:
        import human
        try:
            m = o.data.shape_keys.key_blocks["eyeBlinkLeft"]
            base = o.data.shape_keys.reference_key
            moved = [base.data[i].co.z for i in range(len(base.data)) if (m.data[i].co - base.data[i].co).length > .002]
            eyes = float(np.mean(moved)) if moved else eyes
        except KeyError:
            pass
    Q = P[P[:, 2] > eyes + .02]
    s = _Head()
    y0 = np.percentile(Q[:, 1], .5)
    y1 = np.percentile(P[P[:, 2] > eyes - .3 * (top - eyes)][:, 1], 99.8)            # hair at the back counts too
    x = np.percentile(np.abs(Q[:, 0]), 99) if real else np.abs(P[P[:, 2] > eyes - .3 * (top - eyes)][:, 0]).max() * .97
    chin = P[(P[:, 1] < y0 + .05)][:, 2].min() if real else low
    s.w, s.d, s.t, s.c = x + gap, (y1 - y0) / 2 + gap, top - eyes + gap, max(eyes - chin, .07) + gap * .6
    s.at = Vector((0, (y0 + y1) / 2, eyes))
    return s


def _hand(arm, side):
    """Where a grip sits in this hand: matrix from piece space to armature space."""
    B, sg = arm.data.bones, 1 if side == "L" else -1
    h = B[f"hand.{side}"]
    if f"index1.{side}" in B:
        kn = [B[f"{f}1.{side}"].head_local for f in ("index", "middle", "ring", "pinky")]
        c = sum(kn, Vector()) / 4
        d = (c - h.head_local).normalized()
        thumb = (kn[0] - kn[3]).normalized()
        thumb = (thumb - d * thumb.dot(d)).normalized()
        palm = d.cross(thumb).normalized() * sg
        L = (c - h.head_local).length
        p = c - d * L * .06 + palm * L * .24
    else:
        d = (h.tail_local - h.head_local).normalized()
        thumb = Vector((0, -1, 0))
        palm = d.cross(thumb).normalized() * sg
        L = h.length * arm.get("hands", 1.3)
        p = h.head_local + d * L * .60 + palm * L * .27
    y = -d
    x = y.cross(thumb).normalized()
    return Matrix((x, y, thumb)).transposed().to_4x4(), p, palm


def _place(arm, slot, place):
    B = arm.data.bones
    if place == "head":
        return None, "head"
    M, p, palm = _hand(arm, slot)
    if place == "hand":
        return Matrix.Translation(p) @ M, f"hand.{slot}"
    a = B[f"forearm.{slot}"]                          # shields: strapped to the outside of the forearm
    d = (a.tail_local - a.head_local).normalized()
    out = (-palm - d * (-palm).dot(d)).normalized()
    y = -out
    z = M.to_3x3().col[2]                             # thumb side up: upright when the forearm crosses the body
    z = (z - y * z.dot(y)).normalized()
    x = y.cross(z).normalized()
    R = Matrix((x, y, z)).transposed().to_4x4()
    return Matrix.Translation(a.head_local.lerp(a.tail_local, .62) + out * (.105 * B["head"].tail_local.z / 1.8)) @ R, f"forearm.{slot}"


def make(name, colors=None, flat=False, rust=.1, head=None, scale=1.0, **kw):
    """Parts of one piece in its own space, to use or change in a script."""
    fn, place = PIECES[name]
    m = colors if isinstance(colors, _Mats) else _Mats(colors, flat, rust)
    P = fn(m, head, **kw) if place == "head" else fn(m, **kw)
    if scale != 1:
        for o in P:
            o.matrix_world = Matrix.Scale(scale, 4) @ o.matrix_basis
    for o in P:
        if not flat:
            k.shade(o, 40)
    return P


def _string(arm, o, M, hand, scale):
    """A bone that pulls the middle of the bowstring."""
    c = M @ Vector((0, .112 * scale, 0))
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    E = arm.data.edit_bones
    b = E.new("bowstring")
    b.head, b.tail = c, c + M.to_3x3() @ Vector((0, .05 * scale, 0))
    b.parent = E[hand]
    bpy.ops.object.mode_set(mode="OBJECT")
    arm.pose.bones["bowstring"].rotation_mode = "QUATERNION"
    mid = [v.index for v in o.data.vertices if (v.co - c).length < .01 * scale]
    o.vertex_groups[hand].remove(mid)
    o.vertex_groups.new(name="bowstring").add(mid, 1.0, "REPLACE")


def equip(arm, pieces, path="gear", colors=None, flat=False, rust=.1, size=1024, scale=None, export=False, body=None):
    """pieces = {"R": "sword", "L": "shield", "head": "visor"}. Returns {piece: object}. scale: weapons for small or big heads."""
    H = arm.data.bones["head"].tail_local.z
    scale = scale or H / 1.8
    tag = os.path.basename(path)
    m = _Mats(colors, flat, rust)
    hs = head_size(arm, body) if any(PIECES[p][1] == "head" for p in pieces.values()) else None
    group, order = {}, []
    for i, (slot, n) in enumerate(pieces.items()):
        P = make(n, m, flat, rust, hs, 1.0 if PIECES[n][1] == "head" else scale)
        bpy.context.view_layer.update()
        for o in P:
            o.matrix_world = Matrix.Translation((4 * i, 0, 0)) @ o.matrix_world
        order.append((slot, n, P))
    out = {}
    if flat:
        for i, (slot, n, P) in enumerate(order):
            out[n] = k.join(tag.capitalize() + "_" + n, P)
    else:
        import textures as x
        lit = [o for _, _, P in order for o in P if o.data.materials[0].get("emit")]
        solid = [o for _, _, P in order for o in P if o not in lit]
        hide = [o for o in bpy.context.scene.objects if o.type == "MESH" and o not in solid and not o.hide_render]
        for o in hide:
            o.hide_render = True
        whole = x.bake(tag + "_Gear", solid, path + "_Gear", size=size)
        for o in hide:
            o.hide_render = False
        for i, (slot, n, P) in enumerate(order):       # cut the shared, baked mesh back into pieces
            c = whole.copy()
            c.data = whole.data.copy()
            bpy.context.scene.collection.objects.link(c)
            bm = bmesh.new()
            bm.from_mesh(c.data)
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if round(v.co.x / 4) != i], context="VERTS")
            bm.to_mesh(c.data)
            bm.free()
            mine = [o for o in lit if round(o.matrix_world.translation.x / 4) == i]
            out[n] = k.join(tag.capitalize() + "_" + n, [c] + mine) if mine else c
            out[n].name = out[n].data.name = tag.capitalize() + "_" + n
        bpy.data.objects.remove(whole)
    for i, (slot, n, _) in enumerate(order):
        o = out[n]
        o.data.transform(Matrix.Translation((-4 * i, 0, 0)))
        if export and not flat:
            k.export_fbx(f"{path}_{n}.fbx", [o])
        M, bone = _place(arm, slot, PIECES[n][1])
        if M is None:
            M = Matrix.Translation(hs.at)
        o.data.transform(M)
        o["held"] = 1
        o.vertex_groups.new(name=bone).add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
        import rig
        rig._parent(arm, o)
        if n == "bow":
            _string(arm, o, M, bone, scale)
        print(f"GEAR {n}: {sum(len(f.vertices) - 2 for f in o.data.polygons)} triangles on {bone}")
    return out


def hold(arm, clips, sides="R", deg=58):
    """Close the hands around their grips in finished clips (characters with finger bones)."""
    import motions
    import rig
    B = arm.data.bones
    for act in clips if isinstance(clips, (list, tuple)) else [clips]:
        arm.animation_data.action = act
        arm.animation_data.action_slot = act.slots[0]
        for s in sides:
            for b in [b.name for b in B if b.name[:-3] in ("thumb", "index", "middle", "ring", "pinky") and b.name.endswith(s)]:
                for la in act.layers:
                    for st in la.strips:
                        for cb in st.channelbags:
                            for fc in [f for f in cb.fcurves if f'"{b}"' in f.data_path]:
                                cb.fcurves.remove(fc)
                j = int(b[-3])
                arm.pose.bones[b].rotation_quaternion = motions._grip(B, b, (deg * .35 if j < 3 else deg * .7) if b.startswith("thumb") else deg * (1.0, 1.25, .9)[j - 1])
                arm.pose.bones[b].keyframe_insert("rotation_quaternion", frame=act.frame_start, group=b)
    return clips
