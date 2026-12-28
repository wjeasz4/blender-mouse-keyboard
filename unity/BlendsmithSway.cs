// Optional. Add to a character with long hair or a cape: they react live to movement, turning and wind.
// Works on the bones hair_*, cape* made by Blendsmith; put other names into "also" (for example "tail" on a horse).
//   BlendsmithSway.globalWind = new Vector3(3, 0, 1);     // metres per second, for every character at once
using System.Collections.Generic;
using UnityEngine;

[DefaultExecutionOrder(200)]
public class BlendsmithSway : MonoBehaviour
{
    public static Vector3 globalWind;

    [Tooltip("Wind for this character only, in metres per second.")] public Vector3 wind;
    [Range(0, 1), Tooltip("How uneven the wind is.")] public float gusts = .5f;
    [Range(0, 1), Tooltip("How strongly hair keeps its shape.")] public float hairStiffness = .55f;
    [Range(0, 1)] public float capeStiffness = .06f;
    [Range(.02f, .6f), Tooltip("Air resistance: more = slower, heavier cloth.")] public float drag = .2f;
    [Range(0, 3)] public float weight = 1;
    [Tooltip("The cape stays above this height over the origin of the character. Riders: the origin is the saddle.")] public bool floor = true;
    [Tooltip("More bone names that should swing, for example tail.")] public string[] also = new string[0];

    class Bone
    {
        public Transform t;
        public Quaternion rest;
        public Vector3 axis;          // to the tail, in the space of the bone
        public float length;
        public Vector3 tip, old;
        public float[] radius;
    }
    class Chain { public List<Bone> bones = new List<Bone>(); public bool cape; public float seed; }
    struct Solid { public Transform a, b; public float r; }

    readonly List<Chain> chains = new List<Chain>();
    readonly List<Solid> hairSolids = new List<Solid>(), capeSolids = new List<Solid>();
    Transform chest;
    float size = 1.8f, step = 1 / 60f, time;
    Vector3 last;
    bool fresh = true, ready;

    void Awake() { if (!ready) Find(); }
    void OnEnable() { fresh = true; }
    void LateUpdate() { Tick(Time.deltaTime); }

    /// <summary>Call after a teleport. Jumps of more than 3 m in one frame are noticed by themselves.</summary>
    public void ResetSway() { fresh = true; }

    public void Find()
    {
        ready = true; chains.Clear(); hairSolids.Clear(); capeSolids.Clear();
        var all = new Dictionary<string, Transform>();
        foreach (var t in GetComponentsInChildren<Transform>()) all[t.name] = t;
        all.TryGetValue("chest", out chest);
        Transform head = null; all.TryGetValue("head", out head);
        if (head) size = Mathf.Max(.2f, transform.InverseTransformPoint(head.position).y * transform.lossyScale.y / .87f);

        void Add(List<Solid> l, string a, string b, float r)
        {
            if (all.TryGetValue(a, out var x) && all.TryGetValue(b, out var y)) l.Add(new Solid { a = x, b = y, r = r * size });
        }
        Add(hairSolids, "chest", "neck", .080f); Add(hairSolids, "neck", "head", .042f); Add(hairSolids, "spine", "chest", .075f);
        Add(hairSolids, "upper_arm.L", "upper_arm.R", .045f);
        foreach (string s in new[] { ".L", ".R" })
        {
            Add(hairSolids, "upper_arm" + s, "forearm" + s, .036f);
            Add(capeSolids, "thigh" + s, "shin" + s, .062f); Add(capeSolids, "shin" + s, "foot" + s, .050f);
            Add(capeSolids, "foot" + s, "toe" + s, .040f);
        }
        Add(capeSolids, "hips", "spine", .085f); Add(capeSolids, "spine", "chest", .085f); Add(capeSolids, "chest", "neck", .080f);

        var names = new List<string>(also) { "hair_", "cape" };
        bool Swings(Transform t) { if (t) foreach (string n in names) if (n.Length > 0 && t.name.StartsWith(n)) return true; return false; }
        foreach (var t in GetComponentsInChildren<Transform>())
        {
            if (!Swings(t) || Swings(t.parent) || t.GetComponent<Renderer>()) continue;
            var c = new Chain { cape = t.name.StartsWith("cape"), seed = 7.3f * chains.Count };
            Vector3 way = Vector3.up;
            for (var b = t; b; )
            {
                Transform next = null;
                foreach (Transform k in b) if (Swings(k)) { next = k; break; }
                var bone = new Bone { t = b, rest = b.localRotation };
                Vector3 v = next ? next.localPosition : way * (c.bones.Count > 0 ? b.localPosition.magnitude : .1f);
                way = v.normalized;
                bone.axis = way; bone.length = b.TransformVector(v).magnitude;
                bone.tip = bone.old = b.TransformPoint(v);
                var solids = c.cape ? capeSolids : hairSolids;
                bone.radius = new float[solids.Count];
                for (int i = 0; i < solids.Count; i++)     // never push a bone further than it already is in the rest pose
                    bone.radius[i] = Mathf.Min(solids[i].r, Away(bone.tip, solids[i], c.cape).magnitude * .98f);
                c.bones.Add(bone);
                b = next;
            }
            if (c.bones.Count > 0 && (c.bones.Count > 1 || !c.cape)) chains.Add(c);
        }
        if (chains.Count == 0) enabled = false;
    }

    // From the body to the point. A cape is as wide as the body, so there left and right do not count.
    Vector3 Away(Vector3 p, Solid s, bool flat)
    {
        Vector3 a = s.a.position, b = s.b.position, side = transform.right;
        if (flat) { p -= side * Vector3.Dot(p, side); a -= side * Vector3.Dot(a, side); b -= side * Vector3.Dot(b, side); }
        Vector3 ab = b - a;
        return p - (a + ab * Mathf.Clamp01(Vector3.Dot(p - a, ab) / Mathf.Max(1e-8f, ab.sqrMagnitude)));
    }

    public void Tick(float dt)
    {
        if (chains.Count == 0 || dt <= 0) return;
        foreach (var c in chains) foreach (var b in c.bones) b.t.localRotation = b.rest;
        if (fresh || (transform.position - last).sqrMagnitude > 9)
        {
            foreach (var c in chains) foreach (var b in c.bones) b.tip = b.old = b.t.position + b.t.rotation * b.axis * b.length;
            fresh = false; step = 1 / 60f;
            for (int i = 0; i < 40; i++) Step(1 / 60f, Vector3.zero);
        }
        last = transform.position;
        int n = Mathf.Clamp(Mathf.RoundToInt(dt * 90), 1, 5);
        float h = Mathf.Min(dt / n, 1 / 30f);
        for (int i = 0; i < n; i++) { time += h; Step(h, wind + globalWind); }
    }

    void Step(float h, Vector3 air)
    {
        float f = h * 60, keep = Mathf.Pow(1 - drag, f), again = h / step, pull = .0267f * size / 1.8f * f * f;
        step = h;
        Vector3 back = -transform.forward, up = transform.up;
        foreach (var c in chains)
        {
            var solids = c.cape ? capeSolids : hairSolids;
            float g = 1 + gusts * (Mathf.PerlinNoise(time * 1.7f + c.seed, 3.1f) * 2.6f - 1.3f);
            Vector3 blow = air * g * h;
            for (int i = 0; i < c.bones.Count; i++)
            {
                var b = c.bones[i];
                b.t.localRotation = b.rest;
                Vector3 at = b.t.position, want = b.t.rotation * b.axis;
                Vector3 p = b.tip + blow + ((b.tip - b.old) * again - blow) * keep;
                p += (want * (c.cape ? capeStiffness : hairStiffness) + Vector3.down * weight) * pull;
                if (air.sqrMagnitude > .01f)          // cloth and hair flutter instead of leaning still
                    p += Vector3.Cross(up, air).normalized * ((Mathf.PerlinNoise(time * 5 + c.seed, i * .7f) - .5f) * pull * Mathf.Min(1.5f, air.magnitude * .25f));
                p = at + (p - at).normalized * b.length;
                for (int k = 0; k < 2; k++)
                {
                    for (int j = 0; j < solids.Count; j++)
                    {
                        Vector3 d = Away(p, solids[j], c.cape);
                        if (c.cape)
                        {
                            // Slide out towards the back, never through the legs to the front.
                            float r = b.radius[j], y = Vector3.Dot(d, up), z = Vector3.Dot(d, back);
                            if (Mathf.Abs(y) < r) { float need = Mathf.Sqrt(r * r - y * y); if (z < need) p += back * (need - z); }
                            Vector3 m = Away((at + p) / 2, solids[j], true);
                            y = Vector3.Dot(m, up); z = Vector3.Dot(m, back); r *= .8f;
                            if (i > 0 && Mathf.Abs(y) < r) { float need = Mathf.Sqrt(r * r - y * y); if (z < need) p += back * Mathf.Min(2 * (need - z), b.length); }
                        }
                        else if (d.sqrMagnitude < b.radius[j] * b.radius[j]) p += d.normalized * (b.radius[j] - d.magnitude);
                    }
                    if (c.cape)
                    {
                        Vector3 q = p - at;
                        float side = Vector3.Dot(q, transform.right), most = b.length * .42f;
                        if (Mathf.Abs(side) > most) p -= transform.right * (side - Mathf.Sign(side) * most);
                        if (floor)
                        {
                            float low = Vector3.Dot(p - transform.position, up) - size * (.012f + .008f * (c.bones.Count - 1 - i));
                            if (low < 0) p += up * -low + back * Mathf.Min(-low, b.length * .5f);
                        }
                    }
                    p = at + (p - at).normalized * b.length;
                }
                b.old = b.tip; b.tip = p;
                b.t.rotation = Quaternion.FromToRotation(want, p - at) * b.t.rotation;
            }
        }
    }
}
