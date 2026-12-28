"""More tailored outfits for realistic humans: soldier, villager, king, ninja, astronaut.

human.make(outfit="ninja", colors={"cloth": "#1c1c22"}). wardrobe.py cuts and bakes them; this file only says what to sew.
A new outfit is one function: @outfit("name", cloth=..., pants=..., ...) def name(t, z): use the tailor's tools.
z has the heights: waist, hip, neck, knee, H (body height) and top(front, back) for the upper edge of a vest.
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector

import kit
import textures as x

MORE = {}


def outfit(name, **colors):
    def add(fn):
        MORE[name] = (colors, fn)
        return fn
    return add


# ---------- extra tools ----------

def ring(t, bone, k, gap, r, m, flat=1.0, n=16):
    """Band or rope around a limb."""
    a, b = t.at(bone, 0), t.at(bone, 1)
    ax = (b - a).normalized()
    side = Vector((1, 0, 0))
    front = side.cross(ax).normalized()
    side = (side - ax * side.dot(ax)).normalized()
    c, R, D = t.section(t.tree({bone}), a.lerp(b, k), side, front, n, .16)
    R = t.even(np.array([R]), 3)[0]
    t.cord([c + d * float(q + gap) for d, q in zip(D, R)], r, m, {bone: 1})


def gloves(t, m, gap=.0035):
    """Cloth over the hands. Returns the skin it hides."""
    hand = np.array([b.startswith(("hand.", "thumb", "index", "middle", "ring", "pinky")) for b in t.bone])
    gone = set(t.shell("glove", hand, gap, 1, m))
    for s in "LR":
        t.limb("gauntlet", f"forearm.{s}", .80, 1.07, .008 + gap, m, None, rows=5, flare=.002, bones={f"forearm.{s}": .6, f"hand.{s}": .4})
    return gone


def collar(t, m, h=.035, gap=.008, open_front=.0):
    n, nk, H = 22, t.at("neck"), t.H
    ax = (t.at("neck", 1) - nk).normalized()
    T = t.tree({"neck", "chest", "shoulder.L", "shoulder.R"})
    P = []
    for q, g in ((-.012, .012), (.004, .004), (h * .55, .003), (h, .007)):
        c, r, D = t.section(T, nk + ax * q * H, Vector((1, 0, 0)), Vector((0, -1, 0)), n, .11)
        r = np.minimum(t.even(np.array([r]), 5)[0], .060 * H)
        P.append([c + D[i] * float(r[i] + g + gap) for i in range(n)])
    t.add(t.grid("collar", P, m, thick=.004, full=True), {"chest": .6, "neck": .4})
    return P


def hood(t, m, eyes=True, gap=.006, low=-.03):
    """Tight hood or mask from the neck to the crown, with a window for the eyes. Returns hidden skin."""
    H, T = t.H, t.tree({"head", "neck"})
    keys = t.base.data.shape_keys
    a, b = keys.reference_key.data, keys.key_blocks["eyeBlinkLeft"].data
    ez = float(np.mean([a[i].co.z for i in range(len(a)) if (a[i].co - b[i].co).length > .002]))
    top = float(t.co[:, 2].max())
    z0 = t.at("neck", 1).z + low * H
    n, zs = 40, [z0 + (ez - .022 - z0) * j / 7 for j in range(8)] + [ez - .008, ez + .008, ez + .021] + [ez + .021 + (top - .004 - ez - .021) * math.sin(math.pi / 2 * j / 7) for j in range(1, 8)]
    head = t.at("head")
    C, R = [], []
    c0 = Vector((0, float(np.median(t.co[t.co[:, 2] > ez][:, 1])), 0))
    for z in zs:
        c, r, D = t.section(T, Vector((0, c0.y if z > head.z else (c0.y + t.at("neck", 1).y) / 2, z)), Vector((1, 0, 0)), Vector((0, -1, 0)), n, .20, fixed=True)
        C.append(c)
        R.append(r + gap)
    R = np.array(R)
    R = (R + np.roll(R[:, ::-1], 1, 1)) / 2
    for j, z in enumerate(zs):                                        # the crown is a clean dome
        q = (z - ez - .02) / (top + gap - ez - .02)
        if q > .35:
            k = next(i for i, y in enumerate(zs) if (y - ez - .02) / (top + gap - ez - .02) > .35) - 1
            R[j] = np.minimum(R[k], R[k] * math.sqrt(max(0, 1 - q ** 2.6)) + .004)
    for _ in range(2):
        R = np.maximum(R, R * .5 + (np.roll(R, 1, 1) + np.roll(R, -1, 1)) * .25)
    P = [[C[j] + D[i] * float(R[j, i]) for i in range(n)] for j in range(len(zs))]
    P.append([Vector((0, c0.y, top + gap)) + D[i] * .012 for i in range(n)])
    ob = t.grid(m, P, m, thick=.003, full=True)
    front = lambda v: abs(math.atan2(v.x, c0.y - v.y)) < math.radians(56)
    if eyes:
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        win = [f for f in bm.faces if front(f.calc_center_median()) and ez - .021 < f.calc_center_median().z < ez + .020]
        bmesh.ops.delete(bm, geom=win, context="FACES")
        bm.to_mesh(ob.data)
        bm.free()
    neck = t.at("neck", 1).z
    t.add(ob, lambda v: {"head": max(.001, min(1, (v.z - z0) / (neck + .02 * H - z0))), "neck": max(.001, 1 - (v.z - z0) / (neck + .02 * H - z0))})
    return {i for i, v in enumerate(t.co) if v[2] > z0 + .02 * H and not (eyes and ez - .045 < v[2] < ez + .042 and abs(math.atan2(v[0], c0.y - v[1])) < math.radians(72))
            and t.bone[i] in ("head", "neck")}


def at_ring(row, i, out=0.0, down=0.0):
    """Point and outward angle on a ring from torso() or skirt(): for pouches, buckles and badges."""
    p = row[i % len(row)]
    o = Vector((p.x, p.y, 0)).normalized()
    return Vector((p.x + o.x * out, p.y + o.y * out, p.z - down)), math.degrees(math.atan2(o.y, o.x)) + 90


def pouch(t, row, i, size, down, m, bones, flap=None):
    p, a = at_ring(row, i, size[1] * .42, down + size[2])
    t.add(kit.box("pouch", size, p, (0, 0, a), t.mat(m), min(size) * .22, 2), bones)
    if flap:
        p, a = at_ring(row, i, size[1] * .50, down + size[2] * .42)
        t.add(kit.box("flap", (size[0] * 1.04, size[1] * .98, size[2] * .45), p, (0, 0, a), t.mat(flap), min(size) * .16, 2), bones)


# ---------- outfits ----------

@outfit("soldier", cloth=("#59613f", "#39402b", "#7d7a56", "#23261c"), pants=("#59613f", "#39402b", "#7d7a56", "#23261c"), vest="#4c4d38", metal="#5a5c55", strap="#3a3b30",
        leather="#4b3a28", glove="#2c2d26", loose=.011, fit=.014)
def soldier(t, z):
    H, gone = z.H, gloves(t, "glove")
    P = t.torso("vest", z.waist + .012 * H, z.top(z.neck - .050 * H, z.neck - .030 * H), .022, "vest", None, flange=.004, bones=("spine", "chest"), hides=True)
    t.cord(P[0], .005, "vest", ["spine", "chest"])
    t.cord(P[-1], .005, "vest", ["chest"])
    n = len(P[0])
    chest = {"spine": .5, "chest": .5}
    for i in (n - 4, n - 1, 2, 5):                                    # magazines
        pouch(t, P[4], i, (.062, .030, .125), -.012, "vest", chest, "vest")
    pouch(t, P[6], 4, (.050, .026, .085), -.02, "strap", {"chest": 1})
    B = t.torso("belt", z.waist - .022 * H, lambda a: z.waist + .010 * H, .012, "vest", rows=3, n=30, flange=0, bones=("hips", "spine"))
    t.add(kit.box("buckle", (.055, .014, .040), (0, B[1][0].y - .006, z.waist - .028 * H), m=t.mat("metal"), bevel=.005, segs=2), {"hips": .5, "spine": .5})
    for i, s in ((7, .085), (11, .10), (19, .10), (23, .085)):
        pouch(t, B[1], i, (s, .045, s * 1.05), .004, "vest", {"hips": 1}, "vest")
    c = P[5][n // 2]
    t.add(kit.box("pack", (.27, .11, .34), (0, c.y + .045, c.z - .19), m=t.mat("vest"), bevel=.035, segs=3), {"chest": 1})
    t.add(kit.box("pocket", (.20, .05, .17), (0, c.y + .11, c.z - .16), m=t.mat("vest"), bevel=.02, segs=2), {"chest": 1})
    t.add(kit.limb("roll", [(-.16, c.y + .05, c.z + .175, .045), (.16, c.y + .05, c.z + .175, .045)], t.mat("strap"), 12, 3, cap=.15), {"chest": 1})
    collar(t, "cloth", .030)
    for s, sg in (("L", 1), ("R", -1)):
        t.foot(s, "leather", None, 1)
        t.limb("boot", f"shin.{s}", .50, .97, .011, "leather", None, rows=6, flare=.003)
        for k in (.60, .70, .80, .90):
            ring(t, f"shin.{s}", k, .002, .0028, "strap")
        kn = t.at(f"shin.{s}")
        t.dome("kneepad", kn + Vector((0, -.012 * H, 0)), Vector((0, -1, .05)), .042 * H, [(0, 62)], "strap", None, {f"thigh.{s}": .5, f"shin.{s}": .5}, n=14, squash=.8)
        ring(t, f"thigh.{s}", .90, .004, .006, "strap")
        ring(t, f"shin.{s}", .16, .004, .006, "strap")
        ring(t, f"forearm.{s}", .93, .003, .007, "cloth")
        a = t.at(f"thigh.{s}", .45)
        T = t.tree({f"thigh.{s}"})
        hit = T.ray_cast(a + Vector((sg * .25, 0, 0)), Vector((-sg, 0, 0)), .25)[0]
        t.add(kit.box("pocket", (.028, .13, .15), (hit.x + sg * .006, a.y, a.z - .075), m=t.mat("pants"), bevel=.009, segs=2), {f"thigh.{s}": 1})
    return gone


@outfit("villager", cloth="#a98f62", pants="#5b4a36", metal="#7d7566", linen="#cdbf9c", leather="#5f4128", vest="#6b4a30", hood="#5a5f3c", fit=.012)
def villager(t, z):
    H = z.H
    t.skirt("tunic", z.waist, z.knee + .13 * H, .007, .16, "cloth", None, folds=.016, live=True)
    t.cord(t.last[0][-1], .004, "linen", t.last[1])
    t.hide("breeches", lambda v: v.z > z.hip - .06 * H)
    P = t.torso("vest", z.waist - .03 * H, z.top(z.neck - .09 * H, z.neck - .025 * H), .010, "vest", None, flange=.012, bones=("hips", "spine", "chest"), hides=True)
    t.cord(P[-1], .0035, "leather", ["chest"])
    B = t.torso("belt", z.waist - .006 * H, lambda a: z.waist + .006 * H, .009, "leather", rows=3, n=30, flange=0, bones=("hips", "spine"))
    p, a = at_ring(B[1], 2, .010, .0)
    t.add(kit.limb("knot", [(*p, .010), (p.x + .01, p.y - .012, p.z - .05, .007), (p.x + .004, p.y - .016, p.z - .13, .006)], t.mat("leather"), 8, 6), {"hips": 1})
    pouch(t, B[1], 24, (.075, .04, .08), .0, "leather", {"hips": 1}, "leather")
    for s in "LR":
        t.foot(s, "leather", None, 1)
        t.limb("wrap", f"shin.{s}", .42, .97, .006, "linen", None, rows=7, flare=.002)
        for k in (.45, .57, .69, .81, .92):
            ring(t, f"shin.{s}", k, .003, .0035, "leather")
        t.limb("cuff", f"forearm.{s}", .22, .36, .008, "cloth", None, rows=3, flare=.004)
    t.cowl("hood")
    return ()


@outfit("maid", cloth="#d8cdb4", pants="#4a4038", metal="#7d7566", edge="#8b5a3c", leather="#5a3a26", vest="#7a3b34", skirt="#5d6b4a", apron="#e6decb", fit=.012)
def maid(t, z):
    """Village woman: long skirt, laced bodice, apron."""
    H = z.H
    P = t.skirt("skirt", z.waist, .06 * H, .008, .30, "skirt", None, rows=10, folds=.02, live=True)
    w = t.last[1]
    t.cord(P[-1], .004, "edge", w)
    t.hide("breeches", lambda v: v.z > z.hip - .31 * H)
    t.hide("shirt", lambda v: v.z < z.waist - .02 * H and abs(v.x) < .13 * H)
    n, k = len(P[0]), 7
    rows = [[P[j][i % n] + Vector((P[j][i % n].x, P[j][i % n].y, 0)).normalized() * .010 for i in range(-k, k + 1)] for j in range(0, 8)]
    t.add(t.grid("apron", rows, "apron", closed=False, thick=.003, full=True), w)
    t.cord(rows[-1], .003, "apron", w, closed=False)
    wide = [(r[0].z, max(abs(p.x) for p in r)) for r in rows]
    t.hide("skirt", lambda v: v.y < 0 and wide[-1][0] + .03 < v.z < wide[0][0] - .02 and abs(v.x) < min(wide, key=lambda q: abs(q[0] - v.z))[1] - .03)      # nothing to poke through the apron
    B = t.torso("bodice", z.waist - .012 * H, z.top(z.neck - .105 * H, z.neck - .055 * H), .010, "vest", None, flange=.006, bones=("spine", "chest"), hides=True)
    t.cord(B[-1], .0035, "edge", ["chest"])
    mid = [r[0] for r in B]
    for q in range(1, 7):
        j = q * (len(mid) - 1) / 7
        p = mid[int(j)].lerp(mid[min(int(j) + 1, len(mid) - 1)], j % 1)
        for sg in (-1, 1):
            t.add(kit.tube("lace", [p + Vector((-.020 * sg, -.004, -.012)), p + Vector((0, -.009, 0)), p + Vector((.020 * sg, -.004, .012))], .002, t.mat("cloth"), 5), ["spine", "chest"])
    S = t.torso("sash", z.waist - .010 * H, lambda a: z.waist + .008 * H, .012, "apron", rows=3, n=30, flange=0, bones=("hips", "spine"))
    p, a = at_ring(S[1], 15, .012)
    for sg in (-1, 1):
        t.add(kit.limb("bow", [(p.x, p.y, p.z, .008), (p.x + sg * .05, p.y + .015, p.z + .02, .018), (p.x + sg * .075, p.y + .01, p.z - .01, .008), (p.x, p.y + .004, p.z, .006)], t.mat("apron"), 8, 10, flat=.4), {"hips": .5, "spine": .5})
        t.add(kit.limb("tail", [(p.x, p.y, p.z, .006), (p.x + sg * .03, p.y + .03, p.z - .10, .013), (p.x + sg * .045, p.y + .05, p.z - .22, .012)], t.mat("apron"), 8, 7, flat=.3), {"hips": 1})
    for s in "LR":
        t.foot(s, "leather", None, 1)
        t.limb("cuff", f"forearm.{s}", .25, .40, .010, "cloth", None, rows=3, flare=.006)
    return ()


@outfit("king", cloth="#5a1f4a", pants="#2c2430", metal="#c9a24a", trim="#d0a544", leather="#4a2e1c", cape="#8e1b22", fur="#efeae0", fit=.012)
def king(t, z):
    H = z.H
    t.skirt("robe", z.waist, z.knee - .10 * H, .008, .22, "cloth", "trim", rows=10, folds=.018, live=True)
    w = t.last[1]
    front = [r[0] + Vector((0, -.006, 0)) for r in t.last[0]]
    t.hide("breeches", lambda v: v.z > z.hip - .27 * H)
    t.hide("shirt", lambda v: v.z < z.waist - .02 * H and abs(v.x) < .13 * H)
    P = t.torso("doublet", z.waist - .01 * H, z.top(z.neck - .03 * H, z.neck - .012 * H), .010, "cloth", None, bones=("spine", "chest"), hides=True)
    for r, b in ((front, w), ([q[0] + Vector((0, -.004, 0)) for q in P], ["spine", "chest"])):
        t.cord(r, .006, "trim", b, closed=False)
    B = t.torso("belt", z.waist - .016 * H, lambda a: z.waist + .012 * H, .014, "leather", rows=3, n=30, flange=0, bones=("hips", "spine"))
    for r in (B[0], B[-1]):
        t.cord(r, .0045, "trim", ["hips", "spine"])
    for i in range(0, 30, 3):
        p, a = at_ring(B[1], i, .003, .018)
        t.add(kit.box("plate", (.030, .010, .034) if i else (.062, .016, .058), p - Vector((0, 0, 0 if i else .012)), (0, 0, a), t.mat("trim"), .004, 2), {"hips": .5, "spine": .5})
    C = t.cape(z.neck - .035 * H, "cape", None)
    edge = [r[0] for r in C] + C[-1][1:-1] + [r[-1] for r in C[::-1]]
    t.cord(edge, .017, "fur", t.last[1], closed=False)
    t.cowl("fur")
    nk = t.at("neck")
    T = t.tree({"chest", "spine", "neck", "shoulder.L", "shoulder.R"})
    chain = []
    for i in range(-8, 9):                                            # chain of office
        a = i / 8
        q = Vector((.115 * H * math.sin(a * 1.45), 0, nk.z - .150 * H + .125 * H * abs(a) ** 1.7))
        hit = T.ray_cast(Vector((q.x, -.5, q.z)), Vector((0, 1, 0)), .6)[0]
        chain.append(Vector((q.x, (hit.y if hit else -.1) - .008, q.z)))
    t.cord(chain, .0032, "trim", ["chest"], closed=False)
    for p, q in zip(chain, chain[1:]):
        t.add(kit.ball("link", (.017, .010, .017), (p + q) / 2, m=t.mat("trim"), sides=8), {"chest": 1})
    m = chain[8]
    t.add(kit.lathe("medal", [(0, 0), (.030, .001), (.032, .006), (.022, .010), (0, .011)], m + Vector((0, .002, -.035)), (90, 0, 0), t.mat("trim"), 16, smooth=40), {"chest": 1})
    t.add(kit.ball("gem", (.024, .014, .024), m + Vector((0, -.010, -.035)), m=t.mat("cape"), sides=10), {"chest": 1})
    for s in "LR":
        t.foot(s, "leather", "trim", 1)
        t.limb("boot", f"shin.{s}", .25, .97, .010, "leather", "trim", rows=7, flare=.008)
        t.limb("cuff", f"forearm.{s}", .62, .97, .012, "trim", None, rows=4, flare=.008)
    return ()


@outfit("ninja", cloth="#20222a", pants="#1c1e25", metal="#6d727b", red="#7a1f24", leather="#17181d", wrap="#34363f", fit=.009)
def ninja(t, z):
    H = z.H
    gone = gloves(t, "leather", .003) | hood(t, "cloth")
    t.skirt("jacket", z.waist, z.hip - .10 * H, .008, .12, "cloth", None, rows=6, folds=.008)
    P = t.torso("wrap", z.waist - .01 * H, z.top(z.neck - .055 * H, z.neck - .02 * H), .009, "cloth", None, bones=("spine", "chest"), hides=True)
    T = t.tree({"chest", "spine", "neck", "shoulder.L", "shoulder.R"})
    for sg in (1, -1):                                                # crossed jacket edges
        line = []
        for j in range(12):
            a = j / 11
            q = Vector((sg * (.055 * H - .105 * H * a), 0, z.neck - .012 * H - (z.neck - z.waist - .02 * H) * a))
            hit = T.ray_cast(Vector((q.x, -.5, q.z)), Vector((0, 1, 0)), .6)[0]
            line.append(Vector((q.x, (hit.y if hit else -.1) - (.002 if sg > 0 else .005), q.z)))
        t.cord(line, .007, "wrap", ["spine", "chest"], closed=False)
    S = t.torso("sash", z.waist - .030 * H, lambda a: z.waist + .014 * H, .012, "red", rows=4, n=30, flange=0, bones=("hips", "spine"))
    for i in (0, 1, 2):
        t.cord([p + Vector((p.x, p.y, 0)).normalized() * .002 for p in S[i + 0]], .004, "red", ["hips", "spine"])
    p, a = at_ring(S[2], 9, .012)
    t.add(kit.ball("knot", (.04, .04, .045), p, m=t.mat("red"), sides=10), {"hips": 1})
    for d in (-.02, .025):
        t.add(kit.limb("end", [(p.x, p.y, p.z, .007), (p.x + .02, p.y + d, p.z - .10, .017), (p.x + .03, p.y + d * 2, p.z - .24, .018)], t.mat("red"), 8, 7, flat=.25), {"hips": .6, "thigh.L": .4})
    for s in "LR":
        t.foot(s, "wrap", None, 1)
        t.limb("legwrap", f"shin.{s}", .18, .97, .006, "wrap", None, rows=9, flare=.001)
        t.limb("armwrap", f"forearm.{s}", .22, .97, .006, "wrap", None, rows=7, flare=.001)
        for i in range(7):
            ring(t, f"shin.{s}", .22 + .115 * i, .001, .0032, "wrap")
        for i in range(5):
            ring(t, f"forearm.{s}", .30 + .15 * i, .001, .0032, "wrap")
        t.limb("guard", f"forearm.{s}", .40, .82, .006, "metal", None, rows=4, flare=.0)
    t.cowl("cloth")
    return gone


@outfit("astronaut", cloth="#e4e5e3", pants="#e4e5e3", metal="#8f959c", trim="#c8501f", leather="#c9ccca", grey="#5b6066", dark="#25282d", loose=.024, fit=.026, puff=(.007, .052))
def astronaut(t, z):
    H = z.H
    gone = gloves(t, "leather", .009)
    P = t.torso("shell", z.waist + .02 * H, z.top(z.neck - .02 * H, z.neck - .01 * H), .022, "cloth", None, flange=.002, bones=("spine", "chest"), hides=True)
    t.cord(P[0], .009, "grey", ["spine", "chest"])
    B = t.torso("belt", z.waist - .030 * H, lambda a: z.waist - .004 * H, .014, "grey", rows=3, n=30, flange=0, bones=("hips", "spine"))
    nk = t.at("neck")
    c = Vector((0, nk.y + .004 * H, nk.z + .004 * H))
    for r, h, q, m in ((.088, 0, .014, "metal"), (.084, .014, .010, "grey"), (.081, .024, .008, "metal")):
        t.cord([c + Vector((r * H * math.sin(a), -r * H * math.cos(a), h * H)) for a in (2 * math.pi * i / 28 for i in range(28))], q, m, {"chest": 1})
    yoke = []
    for q, h in ((.128, -.052), (.112, -.022), (.092, .0)):
        yoke.append([c + Vector((q * H * math.sin(a), -q * H * .86 * math.cos(a), h * H)) for a in (2 * math.pi * i / 28 for i in range(28))])
    t.add(t.grid("yoke", yoke, "cloth", thick=.006, full=True), {"chest": 1})
    y = min(p.y for p in P[4])
    t.add(kit.box("panel", (.20, .055, .13), (0, y - .012, P[4][0].z - .06), m=t.mat("leather"), bevel=.014, segs=3), {"chest": .7, "spine": .3})
    for i, m in enumerate(("trim", "metal", "dark")):
        t.add(kit.cyl("knob", .014, .016, (-.06 + .06 * i, y - .038, P[4][0].z + .035), (90, 0, 0), t.mat(m), 12, bevel=.003), {"chest": .7, "spine": .3})
    t.add(kit.box("screen", (.11, .010, .035), (0, y - .040, P[4][0].z - .035), m=t.mat("dark"), bevel=.003, segs=2), {"chest": .7, "spine": .3})
    b = max(p.y for p in P[5])
    t.add(kit.box("pack", (.36, .17, .50), (0, b + .075, z.waist + .02 * H), m=t.mat("leather"), bevel=.045, segs=3, taper=.94), {"chest": 1})
    t.add(kit.box("tank", (.22, .06, .30), (0, b + .165, z.waist + .06 * H), m=t.mat("cloth"), bevel=.022, segs=3), {"chest": 1})
    for sg, m in ((1, "trim"), (-1, "grey")):
        t.add(kit.tube("hose", [(sg * .17, b + .02, z.waist + .12 * H), (sg * .215, b - .10, z.waist + .10 * H), (sg * .17, y + .02, z.waist + .085 * H), (sg * .09, y - .012, P[4][0].z)], .011, t.mat(m), 8), {"chest": .8, "spine": .2})
    for s, sg in (("L", 1), ("R", -1)):
        t.foot(s, "leather", None, 1)
        t.limb("boot", f"shin.{s}", .58, .98, .020, "leather", None, rows=5, flare=.004)
        ring(t, f"shin.{s}", .57, .004, .010, "grey")
        ring(t, f"forearm.{s}", .90, .003, .011, "metal")
        ring(t, f"upper_arm.{s}", .30, .000, .009, "trim")
        ring(t, f"thigh.{s}", .42, .000, .010, "trim")
        ring(t, f"forearm.{s}", .10, .000, .006, "grey")
    return gone
