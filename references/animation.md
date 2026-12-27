# Animation

Poses first, then transitions, then life. Do not do everything at once.

## 1. Setup

- Check the FPS in the Output panel (usually 30 for games).
- Switch to the Animation workspace.
- If the character has no armature, build one first and parent the model to it with Automatic Weights. Bone names must end in .L and .R, otherwise mirrored pasting will not work.
- Rotate each main bone a little to learn what each axis does, then press `Ctrl+Z`.
- If a knee bends the wrong way or the mesh breaks, fix the rig first. Animation cannot rescue a broken rig.
- Create and name a new action in the Action Editor. Do not overwrite an existing action.

## 2. Plan

Write a short table: frame, pose, which foot carries the weight.

Starting point for a 30 FPS walk cycle:

| Frame | Pose |
|---|---|
| 1 | Contact: front heel down, legs apart |
| 5 | Down: weight on the front leg, hips at their lowest |
| 9 | Passing: back leg moves forward |
| 13 | Up: hips at their highest |
| 17 | Opposite contact: mirror of frame 1 |
| 21, 25, 29 | Mirrors of frames 5, 9 and 13 |
| 33 | Same as frame 1 (the loop plays 1-32) |

Attack: wind-up (slow), strike (2-4 frames), short hold, recovery.

## 3. Key poses

1. Double-click the current frame field in the Timeline and type the frame.
2. Set the pose in this order: hips, spine, legs, arms, head, fingers. Rotate with numbers: `R` `X` `X` `25` `Enter`.
3. Select all bones with `A` and add a Location & Rotation keyframe from the `K` menu. If the rig also uses scale, choose Location, Rotation & Scale.
4. For mirrored poses: select all bones, press `Ctrl+C`, go to the new frame, press `Ctrl+Shift+V` and add a keyframe.
5. In the Dope Sheet, select all keyframes and press `T` > Constant.

Capture every pose: is the silhouette clear and the balance right? Show the poses to the user. Do not continue if they are not good.

## 4. Transitions

- In the Dope Sheet, select all keyframes, then `T` > Bezier and `V` > Auto Clamped.
- Do not use Linear except for steady mechanical motion.
- Add in-between poses that follow an arc for large movements.
- For loops, select the channels in the Graph Editor and use `Shift+E` > Make Cyclic.

## 5. Life

- The hips move first. The chest follows 1-2 frames later, the head and arms 2-4 frames later. Shift those bones' keyframes in the Dope Sheet with `G` `2` `Enter`. In loops, check for gaps at the start and end.
- Hips and shoulders rotate in opposite directions.
- Add a slight overshoot and settle to strikes and landings.
- Even a still pose needs a small breathing motion.

## 6. Review

Screenshots taken during playback are not enough. Stop and look at 8 or more evenly spaced frames from the front and side. Check every frame in fast sections.

- Does a planted foot slide or sink into the ground?
- Does a knee or elbow flip or pop?
- Do limbs pass through the body?
- Do the hands, feet and head follow smooth arcs?
- Is there a sense of weight?
- Does the loop jump at the end?

Write down problems with their frame numbers and fix them.

## 7. Unity

- File > Export > FBX. Turn Add Leaf Bones off and Bake Animation on.
- Keep every motion as a separate, clearly named action.
- If IK was used, check the baked result.

## Motion capture

For realistic walking, running, dancing or fighting, suggest a ready-made motion first. The user signs in and downloads the file. Then import it, clean up foot sliding and apply sections 5 and 6.
