# Modeling

## What separates good from crude

- **Three sizes of shape.** Big forms, medium forms (frames, trims, roof edges), small details (hinges, nails). Crude models have only the first. Aim for roughly 60/30/10 of visual attention.
- **Nothing is a plain box.** Give each part a taper, bevel, overhang or slight irregularity.
- **Real thickness.** Doors sit inside frames, roofs overhang walls, planks have gaps.
- **Parts interlock.** Sink each part 1-3 cm into its neighbour. Faces that merely touch flicker.
- **Exaggerate for style.** In stylized work make handles thicker, heads larger, roofs steeper than in reality.
- **Rest areas.** Cluster detail at focal points (door, face, blade) and leave other surfaces calm.
- **Controlled randomness.** Vary size, angle and shade of repeated pieces by 5-15 % with a fixed seed.

## Tools in `kit.py`

`loc` is the centre of the part's base. Rotations are degrees. The front faces -Y.

| Need | Call |
|---|---|
| Block, plank, stone | `box(name, size, loc, rot, m, bevel, taper=0.9)` |
| Column, wheel, barrel | `cyl(...)`; any turned profile: `lathe(name, [(radius, z), ...])` |
| Gable, blade, sign, arch | `prism(name, outline_xz, depth)`, with `arch_outline(w, h)` |
| Door or window surround | `frame(name, outer, inner, depth)`, then put the door inside it |
| Rope, pipe, branch, limb | `tube(name, points, r, r_end=...)` |
| Rock, bush, foliage | `blob(name, size, detail, rough, seed)` |
| Repeat around a circle | `ring(ob, count, radius, start=degrees)` |
| Copy, mirror, roughen | `copy`, `mirror_x`, `jitter` |
| Arm, tail, neck, horn, hair lock, root | `limb(name, [(x, y, z, radius), ...], m, flat=.5)` |
| Head, torso, boot, skirt, vase | `loft(name, [(x, y, z, half_w, half_d), ...], m, power=2.4, hollow=.01)` |
| Eye, rivet, knob, paw | `ball(name, size, loc)`; here `loc` is the centre |
| Tree crown, bush | `foliage(name, size, loc, [dark, mid, light])` |
| One continuous skin | `fuse(name, parts, voxel, smooth, tris)` |
| Painted light on rocks and leaves | `shade_top(ob, [dark, mid, light])` |
| Shade variation | `vary(joined_object, [mat1, mat2, mat3])` |
| Rounded look | `shade(ob, angle)` |
| Merge | `join(name, parts)` |

Anything else is ordinary `bpy` and `bmesh`. For cutouts use a Boolean modifier with the EXACT solver and apply it. For organic one-piece shapes use `fuse`.

## Color

- 3-5 main colors plus one accent. Give large surfaces 2-3 close shades.
- Separate neighbouring parts by brightness, not only hue. Squint at the sheet: do the parts still read?
- Avoid pure black, pure white and full saturation. Warm lights against cool shadows work well.
- `atlas()` turns every flat color into one material with a tiny palette texture, which means one draw call in Unity. Skip it if roughness, metal or painted textures matter.

## Budgets for mobile games (triangles)

Small prop 100-1,000. Building 500-3,000. Character 1,500-8,000. A showpiece can go higher. Bevels are the main cost: each beveled box is 44 triangles or more instead of 12. When over budget, remove bevels from small or hidden parts first, then lower `sides`.

## Review questions

- Is it recognizable from the silhouette alone, and at thumbnail size?
- Do proportions match the reference?
- Does any side look unfinished? Check back and top.
- Does it still look like stacked primitives? Where exactly?
- Is there one clear focal point?

## Organic shapes

Build the animal, creature or trunk from overlapping `limb` and `ball` parts, give each its color, then `fuse` them. The parts flow into each other and color borders become clean curves.

- `voxel` is the detail size: about 1/50 of the body length. Thin parts must be at least 3 voxels thick or they vanish.
- Keep eyes, nose, ears and horns separate so they stay crisp, and add them after fusing.
- Look at the clay view: muscles and joints should read as soft changes in thickness, not as sausages.

## Realistic materials

```python
import textures as x
oak, iron = x.wood("oak", "#8a5c36"), x.metal("iron", "#70737a", rust=.45)
...                                       # build parts with these materials
o = x.bake("Chest", parts, "chest", size=2048)     # replaces join and atlas
k.save("chest.blend"); k.export_fbx("chest.fbx")
```

Also `stone(moss=)`, `leather` and `cloth`. `bake` unwraps the model and writes color, normal and mask maps, because Blender's procedural materials do not survive export. The mask holds metallic in R and smoothness in A, as Unity's Standard and URP Lit shaders expect.

- Edge wear and dirt follow the geometry, so give parts real bevels with `segs=2`, `shade` them, and build real gaps between planks.
- Put a dark lining behind gaps, or daylight shows through.
- Size: 512 for a small prop, 1024 normally, 2048 for something seen close up. Baking 2048 takes about 15 seconds on a recent graphics card and much longer without one.
- For a whole tiling floor or terrain use a ready-made texture instead.
