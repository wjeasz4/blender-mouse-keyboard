# Ready-made library

Finished, tested generators. Use them as a starting point, then change colors, size and parts until the result is the thing that was asked for. The docstring at the top of each script lists every option.

| Wanted | Script |
|---|---|
| Weapon, shield, helmet, hat | `gear.py` |
| Soldier, villager, maid, king, ninja, astronaut (realistic) | `outfits.py`, through `human.make` |
| Many different people | `crowd.py` |
| Horse, wolf, bear, eagle, dragon, skeleton, orc; riding | `beasts.py` |
| Fur, mane on your own animal | `fur.py` |
| Car, truck, plane, ship | `vehicles.py` |
| Medieval houses, town wall, street props | `village.py` |
| Natural clips for people | `motions.py` (`animation.md`) |

## Weapons and helmets

```python
G = gear.equip(arm, {"R": "sword", "L": "shield", "head": "visor"}, path="knight", export=True)
```

Hand: sword, greatsword, dagger, axe, battleaxe, mace, hammer, spear, staff, torch, bow, arrow. Arm: shield, roundshield. Head: greathelm, visor, nasal, horned, crown, wizardhat, combathelm, spacehelm, strawhat. `rust=.5` ages them. Works on stylized (`flat=True`) and realistic people, skeletons and orcs. Each piece is its own object, so a game can switch it on and off; `export=True` also writes one FBX per piece for pick-ups. Use `gear.hold(arm, clips, "R")` when a clip leaves the hand open. Look at the hand in the strongest pose: long weapons can cut the ground or the leg.

## Crowds

```bash
python <skill>/scripts/crowd.py village 20 --out crowd [--realistic] [--seed 2] [--clips Idle,Walk,Run,Talk]
```

Themes: village, city, army, fantasy. Stylized people have 6,000 to 9,000 triangles and share one material and one set of clips, which are in the file of person 01 (Humanoid, so every person can play them). `--realistic` needs `setup_human.py`, takes about a minute per person and gives each their own textures: fine for a handful, too heavy for twenty on a phone.

## Animals and creatures

```python
arm = beasts.make("wolf", path="wolf")                       # colors={"coat": "#2b2b2e"}, size=1.2, flat=True
beasts.acts(arm)                                             # all its clips, or name them: "Idle", "Walk", "Attack"
```

`beasts.CLIPS` lists the clips. The skeleton and the orc are humans to the engine: use `motions.play`, `gear.equip` and Humanoid. The others are Generic. `flat=True` leaves out fur and bakes all colors into one tiny palette: use it for stylized games and weak phones. The realistic orc needs `setup_human.py`.

Riding: `beasts.ride(rider, horse)` makes `Ride_Idle`, `Ride_Walk`, `Ride_Trot`, `Ride_Run` to match the clips of that horse. See `examples/rider.py`. In the game the rider is a child of the horse's `saddle` bone, at position 0, and both clips start at the same moment.

## Vehicles

```python
root = vehicles.make("car", colors={"paint": "#1f4e8c"}, taxi=False)
vehicles.finish(root, "car")
```

Options: truck `box=True`, ship `sails`, `guns`. Every moving part is a child object with its pivot at the hub or hinge (`Wheel_FL`, `Door_L`, `Steering`, `Tailgate`, `Propeller`, `Rudder`, `Hatch` ...). `unity/BlendsmithVehicle.cs` rolls the wheels with the distance covered, steers, and opens doors by name. It does not drive: physics stays with the user's game. The front is -Y in Blender and +Z in Unity.

The check reports a few FLICKER lines at door gaps and ship windows. They are hidden seams; leave them unless you see them.

## Medieval village

```bash
python <skill>/scripts/village.py --out village [--style plaster|stone|wood] [--only Wall_Door,Fence]
```

One FBX per piece on a 2 m grid, all with one palette material, plus `Village.blend`, an example street with about 330,000 triangles. In a script `village.Kit(style, seed).house(3, 2, 2, "Inn")` builds a joined house of 3 x 2 cells and 2 floors. In Unity set grid snapping to 2 m and turn pieces in steps of 90 degrees. Tell the user that whole streets need static batching or LODs on phones.

## Fur

`beasts.make` adds it. For your own animal see the top of `fur.py`: `length` and `flow` say how long the hair is and where it points at each spot. Fur is one more mesh and one more material, cut out with alpha, so check it on the target phone.
