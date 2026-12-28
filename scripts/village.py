"""Medieval village kit: matching pieces that snap together on a 2 m grid.

    python village.py --out folder [--style plaster|stone|wood] [--seed 1] [--only Wall_Door,Fence]

Writes <Kit>.blend (the pieces), Village.blend (an example street) and one FBX per piece, all sharing one palette material.
Grid: walls are 2 m wide and 2.8 m high, floors 2 x 2 m, town wall 4 m. The origin of every wall piece is the bottom
middle of its inner line, outside towards -Y; put it on a grid edge, turn it in 90 degree steps, and corners close.

    import village
    K = village.Kit(style="plaster", seed=1)
    K.piece("Wall_Window")                 # one piece
    K.house(3, 2, 2, "Cottage")            # a joined house: 3 x 2 cells, 2 floors
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import bpy
    from mathutils import Matrix, Vector

    import kit as k
except ImportError:                                     # started with plain Python, see the end of the file
    bpy = None

G, H, T = 2.0, 2.8, .22                                 # grid, floor height, wall thickness
PIECES = {}
COLORS = dict(plaster="#d9c7a0", plaster2="#cdb88d", timber="#4d3322", timber2="#5e402b", stone="#8b867b", stone2="#777268", stone3="#9d978a", mortar="#5d5850", roof="#9a4432", roof2="#863828", roof3="#ab5440", door="#6e4a2c", iron="#34363a",
              glass="#e8b45c", straw="#c9a551", plank="#94704a", plank2="#836040", grass="#6f8f45", dirt="#8a6d4a", cobble="#8f8b82", cobble2="#7d7970", leaf="#3f7236", leaf2="#56893f", leaf3="#76a64c", bark="#5b412c",
              cloth="#b1382f", cloth2="#e6dcc4", red="#b8342a", orange="#d98a34", green="#6b9a3a", water="#4f7f95")


def piece(fn):
    PIECES["_".join(w.capitalize() for w in fn.__name__.split("_"))] = fn
    return fn


class Kit:
    def __init__(self, style="plaster", seed=1, colors=None):
        self.style, self.seed = style, seed
        self.c = {**COLORS, **(colors or {})}
        self.done, self.upper = {}, False

    def m(self, *names):
        out = [k.mat(n, self.c[n], .85, 0, 1.6 if n == "glass" else 0) for n in names]
        return out[0] if len(out) == 1 else out

    def rnd(self, name):
        return random.Random(f"{name}{self.seed}")

    def piece(self, name):
        """The finished object of a piece, made once."""
        if name not in self.done:
            self.upper = name.startswith("Upper_")
            ob = PIECES[name](self, self.rnd(name))
            self.done[name] = k.join(name, ob)
        return self.done[name]

    def put(self, name, x=0.0, y=0.0, z=0.0, turn=0):
        """An instance (shared mesh) at a place; turn in degrees, 0 = outside looks to -Y."""
        src = self.piece(name)
        ob = bpy.data.objects.new(name, src.data)
        bpy.context.scene.collection.objects.link(ob)
        ob.location, ob.rotation_euler = (x, y, z), (0, 0, math.radians(turn))
        return ob

    # ---------- shared details ----------

    def beam(self, a, b, w=.16, d=.10, y=0.0, m="timber"):
        """Timber from (x, z) to (x, z) on the outside face."""
        a, b = Vector((a[0], a[1])), Vector((b[0], b[1]))
        L = (b - a).length
        ob = k.box("beam", (w, d, L), m=self.m(m), bevel=.014)
        ob.data.transform(Matrix.Translation((a.x, y, a.y)) @ Matrix.Rotation(math.atan2(b.x - a.x, b.y - a.y), 4, "Y"))
        return ob

    def stones(self, r, x0, x1, z0, z1, y, h=.26, out=.05, hole=None, deep=None):
        """Courses of stone standing proud of a wall face at y (outside = -Y)."""
        S, n = [], max(1, round((z1 - z0) / h))
        h = (z1 - z0) / n
        for c in range(n):
            x, z = x0, z0 + c * h
            first = r.uniform(.22, .5)
            while x < x1 - .02:
                w = min(first if x == x0 else r.uniform(.34, .62), x1 - x)
                if x1 - x - w < .16:
                    w = x1 - x
                if not hole or not hole(x + w / 2, z + h / 2, w / 2, h / 2):
                    o = r.uniform(out * .5, out * 1.25)
                    S.append(k.box("s", (w - .022, (deep or .08) + o, h - .022), (x + w / 2, y + ((deep or .08) - o) / 2, z + .011), m=self.m("stone"), bevel=.02))
                x += w
        ob = k.join("stones", S)
        k.vary(ob, self.m("stone", "stone2", "stone3"), r.randint(0, 999))
        return ob

    def wall(self, r, door=None, window=None, braces="x", w=G, h=H):
        """A panel. door / window: (width, height, sill)."""
        P, o = [], door or window
        xs = [-w / 2, w / 2]
        if o:
            ow, oh, sill = o
            q = ow / 2
            boxes = [(-w / 2, -q, 0, h), (q, w / 2, 0, h), (-q, q, sill + oh, h)] + ([(-q, q, 0, sill)] if sill > 0 else [])
        else:
            boxes = [(-w / 2, w / 2, 0, h)]
        stone = self.style == "stone"
        core = "mortar" if stone else "plank2" if self.style == "wood" else "plaster"
        for a, b, c, d in boxes:
            P.append(k.box("core", (b - a, T, d - c), ((a + b) / 2, -T / 2, c), m=self.m(core)))
        y = -T
        hit = (lambda x, z, a, b: o and abs(x) < ow / 2 + a - .01 and sill - b + .01 < z < sill + oh + b - .01) if o else None
        if stone:
            P.append(self.stones(r, -w / 2, w / 2, 0, h, y, hole=hit))
        else:
            base = .05 if self.upper else .45                 # upper floors stand on beams, not on stone
            if not self.upper:
                P.append(self.stones(r, -w / 2, w / 2, 0, .45, y, .225, .07, hit if door else None))
            if self.style == "wood":
                n = 11
                for i in range(n):
                    x = -w / 2 + w * (i + .5) / n
                    if hit and abs(x) < ow / 2 + .05:
                        P += [k.box("plank", (w / n - .012, .035, d - c), (x, y - .012, c), m=self.m(r.choice(("plank", "plank2")))) for c, d in ((base, sill), (sill + oh, h)) if d - c > .05]
                    else:
                        P.append(k.box("plank", (w / n - .012, .035 + r.uniform(0, .012), h - base), (x, y - .012, base), m=self.m(r.choice(("plank", "plank2")))))
        # timber frame
        f = y - .035
        if not stone:
            P += [self.beam((-w / 2, h - .10), (w / 2, h - .10), .20, .13, f), self.beam((-w / 2 + .001, base + .07), ((-q if door else w / 2), base + .07), .15, .115, f)]
            if door:
                P.append(self.beam((q, .52), (w / 2, .52), .15, .115, f))
            P += [self.beam((x, base), (x, h - .05), .13, .10, f) for x in ((-w / 2 + .065, w / 2 - .065) if not o else (-w / 2 + .065, w / 2 - .065))]
            if self.style == "plaster" and not o:
                z0, z1, a = base + .15, h - .2, w / 2 - .13
                if braces == "x":
                    P += [self.beam((-a, z0), (a, z1), .12, .075, f), self.beam((a, z0), (-a, z1), .12, .068, f)]
                elif braces == "v":
                    P += [self.beam((0, z0), (-a, z1), .12, .075, f), self.beam((0, z0), (a, z1), .12, .068, f)]
                else:
                    P += [self.beam((0, z0), (0, z1), .13, .08, f), self.beam((-a, 1.55), (a, 1.55), .12, .07, f)]
        if o:
            fr = "stone3" if stone else "timber2"
            P += [k.box("jamb", (.13, T + .14, oh + .0), (s * (q + .02), -T / 2 - .02, sill), m=self.m(fr), bevel=.012) for s in (-1, 1)] + [k.box("lintel", (ow + .36, T + .17, .17), (0, -T / 2 - .02, sill + oh - .02), m=self.m(fr), bevel=.015)]
        return P

    def shutter(self, x, side, sill, h):
        P = [k.box("sh", (.105, .035, h), (x + side * (.06 + .112 * i), -T - .10, sill), m=self.m("door"), bevel=.006) for i in range(3)]
        return P + [k.box("bar", (.33, .03, .06), (x + side * .172, -T - .128, sill + h * q), m=self.m("timber"), bevel=.006) for q in (.18, .74)]

    def tiles(self, r, x0, x1, run, rise, edge=.0, z=0.0, side=1):
        """Roof side: rows of tiles from the eave (y = 0) up to the ridge (y = run). Outside looks down to -Y."""
        L = math.hypot(run, rise)
        n, S = max(3, round(L / .36)), []
        a = math.atan2(rise, run)
        for i in range(n):
            q = i / n
            x, odd = x0, i % 2
            while x < x1 - .01:
                w = min((.17 if odd and x == x0 else .34) * r.uniform(.93, 1.07), x1 - x)
                if x1 - x - w < .10:
                    w = x1 - x
                b = k.box("t", (w - .012, L / n * 1.32, .045), (0, 0, 0), m=self.m("roof"), taper=1.0)
                b.data.transform(Matrix.Translation((x + w / 2, run * q + math.cos(a) * L / n * .60, z + rise * q + math.sin(a) * L / n * .60 + .02)) @ Matrix.Rotation(a - .075 + r.uniform(-.012, .012), 4, "X"))
                S.append(b)
                x += w
        ob = k.join("tiles", S)
        k.vary(ob, self.m("roof", "roof2", "roof3"), r.randint(0, 999))
        return ob


# ---------- house pieces ----------

@piece
def wall_plain(s, r):
    return s.wall(r, braces="x")


@piece
def wall_brace(s, r):
    return s.wall(r, braces="v")


@piece
def wall_cross(s, r):
    return s.wall(r, braces="t")


def _window(s, P, w=.86, h=1.0, sill=1.05, shut=True):
    P += [k.box("glow", (w, .03, h), (0, -T * .45, sill), m=s.m("glass"))] + [k.box("mull", (.045, .06, h), (x, -T * .55, sill), m=s.m("timber")) for x in (-w / 6, w / 6)] + [k.box("mull", (w, .055, .045), (0, -T * .55, sill + h * q), m=s.m("timber")) for q in (.33, .66)]
    P += [k.box("sill", (w + .42, .22, .09), (0, -T - .06, sill - .08), m=s.m("timber2"), bevel=.015)]
    if shut:
        P += s.shutter(-w / 2 - .06, -1, sill, h) + s.shutter(w / 2 + .06, 1, sill, h)
    return P


@piece
def wall_window(s, r):
    return _window(s, s.wall(r, window=(.86, 1.0, 1.05)))


@piece
def wall_flowers(s, r):
    P = _window(s, s.wall(r, window=(.86, 1.0, 1.05)))
    P.append(k.box("trough", (.96, .22, .18), (0, -T - .20, .84), m=s.m("door"), bevel=.015))
    for i in range(7):
        x = -.40 + .8 * i / 6
        P += [k.blob("leaf", (.17, .16, .15), (x, -T - .20 + r.uniform(-.03, .03), .98), (0, 0, r.uniform(0, 90)), s.m("leaf2"), 1, .2, i), k.blob("flower", (.085, .085, .07), (x + r.uniform(-.03, .03), -T - .25, 1.10 + r.uniform(0, .03)), m=s.m(r.choice(("red", "orange", "cloth2"))), detail=1, seed=i)]
    return P


@piece
def wall_door(s, r):
    P = s.wall(r, door=(1.0, 2.1, 0))
    return P + [k.box("step", (1.35, .50, .12), (0, -T - .18, 0), m=s.m("stone3"), bevel=.03)]


@piece
def door(s, r):
    """The leaf; its origin is the hinge."""
    P = [k.box("p", (.186, .055, 2.03), (.105 + .194 * i, 0, 0), m=s.m("door"), bevel=.008) for i in range(5)]
    P += [k.box("hinge", (.74, .085, .07), (.38, 0, z), m=s.m("iron"), bevel=.01) for z in (.36, 1.55)] + [k.tube("ring", [(.82 + .05 * math.cos(a), y, 1.02 + .05 * math.sin(a)) for a in (2 * math.pi * i / 10 for i in range(11))], .011, s.m("iron"), 6) for y in (-.045, .045)]
    return P


@piece
def corner(s, r):
    """Post that closes an outside corner, inner corner at the origin, outside to -X and -Y."""
    if s.style == "stone":
        P = [k.box("q", (T + .06 + .05 * (i % 2), T + .06 + .05 * ((i + 1) % 2), H / 9 - .015), (-(T + .06 + .05 * (i % 2)) / 2 + .0, -(T + .06 + .05 * ((i + 1) % 2)) / 2, i * H / 9), m=s.m("stone3" if i % 2 else "stone"), bevel=.02) for i in range(9)]
        return P
    return [k.box("post", (T + .07, T + .07, H - .012), (-T / 2 - .035, -T / 2 - .035, .006), m=s.m("timber"), bevel=.022)] + ([] if s.upper else [k.box("foot", (T + .13, T + .13, .47), (-T / 2 - .045, -T / 2 - .045, 0), m=s.m("stone2"), bevel=.03)])


for _n, _f in (("Plain", wall_plain), ("Brace", wall_brace), ("Cross", wall_cross), ("Window", wall_window), ("Flowers", wall_flowers), ("Corner", corner)):
    PIECES["Upper_" + _n] = _f


@piece
def floor(s, r):
    P = [k.box("base", (G, G, .06), (0, 0, -.10), m=s.m("timber"))]
    for i in range(8):
        P.append(k.box("p", (G / 8 - .010, G, .05), (-G / 2 + G * (i + .5) / 8, 0, -.045), m=s.m(r.choice(("plank", "plank2"))), bevel=.006))
    return P


@piece
def stairs(s, r):
    n = 12
    P = [k.box("t", (.92, .27, .05), (0, .13 + i * (G * 1.45 / n), H * (i + 1) / n - .05), m=s.m("plank"), bevel=.01) for i in range(n)]
    a = math.atan2(H, G * 1.45)
    for x in (-.42, .42):
        b = k.box("s", (.06, .24, math.hypot(H, G * 1.45)), m=s.m("timber"), bevel=.01)
        b.data.transform(Matrix.Translation((x, .06, -.07)) @ Matrix.Rotation(-(math.pi / 2 - a), 4, "X"))
        P.append(b)
    return P


@piece
def beam_ends(s, r):
    """Goes between two floors: the upper floor stands on these."""
    return [k.box("sill", (G, .30, .16), (0, -T / 2 - .03, -.08), m=s.m("timber"), bevel=.015)] + [k.box("e", (.14, .20, .14), (-G / 2 + G * (i + .5) / 4, -T - .12, -.07), m=s.m("timber2"), bevel=.015) for i in range(4)]


SLOPE = 1.05                                                              # rise per run
LIFT = (T + .07) * SLOPE                                                  # the roof clears the outer edge of the wall


def _roof(s, r, half, x0=-G / 2, x1=G / 2, over=.42, lift=LIFT):
    rise = half * SLOPE
    P = []
    for side in (0, 180):
        a, b = (x0, x1) if side == 0 else (-x1, -x0)                          # the far side is turned around
        t = s.tiles(r, a, b, half + over, rise + over * SLOPE, z=-over * SLOPE)
        under = k.box("u", (x1 - x0, math.hypot(half + over, rise + over * SLOPE), .06), m=s.m("timber2"))
        under.data.transform(Matrix.Translation(((a + b) / 2, (half + over) / 2, (rise - over * SLOPE) / 2 - .04)) @ Matrix.Rotation(math.atan(SLOPE), 4, "X"))
        for o in (t, under):
            o.data.transform(Matrix.Rotation(math.radians(side), 4, "Z") @ Matrix.Translation((0, -half - over, 0)))
            P.append(o)
    n = max(2, round((x1 - x0) / .4))
    P += [k.limb("ridge", [(x0 + (x1 - x0) * i / n - (.02 if i else 0), 0, rise + .06, .10), (x0 + (x1 - x0) * (i + 1) / n, 0, rise + .06, .115)], s.m("roof2" if i % 2 else "roof"), 8, 2, cap=.1) for i in range(n)]
    for o in P:
        o.data.transform(Matrix.Translation((0, 0, lift)))
    return P


def _roof_piece(half, end):
    def make(s, r):
        out = .34 if end else 0
        P = _roof(s, r, half, -G / 2 - out, G / 2)
        if end:                                                            # wind boards on the open end
            for sg in (-1, 1):
                L = math.hypot(half + .45, (half + .45) * SLOPE)
                b = k.box("b", (.07, .20, L), m=s.m("timber"), bevel=.012)
                b.data.transform(Matrix.Translation((-G / 2 - out - .01, sg * (half + .45), -.45 * SLOPE - .02 + LIFT)) @ Matrix.Rotation(sg * (math.pi / 2 - math.atan(SLOPE)), 4, "X"))
                P.append(b)
        return P
    return make


def _gable(half):
    def make(s, r, half=half):
        y, half = -T, half + T + .02
        rise = half * SLOPE
        core = k.prism("g", [(-half - .02, 0), (half + .02, 0), (0, rise)], T, (0, -T / 2, 0), m=s.m("mortar" if s.style == "stone" else "plank2" if s.style == "wood" else "plaster"))
        P = [core]
        if s.style == "stone":
            n = round(rise / .26)
            for c in range(n):
                z = rise * c / n
                w = half * (1 - (c + 1) / n) - .02
                if w > .15:
                    P.append(s.stones(r, -w, w, z, z + rise / n, y))
        else:
            f = y - .035
            P += [s.beam((-half, .08), (half, .08), .18, .12, f), s.beam((0, .16), (0, rise - .15), .14, .09, f)]
            P += [s.beam((sg * half * .97, .02), (0, rise - .10), .14, .10, f + .004) for sg in (-1, 1)]
            if s.style == "plaster":
                P += [s.beam((0, .20), (sg * half * .48, rise * .46), .11, .07, f) for sg in (-1, 1)]
        if half > 1.7:
            z = rise * .30
            P += [k.lathe("round", [(.21, 0), (.30, 0), (.30, .16), (.21, .16)], (0, y - .02, z + .30), (90, 0, 0), s.m("timber2"), 14, hole=True), k.lathe("pane", [(0, 0), (.22, 0), (.22, .13), (0, .13)], (0, y - .02, z + .30), (90, 0, 0), s.m("glass"), 14), k.box("mu", (.04, .16, .44), (0, y - .09, z + .08), m=s.m("timber")), k.box("mu", (.44, .155, .04), (0, y - .09, z + .28), m=s.m("timber"))]
        return P
    return make


for _n in (1, 2, 3):
    PIECES[f"Roof_{_n * 2}m"] = _roof_piece(_n * G / 2, False)
    PIECES[f"Roof_{_n * 2}m_End"] = _roof_piece(_n * G / 2, True)
    PIECES[f"Gable_{_n * 2}m"] = _gable(_n * G / 2)


@piece
def chimney(s, r):
    P = [k.box("core", (.62, .62, 2.5), (0, 0, -1.0), m=s.m("mortar"))]
    for a in range(4):
        q = s.stones(r, -.33, .33, -1.0, 1.45, -.31, .24, .035)
        q.data.transform(Matrix.Rotation(math.pi / 2 * a, 4, "Z"))
        P.append(q)
    return P + [k.box("cap", (.88, .88, .13), (0, 0, 1.45), m=s.m("stone3"), bevel=.03), k.cyl("pot", .15, .34, (0, 0, 1.56), m=s.m("roof"), sides=12, r_top=.12, bevel=.015), k.cyl("soot", .10, .01, (0, 0, 1.895), m=s.m("iron"), sides=12)]


@piece
def porch(s, r):
    """Small roof over a door."""
    P = []
    t = s.tiles(r, -.95, .95, .95, .55, z=2.30)
    t.data.transform(Matrix.Translation((0, -T - .97, 0)))
    P.append(t)
    b = k.box("u", (1.9, 1.10, .05), m=s.m("timber2"))
    b.data.transform(Matrix.Translation((0, -T - .49, 2.545)) @ Matrix.Rotation(math.atan(.55 / .95), 4, "X"))
    P += [b]
    for x in (-.82, .82):
        P += [k.box("post", (.13, .13, 2.28), (x, -T - .80, .0), m=s.m("timber"), bevel=.015), k.box("foot", (.24, .24, .14), (x, -T - .80, 0), m=s.m("stone2"), bevel=.03)]
        d = k.box("br", (.09, .09, .62), m=s.m("timber2"), bevel=.01)
        d.data.transform(Matrix.Translation((x, -T - .78, 1.80)) @ Matrix.Rotation(math.radians(-48), 4, "X"))
        P.append(d)
    return P + [k.box("beam", (1.86, .13, .13), (0, -T - .80, 2.22), m=s.m("timber"), bevel=.015)]


# ---------- town wall ----------

W, WH, WT = 4.0, 4.2, 1.0


def _merlons(s, x0, x1, y, z, n):
    st = (x1 - x0) / n
    return [k.box("m", (st * .56, .34, .62), (x0 + st * (i + .5), y, z), m=s.m("stone3" if i % 2 else "stone"), bevel=.03) for i in range(n)] + [k.box("c", (st * .62, .42, .08), (x0 + st * (i + .5), y, z + .62), m=s.m("stone2"), bevel=.02) for i in range(n)]


@piece
def town_wall(s, r):
    P = [k.box("core", (W, WT, WH), (0, 0, 0), m=s.m("mortar"))]
    for a in (0, 180):
        q = s.stones(r, -W / 2, W / 2, 0, WH, -WT / 2, .35, .06)
        q.data.transform(Matrix.Rotation(math.radians(a), 4, "Z"))
        P.append(q)
    P += [k.box("base", (W, WT + .26, .40), (0, 0, 0), m=s.m("stone2"), bevel=.05), k.box("walk", (W, WT + .30, .14), (0, 0, WH), m=s.m("stone3"), bevel=.03)]
    return P + _merlons(s, -W / 2, W / 2, -WT / 2 + .06, WH + .14, 4) + [k.box("para", (W, .22, .30), (0, WT / 2 - .02, WH + .14), m=s.m("stone"), bevel=.03)]


def _round(s, r, R, z0, z1, n, h=.36):
    """A stone drum."""
    S, c = [], round((z1 - z0) / h)
    h = (z1 - z0) / c
    for i in range(c):
        for j in range(n):
            a = 2 * math.pi * (j + .5 * (i % 2)) / n
            w = 2 * math.pi * R / n
            S.append(k.box("s", (w * r.uniform(.93, .975), .26, h - .02), (math.cos(a) * (R - .10), math.sin(a) * (R - .10), z0 + i * h + .01), (0, 0, math.degrees(a) + 90 + r.uniform(-1.5, 1.5)), s.m("stone"), .025))
    ob = k.join("drum", S)
    k.vary(ob, s.m("stone", "stone2", "stone3"), r.randint(0, 999))
    return ob


@piece
def town_tower(s, r):
    R, h = 1.7, 6.2
    P = [k.cyl("core", R - .04, h, m=s.m("mortar"), sides=22), _round(s, r, R, 0, h, 20), k.lathe("base", [(R + .32, 0), (R + .30, .35), (R + .02, .55)], m=s.m("stone2"), sides=22, bevel=.02), k.lathe("crown", [(R, h - .5), (R + .34, h - .05), (R + .34, h + .16), (0, h + .16)], m=s.m("stone3"), sides=22)]
    q = k.box("m", (.52, .32, .60), (0, 0, h + .16), m=s.m("stone"), bevel=.03)
    P += k.ring(q, 11, R + .16)
    P += k.ring(k.box("post", (.12, .12, 1.2), (0, 0, h + .16), m=s.m("timber")), 6, R - .25)
    cone = []
    for i in range(9):
        rr, z = (R + .75) * (1 - i / 9.2), h + 1.25 + i * .30
        n = max(6, round(rr * 9))
        for j in range(n):
            a = 2 * math.pi * (j + .5 * (i % 2)) / n
            b = k.box("t", (2 * math.pi * rr / n * .97, .46, .05), m=s.m("roof"))
            b.data.transform(Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((0, -rr + .14, z + .08)) @ Matrix.Rotation(math.radians(45), 4, "X"))
            cone.append(b)
    c = k.join("cone", cone)
    k.vary(c, s.m("roof", "roof2", "roof3"), 4)
    P += [c, k.lathe("under", [(R + .62, 0), (.05, 2.70), (0, 2.72)], (0, 0, h + 1.22), m=s.m("timber2"), sides=20), k.lathe("knob", [(.10, 0), (.06, .3), (.10, .42), (0, .55)], (0, 0, h + 4.0), m=s.m("iron"), sides=10), k.box("pole", (.05, .05, 1.0), (0, 0, h + 4.4), m=s.m("iron")), k.prism("flag", [(0, 0), (.9, .20), (0, .42)], .03, (.02, 0, h + 4.92), m=s.m("cloth"))]
    for a in (0, 90, 180, 270):
        t = math.radians(a)
        P += [k.box("slit", (.12, .10, .9), (math.sin(t) * (R + .02), -math.cos(t) * (R + .02), 3.3), (0, 0, a), s.m("iron"))] + [k.box("j", (.13, .22, 1.0), (math.sin(t) * (R + .0) + math.cos(t) * d, -math.cos(t) * (R + .0) + math.sin(t) * d, 3.25), (0, 0, a), s.m("stone3"), .02) for d in (-.13, .13)]
    return P


def _arch_boxes(s, w, h, depth, x=0.0):
    """Ring of wedge stones around a round-topped opening."""
    R, z = w / 2, h - w / 2
    out = []
    n = 9
    for i in range(n):
        a0, a1 = math.pi * i / n + .012, math.pi * (i + 1) / n - .012
        out.append(k.prism("v", [(math.cos(a0) * R, math.sin(a0) * R), (math.cos(a0) * (R + .42), math.sin(a0) * (R + .42)), (math.cos(a1) * (R + .42), math.sin(a1) * (R + .42)), (math.cos(a1) * R, math.sin(a1) * R)], depth, (x, 0, z), m=s.m("stone3" if i % 2 else "stone"), bevel=.02))
    for sg in (-1, 1):
        q = max(1, round(z / .45))
        out += [k.box("j", (.40 + .08 * (i % 2), depth, z / q - .02), (x + sg * (R + .20 + .04 * (i % 2)), 0, z / q * i + .01), m=s.m("stone3" if i % 2 else "stone"), bevel=.02) for i in range(q)]
    return out


@piece
def town_gate(s, r):
    """Gate house, 6 m wide, opening 3 x 3.6 m. The two leaves are the piece Gate_Leaf."""
    w, h, d = 6.0, 6.2, 2.0
    ow, oh = 3.0, 3.6
    body = k.cut(k.box("core", (w, d, h), m=s.m("mortar")), k.prism("hole", k.arch_outline(ow, oh, 12), d * 2, (0, 0, -.02), m=s.m("stone2")))
    P = [body]
    R = ow / 2 + .42

    def hole(x, z, a, b):
        dx = max(0, abs(x) - a + .03)
        zz = max(0, z - b + .03 - (oh - ow / 2))
        return math.hypot(dx, zz) < R
    for a in (0, 180):
        q = s.stones(r, -w / 2, w / 2, 0, h, -d / 2, .36, .06, hole)
        q.data.transform(Matrix.Rotation(math.radians(a), 4, "Z"))
        P.append(q)
        e = s.stones(r, -d / 2, d / 2, 0, h, -w / 2, .36, .05)
        e.data.transform(Matrix.Rotation(math.radians(a + 90), 4, "Z"))
        P.append(e)
    P += _arch_boxes(s, ow, oh, d + .26)
    P += [k.box("walk", (w + .34, d + .34, .16), (0, 0, h), m=s.m("stone3"), bevel=.03)] + _merlons(s, -w / 2 - .1, w / 2 + .1, -d / 2 - .02, h + .16, 6) + _merlons(s, -w / 2 - .1, w / 2 + .1, d / 2 + .02, h + .16, 6)
    for sg in (-1, 1):
        P += [k.box("pole", (.05, .5, .05), (sg * 2.35, -d / 2 - .28, 5.35), m=s.m("timber")), k.prism("banner", [(-.42, 0), (0, -.26), (.42, 0), (.42, 1.9), (-.42, 1.9)], .03, (sg * 2.35, -d / 2 - .22, 3.45), m=s.m("cloth")), k.prism("sign", [(-.20, 0), (0, -.26), (.20, 0), (.20, .28), (-.20, .28)], .05, (sg * 2.35, -d / 2 - .225, 4.45), m=s.m("orange"))]
        P += [k.box("win", (.42, .06, .85), (sg * .85, -d / 2 - .055, 4.62), m=s.m("glass")), k.box("bar", (.05, .10, .85), (sg * .85, -d / 2 - .07, 4.62), m=s.m("iron")), k.box("head", (.72, .20, .16), (sg * .85, -d / 2 - .05, 5.45), m=s.m("stone3"), bevel=.02), k.box("sill", (.66, .22, .12), (sg * .85, -d / 2 - .06, 4.50), m=s.m("stone3"), bevel=.02)]
    return P


@piece
def gate_leaf(s, r):
    """One leaf of the town gate; the origin is the hinge, the leaf goes to +X. Turn 180 for the other side."""
    n, w = 6, 1.47
    P = []
    for i in range(n):
        x = (i + .5) * w / n
        d = 1.5 - x
        P.append(k.box("p", (w / n - .01, .12, 2.1 + math.sqrt(max(0, 1.5 ** 2 - max(d - w / n / 2, 0) ** 2)) - .08 - (.0 if i else .12)), (x, 0, .02), m=s.m("door"), bevel=.01))
    P += [k.box("strap", (w - .1, .17, .11), (w / 2, 0, z), m=s.m("iron"), bevel=.015) for z in (.5, 1.35, 2.15)] + [k.ball("stud", (.06, .21, .06), (.15 + .24 * i, 0, z + .03), m=s.m("iron"), sides=6) for z in (.5, 1.35, 2.15) for i in range(6)]
    return P


# ---------- ground, fences, trees ----------

def _road(s, r, inside, size=G):
    """Cobbles where inside(x, y); a thin dirt bed below."""
    S, st = [], .25
    n = round(size / st)
    for i in range(n):
        for j in range(n):
            x, y = -size / 2 + st * (i + .5), -size / 2 + st * (j + .5)
            o = (st / 2 if j % 2 else 0)
            x2 = x + o - (size if x + o > size / 2 else 0)
            if inside(x, y):
                xx = min(max(x + r.uniform(-.015, .015), -size / 2 + st * .46), size / 2 - st * .46)
                S.append(k.box("c", (st * r.uniform(.84, .92), st * r.uniform(.84, .92), .05), (xx, y, -.012 + r.uniform(-.008, .008)), (0, 0, r.uniform(-7, 7)), s.m("cobble"), .022))
    ob = k.join("cobbles", S)
    k.vary(ob, s.m("cobble", "cobble2", "stone3"), r.randint(0, 99))
    return ob


@piece
def road_straight(s, r):
    return [k.box("bed", (G, G, .05), (0, 0, -.05), m=s.m("dirt")), _road(s, r, lambda x, y: True)]


@piece
def road_edge(s, r):
    """Road that ends in grass on the -Y side."""
    P = [k.box("bed", (G, G, .05), (0, 0, -.05), m=s.m("dirt")), _road(s, r, lambda x, y: y > -.55 + .22 * math.sin(x * 9))]
    for i in range(14):
        x = r.uniform(-.95, .95)
        P.append(k.lathe("tuft", [(.05, 0), (.03, .10), (0, r.uniform(.14, .22))], (x, r.uniform(-.95, -.78), 0), (r.uniform(-12, 12), r.uniform(-12, 12), 0), s.m("grass"), 4))
    return P


@piece
def fence(s, r):
    P = [k.box("post", (.11, .11, 1.10 + r.uniform(-.03, .03)), (x, 0, 0), (r.uniform(-1.5, 1.5), 0, r.uniform(-4, 4)), s.m("timber2"), .015, taper=.92) for x in (-G / 2, 0)]
    for z in (.36, .78):
        P.append(k.box("rail", (G, .05, .10), (0, -.07, z), (0, r.uniform(-.6, .6), 0), s.m("plank"), .012))
    for i in range(7):
        P.append(k.prism("pale", [(-.06, 0), (.06, 0), (.06, .86), (0, .95), (-.06, .86)], .03, (-.86 + G / 7 * i + r.uniform(-.01, .01), -.11, .08 + r.uniform(-.03, .03)), (0, r.uniform(-2, 2), 0), s.m(r.choice(("plank", "plank2"))), .006))
    return P


@piece
def fence_gate(s, r):
    P = [k.box("rail", (1.70, .05, .11), (.86, 0, z), m=s.m("plank"), bevel=.012) for z in (.28, .84)] + [k.prism("pale", [(-.06, 0), (.06, 0), (.06, .80), (0, .89), (-.06, .80)], .03, (.09 + .255 * i, -.04, .12), m=s.m("plank2"), bevel=.006) for i in range(7)]
    d = k.box("d", (.09, .045, 1.62), m=s.m("plank"), bevel=.01)
    d.data.transform(Matrix.Translation((.10, .035, .32)) @ Matrix.Rotation(math.radians(69), 4, "Y"))
    return P + [d]


@piece
def tree(s, r):
    P = [k.limb("trunk", [(0, 0, -.05, .30), (0, .02, .35, .20), (.06, 0, 1.5, .16), (.02, .05, 2.6, .11)], s.m("bark"), 9, 8)]
    tips = [(.02, .05, 2.5, 2.3)]
    for i in range(4):
        a = 2 * math.pi * i / 4 + r.uniform(-.4, .4)
        z = 1.5 + .22 * i
        e = (.05 + math.cos(a) * .95, math.sin(a) * .95, z + .85)
        P.append(k.limb("branch", [(.05, .02, z, .09), (.05 + math.cos(a) * .45, math.sin(a) * .45, z + .35, .07), (*e, .035)], s.m("bark"), 6, 5))
        tips.append((e[0], e[1], e[2] - .45, 1.35))
    return P + [k.foliage("crown", (q, q, q * .82), (x, y, z), s.m("leaf", "leaf2", "leaf3"), 7 if q > 2 else 4, 2 if q > 2 else 1, 5 + i) for i, (x, y, z, q) in enumerate(tips)]


@piece
def bush(s, r):
    return [k.foliage("bush", (1.1, 1.0, .8), (0, 0, -.06), s.m("leaf", "leaf2", "leaf3"), 7, 2, 3)]


# ---------- props ----------

@piece
def well(s, r):
    P = [_round(s, r, .78, 0, .84, 12, .28), k.lathe("rim", [(.60, .78), (.86, .78), (.88, .92), (.60, .92)], m=s.m("stone3"), sides=18, hole=True), k.cyl("water", .66, .02, (0, 0, .42), m=s.m("water"), sides=18), k.lathe("in", [(.61, .10), (.66, .10), (.66, .80), (.61, .80)], m=s.m("mortar"), sides=18, hole=True)]
    for x in (-.82, .82):
        P.append(k.box("post", (.14, .14, 2.15), (x, 0, 0), m=s.m("timber"), bevel=.015))
    P += [k.cyl("axle", .06, 1.9, (-.95, 0, 1.62), (0, 90, 0), s.m("timber2"), 10), k.limb("coil", [(-.18, 0, 1.62, .09), (.18, 0, 1.62, .09)], s.m("straw"), 10, 3), k.tube("rope", [(0, -.09, 1.62), (0, -.09, 1.16)], .015, s.m("straw"), 6), k.lathe("bucket", [(0, 0), (.12, 0), (.155, .24), (.135, .24), (.11, .03)], (0, -.09, .90), m=s.m("plank"), sides=12), k.tube("bail", [(-.14, -.09, 1.12), (-.08, -.09, 1.20), (.08, -.09, 1.20), (.14, -.09, 1.12)], .010, s.m("iron"), 5)]
    P += [k.tube("crank", [(.92, 0, 1.62), (1.08, 0, 1.62), (1.08, 0, 1.36), (1.26, 0, 1.36)], .022, s.m("iron"), 6)]
    t = _roof(s, r, .60, -1.12, 1.12, .18, 0)
    for o in t:
        o.data.transform(Matrix.Translation((0, 0, 2.06)))
    return P + t


@piece
def market_stall(s, r):
    P = [k.box("post", (.10, .10, 2.45 if y > 0 else 2.10), (x, y, 0), m=s.m("timber2"), bevel=.012) for x in (-1.2, 1.2) for y in (-.65, .65)]
    P += [k.box("top", (2.5, .24, .06), (0, -.42 + .25 * i, .86), m=s.m("plank" if i % 2 else "plank2"), bevel=.01) for i in range(4)] + [k.box("front", (2.42, .05, .55), (0, -.52, .31), m=s.m("plank2"), bevel=.01), k.box("beam", (2.5, .08, .10), (0, -.65, 2.04), m=s.m("timber2")), k.box("beam", (2.5, .08, .10), (0, .65, 2.39), m=s.m("timber2"))]
    n = 8
    for i in range(n):
        x = -1.38 + 2.76 * (i + .5) / n
        b = k.box("cl", (2.76 / n, 1.82, .03), m=s.m("cloth" if i % 2 else "cloth2"))
        b.data.transform(Matrix.Translation((x, -.02, 2.33)) @ Matrix.Rotation(math.atan2(.35, 1.3), 4, "X"))
        P += [b, k.prism("fr", [(-2.76 / n / 2, .02), (0, -.17), (2.76 / n / 2, .02), (2.76 / n / 2, .08), (-2.76 / n / 2, .08)], .025, (x, -.895, 2.045), m=s.m("cloth" if i % 2 else "cloth2"))]
    for i, c in enumerate(("red", "orange", "green")):
        x = -.78 + .78 * i
        P += [k.box("crate", (.64, .62, .16), (x, -.12, .92), (-9, 0, 0), s.m("door"), .012)]
        P += [k.ball("fruit", (.13, .13, .12), (x - .22 + .145 * a + r.uniform(-.01, .01), -.34 + .145 * b, 1.035 + .023 * b), m=s.m(c), sides=8) for a in range(4) for b in range(4)]
    return P


@piece
def cart(s, r):
    P = [k.box("p", (.215, 1.9, .05), (-.44 + .22 * i, 0, .74), m=s.m("plank" if i % 2 else "plank2"), bevel=.008) for i in range(5)]
    for sg in (-1, 1):
        P += [k.box("side", (.045, 1.9, .17), (sg * .56, 0, .80 + .19 * i), m=s.m("plank"), bevel=.008) for i in range(2)] + [k.box("post", (.07, .07, .50), (sg * .60, y, .70), m=s.m("timber2"), bevel=.01) for y in (-.85, 0, .85)]
        P.append(k.limb("shaft", [(sg * .42, .9, .68, .045), (sg * .42, -1.0, .68, .045), (sg * .36, -2.3, .82, .035)], s.m("timber2"), 8, 6))
        c = Vector((sg * .74, .10, .52))
        w = [k.lathe("rim", [(.44, -.04), (.52, -.04), (.52, .04), (.44, .04)], m=s.m("timber2"), sides=20, hole=True), k.lathe("tyre", [(.515, -.045), (.535, -.045), (.535, .045), (.515, .045)], m=s.m("iron"), sides=20, hole=True), k.cyl("hub", .09, .20, (0, 0, -.10), m=s.m("timber"), sides=10)]
        w += [k.limb("sp", [(math.cos(a) * .07, math.sin(a) * .07, 0, .028), (math.cos(a) * .46, math.sin(a) * .46, 0, .022)], s.m("timber2"), 6, 2) for a in (2 * math.pi * i / 8 for i in range(8))]
        o = k.join("wheel", w)
        o.data.transform(Matrix.Translation(c) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
        P.append(o)
    P += [k.box("end", (1.1, .045, .36), (0, y, .79), m=s.m("plank2"), bevel=.008) for y in (-.93, .93)] + [k.cyl("axle", .04, 1.5, (-.75, .10, .52), (0, 90, 0), s.m("timber"), 8), k.box("bolster", (1.0, .12, .18), (0, .10, .55), m=s.m("timber"))]
    P += [k.foliage("hay", (1.05, 1.75, .75), (0, 0, .74), [s.m("straw")], 6, 1, 8)]
    return P


@piece
def barrel(s, r):
    return [k.lathe("b", [(.24, 0), (.31, .24), (.32, .43), (.31, .62), (.24, .86), (.21, .86), (.21, .81), (0, .81)], m=s.m("plank"), sides=14, smooth=40)] + [k.lathe("h", [(a, z), (a + .015, z + .005), (b + .015, z + .065), (b, z + .07)], m=s.m("iron"), sides=14, hole=True) for a, b, z in ((.262, .287, .08), (.310, .287, .70))]


@piece
def crate(s, r):
    a = .72
    P = [k.box("in", (a - .06, a - .06, a - .04), (0, 0, .02), m=s.m("plank2"))]
    for t in range(4):
        q = [k.box("p", (a - .02, .04, a / 4 - .012), (0, -a / 2 + .02, a / 4 * i + .006), m=s.m("plank" if (i + t) % 2 else "plank2"), bevel=.006) for i in range(4)] + [k.box("e", (.09, .05, a), (-a / 2 + .045, -a / 2 + .0, 0), m=s.m("timber2"), bevel=.008)]
        for o in q:
            bpy.context.view_layer.update()
            o.data.transform(o.matrix_world)
            o.matrix_world = Matrix.Identity(4)
            o.data.transform(Matrix.Rotation(math.pi / 2 * t, 4, "Z"))
        P += q
    return P + [k.box("lid", (a + .04, a / 4 - .01, .045), (0, -a / 2 + a / 4 * (i + .5), a - .005), m=s.m("plank" if i % 2 else "plank2"), bevel=.006) for i in range(4)]


@piece
def hay_bale(s, r):
    return [k.box("bale", (1.05, .55, .5), m=s.m("straw"), bevel=.06, segs=2)] + [k.box("cord", (.03, .565, .51), (x, 0, -.003), m=s.m("timber2"), bevel=.0) for x in (-.27, .27)]


@piece
def lantern(s, r):
    return [k.box("foot", (.34, .34, .22), m=s.m("stone2"), bevel=.04), k.box("post", (.12, .12, 2.7), (0, 0, .15), m=s.m("timber"), bevel=.015), k.box("arm", (.62, .08, .09), (.24, 0, 2.62), m=s.m("timber"), bevel=.012), s.beam((.02, 2.25), (.36, 2.62), .06, .06, 0, "timber2"), k.tube("hook", [(.46, 0, 2.62), (.46, 0, 2.50)], .012, s.m("iron"), 5),
            k.lathe("cap", [(.15, 0), (.02, .13), (0, .14)], (.46, 0, 2.38), m=s.m("iron"), sides=4), k.lathe("light", [(.085, 0), (.115, .25), (0, .25)], (.46, 0, 2.13), m=s.m("glass"), sides=4), k.lathe("base", [(.10, 0), (.10, .035), (0, .035)], (.46, 0, 2.10), m=s.m("iron"), sides=4)]


@piece
def bench(s, r):
    return [k.box("seat", (1.5, .16, .06), (0, y, .42), m=s.m("plank"), bevel=.012) for y in (-.09, .09)] + [k.box("leg", (.09, .34, .42), (x, 0, 0), m=s.m("timber2"), bevel=.015, taper=.86) for x in (-.55, .55)]


@piece
def sign(s, r):
    return [k.box("post", (.12, .12, 2.1), m=s.m("timber"), bevel=.015, taper=.9), k.prism("board", [(-.55, 0), (.42, 0), (.62, .14), (.42, .28), (-.55, .28)], .05, (.12, -.08, 1.62), m=s.m("plank"), bevel=.01), k.prism("board", [(.55, 0), (-.42, 0), (-.62, .14), (-.42, .28), (.55, .28)], .05, (-.08, -.08, 1.26), (0, 3, 0), s.m("plank2"), .01), k.blob("stone", (.42, .38, .20), (0, 0, -.03), m=s.m("stone2"), detail=1, seed=4)]


# ---------- putting it together ----------

def house(s, nx, ny, floors=1, name="House", door_at=0, chimney_at=1, porch_at=True, styles=None):
    """Joined house of nx x ny cells (ridge along X), front to -Y, centre at the origin. Returns the list of instances."""
    r = s.rnd(name)
    out, hx, hy = [], nx * G / 2, ny * G / 2
    plain = ("Wall_Plain", "Wall_Brace", "Wall_Cross")
    for f in range(floors):
        z = f * H
        up = lambda n: n.replace("Wall_", "Upper_") if f else n
        for i in range(nx):
            x = -hx + G * (i + .5)
            front = "Wall_Door" if f == 0 and i == door_at else r.choice(("Wall_Window", "Wall_Flowers"))
            out += [s.put(up(front), x, -hy, z), s.put(up(r.choice(("Wall_Window",) + plain)), x, hy, z, 180)]
            if f:
                out += [s.put("Beam_Ends", x, -hy, z), s.put("Beam_Ends", x, hy, z, 180)]
        for j in range(ny):
            y = -hy + G * (j + .5)
            for sg, a in ((1, 90), (-1, -90)):
                out.append(s.put(up("Wall_Window" if r.random() < .45 else r.choice(plain)), sg * hx, y, z, a))
                if f:
                    out.append(s.put("Beam_Ends", sg * hx, y, z, a))
            out += [s.put("Floor", -hx + G * (i + .5), y, z if f else .02) for i in range(nx)]
        out += [s.put("Upper_Corner" if f else "Corner", x, y, z, a) for x, y, a in ((-hx, -hy, 0), (hx, -hy, 90), (hx, hy, 180), (-hx, hy, 270))]
    top = floors * H + .012
    d = ny * 2
    for i in range(nx):
        x = -hx + G * (i + .5)
        end = i in (0, nx - 1)
        out.append(s.put(f"Roof_{d}m" + ("_End" if end else ""), x, 0, top, 180 if i == nx - 1 and nx > 1 else 0))
    out += [s.put(f"Gable_{d}m", -hx, 0, top, -90), s.put(f"Gable_{d}m", hx, 0, top, 90)]
    dx = -hx + G * (door_at + .5)
    out.append(s.put("Door", dx - .5, -hy - T * .5, .02))
    if porch_at:
        out.append(s.put("Porch", dx, -hy, 0))
    if chimney_at is not None:
        out.append(s.put("Chimney", -hx + G * (chimney_at + .5), hy * .45, top + hy * .55 * SLOPE + .4))
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    for o in out:
        o.parent = root
    return root


def village(s):
    """Example street with a wall and gate behind it. Returns the roots."""
    R = []

    def at(root, x, y, a=0):
        root.location, root.rotation_euler = (x, y, 0), (0, 0, math.radians(a))
        R.append(root)
    at(house(s, 3, 2, 2, "Inn", 1, 0), -8, 5.0)
    at(house(s, 2, 2, 1, "Cottage", 0, 1), 7.2, 4.2)
    at(house(s, 2, 2, 2, "Smithy", 1, 0, False), -9.5, -4.6, 90)
    at(house(s, 3, 2, 1, "Farm", 2, 0), 9.8, -4.6, -90)
    P = lambda n, x, y, a=0, z=0: R.append(s.put(n, x, y, z, a))
    for i in range(-6, 7):
        P("Road_Straight", 0, i * G, 90 * (i % 4))
        P("Road_Edge", G, i * G, 90)
        P("Road_Edge", -G, i * G, -90)
    P("Town_Gate", 0, 13.6)
    P("Gate_Leaf", -1.5, 13.4, 75)
    P("Gate_Leaf", 1.5, 13.4, 105)
    for sg in (-1, 1):
        for i in range(2):
            P("Town_Wall", sg * (5 + 4 * i), 13.6)
        P("Town_Tower", sg * 12.2, 13.6)
    P("Well", 4.0, .4, 20)
    P("Market_Stall", -4.7, .2, 78)
    P("Cart", 5.0, 8.6, 140)
    for x, y, a in ((-4.3, 3.0, 0), (-3.7, 3.5, 30), (10.4, 5.4, 0), (-6.8, -1.0, 0)):
        P("Barrel", x, y, a)
    for x, y, a, z in ((-4.2, -1.9, 12, 0), (-4.95, -2.15, -6, 0), (-4.55, -2.0, 30, .765), (6.0, -8.6, 9, 0)):
        P("Crate", x, y, a, z)
    for x, y, a, z in ((6.0, -1.0, 8, 0), (6.1, -.35, 4, 0), (6.05, -.7, 6, .5)):
        P("Hay_Bale", x, y, a, z)
    for x, y, a in ((3.35, 3.2, 180), (-3.35, -5.0, 0), (3.35, -8.4, 180), (-3.35, 9.2, 0)):
        P("Lantern", x, y, a)
    P("Bench", 3.9, 1.9 + .3, 180)
    P("Sign", 3.4, -11.4, 0)
    for i in range(3):
        P("Fence", 4.6 + 2 * i, -11.0)
        P("Fence", -4.6 - 2 * i, -9.4)
    P("Fence_Gate", 3.6 + 6.05, -11.0)
    for x, y, a in ((-13.5, 1.5, 0), (13.6, 6.4, 90), (4.6, -13.6, 50), (-13.2, -9.5, 200), (12.8, 10.0, 20), (-5.6, -12.8, 100)):
        P("Tree", x, y, a)
    for x, y, a in ((-12.4, 5.6, 0), (4.4, 6.0, 40), (-5.8, -7.0, 80), (12.4, 2.5, 10), (9.9, 7.3, 0)):
        P("Bush", x, y, a)
    g = k.box("Ground", (44, 44, .3), (0, 0, -.36), m=s.m("grass"))
    R.append(g)
    return R


Kit.house = house
Kit.village = village

def build(out, style="plaster", seed=1, only=""):
    os.makedirs(out, exist_ok=True)
    k.reset()
    s = Kit(style, seed)
    obs = [s.piece(n) for n in only.split(",") if n] or [s.piece(n) for n in PIECES]
    k.atlas(obs, os.path.join(out, "Village_palette.png"), "Village")
    for o in obs:
        print(f"PIECE {o.name}: {sum(len(f.vertices) - 2 for f in o.data.polygons)} triangles, {o.dimensions.x:.2f} x {o.dimensions.y:.2f} x {o.dimensions.z:.2f} m")
        k.export_fbx(os.path.join(out, o.name + ".fbx"), [o])
    if not only:
        s.village()
        for o in obs:                                                      # the originals only lend their meshes
            bpy.context.scene.collection.objects.unlink(o)
            o.use_fake_user = True
        k.save(os.path.join(out, "Village.blend"))
        for o in list(bpy.context.scene.objects):
            bpy.data.objects.remove(o)
        for o in obs:
            bpy.context.scene.collection.objects.link(o)
            o.use_fake_user = False
    for i, o in enumerate(obs):                                            # laid out side by side
        o.location = (i % 8 * 6.5, -(i // 8) * 6, 0)
    k.save(os.path.join(out, "Pieces.blend"))


if __name__ == "__main__" and bpy is None:
    import argparse
    import subprocess
    import tempfile
    HERE = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=".")
    ap.add_argument("--style", default="plaster", choices=("plaster", "stone", "wood"))
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--only", default="", help="piece names with commas")
    a = ap.parse_args()
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as f:
        f.write(f"import sys; sys.path.insert(0, {HERE!r})\nimport village\nvillage.build({os.path.abspath(a.out)!r}, {a.style!r}, {a.seed}, {a.only!r})\n")
    code = subprocess.run([sys.executable, os.path.join(HERE, "make.py"), f.name, "--no-review"]).returncode
    os.remove(f.name)
    sys.exit(code)
