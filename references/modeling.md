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
| Shade variation | `vary(joined_object, [mat1, mat2, mat3])` |
| Rounded look | `shade(ob, angle)` |
| Merge | `join(name, parts)` |

Anything else is ordinary `bpy` and `bmesh`. For cutouts use a Boolean modifier with the EXACT solver and apply it. For organic one-piece shapes use a Skin or Subdivision modifier and apply it.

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

## Realistic materials

For non-flat styles unwrap with Smart UV Project, build procedural materials and bake them to textures in Cycles, because procedural nodes do not survive FBX export.
