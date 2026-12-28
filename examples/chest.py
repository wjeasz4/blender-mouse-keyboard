"""A realistic, textured treasure chest: procedural materials baked to color, normal and mask maps."""
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import kit as k, textures as x
k.reset()
oak, dark = x.wood("oak", "#8a5c36"), x.wood("dark_oak", "#5a3b24", worn=.8)
iron, brass = x.metal("iron", "#70737a", rust=.45), x.metal("brass", "#b98a3c", rough=.35)
P = []
W, D, H = 1.0, .6, .46
def add(o, a=40): P.append(k.shade(o, a)); return o
def box(size, loc, m, b=.008, rot=(0, 0, 0)): return add(k.box("p", size, loc, rot, m, b, 2))
for i in range(4):      # planked sides
    z, h = .05 + i * H / 4, H / 4 - .005
    for s in (-1, 1):
        box((W - .02, .04, h), (0, s * (D / 2 - .02), z), oak)
        box((.04, D - .08, h), (s * (W / 2 - .03), 0, z), oak)
box((W - .06, D - .06, .04), (0, 0, .04), dark)
for s in (-1, 1):       # corner posts, feet and base rails
    for t in (-1, 1):
        box((.075, .075, H + .05), (s * (W / 2 - .03), t * (D / 2 - .03), .0), dark, .01)
    box((W + .01, .05, .07), (0, s * (D / 2 - .012), .035), dark, .01)
    box((.05, D - .03, .07), (s * (W / 2 - .012), 0, .035), dark, .01)
z0, R, n = H + .055, D / 2 + .005, 7
box((W - .09, D - .07, z0 - .025), (0, 0, .045), dark, 0)     # inner lining, so no gap shows daylight
def curve(a, r): return -math.cos(a) * r, z0 + math.sin(a) * r * .82
for i in range(n):      # barrel lid from staves
    a = math.pi * (i + .5) / n; y, z = curve(a, R - .035)
    ang = math.degrees(math.atan2(math.cos(a), math.sin(a) * .82) ) * .93
    box((W - .01 - .014 * (i % 2), math.pi * R / n * .93, .035), (0, y, z), oak, .008, (ang, 0, 0))
arc = [(-math.cos(math.pi * i / 14) * (R - .03), math.sin(math.pi * i / 14) * (R - .03) * .82) for i in range(15)]
add(k.prism("lining", [(x * .965, z * .965) for x, z in arc], W - .2, (0, 0, z0 + .008), (0, 0, 90), dark))
for s in (-1, 1): add(k.prism("end", arc, .035, (s * (W / 2 - .05), 0, z0), (0, 0, 90), oak, .005))
def band(xp, w, r0, r1, m):
    o = [(-math.cos(math.pi * i / 16) * r1, math.sin(math.pi * i / 16) * r1 * .82) for i in range(17)]
    q = [(-math.cos(math.pi * i / 16) * r0, math.sin(math.pi * i / 16) * r0 * .82) for i in range(16, -1, -1)]
    import bmesh
    bm = bmesh.new(); A = [[bm.verts.new((xp + d * w / 2, y, z0 + z)) for y, z in o + q] for d in (-1, 1)]; N = len(A[0])
    for i in range(N): j = (i + 1) % N; bm.faces.new((A[0][i], A[0][j], A[1][j], A[1][i]))
    for side in A:
        for i in range(16): bm.faces.new((side[i], side[i + 1], side[N - 2 - i], side[N - 1 - i]))
    add(k._finish(bm, "band", (0, 0, 0), (0, 0, 0), m, .004, 1), 35)
for xp in (-.34, .34):
    band(xp, .075, R - .02, R + .018, iron)
    for s in (-1, 1): box((.075, .016, H - .05), (xp, s * (D / 2 + .004), .09), iron, .004)
    for i in range(1, 8):
        a = math.pi * i / 8; y, z = curve(a, R + .018); add(k.ball("rivet", (.026, .026, .02), (xp, y, z), m=brass, sides=8))
    for z in (.14, .27, .41):
        for s in (-1, 1): add(k.ball("rivet", (.026, .018, .026), (xp, s * (D / 2 + .013), z), m=brass, sides=8))
for s in (-1, 1): box((W + .02, .03, .04), (0, s * (D / 2 + .004), z0 - .022), iron, .005)
box((.17, .03, .19), (0, -D / 2 - .012, z0 - .13), brass, .008); box((.1, .03, .11), (0, -D / 2 - .022, z0 - .01), brass, .008)
add(k.cyl("key", .017, .012, (0, -D / 2 - .024, z0 - .035), (90, 0, 0), dark, 12)); box((.013, .012, .045), (0, -D / 2 - .027, z0 - .09), dark, .001)
for s in (-1, 1):
    xx = s * (W / 2 + .012)
    for y in (-.09, .09): box((.03, .04, .06), (xx - s * .008, y, .33), iron, .005)
    add(k.limb("handle", [(xx, -.09, .36, .011), (xx + s * .045, -.08, .31, .012), (xx + s * .055, 0, .29, .013), (xx + s * .045, .08, .31, .012), (xx, .09, .36, .011)], iron, 8, 12))
o = x.bake("Chest", P, "chest", size=2048)
k.save("chest.blend"); k.export_fbx("chest.fbx")
