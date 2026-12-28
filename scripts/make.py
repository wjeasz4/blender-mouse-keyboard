"""One command: build, then check and render everything in parallel.

python make.py build_tower.py [--ground] [--max-tris 5000] [--views hero,front] [--clips Walk,Run] [--no-review]

Runs a build script in background Blender (no window, no mouse, no keyboard), reads which
.blend and clips it produced, and writes <name>_review.png plus <name>_<clip>.png next to it.
Set BLENDER to the executable if it is not found automatically.
"""
import argparse
import glob
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SHOW = re.compile(r"^(SAVED|EXPORTED|CLIP|SPEED|ANIM|WEIGHTS|WARN|STATS|CHECK|ROW|SHEET|INFO)\b|Error|^\s+File \"|^Traceback")


def blender():
    found = [os.environ.get("BLENDER"), shutil.which("blender")]
    pats = [r"C:\Program Files\Blender Foundation\Blender *\blender.exe",
            "/Applications/Blender*.app/Contents/MacOS/Blender", "/opt/blender*/blender", "/snap/bin/blender"]
    for p in pats:
        found += sorted(glob.glob(p), key=lambda s: [int(n) for n in re.findall(r"\d+", s)], reverse=True)
    for f in found:
        if f and os.path.exists(f):
            return f
    sys.exit("Blender was not found. Install it or set the BLENDER environment variable to its path.")


def run(args):
    p = subprocess.run([BLENDER, "-b", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = [ln for ln in (p.stdout + "\n" + p.stderr).splitlines() if SHOW.search(ln)]
    return p.returncode, out


def script(blend, name, *args):
    return run([blend, "--factory-startup", "--python-exit-code", "1", "--python", os.path.join(HERE, name), "--", *args])


ap = argparse.ArgumentParser()
ap.add_argument("build")
ap.add_argument("--ground", action="store_true")
ap.add_argument("--max-tris", default="0")
ap.add_argument("--views", default="hero,front,side,back,rear,top,clay,silhouette")
ap.add_argument("--clips", default="", help="only render these clips")
ap.add_argument("--no-review", action="store_true")
a = ap.parse_args()
BLENDER = blender()
t0 = time.time()
code, out = run(["--factory-startup", "--python-exit-code", "1", "--python", os.path.abspath(a.build)])
print("\n".join(out))
if code:
    sys.exit(f"BUILD FAILED ({code})")
blend = next((ln[6:].strip() for ln in out if ln.startswith("SAVED ")), None)
if not blend:
    sys.exit("The build script did not call kit.save()")
stem = os.path.splitext(blend)[0]
print(f"BUILT in {time.time() - t0:.1f}s")

jobs = [("check.py", ["--max-tris", a.max_tris] + (["--ground"] if a.ground else []))]
if not a.no_review:
    jobs.append(("review.py", ["--out", stem + "_review.png", "--views", a.views]))
    for m in re.finditer(r"^CLIP (.+) frames=(\d+)-(\d+) loop=(\w+)$", "\n".join(out), re.M):
        name, first, last, loop = m[1], int(m[2]), int(m[3]), m[4] == "True"
        if a.clips and name not in a.clips.split(","):
            continue
        span = (last - first) / (8 if loop else 7)
        fr = sorted({round(first + span * i) for i in range(8)})
        jobs.append(("review.py", ["--out", f"{stem}_{name}.png", "--action", name, "--views", "side,front",
                                   "--frames", ",".join(map(str, fr)), "--cols", "8", "--size", "260"]))
bad = 0
with ThreadPoolExecutor(4) as pool:
    for (s, _), (code, out) in zip(jobs, pool.map(lambda j: script(blend, j[0], *j[1]), jobs)):
        print("\n".join(out))
        bad |= code
print(f"DONE in {time.time() - t0:.1f}s")
sys.exit(1 if bad else 0)
