# blender-mouse-keyboard

A Claude skill for **3D modeling** and **animation** in Blender, using the mouse and keyboard instead of Python scripts.

> Status: first version. Not yet tested on a real Blender project.

## What it does

- Works in the Blender interface: clicks, uses shortcuts and types exact values.
- Goes step by step: plan, rough shape or key poses, detail, review.
- Looks at screenshots after every stage, finds problems and fixes them.
- Prepares the result for Unity (FBX).

## Requirements

- Blender
- Claude with computer use

## Installation

**Claude app:** Zip this folder, including `SKILL.md`, and upload it as a skill.

**Claude Code:**

```bash
git clone https://github.com/wjeasz4/blender-mouse-keyboard ~/.claude/skills/blender-mouse-keyboard
```

## Example prompts

- "Make a low-poly tower in the style of this image, using mouse and keyboard."
- "Make a 30 FPS walk cycle for this character."
- "This animation looks robotic. Fix it."

## Limitations

- Slower than Python scripting.
- Weak at realistic humans, faces and animals. Editing a ready-made model or motion capture works better for these.
- Do not touch the mouse or keyboard while the skill is working.

## Files

| File | Contents |
|---|---|
| `SKILL.md` | Main instructions |
| `references/modeling.md` | Modeling stages |
| `references/animation.md` | Animation stages |
| `references/shortcuts.md` | Blender shortcuts |
