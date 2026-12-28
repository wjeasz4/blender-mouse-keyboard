---
name: blendsmith
description: "Creates, improves and animates 3D models in Blender, fast and in the background, while the user keeps using the PC, and can test them in Unity. Use for any request to make or fix a 3D model, low-poly or game asset, character, crowd, realistic human, knight or face, hair, armor, clothes, cape, facial expression, animal, horse and rider, dragon, monster, fur, vehicle, car, ship, plane, tree, building, village, prop, weapon, matching a photo, realistic or textured material, rig, walk or run cycle, attack, idle or Unity FBX, and when a result looks crude, blocky or robotic, even if Blender is not named. Can also operate an open Blender window with mouse and keyboard when the user asks for that."
---

# Blender: models and animation, built in the background

Write a Python build script, run it in Blender without a window, look at the rendered sheet, fix, repeat. One round takes seconds and never touches the user's mouse, keyboard or open Blender window.

Why results usually look bad: one attempt, nobody looked at it, no reference. The speed here exists to pay for more rounds of looking and fixing, so spend it on that.

Reply in the user's language, in plain words.

## Which file to read

| Job | Read |
|---|---|
| Any model | `references/modeling.md` |
| Weapon, helmet, animal, creature, rider, vehicle, village, crowd | first `references/library.md`: it is probably already made |
| Realistic person, face or expression | `references/humans.md` |
| Rig or animation | also `references/animation.md` |
| User wants work done in their open Blender window | `references/interface.md` |

Complete, tested build scripts. Read the closest one before writing the first script; copy its structure, not its design.

| Example | Shows |
|---|---|
| `examples/tower.py` | Building from many parts, one palette texture |
| `examples/party.py` | Three finished characters from `character.make`: ranger, knight, wizard |
| `examples/human.py` | Four realistic people from `human.make`, with face shapes and detail levels |
| `examples/fantasy.py` | Realistic knight, ranger and mage: tailored armor and cape, all ready-made clips, light version for phones |
| `examples/costumes.py` | Soldier, villager, maid, king, ninja, astronaut with headgear and recorded motions |
| `examples/bestiary.py` | Wolf, bear, horse, eagle, dragon, skeleton, orc |
| `examples/rider.py` | Knight on a horse, clips that fit together |
| `examples/garage.py` | Car, truck, plane, ship with moving parts |
| `examples/hero.py` | Blocky character from rigid parts, custom attack clip |
| `examples/fox.py` | Animal: parts fused into one skin, four-legged rig, walk, trot, gallop |
| `examples/nature.py` | Trees, fir, bush, rocks |
| `examples/chest.py` | Realistic wood and metal baked to color, normal and mask maps |

## Workflow

1. **Brief.** Settle what it is, the style, where it is used and the size in meters. If the user gave a reference image, study it and list proportions, colors and the 3 features that make it recognizable. If something essential is missing, ask one question; otherwise choose sensibly and say what you chose.
2. **Blockout.** Write `build_<name>.py` in the user's project folder with the big shapes only. Run it and judge the silhouette. Fixing proportions now is cheap; after detailing it is not.
3. **Detail.** Add secondary shapes, then small details, bevels and color variation.
4. **Review loop.** After every run, open the PNG sheets and look. Write down the 3 worst problems, fix them in the script, run again. Do at least 2 rounds and usually no more than 5. Stop when what is left is taste.
5. **Deliver.** Export, and show the user the final sheet.

Keep one build script and edit it, instead of patching the .blend. Any part can then be changed later and rebuilt in seconds.

## Running

```bash
python <skill>/scripts/make.py build_tower.py --ground --max-tris 5000
```

This builds, then checks and renders in parallel. It prints problems as `WARN` lines and writes `<name>_review.png` (3/4, front, side, back, rear 3/4, top, clay, silhouette) and one sheet per animation clip. It finds Blender by itself, or uses the `BLENDER` environment variable. Without Python, run the same steps with `blender -b --factory-startup --python build_tower.py`, then `scripts/check.py` and `scripts/review.py` as described at the top of each file.

Run at most two builds at the same time. Each one starts several Blender processes, and more than that fills the graphics memory and stalls the whole PC.

To be quick: `--views hero,front` during blockout, `--clips Walk` when only one clip changed, and `review.py --focus OBJECT` for a close look at one part.

A build script starts and ends like this:

```python
import sys; sys.path.insert(0, r"<skill>/scripts")
import kit as k            # and: import rig as g
k.reset()
...
body = k.join("Tower", parts)
k.save("tower.blend")      # editable version, before the palette is baked
k.atlas([body], "tower_palette.png")
k.export_fbx("tower.fbx")
```

## Matching a photo or drawing

When the user gives a picture of the thing to build, look at it yourself first, build, then measure:

```bash
python <skill>/scripts/compare.py photo.jpg model.blend --outline "120,400 300,80 640,90 800,410 ..."
```

`--outline` are 15 to 40 points around the subject, in pixels, that you read off the photo. On a plain background leave it out. The script finds the camera angle, writes `<model>_compare.png` (photo, model, both outlines, difference) and prints `MATCH` and `DIFF` lines that say what is too wide, too low or missing. Fix the largest one, run again, and stop around 90 to 95. Check the red line on the sheet first: if it does not follow the subject, the numbers mean nothing. It measures outline, proportion and main colors, not detail; judge the detail yourself.

## Testing in Unity

When the model is for Unity and Unity is installed, finish with:

```bash
python <skill>/scripts/unity_check.py hero.fbx [--urp]
```

It imports the FBX into a small throwaway project in the temp folder, never the user's own project, and writes `hero_unity.png`. Look at it, and read the lines: size, textures, avatar, loops, and the planted foot speed, which must match the `SPEED` from the build. Use `--urp` if the user's project uses URP. Each of the two projects takes 2 to 4 minutes the first time and well under a minute later, so run it in the background and only when the model is otherwise finished.

## Reading the results

- `WARN` lines are measured facts: floating or inside-out pieces, flickering faces, sliding feet, loop gaps. Fix every one, or tell the user why it stays.
- `CHECK OK` only means nothing is broken. Whether it looks good is decided by looking at the sheet.
- Clay shows form without color. If the clay view is dull, more color will not help.
- If the silhouette is not recognizable, go back to the blockout.

## Working on existing files

Never overwrite the user's .blend. Load it in a script with `bpy.ops.wm.open_mainfile`, change it and `k.save()` under a new name. Look at the original first with `review.py`. If the file is open in Blender with unsaved changes, those are not on disk: ask the user to save first.

## Limits

- Strong at: buildings, props, weapons, vehicles, environments, stylized characters and crowds, animals and creatures, trees and rocks, textured hard-surface props, recorded human motion from the library.
- Good at, after a one-time setup: realistic adult humans at game quality, in modern or fantasy clothes (`references/humans.md`).
- Weak at: film-quality people, a likeness of a specific person, close-up animal fur, loose robes and skirts (capes are real cloth), accurate lip sync, and acting that is not in the motion library. Say so at the start and suggest a ready-made model or motion capture. Check its license; the user handles accounts, payments and downloads.

## Delivery

State the file locations, triangle count, size, clip names and movement speeds, and the flaws that remain. Offer to open the .blend in Blender.

For Unity, tell the user to copy the FBX **together with** the files of the same name beside it (`_palette.png`, or every `_color`, `_normal` and `_mask.png`, and `_clips.txt`) into a folder called `BlenderModels`, and offer `unity/BlenderModelsImporter.cs` for an `Editor` folder: it sets up the rig, loops and textures automatically. For realistic humans also offer `unity/BlendsmithFace.cs` (blinking, moods, talking) and `unity/BlendsmithSkin.shader` (skin that does not look like plastic; the importer assigns it), for capes and long hair `unity/BlendsmithSway.cs` (moves with speed and wind), and for vehicles `unity/BlendsmithVehicle.cs`. These go on the object and anywhere outside an `Editor` folder. Without the importer they have to do the steps in `references/animation.md` by hand. Ask before changing anything in their project.
