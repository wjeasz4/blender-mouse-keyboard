"""Realistic people with clothes, clips and 52 face shapes. Needs scripts/setup_human.py once.

WHO=guard (default) | worker | officer | professor      blender -b --factory-startup --python human.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import human as h
import kit as k
import rig as g

CAST = {
    "guard": dict(age=42, height=1.84, muscle=.65, weight=.55, seed=3, beard="short", hair=("crop", "#3b2a1c")),
    "worker": dict(age=33, height=1.80, muscle=.8, race="african", seed=8, beard="stubble", hair=("buzz", "#1a1310"),
                   outfit="male_worksuit01", shoes="shoes03"),
    "officer": dict(gender="female", age=27, seed=5, eyes="green", hair=("bob", "#5a3420"),
                    outfit="female_elegantsuit01", shoes="shoes04"),
    "professor": dict(age=68, height=1.75, weight=.65, seed=11, eyes="blue", beard=("full", "#b9b4ac"),
                      hair=("slick", "#a8a49c"), outfit="male_elegantsuit01", shoes="shoes03"),
}
who = os.environ.get("WHO", "guard")
name = who.capitalize()

k.reset()
arm = h.make(name, path=who, **CAST[who])
for clip in [g.idle(arm), g.walk(arm), g.walk(arm, "Run", frames=20, stance=.38, lift=.16, lean=10)] + g.move_set(arm, "Talk", "Wave", "Sit"):
    g.check(arm, clip)
g.rest(arm)
k.save(f"{who}.blend")
k.export_fbx(f"{who}.fbx")
