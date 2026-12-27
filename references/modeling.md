# Modeling

Do not stack cubes and cylinders and call it done. Large shapes first, detail later.

## 1. Plan

Before starting, briefly write down:

- Real-world dimensions (meters) and main proportions.
- A parts list and how each part will be made.
- A palette of 3-5 colors.
- The 2-3 features that make the model recognizable.

If there is a reference image, switch to front view and add it with Add > Image > Reference.

## 2. Rough shape

- Add basic shapes with `Shift+A` and type their dimensions in the `N` panel.
- No detail and no materials yet.
- Look from the front, side and a three-quarter angle. Is the object recognizable from its silhouette?
- Show the user. Do not continue if the proportions are wrong.

## 3. Main form

| Object | Method |
|---|---|
| Symmetrical | Delete one half, add Mirror with Clipping on |
| Bottle, vase, round tower | Draw a profile, use the Screw modifier |
| Cable, pipe, branch | Add a curve, set Bevel Depth |
| Thin surface | Solidify |
| Repeating part | Array |
| Organic | Single mesh, extrude and loop cut, then Subdivision Surface |
| Hole or cutout | Boolean, then clean up |

Add modifiers from the blue wrench icon in the Properties panel. First apply scale in Object Mode with `Ctrl+A` > Scale, otherwise Bevel and Solidify will be uneven.

## 4. Detail

- Bevel the edges of hard surfaces (usually 2-3 segments). Use less in very low-poly styles.
- Concentrate detail at focal points and leave some surfaces plain.
- Give natural objects small variations in tilt, size and spacing.
- Give doors, leaves, cloth and roofs real thickness.
- For smooth surfaces, right-click > Shade Smooth or Shade Auto Smooth.

## 5. Materials and light

- Use Principled BSDF. Vary Roughness between materials. Metallic is usually 0 or 1.
- Avoid pure black, pure white and oversaturated colors.
- Set up a neutral floor and simple lighting for review.

## 6. Review

Look from the front, side, back, top and a three-quarter angle. Also capture a wireframe view.

- Do the proportions match the reference?
- Are any parts floating or intersecting by mistake?
- Are there dark patches, flipped normals or flickering surfaces?
- Does it still look like stacked cubes?
- Were the back and underside forgotten?

## 7. Cleanup and Unity

- In Edit Mode: `A`, `M` > By Distance, then `Shift+N`.
- Put the origin somewhere sensible (for characters, on the ground between the feet).
- Give objects and materials clear names.
- For characters that will move, use at least 3 edge loops around each joint.
- Check the triangle count with Overlays > Statistics. Rough starting points for mobile: small prop 100-1,000, building 500-3,000, character 1,500-8,000. Stay at the low end if many units are on screen.
- Unwrap UVs. Procedural materials do not transfer through FBX, so bake them to textures or use flat colors.
- File > Export > FBX.
