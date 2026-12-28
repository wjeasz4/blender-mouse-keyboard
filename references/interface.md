# Working in the open Blender window

Use this only when the user wants to watch, or to change something in the scene that is open right now. It needs computer use, it is many times slower than a build script, and the user cannot use the mouse or keyboard meanwhile. Tell them so first.

- Request access to Blender and take a screenshot. Note the mode, the file and the language.
- Save a copy with File > Save As before changing anything.
- Shortcuts go to the panel under the cursor, so move there first.
- Type numbers instead of dragging: `G` `Z` `1.5` `Enter`. Exact values also go into the `N` panel.
- Find commands with `F3`. Adjust the last one with `F9`.
- Wrong mode is the most common mistake. Check it at the top left.
- Take a screenshot every 2-3 operations. If an action fails twice, try another route.
- To show a background result, simply open the finished .blend in Blender.

# Shortcuts

These are Blender's default keys. The user may have changed them, and they can differ between versions. If one does not work, use the menu or `F3` search.

## View

| Action | Key |
|---|---|
| Front / side / top | Numpad `1` / `3` / `7` |
| Back / other side / bottom | `Ctrl` + the same key |
| Camera | Numpad `0` |
| Focus on selection | Numpad `.` |
| Show everything | `Home` |
| X-ray | `Alt+Z` |
| Shading menu (wireframe, solid, rendered) | `Z` |
| Enlarge / restore panel | `Ctrl+Space` |
| Sidebar | `N` |

Without a numpad, use View > Viewpoint.

## General

| Action | Key |
|---|---|
| Search commands | `F3` |
| Add | `Shift+A` |
| Move / rotate / scale | `G` / `R` / `S` |
| Lock to axis | `X`, `Y`, `Z` |
| Local axis | press the same axis key twice |
| Duplicate | `Shift+D` |
| Select all / deselect | `A` / `Alt+A` |
| Hide / unhide | `H` / `Alt+H` |
| Apply transforms | `Ctrl+A` |
| Undo / redo | `Ctrl+Z` / `Ctrl+Shift+Z` |

## Modeling (Edit Mode)

| Action | Key |
|---|---|
| Toggle Edit Mode | `Tab` |
| Vertex / edge / face | `1` / `2` / `3` |
| Extrude / inset | `E` / `I` |
| Loop cut / bevel | `Ctrl+R` / `Ctrl+B` |
| Select edge loop | `Alt` + left click |
| Knife | `K` |
| Fill face | `F` |
| Merge vertices | `M` |
| Separate selection | `P` |
| Recalculate normals outside | `Shift+N` |
| Unwrap UVs | `U` |

Cancelling an extrude with `Esc` can leave duplicate vertices. Press `Ctrl+Z` afterwards.

## Animation

| Action | Key |
|---|---|
| Pose Mode (armature selected) | `Ctrl+Tab` |
| Insert keyframe / keyframe menu | `I` / `K` |
| Play or stop | `Space` |
| Previous / next frame | Left / right arrow |
| Previous / next keyframe | Down / up arrow |
| Copy / paste pose | `Ctrl+C` / `Ctrl+V` |
| Paste pose mirrored | `Ctrl+Shift+V` |
| Interpolation (Dope Sheet, Graph Editor) | `T` |
| Handle type (Dope Sheet, Graph Editor) | `V` |
| Reset bone | `Alt+G`, `Alt+R`, `Alt+S` |
