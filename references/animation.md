# Rigging and animation

## Finished characters

```python
import character as c
arm, body = c.make("Ranger", height=1.68, head=.2, build="slim", skin="#dba07c", eyes="#4f8a4c",
                   hair=("ponytail", "#8f4a26"), outfit="tunic", colors=dict(top="#4f7d4a", cape="#35563c"),
                   face=dict(smile=.03, brow_angle=-5), extra=my_props)
```

This gives a face, hair, fingers, layered clothes and skin that bends at the joints. `make`'s docstring lists every option. It is a starting point: use `extra=function(arm, P)` to add hats, weapons and bags by appending `(object, bone)` to `P`, and change proportions, colors and props until the character is recognizably the one that was asked for. Pass `hat=True` when something covers the hair.

`head` is the head's share of the height: .14 realistic, .2 stylized, .32 chibi.

## Your own character

```python
a = g.humanoid("Hero", height=1.6, leg=.42, head=.24)   # chibi: leg=.36, head=.33
p = g.at(a, "forearm.L", 0.5)                           # world position, to place body parts
body = g.bind_parts(a, {"head": [skull, hair], "forearm.L": [...], ...})
```

Build body parts around the bones using `g.at`, then `bind_parts`. Each part follows one bone, so joints never collapse; overlap parts at joints. Best for blocky, toy, robot and armored figures.

`bind_soft(a, [(skull, "head"), (sleeve, ["upper_arm.L", "forearm.L"]), ...])` lets a part bend smoothly between the bones you name, and only those. Best for sleeves, trousers, skirts and capes. For one fused skin pass all deforming bones and `soften=14`. `bind_auto` is the fallback.

`ik_foot.L/R` control the feet and `ik_knee.L/R` the knee direction. They are not exported; the exporter bakes the result.

## Animals

```python
a = g.quadruped("Fox", height=.40, length=.46, width=.13, neck=.17, head=.2, tail=.48)
clips = [g.gait(a, "Walk"), g.gait(a, "Trot", 18, "trot"), g.gait(a, "Run", 14, "gallop")]
```

`height` is the shoulder. Legs are `thigh.FL`, `shin.HR` and so on: front or hind, left or right. Build the body along the bones, `fuse`, then `bind_soft`. Clear the pose with `g.rest(a)` before saving, so the review sheet shows the rest pose.

## Recorded motions: use these first for people

```python
import motions as mo
walk = mo.play(arm, "Walk_Loop", "Walk")
mo.play(arm, "Sword_Regular_Combo", "Combo"); print(mo.names("Sword"))
```

84 clips made by animators (Quaternius, CC0), fingers included, for every humanoid of this skill: walking, running, sneaking, rolling, swimming, sitting, dancing, talking, sword, pistol, magic, hits and deaths. They look far more natural than keyed clips. `wide=6` to `12` keeps the arms off thick armor. `play` prints `SPEED` for moving clips. Check a clip on the finished character, because long weapons and wide clothes change what touches what. For bow, two-handed weapons and staff use `combat.moves(arm, "Bow_Aim", "Bow_Shoot", "Heavy_Idle", "Heavy_Strike", "Staff_Cast")`, where the hands are placed exactly. More clips can be read from a `.glb` with the same bone names, see the top of `motions.py`.

## Loops made by formula

For animals, for characters with unusual proportions, and when the gait itself must be designed:

- `g.walk(a)`: planted feet move at constant speed, so they do not slide. The docstring has settings for running, heavy and sneaking gaits.
- `hold="R"` in `g.walk` keeps the arm with a weapon or staff steady. Without it a sword swings through the body.
- `g.idle(a)`: breathing and weight shift.
- `g.move_set(a, "Jump", "Attack")`: ready-made clips for people, or all ten without names: Jump, Attack, Punch, Hit, Death, Block, Wave, Cheer, Talk, Sit. Attack is a right-hand slash that fits a sword or an empty hand. Jump stays in place, because the game lifts the character. Sit needs a seat at 28 % of the body height. Check them on the finished character: thick armor or a wide body can need larger arm angles.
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

With `unity/BlenderModelsImporter.cs` in any `Editor` folder, files placed in a folder called `BlenderModels` are set up automatically. By hand, for a character:

1. Copy the FBX and its texture files into the project together. The FBX alone is white.
2. Rig tab: Animation Type Humanoid for people, Generic for animals.
3. Animation tab: Loop Time on for loops. For Root Transform Rotation and Position turn on Bake Into Pose and set Based Upon to Original. Otherwise feet slide during attacks. Delete the `0_Rest` clip, which only sets the default pose.
4. `_mask.png`: turn off sRGB and put it in the material's Metallic slot. `_palette.png`: Filter Mode Point, no compression.

Move the character at the `SPEED` printed by the build.

**Live cape and hair:** `unity/BlendsmithSway.cs` on the character. It takes over the bones `cape*`, `skirt*` and `hair_*` after the clip and lets them follow movement, turning and wind (`BlendsmithSway.globalWind`). It keeps the cape off the legs and the floor. A cape is a net of bones (`cape<column>_<row>`) simulated as cloth: it folds, billows and rests on body and ground. `capeStiffness` 0.1 silk to 0.8 leather, `capeAir` wind caught. For a rider set `roundFloor = 0.17`, so the cape lies over the back of the horse. A long skirt (`skirt<column>_<row>`) is the same cloth, closed around the legs; the cape lies on it. Cost in the Editor on a PC: 0.3 to 0.6 ms per frame for a `mobile=True` character, about 1 ms in full quality. Beyond `fullDistance` (12 m) it costs a quarter to a half, beyond three times that nothing: the clip moves the cloth. It is also skipped while the character is not visible. Call `ResetSway()` after a teleport.
