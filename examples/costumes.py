"""Realistic people in more outfits, with hats and weapons and animator-made clips. Needs scripts/setup_human.py once.

WHO=soldier (default) | villager | maid | king | ninja | astronaut
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import gear
import human as h
import kit as k
import motions as mo
import rig as g

CAST = {
    "soldier": (dict(age=28, seed=11, muscle=.7, hair=("buzz", "#2b1f17"), beard="stubble"), {"head": "combathelm"}),
    "villager": (dict(age=45, seed=12, hair=("messy", "#6b4a2c"), beard="full"), {"head": "strawhat"}),
    "maid": (dict(gender="female", age=30, seed=13, hair=("bob", "#4a2b18")), {}),
    "king": (dict(age=60, seed=14, weight=.62, hair=("bob", "#b5aea2"), beard=("full", "#b5aea2")), {"head": "crown"}),
    "ninja": (dict(age=26, seed=15, hair=None), {"R": "sword"}),
    "astronaut": (dict(age=36, seed=16, hair=("crop", "#2b1f17")), {"head": "spacehelm"}),
}
who = os.environ.get("WHO", "soldier")
look, items = CAST[who]

k.reset()
arm = h.make(who.capitalize(), outfit=who, path=who, mobile=True, **look)
if items:
    gear.equip(arm, items, path=who)
for clip in (mo.play(arm, "Idle_Loop", "Idle"), mo.play(arm, "Walk_Loop", "Walk"), mo.play(arm, "Jog_Fwd_Loop", "Run", wide=5)):
    g.check(arm, clip)
g.rest(arm)
k.save(f"{who}.blend")
k.export_fbx(f"{who}.fbx")
