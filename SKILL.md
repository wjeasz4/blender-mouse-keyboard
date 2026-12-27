---
name: blender-mouse-keyboard
description: "Creates and fixes 3D models and animations in Blender using mouse and keyboard. Use for characters, buildings, props, walk cycles, attacks, idles and camera moves, or when a result looks crude or robotic."
---

# Blender: modeling and animation with mouse and keyboard

Use Blender through its interface, like a person would. This skill needs computer use (screenshots, clicks, key presses). If it is not available, tell the user and stop. Do not switch to Python or Blender MCP without the user's permission. If a job would take very long through the interface, say so and let the user choose.

Core rule: do, look, fix. Never call a stage done without looking at a screenshot.

Reply in the user's language, in plain words, one stage at a time.

## Which file to read

- Every job: `references/shortcuts.md`
- Modeling: `references/modeling.md`
- Animation: `references/animation.md`
- If both are needed, finish the model first, then build the rig, then animate.

## Getting started

1. Request screen access to Blender. Ask the user not to touch the mouse or keyboard while you work.
2. Take a screenshot. Note the version, open file, mode and panels.
3. If the open file contains work, save a copy under a new name with File > Save As. Do not delete the user's objects or overwrite the original file.
4. Check the interface language. If menus are not in English, find the matching names on screen.
5. If something is missing, ask in a single question: what to make, which style, where it will be used, and whether there is a reference image.

## Using the interface reliably

- Shortcuts go to the panel under the cursor. Move the cursor over the right panel before pressing a key.
- Do not drag by eye. Type numbers: `G` `Z` `1.5` `Enter`.
- For exact location, rotation and scale, double-click the fields in the `N` panel, type the value and press `Enter`.
- If you cannot find a command, search for it with `F3`. This is faster than hunting through menus.
- Adjust the last operation in the bottom-left panel or with `F9`.
- Do not work in a tiny panel: hover over it and press `Ctrl+Space` to enlarge it. Press it again when done.
- Confirm small targets in a zoomed screenshot before clicking.
- Being in the wrong mode is the most common mistake. Check the mode at the top left: Object, Edit or Pose.
- Take a screenshot every 2-3 operations. If something is wrong, press `Ctrl+Z` right away.
- If the same action fails twice, stop repeating it and try another route through the menus.
- Save the copy with `Ctrl+S` after every stage.

## Quality loop

After every stage:

1. Capture it: several angles for a model, several frames for an animation.
2. Write down the 3 most important problems.
3. Fix them and look again from the same angles or frames.
4. Do at most 3 rounds. If problems remain, say so plainly and suggest a ready-made model or motion.

## Limits

- Freehand sculpting and realistic humans, faces and animals come out weak with this method. Say so at the start and suggest editing a ready-made model or motion capture.
- Check the license of ready-made files. The user handles account creation, payments and passwords. Ask before downloading files.

## Delivery

Save under a new name. Briefly state what was done, where the file is and which flaws remain.
