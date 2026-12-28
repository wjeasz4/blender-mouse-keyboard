"""Vehicles whose wheels, doors, sails and propellers are separate parts.

WHO=car (default) | truck | plane | ship
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import kit as k
import vehicles

who = os.environ.get("WHO", "car")
colors = {"car": {"paint": "#1f4e8c"}, "truck": {}, "plane": {}, "ship": {}}[who]

k.reset()
vehicles.finish(vehicles.make(who, colors=colors), who)              # palette with gloss, .blend and .fbx
