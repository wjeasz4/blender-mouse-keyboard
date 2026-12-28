// Runs inside a throwaway Unity project. Started by unity_check.py.
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

public static class UnityCheck
{
    const int S = 420;
    static Camera cam;
    static Dictionary<Transform, Quaternion> rest;
    static readonly List<Texture2D> tiles = new List<Texture2D>();

    static void Say(string s) { Debug.Log("UC " + s); }

    public static void Run()
    {
        try { Go(); EditorApplication.Exit(0); }
        catch (System.Exception e) { Say("ERROR " + e); EditorApplication.Exit(1); }
    }

    static void Go()
    {
        string outDir = File.ReadAllText("out.txt").Trim();
        Say("UNITY " + Application.unityVersion);
        System.Type.GetType("UrpSetup")?.GetMethod("Go").Invoke(null, null);
        Setup();
        foreach (string path in AssetDatabase.FindAssets("t:Model", new[] { "Assets/BlenderModels" })
                     .Select(AssetDatabase.GUIDToAssetPath).Distinct())
        {
            tiles.Clear();
            Check(path);
            Save(Path.Combine(outDir, Path.GetFileNameWithoutExtension(path) + "_unity.png"));
        }
    }

    static void Check(string path)
    {
        string name = Path.GetFileNameWithoutExtension(path);
        var imp = (ModelImporter)AssetImporter.GetAtPath(path);
        var clips = imp.clipAnimations;

        var go = Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(path));
        var rs = go.GetComponentsInChildren<Renderer>();
        Bounds b = rs[0].bounds;
        foreach (var r in rs) b.Encapsulate(r.bounds);
        foreach (var r in go.GetComponentsInChildren<SkinnedMeshRenderer>()) { r.forceMatrixRecalculationPerRender = true; r.updateWhenOffscreen = true; }
        int tris = go.GetComponentsInChildren<MeshFilter>().Sum(m => m.sharedMesh.triangles.Length / 3)
                 + go.GetComponentsInChildren<SkinnedMeshRenderer>().Sum(m => m.sharedMesh.triangles.Length / 3);
        var mats = rs.SelectMany(r => r.sharedMaterials).Distinct().ToArray();
        Say($"MODEL {name} size={b.size.x:F2}x{b.size.y:F2}x{b.size.z:F2} m (width, height, depth) base={b.min.y:F2} tris={tris} renderers={rs.Length} materials={mats.Length}");
        foreach (var t in go.GetComponentsInChildren<Transform>())
            if ((t == go.transform || t.GetComponent<MeshRenderer>()) &&
                ((t.localScale - Vector3.one).magnitude > .001f || Quaternion.Angle(t.localRotation, Quaternion.identity) > .1f))
                Say($"WARN {name}: {t.name} has rotation {t.localEulerAngles} scale {t.localScale}");
        foreach (var m in mats)
        {
            if (m == null) { Say($"WARN {name}: missing material"); continue; }
            Say($"MATERIAL {m.name} shader={m.shader.name} texture={(m.mainTexture ? m.mainTexture.name : "none")} normal={(m.HasProperty("_BumpMap") && m.GetTexture("_BumpMap") ? "yes" : "no")} mask={(m.HasProperty("_MetallicGlossMap") && m.GetTexture("_MetallicGlossMap") ? "yes" : "no")} emission={m.IsKeywordEnabled("_EMISSION")}");
        }
        // In Unity a correct model faces +Z, so this camera sees its front.
        Shoot(b, new Vector3(.75f, .5f, 1));
        Shoot(b, new Vector3(0, 0, 1));
        Shoot(b, new Vector3(1, 0, 0));
        Shoot(b, new Vector3(-.75f, .5f, -1));

        var lod = go.GetComponentInChildren<LODGroup>();
        if (lod) Say($"LOD {name}: " + string.Join(" / ", lod.GetLODs().Select(l => l.renderers.OfType<SkinnedMeshRenderer>().Sum(r => r.sharedMesh.triangles.Length / 3) + " tris at " + l.screenRelativeTransitionHeight.ToString("F2"))));
        Face(go, name);
        Vehicle(go, name, b);
        var an = go.GetComponent<Animator>();
        if (clips.Length > 0)
        {
            bool ok = an && an.avatar && an.avatar.isValid;
            Say((ok ? "" : "WARN ") + $"AVATAR {name} valid={ok} human={(ok && an.avatar.isHuman)}");
        }
        rest = go.GetComponentsInChildren<Transform>().ToDictionary(x => x, x => x.localRotation);
        foreach (var clip in AssetDatabase.LoadAllAssetsAtPath(path).OfType<AnimationClip>().Where(c => !c.name.StartsWith("__")))
        {
            Say($"CLIP {clip.name} {clip.length:F2}s loop={clip.isLooping}");
            Feet(go, clip);
            Cape(go, clip, name);
            for (int i = 0; i < 4; i++)
            {
                Sample(go, clip, clip.length * i / 4f);
                Bounds bb = b; bb.Expand(b.size.y * .25f);
                Shoot(bb, new Vector3(1, .12f, .35f));
            }
        }
        AnimationMode.StopAnimationMode();
        Rest(); Sway(go, name, b, AssetDatabase.LoadAllAssetsAtPath(path).OfType<AnimationClip>().Where(c => !c.name.StartsWith("__")).ToArray());
        Object.DestroyImmediate(go);
    }

    // The live hair and cape: standing, running, side wind, just stopped.
    static void Sway(GameObject go, string name, Bounds b, AnimationClip[] clips)
    {
        if (!go.GetComponentsInChildren<Transform>().Any(t => t.name == "cape0_1" || t.name == "skirt0_1" || t.name.StartsWith("hair_"))) return;
        var s = go.AddComponent<BlendsmithSway>();
        s.Find();
        var tips = go.GetComponentsInChildren<Transform>().Where(t => (t.name.StartsWith("cape") || t.name.StartsWith("skirt")) && t.childCount == 0 || t.name.StartsWith("hair_") && t.childCount == 0).ToArray();
        var run = clips.FirstOrDefault(c => c.name == "Run") ?? clips.FirstOrDefault(c => c.name == "Jog") ?? clips.FirstOrDefault(c => c.name == "Walk");
        var idle = clips.FirstOrDefault(c => c.name == "Idle") ?? run;
        Bounds bb = b; bb.Expand(b.size.y * .3f);
        Vector3 at = Vector3.zero; float jump = 0, time = 0; var watch = new System.Diagnostics.Stopwatch(); int ticks = 0;
        void Go(AnimationClip c, int frames, float speed, Vector3 wind, bool shoot = true)
        {
            s.wind = wind;
            var was = tips.Select(t => go.transform.InverseTransformPoint(t.position + t.up * .1f)).ToArray();
            for (int i = 0; i < frames; i++)
            {
                time += 1 / 60f; at += Vector3.forward * speed / 60;
                if (c) Sample(go, c, time % (c.length * .999f));
                go.transform.position = at;
                watch.Start(); s.Tick(1 / 60f); watch.Stop(); ticks++;
                for (int j = 0; j < tips.Length; j++)
                {
                    Vector3 p = go.transform.InverseTransformPoint(tips[j].position + tips[j].up * .1f);
                    if (i > 5) jump = Mathf.Max(jump, (p - was[j]).magnitude * 60);
                    was[j] = p;
                }
            }
            if (!shoot) return;
            var c2 = bb; c2.center += at; Shoot(c2, new Vector3(1, .12f, -.55f));
        }
        Go(idle, 90, 0, Vector3.zero); Go(run, 90, 4.2f, Vector3.zero); Go(idle, 90, 0, new Vector3(6, 0, 2)); Go(idle, 40, 0, Vector3.zero);
        double full = watch.Elapsed.TotalMilliseconds / ticks;
        if (run ?? idle) Sample(go, run ?? idle, .1f);
        s.ResetSway(); watch.Reset(); watch.Start(); s.Tick(1 / 60f); watch.Stop();
        double first = watch.Elapsed.TotalMilliseconds;
        watch.Reset(); ticks = 0; s.cheap = true; Go(run, 90, 4.2f, Vector3.zero, false);
        Say($"SWAY {name}: {tips.Length} chains, fastest tip {jump:F1} m/s, {full:F2} ms per frame in the Editor, {watch.Elapsed.TotalMilliseconds / ticks:F2} far away, {first:F1} when it comes into view" + (float.IsNaN(jump) || jump > 14 ? "  WARN jitter" : ""));
        // Every clip with live cloth: how often does a leg cut through the skirt?
        string cut = ""; int bad = 0, all = 0; double worst = 0; var one = new System.Diagnostics.Stopwatch();
        go.transform.position = Vector3.zero; s.wind = Vector3.zero; s.cheap = false;
        foreach (var c in clips)
        {
            int n = 0; s.ResetSway();
            for (int i = 0; i < Mathf.CeilToInt(c.length * 60); i++)
            {
                Sample(go, c, i / 60f); one.Restart(); s.Tick(1 / 60f); if (i > 0) worst = System.Math.Max(worst, one.Elapsed.TotalMilliseconds);
                all++; if (s.crossings > 0) n++;
            }
            bad += n; if (n > 0) cut += $" {c.name} {n}";
        }
        Say($"SWAY {name}: a leg cuts through the skirt in {bad} of {all} frames{cut}, slowest frame {worst:F1} ms");

        // The whole component as in a game: near = live, far = cheap, very far = the clip moves the cloth.
        var eye = new GameObject("Eye", typeof(Camera)) { tag = "MainCamera" };
        var late = typeof(BlendsmithSway).GetMethod("LateUpdate", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic);
        var view = eye.GetComponent<Camera>(); view.targetTexture = new RenderTexture(64, 64, 16); view.farClipPlane = 500;
        string seen = "";
        foreach (float d in new[] { 5f, 20f, 60f })
        {
            if (run ?? idle) Sample(go, run ?? idle, .1f);
            go.transform.position = Vector3.zero;
            eye.transform.position = b.center + Vector3.back * d; eye.transform.LookAt(b.center);
            view.Render(); s.wind = new Vector3(20, 0, 0); s.ResetSway();
            var before = tips.Select(t => t.position + t.up * .1f).ToArray();
            for (int i = 0; i < 5; i++) late.Invoke(s, null);
            float moved = tips.Select((t, i) => (t.position + t.up * .1f - before[i]).magnitude).Max();
            seen += $" {d:F0} m: {(moved > 1e-5f ? s.cheap ? "cheap" : "full" : "rests")}";
        }
        Say($"SWAY {name} by distance:{seen}" + (seen.Contains("5 m: full") && seen.Contains("20 m: cheap") && seen.Contains("60 m: rests") ? "" : "  WARN"));
        Object.DestroyImmediate(eye);
        AnimationMode.StopAnimationMode(); go.transform.position = Vector3.zero;
        Object.DestroyImmediate(s);
    }

    // Doors open, wheels steered.
    static void Vehicle(GameObject go, string name, Bounds b)
    {
        if (!go.GetComponentsInChildren<Transform>().Any(t => t.name.StartsWith("Wheel_") || t.name == "Helm")) return;
        var v = go.AddComponent<BlendsmithVehicle>();
        foreach (string n in v.Names.ToArray()) v.Open(n, true);
        v.steer = .8f; v.propeller = 600; v.stick = new Vector3(1, 1, 0);
        var w = go.GetComponentsInChildren<Transform>().FirstOrDefault(t => t.name.StartsWith("Wheel_"));
        for (int i = 0; i < 60; i++) { go.transform.position += Vector3.forward * .05f; v.Tick(1 / 60f); }
        go.transform.position = Vector3.zero;
        Bounds c = b; c.Expand(b.size.magnitude * .12f);
        Shoot(c, new Vector3(.75f, .5f, 1)); Shoot(c, new Vector3(-.75f, .5f, -1)); Shoot(c, new Vector3(0, 1, .01f)); Shoot(c, new Vector3(1, .2f, .1f));
        Say($"VEHICLE {name}: " + string.Join(", ", v.Names));
        Object.DestroyImmediate(v);
    }

    // Close-ups of the face shapes, driven by the same component a game would use.
    static void Face(GameObject go, string name)
    {
        var skin = go.GetComponentsInChildren<SkinnedMeshRenderer>().FirstOrDefault(r => r.sharedMesh.GetBlendShapeIndex("eyeBlinkLeft") >= 0);
        if (!skin) return;
        var f = go.AddComponent<BlendsmithFace>();
        f.Find();
        var head = go.GetComponentsInChildren<Transform>().First(t => t.name == "head");
        var b = new Bounds(head.position + Vector3.up * .045f, Vector3.one * .19f);
        foreach (BlendsmithFace.Mood m in System.Enum.GetValues(typeof(BlendsmithFace.Mood)))
        {
            if (m == BlendsmithFace.Mood.Sad) continue;
            f.mood = m; f.blink = false; f.talking = m == BlendsmithFace.Mood.Surprised;
            for (int i = 0; i < 60; i++) f.Tick(.05f);
            Shoot(b, new Vector3(.35f, .05f, 1));
        }
        f.mood = BlendsmithFace.Mood.Neutral; f.talking = false; f.blink = true;
        int blinks = 0; bool shut = false; int id = skin.sharedMesh.GetBlendShapeIndex("eyeBlinkLeft");
        for (int i = 0; i < 1200; i++)
        {
            f.Tick(1 / 60f);
            bool now = skin.GetBlendShapeWeight(id) > 80;
            if (now && !shut) blinks++;
            shut = now;
        }
        Say($"FACE {name}: {skin.sharedMesh.blendShapeCount} shapes, {blinks} blinks in 20 s");
        for (int i = 0; i < skin.sharedMesh.blendShapeCount; i++) skin.SetBlendShapeWeight(i, 0);
        Object.DestroyImmediate(f);
    }

    // Speed of the planted foot. It should equal the SPEED printed by the build script.
    static void Rest() { AnimationMode.StopAnimationMode(); foreach (var k in rest) k.Key.localRotation = k.Value; }

    static void Feet(GameObject go, AnimationClip clip)
    {
        foreach (string side in new[] { "L", "R" })
        {
            var foot = go.GetComponentsInChildren<Transform>().FirstOrDefault(x => x.name == "foot." + side);
            if (!foot) return;
            Rest();
            Vector3 toe = foot.InverseTransformPoint(foot.position + new Vector3(0, -foot.position.y, foot.position.y * 1.3f));
            const int n = 120;
            var p = new Vector3[n + 1];
            for (int i = 0; i <= n; i++) { Sample(go, clip, clip.length * i / n * .9999f); p[i] = foot.TransformPoint(toe); }
            float low = p.Min(v => v.y), h = p.Max(v => v.y) - low, dt = clip.length / n;
            var v = new List<float>();
            for (int i = 0; i < n; i++)
                if (Mathf.Max(p[i].y, p[i + 1].y) < low + Mathf.Max(.004f, h * .04f)) v.Add((p[i + 1].z - p[i].z) / dt);
            if (v.Count > 3)
                Say($"FOOT {clip.name} {side}: planted speed {-v.Average():F2} m/s, varies {v.Max() - v.Min():F2}, lowest toe {low:F3} m");
        }
    }

    // Extra bones are easily lost when a clip becomes humanoid, so measure that the cape still moves.
    static void Cape(GameObject go, AnimationClip clip, string name)
    {
        var c = go.GetComponentsInChildren<Transform>().FirstOrDefault(x => x.name == "cape4_3") ?? go.GetComponentsInChildren<Transform>().FirstOrDefault(x => x.name == "skirt0_2") ?? go.GetComponentsInChildren<Transform>().FirstOrDefault(x => x.name.StartsWith("hair_") && x.name.EndsWith("_2"));
        if (!c) return;
        Rest();
        var still = c.localRotation; float most = 0;
        for (int i = 0; i <= 20; i++) { Sample(go, clip, clip.length * i / 20f * .999f); most = Mathf.Max(most, Quaternion.Angle(still, c.localRotation)); }
        Say((most < 1 ? "WARN " + name + ": " : "") + $"{(c.name == "cape4_3" ? "CAPE" : c.name == "skirt0_2" ? "SKIRT" : "HAIR")} {clip.name} swings {most:F0} degrees");
    }

    static void Sample(GameObject go, AnimationClip clip, float t)
    {
        AnimationMode.StartAnimationMode();
        AnimationMode.BeginSampling();
        AnimationMode.SampleAnimationClip(go, clip, t);
        AnimationMode.EndSampling();
        go.transform.position = Vector3.zero;
    }

    static void Setup()
    {
        RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Flat;
        RenderSettings.ambientLight = new Color(.36f, .39f, .46f);
        QualitySettings.shadowDistance = 200;
        var l = new GameObject("Sun").AddComponent<Light>();
        l.type = LightType.Directional; l.intensity = .85f; l.color = new Color(1, .95f, .86f); l.shadows = LightShadows.Soft;
        l.transform.rotation = Quaternion.Euler(45, 215, 0);
        var f = GameObject.CreatePrimitive(PrimitiveType.Plane);
        f.transform.localScale = Vector3.one * 50;
        f.GetComponent<Renderer>().sharedMaterial = new Material(Shader.Find(UnityEngine.Rendering.GraphicsSettings.defaultRenderPipeline ? "Universal Render Pipeline/Lit" : "Standard")) { color = new Color(.5f, .52f, .55f) };
        cam = new GameObject("Cam").AddComponent<Camera>();
        cam.clearFlags = CameraClearFlags.SolidColor; cam.backgroundColor = new Color(.5f, .55f, .62f); cam.fieldOfView = 25; cam.farClipPlane = 1000;
    }

    static void Shoot(Bounds b, Vector3 dir)
    {
        float d = b.extents.magnitude / Mathf.Sin(cam.fieldOfView * .5f * Mathf.Deg2Rad) * .92f;
        cam.transform.position = b.center + dir.normalized * d;
        cam.transform.LookAt(b.center);
        var rt = RenderTexture.GetTemporary(S, S, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB, 4);
        cam.targetTexture = rt; cam.Render(); RenderTexture.active = rt;
        var t = new Texture2D(S, S, TextureFormat.RGB24, false);
        t.ReadPixels(new Rect(0, 0, S, S), 0, 0); t.Apply();
        RenderTexture.active = null; cam.targetTexture = null; RenderTexture.ReleaseTemporary(rt);
        tiles.Add(t);
    }

    static void Save(string file)
    {
        int cols = 4, rows = Mathf.CeilToInt(tiles.Count / (float)cols);
        var o = new Texture2D(cols * S, rows * S, TextureFormat.RGB24, false);
        for (int i = 0; i < tiles.Count; i++)
            o.SetPixels(i % cols * S, (rows - 1 - i / cols) * S, S, S, tiles[i].GetPixels());
        File.WriteAllBytes(file, o.EncodeToPNG());
        Say("SHEET " + file);
    }
}
