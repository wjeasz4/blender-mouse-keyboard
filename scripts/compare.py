"""Put a reference picture and the model side by side and measure how they differ.

    python compare.py photo.jpg model.blend                      # finds the camera angle by itself
    python compare.py photo.jpg model.blend --view side          # front, side (left side), right, back, top, or --yaw 30 --pitch 10
    python compare.py photo.jpg model.blend --box 120,40,800,900 # where the subject is, in pixels of the photo
    python compare.py photo.jpg model.blend --outline "120,400 300,80 640,90 800,410"   # corner points around the subject, in pixels:
                                                                 # look at the photo and give 15-40 points. Best for busy backgrounds
    python compare.py photo.jpg model.blend --mask mask.png      # white = subject; a PNG with transparency needs nothing

Writes <model>_compare.png: photo, model from the same angle, both outlines on top of each other (red photo, blue model),
and the difference (red = missing on the model, blue = too much). Prints MATCH (0-100, overlap of the outlines) and DIFF
lines with what to change, in percent of the height. It compares outline, proportions and main colors, not fine detail:
look at the sheet for the rest. The photo stays on this computer.
"""
import math
import os
import subprocess
import sys

VIEWS = {"front": (0, 0), "side": (90, 0), "right": (-90, 0), "back": (180, 0), "top": (0, 89)}


def options(argv):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("photo")
    ap.add_argument("model")
    ap.add_argument("--view", default="", choices=["", *VIEWS])
    ap.add_argument("--yaw", type=float)
    ap.add_argument("--pitch", type=float)
    ap.add_argument("--box", default="")
    ap.add_argument("--mask", default="")
    ap.add_argument("--outline", default="")
    ap.add_argument("--only", default="", help="names of the objects to compare, with commas")
    ap.add_argument("--action", default="")
    ap.add_argument("--frame", type=int, default=1)
    ap.add_argument("--out", default="")
    return ap.parse_args(argv)


try:
    import bpy
    import numpy as np
    from mathutils import Matrix, Vector
except ImportError:
    a = options(sys.argv[1:])
    sys.argv = [sys.argv[0], "-"]
    HERE = os.path.dirname(os.path.abspath(__file__))
    import glob
    import shutil
    found = [os.environ.get("BLENDER"), shutil.which("blender")]
    for p in (r"C:\Program Files\Blender Foundation\Blender *\blender.exe", "/Applications/Blender.app/Contents/MacOS/Blender", "/usr/share/blender*/blender"):
        found += sorted(glob.glob(p), reverse=True)
    exe = next((f for f in found if f and os.path.exists(f)), None) or sys.exit("Blender was not found. Set the BLENDER environment variable.")
    more = []
    for n, v in vars(a).items():
        if n not in ("photo", "model") and v not in ("", None):
            more.append(f"--{n}={os.path.abspath(v) if n in ('mask', 'out') else v}")
    q = subprocess.run([exe, "-b", "--factory-startup", os.path.abspath(a.model), "--python-exit-code", "1", "--python", os.path.abspath(__file__), "--", os.path.abspath(a.photo), os.path.abspath(a.model), *more], capture_output=True, text=True, encoding="utf-8", errors="replace")
    print("\n".join(ln for ln in q.stdout.splitlines() + q.stderr.splitlines() if ln.startswith(("MATCH", "DIFF", "ANGLE", "SHEET", "WARN ", "INFO", "COLOR")) or "Error" in ln))
    sys.exit(q.returncode)

N = 220                                                       # working size of the masks


# ---------- pictures ----------

def load(path):
    im = bpy.data.images.load(path)
    w, h = im.size
    px = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(px)
    return px.reshape(h, w, 4)[::-1].copy()                   # first row = top


def resize(im, w, h):
    """Area average when shrinking, nearest when growing."""
    H, W = im.shape[:2]
    if w >= W or h >= H:
        return im[np.clip((np.arange(h) + .5) * H / h, 0, H - 1).astype(int)][:, np.clip((np.arange(w) + .5) * W / w, 0, W - 1).astype(int)]
    ys, xs = (np.arange(h + 1) * H / h).astype(int), (np.arange(w + 1) * W / w).astype(int)
    f = im.astype(np.float64)
    f = np.add.reduceat(f, ys[:-1], 0)
    f = np.add.reduceat(f, xs[:-1], 1)
    n = np.diff(ys)[:, None] * np.diff(xs)[None]
    return (f / (n[..., None] if f.ndim == 3 else n)).astype(np.float32)


def blur(m, r):
    for ax in (0, 1):
        p = np.pad(m, [(r + 1, r) if i == ax else (0, 0) for i in range(m.ndim)], mode="edge")
        c = np.cumsum(p, ax)
        n = m.shape[ax]
        m = (np.take(c, np.arange(2 * r + 1, n + 2 * r + 1), ax) - np.take(c, np.arange(0, n), ax)) / (2 * r + 1)
    return m


def largest(m, fill=True):
    """Biggest connected piece, holes smaller than 2 % closed."""
    def parts(b):
        lab, n, sizes = np.zeros(b.shape, int), 0, [0]
        for y, x in zip(*np.nonzero(b)):
            if lab[y, x]:
                continue
            n += 1
            st, c = [(y, x)], 0
            lab[y, x] = n
            while st:
                i, j = st.pop()
                c += 1
                for u, v in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                    if 0 <= u < b.shape[0] and 0 <= v < b.shape[1] and b[u, v] and not lab[u, v]:
                        lab[u, v] = n
                        st.append((u, v))
            sizes.append(c)
        return lab, np.array(sizes)
    lab, s = parts(m)
    if len(s) < 2:
        return m
    main_ = int(np.argmax(s))
    rim = set(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    out = np.isin(lab, [i for i in range(1, len(s)) if i == main_ or (s[i] > .05 * s[main_] and i not in rim)])
    if fill:
        lab, s = parts(~out)
        small = [i for i in range(1, len(s)) if s[i] < .02 * out.sum()]
        out |= np.isin(lab, small)
    return out


def polygon(pts, w, h):
    """Filled outline, first row = top."""
    y, x = np.mgrid[0:h, 0:w] + .5
    m = np.zeros((h, w), bool)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        if y0 != y1:
            m ^= ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
    return m


def subject(im, box):
    """Mask of the subject: transparency if there is some, else what does not look like the rim of the picture."""
    H, W = im.shape[:2]
    k_ = 260 / max(H, W)
    w, h = max(8, round(W * k_)), max(8, round(H * k_))
    s = resize(im, w, h)
    if s[..., 3].min() < .5:
        return s[..., 3] > .5, w, h
    rgb = np.clip(s[..., :3], 0, 1)
    inside = np.ones((h, w), bool)
    if box:
        x0, y0, x1, y1 = (int(round(v * k_)) for v in box)
        inside[:] = False
        inside[y0:y1, x0:x1] = True
    e = max(2, round(.035 * min(w, h)))
    rim = np.zeros((h, w), bool)
    rim[:e], rim[-e:], rim[:, :e], rim[:, -e:] = True, True, True, True
    if box:
        rim = ~inside
        rim[:2], rim[-2:], rim[:, :2], rim[:, -2:] = True, True, True, True
    # color against a smooth backdrop first, then color statistics of both sides, a few rounds
    yy, xx = np.mgrid[0:h, 0:w]
    A = np.stack([np.ones(h * w), xx.ravel() / w, yy.ravel() / h, (xx.ravel() / w) ** 2, (yy.ravel() / h) ** 2, xx.ravel() * yy.ravel() / w / h], 1)
    keep = rim.ravel().copy()
    for _ in range(4):
        c = np.linalg.lstsq(A[keep], rgb.reshape(-1, 3)[keep], rcond=None)[0]
        d = np.linalg.norm(rgb.reshape(-1, 3) - A @ c, axis=1)
        keep = rim.ravel() & (d < max(.04, np.percentile(d[rim.ravel()], 80)))
    d = d.reshape(h, w)
    fg = (d > max(.09, 2.2 * np.percentile(d[rim], 70))) & inside
    q = (np.clip(rgb, 0, .999) * 12).astype(int)
    key = q[..., 0] * 144 + q[..., 1] * 12 + q[..., 2]

    def hist(m):
        c = np.bincount(key[m], minlength=1728).reshape(12, 12, 12).astype(float)
        for ax in range(3):
            c = c + .5 * (np.roll(c, 1, ax) + np.roll(c, -1, ax))
        return ((c + .02) / (c.sum() + 35)).ravel()
    simple = np.percentile(d[rim], 70) < .035                 # a plain backdrop needs no guessing
    for _ in range(0 if simple else 6):
        if not fg.any():
            break
        p = np.log(hist(fg)[key]) - np.log(hist(~fg | rim)[key])
        p = blur(np.clip(p, -4, 4), 2) + (blur(fg.astype(float), 5) - .45) * 2
        fg = (p > 0) & inside & ~(rim & (p < 2))
    return largest(fg), w, h


def crop(m):
    y, x = np.nonzero(m.any(1))[0], np.nonzero(m.any(0))[0]
    return y[0], y[-1] + 1, x[0], x[-1] + 1


def norm(m, n=N):
    """Mask scaled so its height fills n rows, centred by its box in an n x 3n field."""
    y0, y1, x0, x1 = crop(m)
    s = n / (y1 - y0)
    w = min(3 * n, max(1, round((x1 - x0) * s)))
    r = resize(m[y0:y1, x0:x1].astype(np.float32), w, n) > .5
    out = np.zeros((n, 3 * n), bool)
    a = (3 * n - w) // 2
    out[:, a:a + w] = r
    return out


def iou(a, b):
    return (a & b).sum() / max(1, (a | b).sum())


def moved(m, s, dx, dy):
    """The mask scaled by s around the middle and shifted, in parts of the height."""
    n, w = m.shape
    y, x = ((np.arange(n) + .5) / n - .5 - dy) / s + .5, ((np.arange(w) + .5 - w / 2) / n - dx) / s
    Y, X = np.floor(y * n).astype(int), np.floor(x * n + w / 2).astype(int)
    out = np.zeros_like(m)
    a, b = (Y >= 0) & (Y < n), (X >= 0) & (X < w)
    out[np.ix_(a, b)] = m[np.ix_(Y[a], X[b])]
    return out


def align(A, B):
    """Scale and shift for the model that overlap best, so that one wrong part does not move all the others."""
    pad_ = lambda m: np.pad(m, ((N // 4, N // 4), (0, 0)))
    A, B = pad_(A), pad_(B)
    f = lambda c: iou(A, moved(B, *c)) - .02 * abs(c[0] - 1)
    cur, step = (1.0, 0.0, 0.0), .06
    best = f(cur)
    while step > .003:
        c = [(cur[0] + i * step, cur[1] + j * step * .5, cur[2] + l * step * .5) for i in (-1, 0, 1) for j in (-1, 0, 1) for l in (-1, 0, 1)]
        q = max(c, key=f)
        v = f(q)
        if v > best + 1e-5:
            cur, best = q, v
        else:
            step /= 2
    k_ = A.shape[0] / N                                         # shifts were in parts of the padded height
    return cur[0], cur[1] * k_, cur[2] * k_


# ---------- model ----------

def cloud(obs, n=70000):
    """Points spread evenly over the surface."""
    dg = bpy.context.evaluated_depsgraph_get()
    T = []
    for o in obs:
        e = o.evaluated_get(dg)
        m = e.to_mesh()
        m.calc_loop_triangles()
        v = np.empty(len(m.vertices) * 3, np.float32)
        m.vertices.foreach_get("co", v)
        t = np.empty(len(m.loop_triangles) * 3, np.int32)
        m.loop_triangles.foreach_get("vertices", t)
        M = np.array(e.matrix_world)
        v = v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        T.append(v[t.reshape(-1, 3)])
        e.to_mesh_clear()
    T = np.concatenate(T)
    ar = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1)
    r = np.random.default_rng(1)
    i = r.choice(len(T), n, p=ar / ar.sum())
    u, w = r.random((2, n))
    f = u + w > 1
    u[f], w[f] = 1 - u[f], 1 - w[f]
    return T[i, 0] + (T[i, 1] - T[i, 0]) * u[:, None] + (T[i, 2] - T[i, 0]) * w[:, None], T.reshape(-1, 3)


def axes(yaw, pitch, roll=0.0):
    """Camera right, up and backward (towards the camera). yaw 0 = front (-Y), 90 = the model's left (+X)."""
    y, p, r = (math.radians(v) for v in (yaw, pitch, roll))
    back = np.array([math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p)])
    right = np.array([math.cos(y), math.sin(y), 0])
    up = np.cross(back, right)
    return right * math.cos(r) + up * math.sin(r), up * math.cos(r) - right * math.sin(r), back


def project(P, mid, rad, yaw, pitch, dist):
    r, u, b = axes(yaw, pitch)
    q = P - mid
    k_ = 1 / np.maximum(.05, 1 - (q @ b) / (rad * dist))
    return (q @ r) * k_, (q @ u) * k_


def splat(P, mid, rad, yaw, pitch, dist, n):
    x, y = project(P, mid, rad, yaw, pitch, dist)
    s = (n - 1) / max(1e-6, y.max() - y.min())
    X, Y = np.round((x - (x.max() + x.min()) / 2) * s + 1.5 * n).astype(int), np.round((y.max() - y) * s).astype(int)
    m = np.zeros((n, 3 * n), bool)
    ok = (X >= 0) & (X < 3 * n)
    m[Y[ok], X[ok]] = True
    p = np.pad(m, 1)                                          # close pinholes
    g = p[1:-1, 1:-1] | (p[:-2, 1:-1] & p[2:, 1:-1]) | (p[1:-1, :-2] & p[1:-1, 2:])
    return g


def find_angle(P, mid, rad, want, a):
    n = 72
    W = norm(want, n)
    fixed = VIEWS.get(a.view)
    if a.yaw is not None or a.pitch is not None:
        fixed = (a.yaw or 0, a.pitch or 0)
    Q = P[:26000]
    if fixed:
        d = max((3, 5, 9, 40), key=lambda d: iou(splat(Q, mid, rad, *fixed, d, n), W))
        return (*fixed, d)
    best = []
    for pitch in (-12, 0, 12, 26, 45):
        for yaw in range(-180, 180, 12):
            best.append((iou(splat(Q, mid, rad, yaw, pitch, 6, n), W), yaw, pitch, 6))
    best.sort(reverse=True)
    top = []
    for sc_, yaw, pitch, d in best[:5]:
        cur, step = (sc_, yaw, pitch, d), 8.0
        while step > .7:
            c = [cur] + [(iou(splat(Q, mid, rad, y, p, q, n), W), y, p, q) for y, p, q in
                         ((cur[1] + step, cur[2], cur[3]), (cur[1] - step, cur[2], cur[3]), (cur[1], min(89, cur[2] + step), cur[3]), (cur[1], max(-60, cur[2] - step), cur[3]), (cur[1], cur[2], cur[3] * 1.5), (cur[1], cur[2], max(2.2, cur[3] / 1.4)))]
            new = max(c)
            if new[0] <= cur[0] + 1e-5:
                step /= 2
            cur = new
        top.append(cur)
    top.sort(reverse=True)
    mir = [t for t in top[1:] if abs((t[1] - top[0][1] + 180) % 360 - 180) > 25 and top[0][0] - t[0] < .012]
    if mir:
        print(f"WARN the outline fits almost as well from yaw {mir[0][1]:.0f} pitch {mir[0][2]:.0f}: check the sheet, set --yaw and --pitch if the wrong side is shown")
    return top[0][1:]


def render(mid, rad, yaw, pitch, dist, P, aspect):
    sc = bpy.context.scene
    r, u, b = axes(yaw, pitch)
    cam = bpy.data.objects.new("compare", bpy.data.cameras.new("compare"))
    sc.collection.objects.link(cam)
    D = rad * dist
    cam.matrix_world = Matrix((*zip(r, u, b),)).to_4x4()
    cam.location = Vector(mid + b * D)
    x, y = project(P, mid, rad, yaw, pitch, dist)
    cx, cy = (x.max() + x.min()) / 2, (y.max() + y.min()) / 2
    w, h = (x.max() - x.min()) * 1.06, (y.max() - y.min()) * 1.06
    size = max(w, h)
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = round(900 * w / size), round(900 * h / size), 100
    cd = cam.data
    cd.sensor_fit, cd.sensor_width = ("HORIZONTAL" if w >= h else "VERTICAL"), 36
    cd.sensor_height = 36
    cd.lens = 36 * D / size
    cd.shift_x, cd.shift_y = cx / size, cy / size
    cd.clip_start, cd.clip_end = D * .01, D * 10
    for o in list(sc.objects):
        if o.type == "LIGHT":
            o.hide_render = True
    for rot, e in (((-.5, .5, -1.0), 3.2), ((.9, .3, -.6), 1.1)):
        d = r * rot[0] - u * rot[1] + b * rot[2]                # light comes from the upper left of the picture
        L = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
        L.data.energy, L.data.angle = e, .2
        L.rotation_euler = Vector(-d if rot[2] > 0 else d).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(L)
    wd = bpy.data.worlds.new("w")
    wd.use_nodes = True
    wd.node_tree.nodes["Background"].inputs[0].default_value = (.5, .53, .58, 1)
    sc.world, sc.camera = wd, cam
    sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in type(sc.render).bl_rna.properties["engine"].enum_items else "BLENDER_EEVEE_NEXT"
    sc.render.film_transparent, sc.view_settings.view_transform = True, "Standard"
    import tempfile
    f = os.path.join(tempfile.mkdtemp(), "m.png")
    sc.render.image_settings.file_format, sc.render.image_settings.color_mode = "PNG", "RGBA"
    sc.render.filepath = f
    bpy.ops.render.render(write_still=True)
    im = load(f)
    os.remove(f)
    return im


# ---------- the comparison ----------

def edge(m, t=2):
    p = np.pad(m, t)
    e = np.zeros_like(m)
    for dy in range(-t, t + 1):
        for dx in range(-t, t + 1):
            e |= p[t + dy:t + dy + m.shape[0], t + dx:t + dx + m.shape[1]] != m
    return e & ~(~m & False)


def spans(m):
    """Left and right border of every row, in rows of the height, from the centre of the box."""
    n = m.shape[0]
    c = m.shape[1] / 2
    L, R, F = np.full(n, np.nan), np.full(n, np.nan), np.zeros(n)
    for i in range(n):
        x = np.nonzero(m[i])[0]
        if len(x):
            L[i], R[i], F[i] = (x[0] - c) / N, (x[-1] + 1 - c) / N, len(x) / N
    return L, R, F


def measure(A, B):
    """What to change, in words. A photo, B model, in the same field; the photo is N rows high."""
    out = []
    (la, ra, fa), (lb, rb, fb) = spans(A), spans(B)
    ya, yb = np.nonzero(fa)[0], np.nonzero(fb)[0]
    top, low = ya[0], ya[-1] + 1
    ha, hb = low - top, yb[-1] + 1 - yb[0]
    wa, wb = np.nanmax(ra) - np.nanmin(la), np.nanmax(rb) - np.nanmin(lb)
    if abs(wa / ha / (wb / hb) - 1) > .025:
        q = wa / ha / (wb / hb)
        out.append(f"whole: width / height is {wa * N / ha:.2f} in the photo, {wb * N / hb:.2f} on the model ({abs(q - 1) * 100:.0f} % too {'slim' if q > 1 else 'wide'})")
    for v, w, n1, n2 in ((yb[0] - top, "top", "low", "high"), (low - yb[-1] - 1, "bottom", "high", "low")):
        if abs(v) > .02 * N:
            out.append(f"{w}: the model ends {abs(v) / N * 100:.0f} % of the height too {n1 if v > 0 else n2} when the rest is lined up")
    rows = []
    for i in range(20):
        s = slice(round(top + ha * i / 20), round(top + ha * (i + 1) / 20))
        with np.errstate(all="ignore"):
            import warnings
            warnings.simplefilter("ignore")
            rows.append((np.nanmean(la[s]), np.nanmean(ra[s]), np.nanmean(lb[s]), np.nanmean(rb[s]), fa[s].mean(), fb[s].mean()))
    q = np.nan_to_num(np.array(rows))
    for side, e in (("left", q[:, 2] - q[:, 0]), ("right", q[:, 1] - q[:, 3])):          # + = the photo reaches further out
        i = 0
        while i < 20:
            if abs(e[i]) < .03 or not q[i, 5]:
                i += 1
                continue
            j = i
            while j + 1 < 20 and e[j + 1] * e[i] > 0 and abs(e[j + 1]) > .02:
                j += 1
            out.append(f"{side} edge, height {95 - 5 * j}-{100 - 5 * i} %: the model should reach {abs(e[i:j + 1]).mean() * 100:.0f} % of the height {'further out' if e[i] > 0 else 'less far'} (most {abs(e[i:j + 1]).max() * 100:.0f} %)")
            i = j + 1
    ga, gb = q[:, 1] - q[:, 0] - q[:, 4], q[:, 3] - q[:, 2] - q[:, 5]
    hit = np.nonzero(np.abs(ga - gb) > .06)[0]
    if len(hit):
        out.append(f"open space between parts (legs, arms, handles) differs at height {', '.join(f'{95 - 5 * i}-{100 - 5 * i} %' for i in hit)}: the photo has {'more' if (ga - gb)[hit].mean() > 0 else 'less'}")
    return out


def hexa(c):
    return "#" + "".join(f"{int(round(max(0, min(1, v)) * 255)):02x}" for v in c)


def colors(a, ma, b, mb):
    out = []
    for t in range(5):
        c = []
        for im, m in ((a, ma), (b, mb)):
            h = m.shape[0]
            s = slice(h * t // 5, h * (t + 1) // 5)
            px = im[s][m[s]]
            c.append(np.median(px[:, :3], 0) if len(px) > 20 else None)
        if c[0] is not None and c[1] is not None:
            d = np.linalg.norm((c[0] - c[0].mean() * .5) - (c[1] - c[1].mean() * .5))       # shade counts half, the light differs
            out.append((100 - 20 * t, hexa(c[0]), hexa(c[1]), d))
    return out


def main():
    a = options(sys.argv[sys.argv.index("--") + 1:])
    sc = bpy.context.scene
    if a.action:
        for o in sc.objects:
            if o.type == "ARMATURE":
                o.animation_data_create()
                o.animation_data.action = act = bpy.data.actions[a.action]
                o.animation_data.action_slot = act.slots[0]
        sc.frame_set(a.frame)
    only = [n for n in a.only.split(",") if n]
    obs = [o for o in sc.objects if o.type == "MESH" and not o.hide_render and (not only or o.name in only) and "_LOD" not in o.name]
    for o in sc.objects:
        if o.type == "MESH" and o not in obs:
            o.hide_render = True
    photo = load(a.photo)
    if a.outline:
        mask = polygon([[float(v) for v in p.split(",")] for p in a.outline.split()], photo.shape[1], photo.shape[0])
    elif a.mask:
        m = load(a.mask)
        m = m[..., :3].mean(2) * m[..., 3] > .5
        mask = resize(m.astype(np.float32), photo.shape[1], photo.shape[0]) > .5
    else:
        s, w, h = subject(photo, [float(v) for v in a.box.split(",")] if a.box else None)
        if s.sum() < .01 * s.size:
            sys.exit("WARN no subject found in the photo: give --outline, --box or --mask")
        rim = np.concatenate([s[0], s[-1], s[:, 0], s[:, -1]]).mean()
        if rim > .12:
            print("WARN the subject touches the rim of the photo or was not separated well: check the red outline, use --outline")
        big = blur(resize(s.astype(np.float32), photo.shape[1], photo.shape[0]), max(1, photo.shape[1] // 400))
        mask = big > .5
    P, V = cloud(obs)
    lo, hi = V.min(0), V.max(0)
    mid, rad = (lo + hi) / 2, float(np.linalg.norm(hi - lo) / 2)
    yaw, pitch, dist = find_angle(P, mid, rad, mask, a)
    yaw = (yaw + 180) % 360 - 180
    print(f"ANGLE yaw {yaw:.0f} pitch {pitch:.0f} (0 = front, 90 = left side of the model)")
    pic = render(mid, rad, yaw, pitch, dist, V, 1)
    mm = pic[..., 3] > .5
    H = 640

    def fit(im, m):
        """Crop to the subject and scale to the same height on an H x W canvas."""
        y0, y1, x0, x1 = crop(m)
        s = H / (y1 - y0)
        w = round((x1 - x0) * s)
        return resize(im[y0:y1, x0:x1], w, H), resize(m[y0:y1, x0:x1].astype(np.float32), w, H) > .5
    (pa, ma), (pb, mb) = fit(photo, mask), fit(pic, mm)
    s, dx, dy = align(norm(ma), norm(mb))
    W = int(max(pa.shape[1], pb.shape[1] * s + abs(dx) * 2 * H) * 1.06) + 30
    pad = 70

    def canvas(im, m, back=.86, cut=True, s=1.0, dx=0.0, dy=0.0):
        c, q = np.full((H + 2 * pad, W, 3), back, np.float32), np.zeros((H + 2 * pad, W), bool)
        Y, X = np.arange(H + 2 * pad), np.arange(W)
        Y, X = np.floor(((Y + .5 - pad) / H - .5 - dy) / s * H + H / 2).astype(int), np.floor(((X + .5 - W / 2) / H - dx) / s * H + im.shape[1] / 2).astype(int)
        a, b = (Y >= 0) & (Y < im.shape[0]), (X >= 0) & (X < im.shape[1])
        p, g = im[np.ix_(Y[a], X[b])][..., :3], m[np.ix_(Y[a], X[b])]
        k_ = (g.astype(np.float32) if cut else np.ones(g.shape, np.float32))[..., None]
        c[np.ix_(a, b)] = p * k_ + back * (1 - k_)
        q[np.ix_(a, b)] = g
        return c, q
    ca, qa = canvas(pa, ma, cut=False)
    cb, qb = canvas(pb, mb, s=s, dx=dx, dy=dy)
    ea, eb = edge(qa, 1), edge(qb, 1)
    ca2 = ca.copy()
    ca2[ea] = (.9, .1, .1)
    ov = (canvas(pa, ma)[0] + cb) / 2 * .55 + .45 * .9
    ov[eb], ov[ea] = (.10, .25, .95), (.92, .08, .08)
    df = np.full_like(ca, .96)
    df[qa & qb], df[qa & ~qb], df[qb & ~qa] = (.80, .82, .84), (.90, .22, .18), (.20, .38, .92)
    gap = np.ones((H + 2 * pad, 8, 3), np.float32)
    sheet = np.concatenate([ca2, gap, cb, gap, ov, gap, df], 1)
    out = os.path.abspath(a.out or os.path.splitext(a.model)[0] + "_compare.png")
    im = bpy.data.images.new("sheet", sheet.shape[1], sheet.shape[0], alpha=False)
    im.pixels.foreach_set(np.concatenate([sheet[::-1], np.ones((*sheet.shape[:2], 1), np.float32)], 2).ravel())
    im.filepath_raw, im.file_format = out, "PNG"
    im.save()
    f = lambda q: resize(q.astype(np.float32), round(W * N / H), round(q.shape[0] * N / H)) > .5
    A, B = f(qa), f(qb)
    score = iou(qa, qb)
    print(f"MATCH {score * 100:.0f} of 100 (outline overlap; above 90 is close, above 95 very close)")
    d = measure(A, B)
    for ln in d or ["none above 3 % of the height"]:
        print("DIFF " + ln)
    for z, x, y, q in colors(pa, ma, pb, mb):
        if q > .16:
            print(f"COLOR height {z - 20}-{z} %: photo {x}, model {y} (as lit, not the material value)")
    print("SHEET " + out)


main()
