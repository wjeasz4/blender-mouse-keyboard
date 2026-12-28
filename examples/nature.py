"""Trees, a bush, rocks and a stump: organic shapes built from limb(), foliage(), fuse() and shade_top()."""
import math, os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import kit as k
k.reset()
bark = [k.mat("bark1", "#4a3222"), k.mat("bark2", "#6b4a31"), k.mat("bark3", "#86623f")]
def shades(n, *c): return [k.mat(f"{n}{i}", x) for i, x in enumerate(c)]
green, autumn = shades("leaf", "#2c5a34", "#3f7a3d", "#5d9a45", "#86b852"), shades("fall", "#9c3f22", "#c65f27", "#e08a33", "#f0b44c")
pine, grey = shades("pine", "#1f4a3c", "#2d6249", "#417d57"), shades("rock", "#5b6068", "#777d84", "#969b9e")
moss = k.mat("moss", "#6d8f3f")

def tree(name, x, y, h, leaves, seed):
    r = random.Random(seed); bend = r.uniform(-.12, .12) * h; w = h * .045
    parts = [k.limb("trunk", [(0, 0, -.02, w * 1.5), (0, 0, h * .06, w * 1.05), (bend * .4, 0, h * .3, w * .85), (bend, 0, h * .62, w * .6)], bark[1], 9, 9)]
    for i in range(5):     # roots
        a = 2 * math.pi * i / 5 + r.uniform(-.3, .3); c, s = math.cos(a), math.sin(a)
        parts.append(k.limb("root", [(c * w * .3, s * w * .3, h * .07, w * .55), (c * w * 1.5, s * w * 1.5, h * .02, w * .45), (c * w * 2.9, s * w * 2.9, -.01, w * .15)], bark[1], 6, 5))
    tips = [(bend, 0, h * .62, .62)]
    for i in range(3):     # branches carry their own crowns
        a = 2 * math.pi * i / 3 + r.uniform(-.4, .4); c, s = math.cos(a), math.sin(a); z = h * (.36 + .07 * i)
        parts.append(k.limb("branch", [(bend * .55, 0, z, w * .5), (bend * .6 + c * h * .1, s * h * .1, z + h * .07, w * .4), (bend * .7 + c * h * .2, s * h * .2, z + h * .17, w * .25)], bark[1], 6, 5))
        tips.append((bend * .7 + c * h * .21, s * h * .21, z + h * .1, .4))
    wood = k.shade_top(k.fuse("wood", parts, voxel=h * .012, smooth=3, tris=520, facet=True), bark, .15, seed)
    crown = [k.foliage("crown", (h * q, h * q, h * q * .78), (px, py, pz - h * .05), leaves, 7 if j == 0 else 4, 2 if j == 0 else 1, seed + j) for j, (px, py, pz, q) in enumerate(tips)]
    o = k.join(name, [wood] + crown); o.location = (x, y, 0); return o

def fir(name, x, y, h, seed):
    r = random.Random(seed); P = [k.limb("trunk", [(0, 0, -.02, h * .045), (0, 0, h * .3, h * .03)], bark[1], 8, 3)]
    for i in range(5):     # drooping skirts of branches
        z, R = h * (.16 + .155 * i), h * (.27 - .046 * i); n = 11
        rim = [(R * (1 + (.13 if j % 2 else -.1) + r.uniform(-.04, .04)), 2 * math.pi * j / (2 * n) + i) for j in range(2 * n)]
        import bmesh; bm = bmesh.new(); top = bm.verts.new((0, 0, z + h * .25)); low = bm.verts.new((0, 0, z + h * .05))
        ring = [bm.verts.new((q * math.cos(a), q * math.sin(a), z - (h * .02 if j % 2 else -h * .012))) for j, (q, a) in enumerate(rim)]
        for j in range(2 * n): bm.faces.new((ring[j], ring[(j + 1) % (2 * n)], top)); bm.faces.new((ring[(j + 1) % (2 * n)], ring[j], low))
        P.append(k.shade_top(k._finish(bm, "tier", (0, 0, 0), (0, 0, 0), pine[0]), pine, .12, seed + i))
    o = k.join(name, P); o.location = (x, y, 0); return o

def rock(name, x, y, s, seed):
    r = random.Random(seed)
    o = k.fuse(name, [k.blob("r", (s * r.uniform(.6, 1), s * r.uniform(.5, .9), s * r.uniform(.45, .8)), (r.uniform(-.25, .25) * s, r.uniform(-.2, .2) * s, -.1 * s), (0, 0, r.uniform(0, 360)), grey[1], 1, .2, seed + i) for i in range(4)], s * .035, 2, 260, True)
    k.shade_top(o, grey, .1, seed); o.data.materials.append(moss)
    for p in o.data.polygons:
        if p.normal.z > .82 and r.random() < .8: p.material_index = 3
    o.location = (x, y, 0); return o

obs = [tree("Oak", -2.2, .4, 3.4, green, 3), tree("Maple", 2.3, .3, 3.0, autumn, 8), fir("Fir", 0, 1.6, 4.2, 5), rock("RockBig", .5, -1.0, 1.1, 4), rock("RockSmall", 1.35, -1.35, .5, 9)]
b = k.foliage("Bush", (1.1, 1.0, .75), (0, 0, -.06), green, 8, 2, 12); b.location = (-.75, -1.1, 0); obs.append(b)
k.save("nature.blend"); k.atlas(obs, "nature_palette.png"); k.export_fbx("nature.fbx")
