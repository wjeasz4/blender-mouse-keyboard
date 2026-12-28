# Realistic humans

`scripts/human.py` builds clothed adults with the free MPFB extension: natural proportions, photo-based skin, eyes, teeth, hair, clothes, fingers and 52 face shapes. The skeleton is the one from `rig.humanoid`, so walk, run, idle, custom clips, `check` and the Unity importer work unchanged. For stylized people use `character.make` instead; do not mix the two styles in one scene.

## Setup, once per computer

```bash
python <skill>/scripts/setup_human.py --check
python <skill>/scripts/setup_human.py
```

It installs MPFB from extensions.blender.org and five asset packs from files.makehumancommunity.org, about 490 MB. **Ask the user before running it**, naming the size and the two sites. The packs are marked CC0, so characters made from them can be used in commercial games. MPFB itself is GPL, which covers the extension and not the characters. If a pack fails its checksum, its authors have updated it: tell the user instead of removing the check.

## Making someone

```python
import kit as k, rig as g, human as h
k.reset()
arm = h.make("Guard", gender="male", age=42, height=1.84, muscle=.65, weight=.55, race="caucasian", seed=3,
             beard="short", hair=("short02", "#3b2a1c"), eyes="brown", outfit="male_casualsuit05", shoes="shoes02", path="guard")
g.check(arm, g.idle(arm)); g.check(arm, g.walk(arm))
g.rest(arm); k.save("guard.blend"); k.export_fbx("guard.fbx")
```

Turn the user's words into numbers: "a big bearded man of 40" is `age=40, beard="short", muscle=.75, weight=.65, height=1.88`.

- `h.options()` prints every outfit, shoe, hair, skin, eye and face setting.
- `seed` gives a different, repeatable face. Try three or four seeds and choose; it is the cheapest way to a face that fits. `face={"nose-hump-incr": .5, "l-cheek-bones-incr": .6}` steers it. A setting starting with `l-` is copied to the right side.
- Grown hair, painted on the skin plus thin layers, follows the face shapes: beard `stubble`, `short`, `full`, `moustache`, and hair `buzz`. Prefer these to the beards in the packs, which look like modelled leaves.
- `race` can be a mix: `{"asian": .5, "caucasian": .5}`. `skin` overrides the automatic choice.
- Adults only, always clothed.
- Do not copy a real person's face from a photo unless it is the user's own and they ask for it, and then say it will only be a rough resemblance.

## Judging a face

The review sheet shows the whole body, where a face is 40 pixels high. Always render close-ups too: `h.expression(arm, "smile")` sets a face for a picture (`FACES` has smile, angry, sad, surprised, blink, talk; `{}` is neutral). Light from the side and slightly above, use an 85 mm lens and look at the front, a three-quarter view and the profile. Look for: dead or glowing eyes, beard edges, teeth poking through, hair like a helmet, skin through clothes.

## For phones

- `<name>_LOD0` has 35,000 to 53,000 triangles, `_LOD1` about 40 % and `_LOD2` about 13 % of that. Unity makes a LOD Group from the names. The face shapes exist only on LOD0.
- Use LOD0 for one or two people close to the camera. For crowds, delete LOD0 and use the others.
- `size=1024` makes textures four times lighter; good for anything not seen in close-up. A full beard adds about 16,000 triangles, a short one about 8,000.
- Three materials, five draw calls at LOD0.

## In Unity

The importer makes hair cut-out and links the maps. `unity/BlendsmithFace.cs` goes on the character: automatic blinking and eye movement, `mood`, `talking`, and a mouth that follows the loudness of an `AudioSource`. That is mouth movement, not lip reading of words. The shapes have ARKit names, so face capture and lip-sync tools that use those names can drive them.
