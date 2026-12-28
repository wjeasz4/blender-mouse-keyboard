"""Stylized human characters with faces, hair, hands and clothes, rigged and softly skinned.

    import character as c, rig as g
    arm, body = c.make("Ranger", height=1.7, head=.2, hair=("ponytail", "#8a4b2a"), outfit="tunic", ...)

Everything is parametric; add your own parts with extra=[(object, bone or [bones]), ...].
Use g.at(arm, bone) positions, or build them after calling c.skeleton().
"""
import math

import bpy
from mathutils import Vector

import kit as k
import rig as g

BUILD = {"slim": (.88, .9), "normal": (1, 1), "strong": (1.22, 1.15), "stout": (1.15, 1.45)}  # width, depth


def skeleton(name="Hero", height=1.7, head=.2, leg=None, build="normal"):
    """leg defaults to a length that suits the head size. head: .14 realistic, .2 stylized, .32 chibi."""
    w = BUILD[build][0]
    leg = leg or max(.3, .53 - head * .45)
    return g.humanoid(name, height, leg=leg, head=head, hip_width=height * .105 * (1 + (head - .14) * .8),
                      shoulder_width=height * (.2 + .1 * (w - .9)) * (1 + (head - .14) * .6))


def _head(P, z0, h, skin, eyes, brow, face, ear=True):
    """Head from chin height z0 with height h. Returns the surface depth function of the face."""
    m = k.mat("skin", skin, .75)
    prof = [(0, .15, .15, -.17), (.05, .25, .25, -.12), (.16, .335, .34, -.06), (.32, .39, .41, -.02), (.5, .42, .445, 0),
            (.68, .42, .44, .015), (.83, .36, .385, .02), (.94, .22, .25, .02), (1, .09, .1, .02)]
    P.append((k.loft("head", [(0, h * y, z0 + h * z, h * a, h * b) for z, a, b, y in prof], m, 16, 2.25, smooth=80), "head"))

    def surf(x, z):
        i = max(1, next((i for i, q in enumerate(prof) if q[0] >= z), len(prof) - 1))
        a, b = prof[i - 1], prof[i]
        t = (z - a[0]) / (b[0] - a[0])
        rx, ry, yo = (a[j] + (b[j] - a[j]) * t for j in (1, 2, 3))
        return yo - ry * max(0, 1 - (abs(x) / rx) ** 2.25) ** (1 / 2.25)

    white, dark, shine = k.mat("eye_white", "#f4f1ea", .3), k.mat("pupil", "#17151c", .2), k.mat("shine", "#ffffff", .2)
    iris, line = k.mat("iris", eyes, .3), k.mat("brow", brow)
    ez, ex, es = .47, .175, face.get("eye_size", 1.0)
    for sx in (-1, 1):
        x = ex * sx
        y = surf(x, ez)
        tilt = (0, 0, 20 * sx)

        def eye(n, size, dx, dy, dz, mt, sd=10):
            P.append((k.ball(n, [q * h * es for q in size], ((x + dx * sx * es) * h, (y + dy) * h, z0 + (ez + dz * es) * h), tilt, mt, sd), "head"))
        eye("eye", (.165, .06, .2), 0, .008, 0, white)
        eye("iris", (.105, .05, .15), -.012, -.01, -.005, iris)
        eye("pupil", (.055, .04, .09), -.012, -.022, -.005, dark, 8)
        eye("shine", (.03, .03, .035), .012 * sx - .02, -.034, .035, shine, 6)
        # Upper lash line gives the eye its expression.
        lid = [((x + dx * es) * h, (surf(x + dx * es, ez + dz * es) - .022) * h, z0 + (ez + dz * es) * h, r * h)
               for dx, dz, r in ((-.085, .055, .006), (-.045, .098, .013), (.02, .106, .013), (.085, .06, .006))]
        P.append((k.limb("lid", lid, dark, 5, 6, cap=.3), "head"))
        ang, by = face.get("brow_angle", 0) * sx, ez + .165 * es
        br = [((x + dx) * h, (surf(x + dx, by) - .016) * h, z0 + (by + dz - dx * math.tan(math.radians(ang)) * -1) * h, r * h)
              for dx, dz, r in ((-.085, -.012, .012), (0, .014, .02), (.085, -.008, .012))]
        P.append((k.limb("brow", br, line, 6, 5, flat=.6), "head"))
        if ear:
            P.append((k.ball("ear", (.07 * h, .13 * h, .19 * h), (.415 * h * sx, .02 * h, z0 + .43 * h), (0, 8 * sx, -18 * sx), m, 8), "head"))
    ns = face.get("nose", 1.0)
    P.append((k.limb("nose", [(0, (surf(0, .4) + .02) * h, z0 + .42 * h, .02 * h), (0, (surf(0, .33) - .025 * ns) * h, z0 + .335 * h, .036 * h * ns),
                              (0, (surf(0, .3) + .015) * h, z0 + .305 * h, .024 * h * ns)], m, 8, 4), "head"))
    sm, mw = face.get("smile", .02), face.get("mouth", .1)
    P.append((k.limb("mouth", [(x * h, (surf(x, .19) - .004) * h, z0 + (.19 + sm * (abs(x) / mw) ** 1.6) * h, r * h)
                               for x, r in ((-mw, .006), (-mw * .5, .011), (0, .012), (mw * .5, .011), (mw, .006))],
                     k.mat("mouth", face.get("mouth_color", "#8c4238")), 6, 8), "head"))
    if face.get("beard"):
        b = k.mat("beard", face["beard"])
        rows = [(-.09, .1, .12, -.2), (-.02, .24, .25, -.14), (.08, .335, .33, -.085), (.17, .385, .385, -.045), (.24, .405, .4, -.02)]
        P.append((k.loft("beard", [(0, y * h, z0 + z * h, a * h, d * h) for z, a, d, y in rows], b, 14, 2.3), "head"))
        for sx in (-1, 1):
            P.append((k.limb("moustache", [(0, (surf(0, .255) - .02) * h, z0 + .262 * h, .03 * h), (.08 * sx * h, (surf(.08, .24) - .02) * h, z0 + .245 * h, .03 * h),
                                           (.17 * sx * h, (surf(.17, .19) - .005) * h, z0 + .195 * h, .01 * h)], b, 6, 5), "head"))
    return surf


def _hair(P, z0, h, style, color, surf, hat=False):
    m = k.mat("hair", color, .7)
    if style in (None, "bald"):
        return

    def lock(pts, r0, r1, flat=.55, bone="head"):
        n = len(pts)
        P.append((k.limb("lock", [(x * h, y * h, z0 + z * h, h * (r0 * math.sin(math.pi * (i + .75) / (n + .5)) + r1)) for i, (x, y, z) in enumerate(pts)],
                         m, 7, n + 2, flat=flat, cap=.4), bone))
    # Cap: covers the skull behind the hairline.
    back = {"short": .3, "spiky": .32, "ponytail": .3, "bun": .3, "bob": .1, "long": .1}[style]
    cap = [(back, .37, .3, .13), (back + .14, .425, .33, .13), (.6, .455, .36, .115), (.74, .46, .42, .06), (.86, .4, .415, .03), (.97, .27, .3, .025), (1.045, .09, .11, .02)]
    P.append((k.loft("hair", [(0, y * h, z0 + z * h, a * h, d * h) for z, a, d, y in cap], m, 16, 2.3), "head"))
    if hat:     # nothing may poke through a hat: keep only short side locks
        for sx in (-1, 1):
            lock([(.4 * sx, -.1, .72), (.42 * sx, -.17, .55), (.4 * sx, -.18, .36)], .06, .012, .5)
    elif style == "spiky":
        for i, (x, ln, dz) in enumerate(((-.3, .2, .12), (-.17, .27, .2), (0, .28, .24), (.16, .27, .19), (.3, .2, .11))):
            lock([(x * .8, -.2, .84), (x, -.38, .9 + dz * .35), (x * 1.2, -.47, .88 + dz)], .1, .012, .7)
        for i in range(9):
            a = 2 * math.pi * i / 9
            lock([(.22 * math.cos(a), .06 + .2 * math.sin(a), .92), (.34 * math.cos(a), .08 + .33 * math.sin(a), 1.05), (.44 * math.cos(a), .1 + .45 * math.sin(a), 1.17)], .11, .01, .8)
    else:
        for x0, x1, x2, z2 in ((.12, -.06, -.17, .665), (.12, -.17, -.33, .6), (.12, -.27, -.415, .46), (.14, .2, .27, .68), (.14, .3, .4, .5)):
            y2 = surf(min(abs(x2), .38), max(z2, .45)) - .02
            lock([(x0, -.3, .95), ((x0 + x1) / 2, -.41, .89), (x1, -.45 + abs(x1) * .22, .8), (x2, y2 + (.05 if abs(x2) > .38 else 0), z2)], .085, .012, .5)
    if style == "short":
        for i in range(5):
            x = -.26 + .13 * i
            lock([(x, .42, .6), (x * 1.02, .45, .42), (x * .95, .4, .24)], .07, .015, .5)
    if style == "ponytail":
        P.append((k.ball("tie", (.13 * h, .1 * h, .13 * h), (0, .47 * h, z0 + .74 * h), (25, 0, 0), k.mat("tie", "#c9433f"), 8), "head"))
        lock([(0, .47, .74), (0, .66, .74), (0, .74, .5), (.02, .7, .2), (0, .74, -.06)], .13, .02, .8)
    if style == "bun":
        P.append((k.ball("bun", (.34 * h, .3 * h, .32 * h), (0, .4 * h, z0 + .95 * h), (0, 0, 0), m, 10), "head"))
    if style in ("bob", "long"):
        end = .02 if style == "bob" else -.55
        for i in range(9):
            a = math.radians(-12 + 204 * i / 8)
            x, y = .41 * math.cos(a), .06 + .4 * math.sin(a)
            lock([(x * .9, y * .95, .74), (x * 1.1, y * 1.08, .45), (x * 1.12, y * 1.1, (.45 + end) / 2), (x * 1.0, y * 1.12, end + .05 * (i % 2))], .1, .02, .5)


def _sheet(name, nu, nv, fn, thick, m):
    """Cloth panel: fn(u in -1..1, v in 0..1) -> (x, y, z)."""
    import bmesh
    bm = bmesh.new()
    G = [[bm.verts.new(fn(2 * i / nu - 1, j / nv)) for i in range(nu + 1)] for j in range(nv + 1)]
    for a, b in zip(G, G[1:]):
        for i in range(nu):
            bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    me.materials.append(m)
    o.modifiers.new("s", "SOLIDIFY").thickness = thick
    return k.shade(k.apply_modifiers(o), 60)


def _hand(P, arm, s, x, skin, scale, fist=False):
    w, tip = g.at(arm, "hand." + s), g.at(arm, "hand." + s, 1)
    m, d = k.mat("skin", skin, .75), (tip - w).normalized()
    L, fw = (tip - w).length * scale, Vector((0, -1, 0))
    out = d.cross(fw) * x           # away from the palm
    b = "hand." + s

    def seg(pts, flat=1.0, sides=6):
        P.append((k.limb("hand", [(*(w + d * L * a + fw * L * f + out * L * o), L * r) for a, f, o, r in pts], m, sides, len(pts) + 1, flat=flat, cap=.6), b))
    if fist:                        # closed around a grip that lies across the palm
        seg([(-.05, 0, 0, .16), (.2, 0, 0, .23), (.45, 0, 0, .26), (.66, 0, -.02, .22)], .6, 8)
        for f in (-.19, -.065, .065, .19):
            seg([(.62, f, -.02, .072), (.82, f, -.10, .074), (.90, f, -.27, .07), (.78, f, -.43, .066), (.58, f, -.45, .058)])
        seg([(.12, .16, -.05, .078), (.30, .29, -.16, .08), (.50, .30, -.36, .072), (.62, .20, -.50, .06)])
        return
    seg([(-.05, 0, 0, .16), (.2, 0, 0, .24), (.45, 0, 0, .27), (.6, 0, -.01, .23)], .62, 8)
    for f in (-.18, -.06, .065, .185):  # four relaxed fingers
        ln = 1 - abs(f - .03) * .6
        seg([(.5, f, 0, .068), (.5 + .27 * ln, f * 1.04, -.02, .064), (.5 + .5 * ln, f * 1.02, -.11, .05)])
    seg([(.12, .16, -.03, .075), (.33, .31, -.07, .075), (.55, .33, -.12, .055)])


def make(name="Hero", height=1.7, head=.2, leg=None, build="normal", skin="#e3a985", eyes="#4a7fa5", hair=("short", "#4a2d1c"),
         outfit="tunic", colors=None, face=None, hands=1.3, hat=False, extra=None, arm=None, grip=""):
    """Build a complete character. Returns (armature, body mesh).

    hair    = (style, color); styles: short, spiky, ponytail, bun, bob, long, bald
    outfit  = "shirt", "tunic", "robe" or "armor"
    colors  = dict overriding: top, top2, pants, boots, belt, metal, cape (cape is only made if given)
    face    = dict: eye_size, brow_angle (+ stern, - gentle), nose, smile, mouth, beard="#color", brow="#color"
    grip    = "R", "L" or "RL": hands closed around a weapon (see gear.py)
    hat     = True keeps the hair flat, so a hat or helmet from extra fits
    extra   = function(arm, P) that appends (object, bone or [bones]) to P: hats, weapons, bags
    """
    arm = arm or skeleton(name, height, head, leg, build)
    arm["hands"] = hands
    H, W, D = height, *BUILD[build]
    face = dict(face or {})
    c = dict(top="#3f7f6a", top2="#2f6151", pants="#5b4a3c", boots="#4a3324", belt="#33241a", metal="#aab2bd", gold="#d9a441")
    c.update(colors or {})
    top, top2, pant, boot, belt = (k.mat(n, c[n]) for n in ("top", "top2", "pants", "boots", "belt"))
    metal, gold, sk = k.mat("metal", c["metal"], .35, .7), k.mat("gold", c["gold"], .35, .6), k.mat("skin", skin, .75)
    P = []
    at = lambda b, t=0.0: g.at(arm, b, t)
    hip, chest, neck, chin = at("hips").z, at("chest").z, at("neck").z, at("head").z
    sh, hx = at("upper_arm.L"), at("thigh.L").x
    sx = sh.x
    T = neck - hip
    h = H - chin
    _hair(P, chin, h, hair[0], hair[1], _head(P, chin, h, skin, eyes, face.get("brow", hair[1]), face, hair[0] not in ("bob", "long")), hat)
    P.append((k.limb("neck", [(0, .01 * H, neck - .03 * H, .036 * H * W), (0, .0, neck + .01 * H, .03 * H * W), (0, -.004 * H, chin + h * .12, .031 * H * W)], sk, 10, 3), ["chest", "neck", "head"]))

    # torso: hips, waist, chest, shoulders, neck base
    wa, tr = sx * .98, ["hips", "spine", "chest"]
    dep = H * .068 * D
    belly = 1.25 if build == "stout" else 1
    P.append((k.loft("torso", [(0, 0, hip - .01 * H, wa * .86, dep * .98), (0, -.002 * H, hip + T * .2, wa * .8 * belly, dep * .94 * belly), (0, -.004 * H, hip + T * .42, wa * .86 * (belly * .5 + .5), dep * 1.02 * belly),
                               (0, -.006 * H, hip + T * .66, wa * 1.0, dep * 1.14), (0, 0, hip + T * .86, wa * .95, dep * 1.0), (0, .003 * H, hip + T * .97, wa * .62, dep * .76), (0, .003 * H, neck + .012 * H, H * .038 * W, H * .038 * W)],
                     top, 16, 2.5), tr))
    P.append((k.loft("pelvis", [(0, 0, hip - .075 * H, hx * 1.1, dep * .8), (0, 0, hip - .045 * H, hx + H * .042 * W, dep * .92), (0, 0, hip - .004 * H, wa * .82, dep * .9)], pant if outfit != "robe" else top, 16, 2.5), ["hips"]))
    P.append((k.loft("collar", [(0, .002 * H, neck - .012 * H, H * .064 * W, H * .062 * W), (0, .002 * H, neck + .022 * H, H * .052 * W, H * .052 * W)], top2, 16, 2.1, hollow=.016 * H), ["chest"]))
    bz = hip + T * .08
    P.append((k.loft("belt", [(0, 0, bz - .017 * H, wa * .955 * (belly * .4 + .6), dep * 1.13 * belly), (0, 0, bz + .017 * H, wa * .935 * (belly * .5 + .5), dep * 1.11 * belly)], belt, 16, 2.5, hollow=.03 * H), ["hips", "spine"]))
    P.append((k.box("buckle", (.034 * H, .012 * H, .037 * H), (0, -dep * 1.12 * belly, bz - .0185 * H), m=gold, bevel=.004 * H), ["hips"]))

    if outfit in ("tunic", "robe", "armor"):
        low = {"tunic": .115, "armor": .12, "robe": hip / H - .035}[outfit]
        fl = {"tunic": 1.22, "armor": 1.25, "robe": 1.65}[outfit]
        n = 3 if outfit != "robe" else 6
        rows = [(0, 0, bz - low * H * i / n, wa * (.885 + (fl - .885) * i / n), dep * (1.03 + (fl * 1.12 - 1.03) * i / n)) for i in range(n, -1, -1)]
        legs = ["hips", "thigh.L", "thigh.R"]
        if outfit == "robe":                                          # long enough to be real cloth: rig.drape()
            import wardrobe
            ring = [2 * math.pi * i / 16 for i in range(16)]
            e = lambda x: math.copysign(abs(x) ** .8, x)
            legs = wardrobe.cloth(arm, [[Vector((q[3] * e(math.sin(a)), q[4] * -e(math.cos(a)), q[2])) for a in ring] for q in rows[::-1]], 0, (2, 2), "skirt")
        P.append((k.loft("skirt", rows, top if outfit != "armor" else top2, 16, 2.5, hollow=.01 * H), legs))
        r0 = rows[0]
        P.append((k.loft("hem", [(0, 0, r0[2] - .004 * H, r0[3] * 1.015, r0[4] * 1.015), (0, 0, r0[2] + .018 * H, r0[3] * .995, r0[4] * .995)], top2 if outfit != "armor" else metal, 16, 2.5, hollow=.014 * H), legs))
    if outfit == "armor":
        P.append((k.loft("plate", [(0, -.004 * H, hip + T * .3, wa * .9 * (belly * .5 + .5), dep * 1.1 * belly), (0, -.01 * H, hip + T * .62, wa * 1.08, dep * 1.32), (0, -.004 * H, hip + T * .86, wa * 1.0, dep * 1.13), (0, 0, hip + T * .96, wa * .66, dep * .86)], metal, 16, 2.5), ["chest", "spine"]))
        P.append((k.limb("trim", [(-wa * .5, -dep * 1.12, hip + T * .84, .008 * H), (0, -dep * 1.36, hip + T * .66, .008 * H), (wa * .5, -dep * 1.12, hip + T * .84, .008 * H)], gold, 6, 8), ["chest"]))
    else:
        P.append((k.limb("trim", [(0, -dep * .93, hip + T * .93, .006 * H), (0, -dep * 1.15, hip + T * .72, .006 * H), (0, -dep * 1.09, hip + T * .5, .006 * H)], top2, 5, 6), ["chest", "spine"]))

    for s, x in g.SIDES:
        a, e, w = at("upper_arm." + s), at("forearm." + s), at("hand." + s)
        ar, both = H * .031 * (W * .6 + .4), ["upper_arm." + s, "forearm." + s]
        inn = a + Vector((-x * .022 * H, 0, .004 * H))
        P.append((k.limb("sleeve", [(*inn, ar * 1.3), (*a.lerp(e, .3), ar * 1.2), (*a.lerp(e, .7), ar * 1.03), (*e, ar * .97), (*e.lerp(w, .35), ar * 1.02), (*e.lerp(w, .8), ar * (1.35 if outfit == "robe" else .82)), (*e.lerp(w, .95), ar * (1.6 if outfit == "robe" else .74))], top, 10, 12), both))
        cuffm = metal if outfit == "armor" else top2 if outfit in ("robe", "shirt") else boot
        big = 1.72 if outfit == "robe" else 1.0
        P.append((k.limb("cuff", [(*e.lerp(w, .48 if outfit != "shirt" else .84), ar * (1.12 if outfit != "robe" else 1.3)), (*e.lerp(w, .98), ar * .88 * big)], cuffm, 10, 2, cap=.15), "forearm." + s))
        _hand(P, arm, s, x, skin, hands, s in grip)
        if outfit == "armor":
            P.append((k.ball("pauldron", (.105 * H * W, .115 * H, .085 * H), (a.x + x * .008 * H, a.y, a.z + .006 * H), (0, 24 * x, 0), metal, 12), "upper_arm." + s))
            P.append((k.ball("elbow", (.07 * H, .06 * H, .075 * H), (e.x, e.y + .02 * H, e.z), m=metal, sides=8), "forearm." + s))
        t, kn, an = at("thigh." + s), at("shin." + s), at("foot." + s)
        lr = H * .042 * (W * .6 + .4)
        P.append((k.limb("leg", [(t.x, t.y, t.z + .012 * H, lr * 1.12), (*t.lerp(kn, .35), lr * 1.08), (*t.lerp(kn, .8), lr * .86), (*kn, lr * .82), (*kn.lerp(an, .35), lr * .84), (*kn.lerp(an, .9), lr * .62)], pant, 10, 12), ["thigh." + s, "shin." + s]))
        P.append((k.limb("boot", [(*kn.lerp(an, .38), lr * 1.0), (*kn.lerp(an, .6), lr * .95), (*kn.lerp(an, .92), lr * .78), (an.x, an.y, an.z - .012 * H, lr * .82)], boot, 10, 6, cap=.2), "shin." + s))
        P.append((k.loft("bootcuff", [(*kn.lerp(an, .47), lr * 1.13, lr * 1.13), (*kn.lerp(an, .34), lr * 1.2, lr * 1.2)], top2 if outfit != "armor" else metal, 10, 2, hollow=.2 * lr), "shin." + s))
        fw, fl = .036 * H * (W * .5 + .5), .078 * H
        fy = an.y - .03 * H
        P.append((k.loft("sole", [(an.x, fy, 0, fw * 1.06, fl * 1.03), (an.x, fy, .012 * H, fw * 1.06, fl * 1.03)], belt, 12, 2.6), "foot." + s))
        P.append((k.loft("foot", [(an.x, fy, .008 * H, fw, fl * .98), (an.x, fy, .026 * H, fw, fl * .95), (an.x, fy + .012 * H, .043 * H, fw * .92, fl * .74), (an.x, an.y - .004 * H, .064 * H, lr * .8, lr * .92)], boot, 12, 2.4), "foot." + s))
        if outfit == "armor":
            P.append((k.ball("knee", (.07 * H, .06 * H, .075 * H), (kn.x, kn.y - .022 * H, kn.z), m=metal, sides=8), "shin." + s))
    if c.get("cape"):
        cw, cd = (wa * 1.06, dep * 1.3) if outfit == "armor" else (wa, dep)
        hang = lambda u, q: (
            cw * (.86 + .62 * q) * math.sin(u * 1.15) / math.sin(1.15) if q else cw * .86 * u,
            cd * (1.12 + .8 * q ** 1.3) + .014 * H - abs(u) ** 2.2 * cd * (1.15 - .25 * q) + .016 * H * q * math.cos(u * 11),
            neck - .004 * H - abs(u) ** 2 * .02 * H - (neck - hip * .3) * q)
        o = _sheet("cape", 12, 9, hang, .008 * H, k.mat("cape", c["cape"]))
        import wardrobe
        P.append((o, wardrobe.cloth(arm, [[Vector(hang(i / 6 - 1, j / 9)) for i in range(13)] for j in range(10)], 1, (2, 2))))   # real cloth: rig.drape()
        for x in (-1, 1):
            P.append((k.ball("clasp", (.035 * H,) * 3, (x * wa * .74, -dep * .72, neck - .04 * H), m=gold, sides=8), "chest"))
    if extra:
        extra(arm, P)
    return arm, g.bind_soft(arm, P, name + "Body")
