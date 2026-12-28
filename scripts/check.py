"""Find defects that are easy to miss by eye. Read-only.

blender -b model.blend --python check.py -- [--max-tris 3000] [--ground]
--ground: every piece must connect to something that touches z = 0.
"""
import argparse
import math
import sys
from collections import defaultdict

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ap = argparse.ArgumentParser()
ap.add_argument("--max-tris", type=int, default=0)
ap.add_argument("--ground", action="store_true")
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
warn, dg = [], bpy.context.evaluated_depsgraph_get()
islands, total, mats = [], 0, set()

for ob in [o for o in bpy.context.scene.objects if o.type == "MESH" and not o.hide_render]:
    if any(abs(s - 1) > 1e-4 for s in ob.scale):
        warn.append(f"{ob.name}: scale is not applied {tuple(round(s, 3) for s in ob.scale)}")
    mats |= {m.name for m in ob.data.materials if m}
    if not any(ob.data.materials):
        warn.append(f"{ob.name}: no material")
    ev = ob.evaluated_get(dg)
    bm = bmesh.new()
    bm.from_mesh(ev.to_mesh())
    bm.transform(ob.matrix_world)
    total += sum(len(f.verts) - 2 for f in bm.faces)
    loose = sum(1 for v in bm.verts if not v.link_faces)
    zero = sum(1 for f in bm.faces if f.calc_area() < 1e-9)
    multi = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    for n, t in ((loose, "loose vertices"), (zero, "zero-area faces"), (multi, "edges shared by 3+ faces")):
        if n:
            warn.append(f"{ob.name}: {n} {t}")
    cut = {}
    for t in bm.calc_loop_triangles():                                # real triangles: a face with a bite taken out of it covers less than it seems
        cut.setdefault(t[0].face, []).append([q.vert for q in t])
    seen = set()
    for f0 in bm.faces:
        if f0 in seen:
            continue
        seen.add(f0)
        stack, faces = [f0], []
        while stack:
            f = stack.pop()
            faces.append(f)
            for v in f.verts:
                for g in v.link_faces:
                    if g not in seen:
                        seen.add(g)
                        stack.append(g)
        ids, vs, polys, tris = {}, [], [], []
        for f in faces:
            for v in f.verts:
                if v not in ids:
                    ids[v] = len(vs)
                    vs.append(v.co.copy())
            polys.append([ids[v] for v in f.verts])
            tris += [[ids[v] for v in t] for t in cut.get(f, ())]
        opened = sum(1 for f in faces for e in f.edges if len(e.link_faces) == 1)
        c = sum(vs, Vector()) / len(vs)
        vol = sum((p[0] - c).dot((p[i] - c).cross(p[i + 1] - c)) / 6
                  for q in polys for p in [[vs[k] for k in q]] for i in range(1, len(p) - 1))
        lo = Vector([min(v[i] for v in vs) for i in range(3)])
        hi = Vector([max(v[i] for v in vs) for i in range(3)])
        if not opened and vol < 0:
            warn.append(f"{ob.name}: inside-out piece near {tuple(round(x, 2) for x in c)}")
        m = ob.data.materials[faces[0].material_index] if any(ob.data.materials) else None
        islands.append(dict(mat=m.name if m else "?", layered=bool(ob.get("layered")), ob=ob.name, vs=vs, polys=polys, tris=tris, lo=lo, hi=hi, c=c, open=opened))
    bm.free()

layered = [i for i in islands if i["layered"]]
n = len(islands)
size = max(((max(i["hi"][k] for i in islands) - min(i["lo"][k] for i in islands)) for k in range(3)), default=1)
tol = size * 0.002
everything = islands
if layered:
    print(f"INFO {len(layered)} pieces of a realistic human: open, floating and flicker checks skipped, look at close-ups instead")
    islands = [i for i in islands if not i["layered"]]
    n = len(islands)
open_n = sum(1 for i in islands if i["open"])
if open_n:
    warn.append(f"{open_n} open piece(s): holes or single-sided planes are invisible from behind in Unity")


def near(p, q):
    if any(p["lo"][k] > q["hi"][k] + tol or q["lo"][k] > p["hi"][k] + tol for k in range(3)):
        return False
    for x, y in ((p, q), (q, p)):
        y.setdefault("bvh", BVHTree.FromPolygons(y["vs"], y["polys"]))
        for v in x["vs"]:
            hit, nrm, _, dist = y["bvh"].find_nearest(v)
            if hit and (dist <= tol or (not y["open"] and (v - hit).dot(nrm) < 0)):
                return True
    return bool(p["bvh"].overlap(q["bvh"]))


if a.ground:
    if n <= 1500:
        done = {i for i in range(n) if islands[i]["lo"].z <= tol}
        todo, rest = list(done), set(range(n)) - done
        while todo and rest:
            i = todo.pop()
            hit = {j for j in rest if near(islands[i], islands[j])}
            rest -= hit
            todo += hit
        for j in sorted(rest)[:12]:
            warn.append(f"{islands[j]['ob']}: FLOATING piece near {tuple(round(x, 2) for x in islands[j]['c'])}")
        if len(rest) > 12:
            warn.append(f"...and {len(rest) - 12} more floating pieces")
    else:
        warn.append(f"{n} separate pieces: floating check skipped")

# Coplanar overlapping faces that point the same way flicker in game.
planes = defaultdict(list)
for idx, i in enumerate(islands):
    for q in i["tris"]:
        p = [i["vs"][k] for k in q]
        nr = (p[1] - p[0]).cross(p[2] - p[0])
        if nr.length < 1e-9:
            continue
        nr.normalize()
        if nr.z < -0.99:  # undersides are never seen
            continue
        planes[(round(nr.x, 2) + 0.0, round(nr.y, 2) + 0.0, round(nr.z, 2) + 0.0, round(nr.dot(p[0]) / 0.001))].append((idx, p, nr))


def overlap(p, q, nr):
    u = nr.orthogonal().normalized()
    w = nr.cross(u)
    P, Q = [[(v.dot(u), v.dot(w)) for v in x] for x in (p, q)]
    for poly in (P, Q):
        for i in range(len(poly)):
            x1, y1 = poly[i]
            x2, y2 = poly[(i + 1) % len(poly)]
            ax, ay = y1 - y2, x2 - x1
            l = math.hypot(ax, ay)
            if l < 1e-9:
                continue
            s, t = [[(x * ax + y * ay) / l for x, y in z] for z in (P, Q)]
            if max(s) <= min(t) + tol or max(t) <= min(s) + tol:
                return False
    return True


bad = {}
for lst in planes.values():
    for x in range(len(lst)):
        for y in range(x + 1, len(lst)):
            if lst[x][0] != lst[y][0] and abs((sum(lst[y][1], Vector()) / 3 - lst[x][1][0]).dot(lst[x][2])) < 0.0008 and overlap(lst[x][1], lst[y][1], lst[x][2]):
                k = tuple(sorted(f"{q['ob']} ({q['mat']})" for q in (islands[lst[x][0]], islands[lst[y][0]])))
                bad.setdefault(k, []).append(tuple(round(v, 2) for v in lst[x][1][0]))
for (p, q), at in list(bad.items())[:10]:
    warn.append(f"FLICKER: {len(at)} coplanar overlap(s) between {p} and {q}, e.g. near {at[0]}")
if a.max_tris and total > a.max_tris:
    warn.append(f"{total} triangles is over the budget of {a.max_tris}")
dims = [round(max(i['hi'][k] for i in everything) - min(i['lo'][k] for i in everything), 2) for k in range(3)] if everything else []
print(f"STATS tris={total} pieces={len(everything)} materials={len(mats)} size_m={dims}")
print("\n".join("WARN " + w for w in warn) if warn else "CHECK OK")
