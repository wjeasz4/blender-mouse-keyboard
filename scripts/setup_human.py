"""One-time setup for realistic humans. Downloads about 490 MB from the official sites.

    python setup_human.py            install what is missing
    python setup_human.py --check    only say what is missing

Installs the free MPFB extension (GPL) from extensions.blender.org with Blender's own installer,
and asset packs from files.makehumancommunity.org into MPFB's data folder.
"""
import argparse
import concurrent.futures
import glob
import hashlib
import os
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
HOST = "https://files.makehumancommunity.org/"
# name: (path, megabytes, sha256)
PACKS = {
    "makehuman_system_assets": ("asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip", 267, "b542127a8e25547c7c29c19f2d1d2adb9a664c80396ecd694095dbc8028a0107"),
    "skins01": ("asset_packs/skins01/skins01_cc0.zip", 99, "7495ab99287053bd19ff1636114e64b608994d9f7437fea6cc75ea387f96dba9"),
    "skins02": ("asset_packs/skins02/skins02_cc0.zip", 72, "1613f1ef3afca53094511d26620ed7cf1d2dedc29ed3d384d60bdebe250698ae"),
    "bodyparts05": ("asset_packs/bodyparts05/bodyparts05_cc0.zip", 6, "262bba42246f85b2a91f493dd920296b258a3b4544eb495c91c4d08e57c528fd"),
    "faceunits01": ("functional/faceunits01.zip", 1, "d113107bd7eb59f3af4df6fc0ec29bfcc593f496d0b336aec14f086a80ce7146"),
}
FIND = """
import addon_utils, sys
ok = False
for repo in ("blender_org", "user_default"):
    try:
        if addon_utils.enable(f"bl_ext.{repo}.mpfb", default_set=True):
            import importlib
            L = importlib.import_module(f"bl_ext.{repo}.mpfb.services.locationservice").LocationService
            print("MPFB_DATA=" + L.get_user_data()); break
    except Exception: pass
"""


def blender():
    if os.environ.get("BLENDER"):
        return os.environ["BLENDER"]
    import re
    import shutil
    hits = []
    for p in (r"C:\Program Files\Blender Foundation\Blender *\blender.exe", "/Applications/Blender*.app/Contents/MacOS/Blender",
              "/usr/bin/blender", "/snap/bin/blender"):
        hits += glob.glob(p)
    hits.sort(key=lambda p: [int(n) for n in re.findall(r"\d+", p)])
    return hits[-1] if hits else shutil.which("blender") or sys.exit("Blender not found. Set BLENDER to its path.")


def data_dir(exe):
    with tempfile.TemporaryDirectory() as t:
        f = os.path.join(t, "find.py")
        open(f, "w").write(FIND)
        out = subprocess.run([exe, "-b", "--factory-startup", "--python", f], capture_output=True, text=True, errors="replace").stdout
    return next((ln[10:].strip() for ln in out.splitlines() if ln.startswith("MPFB_DATA=")), None)


def fetch(name, dest):
    path, mb, sha = PACKS[name]
    with tempfile.TemporaryDirectory() as t:
        f = os.path.join(t, name + ".zip")
        h = hashlib.sha256()
        with urllib.request.urlopen(HOST + path, timeout=60) as r, open(f, "wb") as w:
            while b := r.read(1 << 20):
                h.update(b)
                w.write(b)
        if sha and h.hexdigest() != sha:
            return f"FAILED {name}: the file changed since this script was written (sha256 {h.hexdigest()})"
        root = os.path.realpath(dest)
        with zipfile.ZipFile(f) as z:
            for n in z.namelist():
                if not os.path.realpath(os.path.join(root, n)).startswith(root + os.sep):
                    return f"FAILED {name}: unsafe path {n}"
            z.extractall(root)
            n = len(z.namelist())
    open(os.path.join(dest, f".blendsmith_{name}"), "w").write(h.hexdigest())
    return f"OK {name}: {n} files, sha256 {h.hexdigest()}"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    exe = blender()
    d = data_dir(exe)
    miss = [n for n in PACKS if not d or not os.path.exists(os.path.join(d, f".blendsmith_{n}"))]
    if a.check:
        print("READY" if d and not miss else f"MISSING {'' if d else 'MPFB, '}{', '.join(miss)} (about {sum(PACKS[n][1] for n in miss) + (0 if d else 46)} MB)")
        sys.exit(0 if d and not miss else 1)
    if not d:
        print("Installing MPFB from extensions.blender.org ...", flush=True)
        subprocess.run([exe, "--online-mode", "--command", "extension", "sync"], stdout=subprocess.DEVNULL)
        subprocess.run([exe, "--online-mode", "--command", "extension", "install", "mpfb"], stdout=subprocess.DEVNULL)
        d = data_dir(exe) or sys.exit("MPFB could not be installed. In Blender: Preferences > Get Extensions > MPFB.")
    os.makedirs(d, exist_ok=True)
    bad = 0
    with concurrent.futures.ThreadPoolExecutor(5) as ex:
        for msg in ex.map(lambda n: fetch(n, d), miss):
            print(msg, flush=True)
            bad += not msg.startswith("OK")
    print("READY" if not bad else "NOT READY")
    sys.exit(bool(bad))
