"""Realistic people in fantasy clothes with a swinging cape and a full set of clips. Needs scripts/setup_human.py once.

WHO=knight (default) | ranger | mage    MOBILE=1 for the light version
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import human as h
import kit as k
import rig as g

CAST = {
    "knight": dict(age=38, height=1.86, muscle=.7, seed=3, beard="short", hair=("crop", "#3b2a1c")),
    "ranger": dict(gender="female", age=28, weight=.42, seed=5, eyes="green", hair=("long", "#5a3420")),
    "mage": dict(age=66, seed=11, eyes="blue", beard=("full", "#c9c5bd"), hair=("slick", "#bdb9b1")),
}
who = os.environ.get("WHO", "knight")

k.reset()
arm = h.make(who.capitalize(), outfit=who, path=who, mobile=bool(os.environ.get("MOBILE")), **CAST[who])
for clip in [g.idle(arm), g.walk(arm), g.walk(arm, "Run", frames=20, stance=.38, lift=.16, lean=10)] + g.move_set(arm):
    g.check(arm, clip)
g.rest(arm)
k.save(f"{who}.blend")
k.export_fbx(f"{who}.fbx")
