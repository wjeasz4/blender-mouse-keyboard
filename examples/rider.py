"""A knight on a horse: two FBX files whose clips fit together (Walk + Ride_Walk ...). Needs scripts/setup_human.py once.

In Unity make the knight a child of the horse's "saddle" bone, at position 0, and start both clips at the same moment.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import beasts
import human as h
import kit as k
import rig as g

k.reset()
horse = beasts.make("horse", path="horse", tack=True)
beasts.acts(horse, "Idle", "Walk", "Trot", "Run")
man = h.make("Knight", outfit="knight", age=35, seed=3, muscle=.7, mobile=True, path="Knight")
beasts.ride(man, horse)
g.rest(horse)
g.rest(man)
k.save("rider.blend")
crew = [man, *man.children_recursive]
k.export_fbx("Knight.fbx", crew)
k.export_fbx("Horse.fbx", [o for o in (horse, *horse.children_recursive) if o not in crew])
