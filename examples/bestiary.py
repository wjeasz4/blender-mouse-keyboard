"""Animals and creatures with fur, scales and clips.

WHO=wolf (default) | bear | horse | eagle | dragon | skeleton | orc    FLAT=1 for the plain-color version for simple mobile games.
Only the realistic orc needs scripts/setup_human.py; everything else works right away.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import beasts
import gear
import kit as k
import motions as mo
import rig as g

who, flat = os.environ.get("WHO", "wolf"), bool(os.environ.get("FLAT"))

k.reset()
arm = beasts.make(who, path=who, flat=flat)
if who in ("skeleton", "orc"):                                       # they have a human skeleton: every human clip and weapon fits
    if not flat:
        gear.equip(arm, {"R": "sword", "L": "roundshield"} if who == "skeleton" else {"R": "battleaxe"}, path=who + "_gear", rust=.6)
    for clip in ("Idle_Loop", "Walk_Loop", "Sword_Attack"):
        g.check(arm, mo.play(arm, clip))
else:
    beasts.acts(arm)                                                 # all clips of this animal, checked
g.rest(arm)
k.save(f"{who}.blend")
k.export_fbx(f"{who}.fbx")
