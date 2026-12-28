"""An animal: parts are melted into one organic surface, then rigged and animated on four legs."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import kit as k, rig as g
k.reset()
a = g.quadruped("Fox", height=.40, length=.46, width=.13, neck=.17, head=.2, tail=.48, foot=.055)
fur, cream, dark = k.mat("fur", "#d9692b"), k.mat("cream", "#f3e4cd"), k.mat("socks", "#3a2620")
black, shine, inner = k.mat("nose", "#1b1718", .3), k.mat("shine", "#ffffff", .2), k.mat("inner", "#6b3a2c")
p = lambda b, t=0.0: g.at(a, b, t)
sh, hp, hd, tip = p("chest", 1), p("hips"), p("head"), p("head", 1)
body = [k.limb("trunk", [(0, hp.y + .035, .385, .062), (0, hp.y - .05, .375, .083), (0, 0, .36, .076), (0, sh.y + .06, .355, .094), (0, sh.y - .025, .385, .07)], fur, 14, 12),
        k.limb("belly", [(0, hp.y - .06, .335, .05), (0, 0, .322, .055), (0, sh.y + .05, .318, .072), (0, sh.y - .055, .36, .056), (0, sh.y - .085, .43, .04)], cream, 12, 10),
        k.limb("neck", [(0, sh.y + .03, .39, .072), (0, sh.y - .04, .45, .058), (0, hd.y + .01, hd.z - .005, .058)], fur, 12, 6)]
z = hd.z
body += [k.ball("skull", (.165, .165, .145), (0, hd.y - .045, z + .022), m=fur, sides=14),
         k.limb("muzzle", [(0, hd.y - .08, z + .005, .052), (0, hd.y - .14, z - .012, .034), (0, hd.y - .192, z - .022, .02)], fur, 12, 6),
         k.limb("jaw", [(0, hd.y - .07, z - .03, .04), (0, hd.y - .13, z - .034, .026), (0, hd.y - .175, z - .036, .015)], cream, 10, 6)]
for s in (-1, 1):
    body.append(k.limb("cheek", [(.035 * s, hd.y - .085, z - .018, .036), (.07 * s, hd.y - .035, z - .02, .034), (.095 * s, hd.y + .0, z - .035, .012)], cream, 8, 5))
for q in ("FL", "FR", "HL", "HR"):
    t, kn, an = p("thigh." + q), p("shin." + q), p("foot." + q)
    big = 1.45 if q[0] == "H" else 1.0
    body += [k.limb("leg", [(t.x * .8, t.y, t.z - .02, .045 * big), (t.x, (t.y + kn.y) / 2, (t.z * .45 + kn.z * .55), .036 * big ** .8), (*kn, .025)], fur, 10, 7),
             k.limb("sock", [(*kn, .0245), (*kn.lerp(an, .5), .019), (an.x, an.y, an.z, .021)], dark, 10, 5),
             k.ball("paw", (.052, .078, .04), (an.x, an.y - .02, .021), m=dark, sides=10)]
T = [p("tail1"), p("tail2"), p("tail3"), p("tail3", 1)]
body += [k.limb("tail", [(*T[0], .026), (*T[1], .056), (*T[2], .072), (*T[2].lerp(T[3], .45), .062)], fur, 12, 9), k.limb("tailtip", [(*T[2].lerp(T[3], .4), .061), (*T[2].lerp(T[3], .8), .043), (*(T[3] + (T[3] - T[2]) * .25), .008)], cream, 12, 6)]
skin = k.fuse("skin", body, voxel=.0085, smooth=5, tris=3600)
bones = [b.name for b in a.data.bones if b.use_deform]
P = [(skin, bones)]
for s in (-1, 1):
    ear = k.limb("ear", [(.05 * s, hd.y - .02, z + .065, .038), (.064 * s, hd.y - .012, z + .115, .027), (.076 * s, hd.y - .002, z + .165, .004)], fur, 8, 5, flat=.45)
    inn = k.limb("inner", [(.051 * s, hd.y - .034, z + .075, .023), (.064 * s, hd.y - .025, z + .112, .016), (.073 * s, hd.y - .012, z + .145, .003)], inner, 6, 4, flat=.4)
    P += [(ear, "head"), (inn, "head"), (k.ball("eye", (.026, .02, .034), (.052 * s, hd.y - .112, z + .032), (0, 0, 28 * s), black, 10), "head"),
          (k.ball("shine", (.008,) * 3, (.052 * s + .003, hd.y - .1225, z + .041), m=shine, sides=6), "head")]
P.append((k.ball("nose", (.028, .02, .02), (0, hd.y - .205, z - .014), m=black, sides=8), "head"))
b = g.bind_soft(a, P, "FoxBody", sharp=5, soften=14)
clips = [g.gait(a, "Walk"), g.gait(a, "Trot", 18, "trot"), g.gait(a, "Run", 14, "gallop", head_nod=8)]
for c in clips: g.check(a, c)
g.rest(a)
k.save("fox.blend"); k.atlas([b], "fox_palette.png"); k.export_fbx("fox.fbx")
