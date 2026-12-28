"""Import FBX files into a real Unity and look at them there.

python unity_check.py tower.fbx hero.fbx [--unity 6000.3] [--urp]

Uses a small throwaway project in the temp folder, never the user's own project. The first run
takes a minute or two, later runs are much faster. Writes <name>_unity.png next to each FBX:
row 1 is 3/4, front, side and back, then one row per animation clip.
Set UNITY to the editor executable if it is not found.
"""
import argparse
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("fbx", nargs="+")
ap.add_argument("--unity", default="", help="version prefix, for example 6000.3")
ap.add_argument("--urp", action="store_true", help="test with the Universal Render Pipeline (separate project)")
a = ap.parse_args()

URP = """using UnityEditor; using UnityEngine; using UnityEngine.Rendering; using UnityEngine.Rendering.Universal;
public static class UrpSetup {
    public static void Go() {
        const string A = "Assets/Urp.asset", D = "Assets/UrpRenderer.asset";
        var p = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(A);
        if (!p) {
            var d = ScriptableObject.CreateInstance<UniversalRendererData>(); AssetDatabase.CreateAsset(d, D);
            p = UniversalRenderPipelineAsset.Create(d); AssetDatabase.CreateAsset(p, A);
        }
        p.shadowDistance = 12; p.shadowCascadeCount = 4; GraphicsSettings.defaultRenderPipeline = p; QualitySettings.renderPipeline = p;
        AssetDatabase.ImportAsset("Assets/BlenderModels", ImportAssetOptions.ForceUpdate | ImportAssetOptions.ImportRecursive);
    }
}"""

found = []
for p in (r"C:\Program Files\Unity\Hub\Editor\*\Editor\Unity.exe",
          "/Applications/Unity/Hub/Editor/*/Unity.app/Contents/MacOS/Unity",
          os.path.expanduser("~/Unity/Hub/Editor/*/Editor/Unity")):
    found += glob.glob(p)
ver = lambda p: next((s for s in re.split(r"[\\/]", p) if re.match(r"\d+\.\d+\.\d+", s)), "0")
found = sorted((f for f in found if ver(f).startswith(a.unity)), key=lambda p: [int(n) for n in re.findall(r"\d+", ver(p))])
unity = os.environ.get("UNITY") or (found[0] if found else None)  # the oldest one: usually the LTS
if not unity:
    sys.exit("Unity was not found. Set the UNITY environment variable to the editor executable.")

proj = os.path.join(tempfile.gettempdir(), "blender-skill-unity-" + ver(unity) + ("-urp" if a.urp else ""))
for d in ("Assets/Editor", "Packages", "ProjectSettings"):
    os.makedirs(os.path.join(proj, d), exist_ok=True)
shutil.rmtree(os.path.join(proj, "Assets", "BlenderModels"), ignore_errors=True)
os.makedirs(os.path.join(proj, "Assets", "BlenderModels"))
urp_pkg = ""
if a.urp:
    base = os.path.dirname(unity)
    hit = glob.glob(os.path.join(base, "Data/Resources/PackageManager/BuiltInPackages/com.unity.render-pipelines.universal")) + \
        glob.glob(os.path.join(base, "../Resources/PackageManager/BuiltInPackages/com.unity.render-pipelines.universal"))
    if not hit:
        sys.exit("This Unity has no bundled URP package.")
    import json
    urp_pkg = json.load(open(os.path.join(hit[0], "package.json"), encoding="utf-8"))["version"]
with open(os.path.join(proj, "Packages", "manifest.json"), "w") as f:
    f.write('{"dependencies": {"com.unity.modules.animation": "1.0.0", "com.unity.modules.physics": "1.0.0", "com.unity.modules.audio": "1.0.0", '
            '"com.unity.modules.imageconversion": "1.0.0"' + (', "com.unity.render-pipelines.universal": "%s"' % urp_pkg if a.urp else "") + "}}")
if a.urp:
    with open(os.path.join(proj, "Assets", "Editor", "UrpSetup.cs"), "w") as f:
        f.write(URP)
shutil.copy(os.path.join(HERE, "UnityCheck.cs"), os.path.join(proj, "Assets", "Editor"))
shutil.copy(os.path.join(HERE, "..", "unity", "BlenderModelsImporter.cs"), os.path.join(proj, "Assets", "Editor"))
for f in glob.glob(os.path.join(HERE, "..", "unity", "Blendsmith*.cs")):
    shutil.copy(f, os.path.join(proj, "Assets"))
shutil.copy(os.path.join(HERE, "..", "unity", "BlendsmithSkin.shader"), os.path.join(proj, "Assets"))
for f in a.fbx:
    shutil.copy(f, os.path.join(proj, "Assets", "BlenderModels"))
    # Same as the user copying the FBX together with its textures.
    for t in glob.glob(glob.escape(os.path.splitext(f)[0]) + "_*.*"):
        if re.search(r"_(palette|color|normal|mask|clips)\.(png|txt)$", t):
            shutil.copy(t, os.path.join(proj, "Assets", "BlenderModels"))
    # Kits share one palette: take every picture whose name is written in the FBX.
    with open(f, "rb") as g:
        raw = g.read()
    for t in glob.glob(os.path.join(glob.escape(os.path.dirname(os.path.abspath(f))), "*.png")):
        if os.path.basename(t).encode() in raw:
            for u in (t, re.sub(r"_(palette|color)\.png$", "_mask.png", t)):
                if os.path.exists(u):
                    shutil.copy(u, os.path.join(proj, "Assets", "BlenderModels"))
out = os.path.dirname(os.path.abspath(a.fbx[0]))
with open(os.path.join(proj, "out.txt"), "w", encoding="utf-8") as f:
    f.write(out)

for f in a.fbx:
    old = os.path.splitext(os.path.abspath(f))[0] + "_unity.png"
    if os.path.exists(old):
        os.remove(old)
log = os.path.join(proj, "check.log")
t = time.time()
try:
    code = subprocess.run([unity, "-batchmode", "-projectPath", proj, "-executeMethod", "UnityCheck.Run", "-logFile", log],
                          timeout=540).returncode
except subprocess.TimeoutExpired:
    code = "timeout"
text = open(log, encoding="utf-8", errors="replace").read()
for ln in text.splitlines():
    if ln.startswith("UC ") or "error CS" in ln or "Shader error" in ln or "No valid Unity Editor license" in ln:
        print(ln[3:] if ln.startswith("UC ") else ln)
for f in a.fbx[1:]:      # Unity writes every sheet next to the first model
    sheet = os.path.splitext(os.path.basename(f))[0] + "_unity.png"
    if os.path.dirname(os.path.abspath(f)) != out and os.path.exists(os.path.join(out, sheet)):
        shutil.move(os.path.join(out, sheet), os.path.join(os.path.dirname(os.path.abspath(f)), sheet))
print(f"UNITY EXIT {code} in {time.time() - t:.0f}s, log: {log}")
sys.exit(0 if code == 0 else 1)
