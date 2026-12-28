---
name: blender-mouse-keyboard
description: "Creates, improves and animates 3D models in Blender, fast and in the background, while the user keeps using the PC. Use for any request to make or fix a 3D model, low-poly or game asset, character, building, prop, weapon, rig, walk or run cycle, attack, idle or Unity FBX, and when a result looks crude, blocky or robotic, even if Blender is not named. Can also operate an open Blender window with mouse and keyboard when the user asks for that."
---

# Blender: models and animation, built in the background

Write a Python build script, run it in Blender without a window, look at the rendered sheet, fix, repeat. One round takes seconds and never touches the user's mouse, keyboard or open Blender window.

Why results usually look bad: one attempt, nobody looked at it, no reference. The speed here exists to pay for more rounds of looking and fixing, so spend it on that.

Reply in the user's language, in plain words.

## Which file to read

| Job | Read |
|---|---|
| Any model | `references/modeling.md` |
| Rig or animation | also `references/animation.md` |
| User wants work done in their open Blender window | `references/interface.md` |

`examples/tower.py` and `examples/hero.py` are complete, tested build scripts. Read the closer one before writing the first script; copy its structure, not its design.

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

## Reading the results

- `WARN` lines are measured facts: floating or inside-out pieces, flickering faces, sliding feet, loop gaps. Fix every one, or tell the user why it stays.
- `CHECK OK` only means nothing is broken. Whether it looks good is decided by looking at the sheet.
- Clay shows form without color. If the clay view is dull, more color will not help.
- If the silhouette is not recognizable, go back to the blockout.

## Working on existing files

Never overwrite the user's .blend. Load it in a script with `bpy.ops.wm.open_mainfile`, change it and `k.save()` under a new name. Look at the original first with `review.py`. If the file is open in Blender with unsaved changes, those are not on disk: ask the user to save first.

## Limits

- Strong at: buildings, props, weapons, vehicles, environments, stylized and low-poly characters, mechanical and stylized motion.
- Weak at: realistic humans, faces, animals, cloth and free sculpting. Say so at the start and suggest adapting a ready-made model or motion capture. Check its license; the user handles accounts, payments and downloads.

## Delivery

State the file locations, triangle count, size, clip names and movement speeds, and the flaws that remain. Offer to open the .blend in Blender.
