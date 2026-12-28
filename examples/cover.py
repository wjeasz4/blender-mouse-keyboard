"""Cover image. Run examples/tower.py and examples/hero.py first, in the same folder."""
import os, sys, math, random
sys.path.insert(0, os.environ.get("KIT") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import bpy, kit as k
from mathutils import Vector
k.reset(); rnd = random.Random(11); sc = bpy.context.scene

def load(path, names):
    with bpy.data.libraries.load(os.path.abspath(path)) as (src, dst):
        dst.objects = names; dst.actions = src.actions
    for o in dst.objects: sc.collection.objects.link(o)
    return dst.objects
tower, = load("tower.blend", ["Tower"])
arm, body = load("hero.blend", ["Hero", "HeroBody"])
act = bpy.data.actions["Run"]; arm.animation_data.action = act; arm.animation_data.action_slot = act.slots[0]
sc.frame_set(1)
tower.location = (1.6, 1.6, 0); tower.rotation_euler.z = math.radians(-22)
arm.scale = (1.35,) * 3; arm.location = (-2.45, -2.5, .03); arm.rotation_euler.z = math.radians(38)

grass = [k.mat("g1", "#7fa650"), k.mat("g2", "#6f9845"), k.mat("g3", "#8fb45c")]
rock = [k.mat("r1", "#8b7f78"), k.mat("r2", "#766a66"), k.mat("r3", "#9b8d82")]
dirt = k.mat("dirt", "#c9a877"); trunk = k.mat("trunk", "#6b4429"); soil = k.mat("soil", "#7d5a40")
leaf = [k.mat("l1", "#4f8a4c"), k.mat("l2", "#3f7a48"), k.mat("l3", "#d98a3a")]
wood = k.mat("w", "#8a5a34"); iron = k.mat("i", "#3a3d44", rough=.4); gold = k.mat("gd", "#ffcf5a", rough=.3, metal=.6)
glow = k.mat("gl", "#ffb850", emit=6); cloud = k.mat("cl", "#ffffff", rough=1)

# island
k.lathe("turf", [(5.0, -.55), (5.35, -.3), (5.15, 0)], m=grass[0], sides=26)
for i in range(16):
    a, q = rnd.uniform(0, 6.28), rnd.uniform(.5, 4)
    k.cyl("patch", rnd.uniform(.4, .95), .012 + i * .0008, (q * math.cos(a), q * math.sin(a), 0), (0, 0, i * 31), grass[1 + i % 2], 7)
u = k.lathe("under", [(0, -3.5), (.8, -3.05), (1.9, -2.4), (3.3, -1.6), (4.4, -1.0), (4.95, -.45)], sides=18); k.jitter(u, .2, 4); k.vary(u, rock, 2, "face")
# path from the door
d = Vector((-math.sin(math.radians(22)), -math.cos(math.radians(22)), 0)); p0 = Vector((1.6, 1.6, 0)) + d * 2.2
for i in range(8):
    t = i / 7; q = p0 + d * (t * 3.6) + Vector((-1.2 * t * t, 0, 0))
    k.cyl("st", rnd.uniform(.3, .42), .06, (q.x + rnd.uniform(-.1, .1), q.y, 0), (0, 0, rnd.uniform(0, 90)), dirt, 7, bevel=.02)
def pine(x, y, s, m):
    k.cyl("tr", .13 * s, .7 * s, (x, y, 0), m=trunk, sides=7)
    for j in range(4):
        r = (.95 - .2 * j) * s; z = (.5 + .52 * j) * s
        c = k.lathe("pn", [(r, z), (r * .93, z + .08 * s), (.06 * s, z + .95 * s), (0, z + .97 * s)], (x, y, 0), (0, 0, rnd.uniform(0, 60)), m, 8); k.jitter(c, .035 * s, j)
def tree(x, y, s, m):
    k.tube("tr", [(x, y, 0), (x + .05, y, .8 * s), (x - .05, y, 1.5 * s)], .14 * s, trunk, 7, .08 * s)
    for a, b, c, r in ((0, 0, 1.2, 1.5), (.45, .1, 1.05, 1.0), (-.45, -.15, 1.1, 1.05)):
        k.blob("lf", (r * s, r * s, r * .85 * s), (x + a * s, y + b * s, c * s), m=m, detail=2, rough=.07, seed=int(r * 50))
pine(-1.9, 2.9, 1.25, leaf[1]); pine(-3.1, 1.7, 1.0, leaf[0]); pine(-.9, 3.9, .95, leaf[0]); pine(4.0, -.6, .95, leaf[1])
tree(-3.9, .1, .85, leaf[2]); tree(3.6, 2.9, 1.05, leaf[2])
for i in range(26):
    a, r = rnd.uniform(0, 6.28), rnd.uniform(3.4, 4.8); s = rnd.uniform(.12, .4)
    k.blob("rk", (s, s * .8, s * .7), (r * math.cos(a), r * math.sin(a), -.03), (0, 0, i * 40), rock[i % 3] if i % 2 else grass[i % 3], 1, .12, i)
# open treasure chest
cx, cy = .35, -3.15; R = (0, 0, 18)
k.box("ch", (.8, .5, .36), (cx, cy, 0), R, wood, .025)
for dx in (-.28, .28): k.box("b", (.07, .53, .385), (cx + dx * .95, cy + dx * .31, 0), R, iron, .01)
k.box("lid", (.8, .12, .46), (cx - .08, cy + .27, .33), (-18, 0, 18), wood, .03)
for i in range(38):
    a, r = rnd.uniform(0, 6.28), rnd.uniform(0, 1) ** .5
    k.cyl("coin", .06, .022, (cx + .3 * r * math.cos(a), cy + .17 * r * math.sin(a), .35 + .1 * (1 - r) + rnd.uniform(0, .03)), (rnd.uniform(-35, 35), rnd.uniform(-35, 35), 0), gold, 10)
# lantern
k.cyl("lp", .045, 1.25, (-.75, -1.55, 0), m=trunk, sides=6); k.box("la", (.36, .05, .05), (-.88, -1.55, 1.2), m=trunk)
k.box("lg", (.15, .15, .2), (-1.0, -1.55, .95), m=glow, bevel=.02); k.lathe("lt", [(.13, 0), (.02, .1)], (-1.0, -1.55, 1.14), m=iron, sides=6)
def lamp(loc, e, col, r):
    l = bpy.data.lights.new("pt", "POINT"); l.energy, l.color, l.shadow_soft_size = e, col, r
    o = bpy.data.objects.new("pt", l); o.location = loc; sc.collection.objects.link(o)
lamp((-1.0, -1.8, 1.0), 45, (1, .62, .28), .12)
# clouds
for x, y, z, s in ((-15.5, 6, -4.3, 1.3), (6.6, 4, 3.6, 1.2), (-4.6, 5, 6.2, 1.0), (4.6, -3, -2.9, 1.1), (-15.5, 8, 6.6, 1.1)):
    for a, b, r in ((0, 0, 1.3), (.8, .1, 1.0), (-.8, 0, .95), (.3, .3, 1.1), (1.4, 0, .6)):
        k.shade(k.blob("cl", (r * s * 1.2, r * s, r * s * .8), (x + a * s, y + b * s, z), m=cloud, detail=3, rough=0), 180)
# sky gradient by view height
w = bpy.data.worlds.new("sky"); sc.world = w
if not w.node_tree: w.use_nodes = True
n, l = w.node_tree.nodes, w.node_tree.links; bg = next(x for x in n if x.type == "BACKGROUND")
tc, sp, rp = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeSeparateXYZ"), n.new("ShaderNodeValToRGB")
l.new(tc.outputs["Window"], sp.inputs[0]); l.new(sp.outputs["Y"], rp.inputs[0]); l.new(rp.outputs[0], bg.inputs["Color"])
e = rp.color_ramp.elements
lin = lambda h: [k._linear(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)] + [1]
e[0].position, e[0].color = 0, lin("f7b38a"); e[1].position, e[1].color = 1, lin("4f6fa8")
m = e.new(.45); m.color = lin("d79aa8")
bg.inputs["Strength"].default_value = .75
def sun(rot, en, col, ang):
    s = bpy.data.lights.new("s", "SUN"); s.energy, s.color, s.angle = en, col, math.radians(ang)
    o = bpy.data.objects.new("s", s); o.rotation_euler = [math.radians(v) for v in rot]; sc.collection.objects.link(o)
sun((58, 0, -48), 4.2, (1, .78, .55), 3); sun((60, 0, 150), 1.2, (.6, .7, 1), 20)
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = 50; cam.location = (-7.5, -33.6, 9.6); tgt = Vector((-5.0, 0, 2.7))
cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
r = sc.render; r.engine = "CYCLES"; r.resolution_x, r.resolution_y = 1600, 800
p = bpy.context.preferences.addons["cycles"].preferences
try:
    p.compute_device_type = "OPTIX"; p.refresh_devices()
    for x in p.devices: x.use = x.type == "OPTIX"
    sc.cycles.device = "GPU"
except Exception as ex: print("CPU render", ex)
sc.cycles.samples = 96; sc.cycles.use_denoising = True
sc.view_settings.view_transform = "Standard"
r.image_settings.file_format = "PNG"; r.filepath = os.path.abspath("cover.png")
bpy.ops.render.render(write_still=True); print("COVER OK")
