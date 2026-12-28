"""Three different characters from one function: ranger, knight and wizard."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
from mathutils import Vector
import kit as k, rig as g, character as c

def sword(arm, P):
    h = g.at(arm, "hand.R", .55); st, gd = k.mat("steel", "#c9d0d8", .25, .8), k.mat("gold", "#d9a441", .35, .6)
    y = h.y - .1
    b = k.prism("blade", [(-.035, 0), (.035, 0), (.03, .72), (0, .82), (-.03, .72)], .014, (h.x, y - .06, h.z), (90, 0, 0), st, .004)
    P += [(b, "hand.R"), (k.limb("grip", [(h.x, h.y + .09, h.z, .017), (h.x, y - .05, h.z, .017)], k.mat("belt", "#33241a"), 8, 2), "hand.R"),
          (k.box("guard", (.19, .035, .04), (h.x, y - .05, h.z - .02), m=gd, bevel=.01), "hand.R"), (k.ball("pommel", (.05,) * 3, (h.x, h.y + .11, h.z), m=gd, sides=8), "hand.R")]

def wizard(arm, P):
    z = g.at(arm, "head").z; h = 1.62 - z; m, t = k.mat("hat", "#4b3f8f"), k.mat("gold", "#d9a441", .35, .6)
    P += [(k.loft("brim", [(0, .02, z + h * .74, h * .8, h * .8), (0, .02, z + h * .8, h * .72, h * .72)], m, 18, 2), "head"),
          (k.limb("hat", [(0, .02, z + h * .76, h * .47), (0, .03, z + h * 1.15, h * .33), (.02, .08, z + h * 1.6, h * .16), (.05, .22, z + h * 1.85, h * .03)], m, 14, 8, cap=.1), "head"),
          (k.loft("band", [(0, .02, z + h * .8, h * .485, h * .485), (0, .02, z + h * .92, h * .45, h * .45)], t, 16, 2), "head")]
    p = g.at(arm, "hand.L", .6); y = p.y - .045
    P += [(k.limb("staff", [(p.x, y, .03, .018), (p.x + .01, y, .8, .02), (p.x, y, 1.45, .022), (p.x + .05, y, 1.62, .02), (p.x + .1, y, 1.56, .012)], k.mat("wood", "#6b4429"), 8, 14), "hand.L"),
          (k.ball("orb", (.1, .1, .1), (p.x + .035, y, 1.53), m=k.mat("orb", "#5fd4e8", .1, emit=2), sides=12), "hand.L")]

SETS = {
    "ranger": dict(height=1.68, head=.2, build="slim", skin="#dba07c", eyes="#4f8a4c", hair=("ponytail", "#8f4a26"), outfit="tunic",
                   colors=dict(top="#4f7d4a", top2="#d8c08a", pants="#6a5340", boots="#5a3b26", cape="#35563c"), face=dict(smile=.03, eye_size=1.08)),
    "knight": dict(height=1.8, head=.185, build="strong", skin="#c98d68", eyes="#5a4632", hair=("short", "#2c211c"), outfit="armor",
                   colors=dict(top="#2f4f86", top2="#2f4f86", pants="#3a3f4c", boots="#3b3e48", cape="#a8343a"), face=dict(brow_angle=14, smile=-.008, beard="#2c211c"), extra=sword),
    "wizard": dict(height=1.62, head=.22, build="normal", skin="#ecc0a0", eyes="#6a58b0", hair=("long", "#d9d5cf"), outfit="robe",
                   colors=dict(top="#5a4aa8", top2="#d9b25a", pants="#40376e", boots="#40302a"), face=dict(beard="#d9d5cf", brow="#cfcac2", nose=1.35, brow_angle=-6), hat=True, extra=wizard)}
who = os.environ.get("WHO", "ranger")
k.reset()
arm, body = c.make(who.title(), **SETS[who])
hold = {"knight": "R", "wizard": "L"}.get(who, "")
clips = [g.walk(arm, hold=hold), g.walk(arm, "Run", hold=hold, frames=20, stance=.36, lift=.16, lean=12, arm_swing=45, elbow=80), g.idle(arm)]
for a in clips: g.check(arm, a)
g.rest(arm)
k.save(who + ".blend"); k.atlas([body], who + "_palette.png"); k.export_fbx(who + ".fbx")
