# Rigging and animation

## Character

```python
a = g.humanoid("Hero", height=1.6, leg=.42, head=.24)   # chibi: leg=.36, head=.33
p = g.at(a, "forearm.L", 0.5)                           # world position, to place body parts
body = g.bind_parts(a, {"head": [skull, hair], "forearm.L": [...], ...})
```

Build body parts around the bones using `g.at`, then `bind_parts`. Each part follows one bone, so joints never collapse; overlap parts at joints. For one continuous mesh use `bind_auto` and look closely at bent elbows, knees and shoulders.

`ik_foot.L/R` control the feet and `ik_knee.L/R` the knee direction. They are not exported; the exporter bakes the result.

## Ready-made loops

- `g.walk(a)`: planted feet move at constant speed, so they do not slide. The docstring has settings for running, heavy and sneaking gaits.
- `g.idle(a)`: breathing and weight shift.
- They print `SPEED`: the game must move the character at exactly that speed, or the feet will slide in game. Pass it on to the user.

Do not ship the defaults for every character. Personality comes from lean, arm_swing, sway, frames and foot_gap.

## Custom clips

```python
g.clip(a, "Attack", {1: ready, 9: windup, 12: strike, 16: follow, 26: ready},
       delay={"head": 1, "hand.R": 2})
```

A pose is `{bone: (x, y, z)}` in degrees around the character's axes, whatever the bone roll. `"hips@loc"` and `"ik_foot.L@loc"` are offsets in meters.

| Axis | Torso, head | Hanging arms and legs |
|---|---|---|
| X | + leans forward | + swings back, - swings forward |
| Y | + tips toward the character's left | + swings toward its right |
| Z | + turns to its left | + twists to its left |

Elbows bend with negative X on the forearm. Left is `.L` and +X. `g.mirror(pose)` swaps sides. Loops need `loop=True` and an identical first and last pose.

## Making it feel alive

- **Timing:** wind-up 6-12 frames, strike 2-4, hold 2-4, recovery 8-15. A strike that takes as long as its wind-up has no power.
- **Hips first.** Power starts there: hips, then chest, then arm. Move and lower the hips in every strong pose.
- **Opposites:** shoulders turn against hips; the free arm counterbalances.
- **Follow-through:** use `delay` for head, hands, hair and weapons.
- **Overshoot:** go 5-10 degrees past the final pose, then settle.
- **Eyes on target:** counter-rotate the head when the torso twists.
- **Never perfectly still or symmetrical.**

## Check

Run `for act in clips: g.check(a, act)` in the build script. It measures sliding, sinking, unreachable legs, pops and loop gaps. Then look at the sheets:

- Does each key pose read clearly as a silhouette?
- Is the hips' mass over the feet, or deliberately falling?
- Do limbs pass through the body?
- Which frame looks weakest? Fix that pose first.

Stills cannot show rhythm. Tell the user to play the clip once in Blender or Unity.

## Unity

Clips are exported as separate takes. In the import settings choose Rig > Humanoid and turn on Loop Time for loops.
