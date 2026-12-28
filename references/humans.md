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
             beard="short", hair=("crop", "#3b2a1c"), eyes="brown", outfit="male_casualsuit05", shoes="shoes02", path="guard")
g.check(arm, g.idle(arm)); g.check(arm, g.walk(arm))
g.rest(arm); k.save("guard.blend"); k.export_fbx("guard.fbx")
```

Turn the user's words into numbers: "a big bearded man of 40" is `age=40, beard="short", muscle=.75, weight=.65, height=1.88`.

- `h.options()` prints every outfit, shoe, hair, skin, eye and face setting.
- `seed` gives a different, repeatable face. Try three or four seeds and choose; it is the cheapest way to a face that fits. `face={"nose-hump-incr": .5, "l-cheek-bones-incr": .6}` steers it. A setting starting with `l-` is copied to the right side.
- Hair is grown lock by lock: `crop`, `messy`, `part`, `slick`, `curly`, `bob`, `long`, plus the very short `buzz`. Beards: `stubble`, `short`, `full`, `moustache`. Prefer these to the ready-made ones in the packs, which look like helmets. The packs are still useful for a ponytail (`ponytail01`), a braid (`braid01`) or an afro (`afro01`). A new haircut is one line in `hair.STYLES`.
- Tailored clothes: `outfit="knight"`, `"ranger"`, `"mage"`, `"soldier"`, `"villager"`, `"maid"`, `"king"`, `"ninja"` or `"astronaut"`, see below. Weapons and headgear: `gear.py` in `library.md`.
- `race` can be a mix: `{"asian": .5, "caucasian": .5}`. `skin` overrides the automatic choice.
- Adults only, always clothed.
- Do not copy a real person's face from a photo unless it is the user's own and they ask for it, and then say it will only be a rough resemblance.

## Fantasy clothes

```python
arm = h.make("Knight", outfit="knight", colors={"cape": "#1f3a6e", "cloth": "#1f3a6e", "trim": "#c0c4cc", "rust": .3}, path="knight")
```

`scripts/wardrobe.py` measures the body and builds the outfit around it, so any age, build and gender fits. Colors: `cloth`, `pants`, `metal`, `trim`, `leather`, `cape`; `rust` 0 to 1; `cape=None` leaves the cape out (the hood of ranger and mage uses its color, so give those a cape). The six others are in `scripts/outfits.py`; a new outfit is one function there, made of the same pieces: `shell` (cloth grown from the skin), `torso`, `limb`, `dome`, `skirt`, `foot`, `cape`, `cord`.

The cape is real cloth on a net of 9 by 6 bones (stylized or `mobile=True`: 7 by 4). Long skirts and robes (mage, maid, king, stylized `robe`) are a closed ring of 12 by 3 bones around the legs (8 by 3); a new outfit gets one with `t.skirt(..., live=True)`. Tunics have the same ring with 2 rows, the tabard of the knight with 3. Let the net start at the waist, above the hip joints (`rows` = 3 x bones + 1, or `live=(rows that stay on the hips, rows per bone)`): a net that starts lower lets a raised thigh come out above it. Hide trousers and shirt under a long skirt with `t.hide`. `unity_check.py` counts in every clip how often a leg cuts through the skirt; it should say 0. Hip-length jackets stay on the body. `rig.clip`, `rig.walk` and the ready-made clips call `rig.drape`, which simulates it over body and ground and takes 1 to 5 seconds per clip. If you key a clip by hand, call `g.drape(arm, action, wind=(0, 0, 0))` at the end. Every fantasy character has a fourth material, `<path>_Armor_baked`, and takes about 50 seconds to build because the armor is baked. Look at a raised knee and at the armpits: that is where cloth pokes through first.

## Judging a face

The review sheet shows the whole body, where a face is 40 pixels high. Always render close-ups too: `h.expression(arm, "smile")` sets a face for a picture (`FACES` has smile, angry, sad, surprised, blink, talk; `{}` is neutral). Light from the side and slightly above, use an 85 mm lens and look at the front, a three-quarter view and the profile. Look for: dead or glowing eyes, beard edges, teeth poking through, hair like a helmet, skin through clothes.

## For phones

- `mobile=True` is the version for phones: about 25,000 triangles up close, 9,000 and 4,000 farther away, 1024 px textures, still with all face shapes. Use it unless the user wants close-ups on a strong device.
- Without it, `<name>_LOD0` has 35,000 to 85,000 triangles, `_LOD1` about 40 % and `_LOD2` about 13 % of that. Unity makes a LOD Group from the names. The face shapes exist only on LOD0.
- Use LOD0 for one or two people close to the camera. For crowds, delete LOD0 and use the others.
- `size=1024` makes textures four times lighter; good for anything not seen in close-up. A full beard is about 9,000 triangles of single locks (3,000 with `mobile=True`), a short one about 8,000.
- Three materials, five draw calls at LOD0; fantasy clothes add one of each.

## In Unity

The importer makes hair cut-out and links the maps. With `unity/BlendsmithSkin.shader` in the project it also gives every `*_Skin_baked` material a skin shader (Built-in and URP): soft reddish shadow edges and two layers of shine; `_Depth` and `_Oil` tune it. `unity/BlendsmithFace.cs` goes on the character: automatic blinking and eye movement, `mood`, `talking`, and a mouth that follows the loudness of an `AudioSource`. That is mouth movement, not lip reading of words. The shapes have ARKit names, so face capture and lip-sync tools that use those names can drive them.
