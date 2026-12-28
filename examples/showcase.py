"""README picture. First run party.py (WHO=ranger, knight, wizard), fox.py, chest.py and nature.py in this folder."""
import math, os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import bpy
from mathutils import Vector
import kit as k
k.reset(); sc = bpy.context.scene; rnd = random.Random(4)
def load(f, loc, turn, clip=None, frame=1, scale=1):
    with bpy.data.libraries.load(os.path.abspath(f + ".blend")) as (src, dst):
        dst.objects = list(src.objects); dst.actions = src.actions
    for o in dst.objects: sc.collection.objects.link(o)
    tops = [o for o in dst.objects if not o.parent]
    for o in tops:
        if f == "nature": continue
        o.location, o.rotation_euler.z, o.scale = loc, math.radians(turn), (scale,) * 3
        if clip:
            act = next(a for a in dst.actions if a.name.split(".")[0] == clip)
            o.animation_data_create(); o.animation_data.action = act; o.animation_data.action_slot = act.slots[0]
    return {o.name.split(".")[0]: o for o in dst.objects}
load("knight", (-1.0, .05, 0), 32, "Idle"); load("ranger", (.05, -.45, 0), -24, "Walk"); load("wizard", (1.05, 0, 0), -14, "Idle")
load("fox", (-1.75, -1.25, 0), 38, "Walk", scale=1.15); load("chest", (1.75, -1.05, 0), -24, scale=.85)
n = load("nature", 0, 0)
for name, loc, s in (("Oak", (-3.1, 2.2, 0), 1.15), ("Maple", (3.2, 2.3, 0), 1.15), ("Fir", (.9, 3.8, 0), 1.1), ("RockBig", (-2.6, .5, 0), .9), ("RockSmall", (2.75, -.3, 0), .8), ("Bush", (2.3, 1.0, 0), .9)):
    n[name].location, n[name].scale = loc, (s,) * 3
for src, loc, s, r in (("Fir", (-1.4, 4.6, 0), 1.2, 40), ("Fir", (4.9, 4.4, 0), 1.3, 80), ("Fir", (-5, 4.6, 0), 1.25, 20), ("Bush", (-3.7, .9, 0), 1, 70), ("RockSmall", (-.75, -1.75, 0), .4, 60)):
    c = k.copy(n[src], loc, (0, 0, r)); c.scale = (s,) * 3
g = [k.mat("grass1", "#6d9a48"), k.mat("grass2", "#7dab52"), k.mat("grass3", "#5e8a40")]
ground = k.cyl("ground", 60, .2, (0, 0, -.2), m=g[0], sides=64)
for i in range(70):
    x, y = rnd.uniform(-6, 6), rnd.uniform(-2.6, 5)
    k.cyl("patch", rnd.uniform(.15, .6), .004 + .0003 * i, (x, y, 0), (0, 0, i * 31), g[1 + i % 2], 7)
for i in range(420):
    x, y = rnd.uniform(-5.5, 5.5), rnd.uniform(-2.7, 4.5); h = rnd.uniform(.05, .13)
    k.limb("blade", [(x, y, 0, .012), (x + rnd.uniform(-.03, .03), y, h, .002)], g[1 + i % 2], 4, 2)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (0, -8.2, 1.55); cam.rotation_euler = (Vector((0, 0, .98)) - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.lens = 56; cam.data.dof.use_dof = True; cam.data.dof.focus_distance = 7.9; cam.data.dof.aperture_fstop = 1.2
def sun(e, rot, col, ang):
    l = bpy.data.lights.new("s", "SUN"); l.energy, l.color, l.angle = e, col, ang
    o = bpy.data.objects.new("s", l); o.rotation_euler = [math.radians(a) for a in rot]; sc.collection.objects.link(o)
sun(4.2, (50, 0, -38), (1, .9, .74), .03); sun(1.6, (62, 0, 150), (.65, .8, 1), .3)
w = sc.world or bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
b = next(x for x in w.node_tree.nodes if x.type == "BACKGROUND"); b.inputs[0].default_value = (.42, .66, .9, 1); b.inputs[1].default_value = .75
sc.render.engine = "CYCLES"; sc.cycles.samples = 96; sc.cycles.use_denoising = True
p = bpy.context.preferences.addons["cycles"].preferences
try:
    p.compute_device_type = "OPTIX"; p.refresh_devices()
    for d in p.devices: d.use = d.type == "OPTIX"
    sc.cycles.device = "GPU"
except TypeError: pass
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; sc.view_settings.exposure = .25
sc.render.resolution_x, sc.render.resolution_y = 1600, 800
sc.render.image_settings.file_format = "JPEG"; sc.render.image_settings.quality = 90
sc.render.filepath = os.path.abspath("showcase.jpg"); bpy.ops.render.render(write_still=True)
