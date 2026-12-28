// Optional. Add to a character with long hair, a cape or a long skirt: they react live to movement, turning and wind.
// Hair (bones hair_*) swings lock by lock. A cape (bones cape<column>_<row>) is a small net of real cloth: it folds, billows,
// and slides over arms, legs, back and ground. A long skirt or robe (bones skirt<column>_<row>) is the same cloth, closed to a ring
// around the legs. Far away it gets cheaper, then the movement stored in the clips takes over. Put other names into "also" (for example "tail" on a horse).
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
    [Range(0, 1), Tooltip("How much a cape resists folding: silk 0.1, wool 0.3, leather 0.8.")] public float capeStiffness = .3f;
    [Range(0, 2), Tooltip("How much wind a cape catches: heavy 0.3, light 1.")] public float capeAir = .55f;
    [Range(.02f, .6f), Tooltip("Air resistance of hair: more = slower.")] public float drag = .2f;
    [Range(0, 3)] public float weight = 1;
    [Tooltip("The cape stays above this height over the origin of the character. Riders: the origin is the saddle.")] public bool floor = true;
    [Range(0, .5f), Tooltip("Riders: 0.17 lets the cape lie over the round back of the horse. 0 = flat ground.")] public float roundFloor = 0;
    [Tooltip("Beyond this distance from the camera the live cloth does half the work, beyond three times as far it rests and the clip moves it. 0 = always full.")] public float fullDistance = 12;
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
    class Chain { public List<Bone> bones = new List<Bone>(); public float seed; }
    struct Solid { public Transform a, b; public float r; }

    readonly List<Chain> chains = new List<Chain>();
    readonly List<Solid> hairSolids = new List<Solid>();
    Renderer[] skins;
    Net net, skirt;
    [System.NonSerialized] public bool cheap;      // set by the distance
    [System.NonSerialized] public int crossings;   // for tests: places where a leg still cuts through the skirt
    Transform chest;
    float size = 1.8f, step = 1 / 60f, time;
    Vector3 last;
    bool fresh = true, ready;

    void Awake() { if (!ready) Find(); }
    void OnEnable() { fresh = true; }
    void LateUpdate()
    {
        var cam = fullDistance > 0 ? Camera.main : null;
        float far = cam ? (cam.transform.position - transform.position).magnitude * Mathf.Tan(cam.fieldOfView * .00873f) / .577f / fullDistance : 0;
        cheap = far > 1;
        if (far < 3) foreach (var s in skins) if (s && s.isVisible) { Tick(Application.isPlaying ? Time.deltaTime : 1 / 60f); return; }
        fresh = true;                 // nobody looks: costs nothing
    }

    /// <summary>Call after a teleport. Jumps of more than 3 m in one frame are noticed by themselves.</summary>
    public void ResetSway() { fresh = true; }

    public void Find()
    {
        ready = true; chains.Clear(); hairSolids.Clear();
        skins = GetComponentsInChildren<Renderer>();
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
        }
        all.TryGetValue("hips", out var hips);
        skirt = hips ? Net.Find(all, "skirt", hips, transform, size, null) : null;
        net = chest ? Net.Find(all, "cape", chest, transform, size, skirt) : null;

        var names = new List<string>(also) { "hair_" };
        bool Swings(Transform t) { if (t) foreach (string n in names) if (n.Length > 0 && t.name.StartsWith(n)) return true; return false; }
        foreach (var t in GetComponentsInChildren<Transform>())
        {
            if (!Swings(t) || t == transform || Swings(t.parent) || t.GetComponent<Renderer>()) continue;
            var c = new Chain { seed = 7.3f * chains.Count };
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
                var solids = hairSolids;
                bone.radius = new float[solids.Count];
                for (int i = 0; i < solids.Count; i++)     // never push a bone further than it already is in the rest pose
                    bone.radius[i] = Mathf.Min(solids[i].r, Away(bone.tip, solids[i]).magnitude * .98f);
                c.bones.Add(bone);
                b = next;
            }
            if (c.bones.Count > 0) chains.Add(c);
        }
        if (chains.Count == 0 && net == null && skirt == null) enabled = false;
    }

    // From the body to the point.
    static Vector3 Away(Vector3 p, Solid s)
    {
        Vector3 a = s.a.position, ab = s.b.position - a;
        return p - (a + ab * Mathf.Clamp01(Vector3.Dot(p - a, ab) / Mathf.Max(1e-8f, ab.sqrMagnitude)));
    }

    public void Tick(float dt)
    {
        if (chains.Count == 0 && net == null && skirt == null || dt <= 0) return;
        bool start = fresh || (transform.position - last).sqrMagnitude > 9;
        skirt?.Tick(this, dt, start);
        net?.Tick(this, dt, start);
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
        Vector3 up = transform.up;
        foreach (var c in chains)
        {
            var solids = hairSolids;
            float g = 1 + gusts * (Mathf.PerlinNoise(time * 1.7f + c.seed, 3.1f) * 2.6f - 1.3f);
            Vector3 blow = air * g * h;
            for (int i = 0; i < c.bones.Count; i++)
            {
                var b = c.bones[i];
                b.t.localRotation = b.rest;
                Vector3 at = b.t.position, want = b.t.rotation * b.axis;
                Vector3 p = b.tip + blow + ((b.tip - b.old) * again - blow) * keep;
                p += (want * hairStiffness + Vector3.down * weight) * pull;
                if (air.sqrMagnitude > .01f)          // cloth and hair flutter instead of leaning still
                    p += Vector3.Cross(up, air).normalized * ((Mathf.PerlinNoise(time * 5 + c.seed, i * .7f) - .5f) * pull * Mathf.Min(1.5f, air.magnitude * .25f));
                p = at + (p - at).normalized * b.length;
                for (int k = 0; k < 2; k++)
                {
                    for (int j = 0; j < solids.Count; j++)
                    {
                        Vector3 d = Away(p, solids[j]);
                        if (d.sqrMagnitude < b.radius[j] * b.radius[j]) p += d.normalized * (b.radius[j] - d.magnitude);
                    }
                    p = at + (p - at).normalized * b.length;
                }
                b.old = b.tip; b.tip = p;
                b.t.rotation = Quaternion.FromToRotation(want, p - at) * b.t.rotation;
            }
        }
    }

    // The same cloth as rig.drape() in Blender: rows and columns of points that keep their distances.
    class Net
    {
        struct Link { public int a, b; public float size, pull, shove; }
        struct Body { public Transform a, b; public float r, tip; public Vector3 p, d; public float inv; }

        int cols, rows;               // rows of bones; there is one more row of points
        bool ring;                    // a skirt: closed around the legs
        Net under;                    // the skirt below a cape
        Transform chest;              // a skirt hangs from the hips
        Transform[] bones, leg;
        Vector3[] pin, end, outward, middle;
        Vector3[][] goal, lean;       // for each leg: where the skirt would be if it followed that leg alone, and which way it is pushed there
        float[][] share;
        float[] left;
        Vector3[][] inLeg, outLeg;
        float[][] legWeight;
        float reach;
        Quaternion[] keep;            // turn of every bone against its piece of cloth
        Vector3[] rest, x, old, move, show;
        float[] down, room;
        Link[] links;
        Body[] body;
        Vector3 back;
        float size, step, time;

        public static Net Find(Dictionary<string, Transform> all, string tag, Transform chest, Transform root, float size, Net under)
        {
            if (!all.ContainsKey(tag + "0_1")) return null;
            var n = new Net { chest = chest, size = size, ring = tag == "skirt", under = under };
            while (all.ContainsKey($"{tag}{n.cols}_1")) n.cols++;
            while (all.ContainsKey($"{tag}0_{n.rows + 1}")) n.rows++;
            int C = n.cols, R = n.rows, N = C * (R + 1);
            if (C < 3 || R < 2) return null;
            n.bones = new Transform[C * R]; n.keep = new Quaternion[C * R];
            n.rest = new Vector3[N]; n.x = new Vector3[N]; n.old = new Vector3[N]; n.move = new Vector3[N]; n.show = new Vector3[N];
            for (int r = 0; r < R; r++) for (int c = 0; c < C; c++)
            {
                if (!all.TryGetValue($"{tag}{c}_{r + 1}", out var b)) return null;
                n.bones[r * C + c] = b; n.x[r * C + c] = b.position;
                if (r == R - 1) n.x[N - C + c] = b.TransformPoint(b.localPosition);      // the last piece is as long as the one before
            }
            for (int i = 0; i < N; i++) n.rest[i] = chest.InverseTransformPoint(n.x[i]);
            for (int r = 0; r < R; r++) for (int c = 0; c < C; c++)
                n.keep[r * C + c] = Quaternion.Inverse(n.Frame(n.x, r, c)) * n.bones[r * C + c].rotation;
            n.back = chest.InverseTransformDirection(-root.forward);

            n.down = new float[C * R];
            for (int i = 0; i < C * R; i++) n.down[i] = (n.x[i + C] - n.x[i]).magnitude;
            var l = new List<Link>();
            void Tie(int r, int c, int r2, int c2, float pull, float shove)
            {
                if (r2 > R || !n.ring && (c2 >= C || c2 < 0)) return;
                c2 = (c2 + C) % C;
                int a = r * C + c, b = r2 * C + c2;
                l.Add(new Link { a = a, b = b, size = (n.x[a] - n.x[b]).magnitude, pull = pull, shove = shove });
            }
            float soft = n.ring ? .12f : 1;                              // a skirt gives way to a long step instead of riding up
            for (int r = 0; r <= R; r++) for (int c = 0; c < C; c++)
            {
                Tie(r, c, r + 1, c, 1, 1);
                Tie(r, c, r + 1, c + 1, .5f * soft, .1f); Tie(r, c, r + 1, c - 1, .5f * soft, .1f); Tie(r, c, r + 2, c, .5f, -.4f);
                if (r > 0) { Tie(r, c, r, c + 1, soft, .35f); Tie(r, c, r, c + 2, .5f * soft, -1); }
            }
            n.links = l.ToArray();
            foreach (var q in l) n.reach = Mathf.Max(n.reach, q.size * .5f);
            n.pin = new Vector3[C]; n.end = new Vector3[C];
            for (int c = 0; c < C; c++) n.end[c] = n.bones[(R - 1) * C + c].InverseTransformPoint(n.x[N - C + c]);
            if (n.ring && !n.Legs(all, root)) return null;

            var s = new List<Body>();
            void Add(string a, string b, float r, float tip)
            {
                if (!all.TryGetValue(a, out var p)) return;
                Transform q = null;
                if (b != null && !all.TryGetValue(b, out q)) return;
                s.Add(new Body { a = p, b = q, r = r * size, tip = tip * size });
            }
            if (n.ring) foreach (string e in new[] { ".L", ".R" }) { Add("thigh" + e, "shin" + e, .062f, 0); Add("shin" + e, "foot" + e, .050f, 0); Add("foot" + e, null, .044f, .08f); }
            else
            {
            Add("hips", "spine", .13f, 0); Add("spine", "chest", .13f, 0); Add("chest", "neck", .11f, 0);
            foreach (string e in new[] { ".L", ".R" })
            {
                Add("thigh" + e, "shin" + e, .095f, 0); Add("shin" + e, "foot" + e, .078f, 0); Add("foot" + e, null, .050f, .08f);
                Add("upper_arm" + e, "forearm" + e, .050f, 0); Add("forearm" + e, "hand" + e, .048f, 0); Add("hand" + e, null, .054f, .05f);
            }
            }
            n.body = s.ToArray();
            n.Pose();
            n.room = new float[n.body.Length * N];                       // never push further out than the cape lies at rest
            for (int j = 0; j < n.body.Length; j++) for (int i = 0; i < N; i++)
                n.room[j * N + i] = Mathf.Min(n.body[j].r, n.Away(j, n.x[i]).magnitude * .97f);
            return n;
        }

        // How much hips, thighs and shins shape a skirt: _legs() in rig.py.
        bool Legs(Dictionary<string, Transform> all, Transform root)
        {
            leg = new Transform[5];
            string[] names = { "hips", "thigh.L", "thigh.R", "shin.L", "shin.R" };
            for (int i = 0; i < 5; i++) if (!all.TryGetValue(names[i], out leg[i])) return false;
            int N = x.Length;
            goal = new[] { new Vector3[N], new Vector3[N] }; lean = new[] { new Vector3[N], new Vector3[N] }; share = new[] { new float[N], new float[N] }; left = new float[N]; outward = new Vector3[N]; middle = new Vector3[rows + 1];
            inLeg = new Vector3[5][]; outLeg = new Vector3[5][]; legWeight = new float[5][];
            for (int b = 0; b < 5; b++) { inLeg[b] = new Vector3[N]; outLeg[b] = new Vector3[N]; legWeight[b] = new float[N]; }
            Vector3 up = root.up, mid = (leg[1].position + leg[2].position) * .5f, side = leg[1].position - leg[2].position, centre = Vector3.zero;
            float wide = Mathf.Max(1e-4f, side.magnitude * .5f), knee = Vector3.Dot(leg[3].position - mid, up);
            side.Normalize();
            for (int c = 0; c < cols; c++) centre += x[N - cols + c] / cols;
            for (int i = 0; i < N; i++)
            {
                float z = Vector3.Dot(x[i] - mid, up), k = Mathf.SmoothStep(0, 1, (.03f * size - z) / (.12f * size)) * .97f;
                float h = Vector3.Dot(x[i] - mid, side) / wide, m = Mathf.Clamp((knee + .04f * size - z) / (.12f * size), 0, .9f);
                legWeight[0][i] = 1 - k; legWeight[1][i] = legWeight[2][i] = k * (1 - m); legWeight[3][i] = legWeight[4][i] = k * m;
                left[i] = Mathf.Clamp01(.5f + h / 1.7f); share[0][i] = Mathf.Clamp01(1.6f + h / 1.3f); share[1][i] = Mathf.Clamp01(1.6f - h / 1.3f);
                Vector3 o = Vector3.ProjectOnPlane(x[N - cols + i % cols] - centre, up).normalized;
                outward[i] = chest.InverseTransformDirection(o);
                for (int b = 0; b < 5; b++) { inLeg[b][i] = leg[b].InverseTransformPoint(x[i]); outLeg[b][i] = leg[b].InverseTransformDirection(o); }
            }
            return true;
        }

        void Shape()
        {
            for (int b = 0; b < 5; b++)
            {
                var at = leg[b].localToWorldMatrix; var turn = leg[b].rotation;
                for (int i = cols; i < x.Length; i++)
                {
                    float w = legWeight[b][i];
                    if (w <= 0 && b > 0) continue;
                    Vector3 p = at.MultiplyPoint3x4(inLeg[b][i]) * w, o = turn * outLeg[b][i] * w;
                    if (b == 0) { goal[0][i] = goal[1][i] = p; lean[0][i] = lean[1][i] = o; }
                    else { goal[(b - 1) % 2][i] += p; lean[(b - 1) % 2][i] += o; }
                }
            }
            for (int e = 0; e < 2; e++) for (int i = cols; i < x.Length; i++)          // a raised thigh lifts the cloth
            {
                Vector3 o = lean[e][i];
                o.y = Mathf.Clamp(o.y, 0, .5f); lean[e][i] = o.normalized;
            }
        }

        // A cape lies on the skirt, not in it.
        void Outside()
        {
            var u = under; int C = u.cols;
            float thick = .010f * size;
            for (int i = cols; i < x.Length; i++)
            {
                Vector3 p = x[i];
                if (p.y > u.middle[0].y || p.y < u.middle[u.rows].y - .02f) continue;
                int r = 0;
                while (r < u.rows - 1 && u.middle[r + 1].y > p.y) r++;
                float f = Mathf.Clamp01((u.middle[r].y - p.y) / Mathf.Max(1e-5f, u.middle[r].y - u.middle[r + 1].y));
                Vector3 m = Vector3.Lerp(u.middle[r], u.middle[r + 1], f), d = p - m; d.y = 0;
                float l = Mathf.Max(1e-5f, d.magnitude), far = 0; d /= l;
                Vector3 a = Vector3.Lerp(u.x[r * C + C - 1], u.x[r * C + C + C - 1], f) - m;
                float ca = d.x * a.z - d.z * a.x;
                for (int c = 0; c < C; c++)
                {
                    Vector3 b = Vector3.Lerp(u.x[r * C + c], u.x[r * C + C + c], f) - m;
                    float cb = d.x * b.z - d.z * b.x;
                    if (ca * cb <= 0 && Mathf.Abs(ca - cb) > 1e-9f)
                    {
                        Vector3 h = Vector3.Lerp(a, b, ca / (ca - cb));
                        far = Mathf.Max(far, h.x * d.x + h.z * d.z);
                    }
                    a = b; ca = cb;
                }
                if (far <= 0 || far + thick <= l) continue;
                Vector3 q = d * (far + thick - l);
                x[i] += q; old[i] += q;
            }
        }

        void Pose()
        {
            for (int j = 0; j < body.Length; j++)
            {
                ref var b = ref body[j];
                b.p = b.a.position; b.d = b.b ? b.b.position - b.p : b.a.up * b.tip;
                b.inv = 1 / Mathf.Max(1e-8f, b.d.sqrMagnitude);
            }
        }

        Vector3 Away(int j, Vector3 p)
        {
            Vector3 q = p - body[j].p;
            return q - body[j].d * Mathf.Clamp01(Vector3.Dot(q, body[j].d) * body[j].inv);
        }

        Quaternion Frame(Vector3[] v, int r, int c)
        {
            int i = r * cols + c, a = c > 0 ? 1 : ring ? 1 - cols : 0, b = c < cols - 1 ? 1 : ring ? 1 - cols : 0;
            Vector3 y = v[i + cols] - v[i], t = v[i + b] - v[i - a] + v[i + cols + b] - v[i + cols - a], n = Vector3.Cross(t, y);
            return n.sqrMagnitude < 1e-12f ? Quaternion.identity : Quaternion.LookRotation(n, y);
        }

        public void Tick(BlendsmithSway s, float dt, bool fresh)
        {
            int N = x.Length;
            Pose();
            for (int c = 0; c < cols; c++) pin[c] = chest.TransformPoint(rest[c]);
            if (ring) Shape();
            if (fresh)
            {
                for (int i = 0; i < N; i++)                              // start from the cloth of the clip, so that nothing has to settle
                    x[i] = old[i] = i < N - cols ? bones[i].position : bones[i - cols].TransformPoint(end[i - N + cols]);
                step = 1 / 120f;
                for (int i = 0; i < 6; i++) Step(s, 1 / 120f, Vector3.zero);
            }
            int n = Mathf.Clamp(Mathf.RoundToInt(dt * (s.cheap ? 60 : 120)), 1, 6);
            float h = Mathf.Min(dt / n, 1 / 60f);
            for (int i = 0; i < n; i++) Step(s, h, s.wind + globalWind);

            if (ring) for (int r = 0; r <= rows; r++)
            {
                Vector3 m = Vector3.zero;
                for (int c = 0; c < cols; c++) m += x[r * cols + c];
                middle[r] = m / cols;
            }
            System.Array.Copy(x, show, N);
            Tight();
            if (ring && (s.crossings = Through(show, null, .04f)) > 0)   // shorter cloth: a leg may stick out again
                for (int k = 1; k <= (s.cheap ? 4 : 60); k++)
                {
                    Tight();
                    if (k % 12 == 0) Wider(.017f * (k / 12));
                    if ((s.crossings = Through(show, null, k % 12 < 8 ? .04f : .015f)) == 0) break;
                }
            if (ring && s.crossings > 0) Tight();
            for (int i = 0; i < bones.Length; i++) bones[i].rotation = Frame(show, i / cols, i % cols) * keep[i];
        }

        void Step(BlendsmithSway s, float h, Vector3 wind)
        {
            int N = x.Length, C = cols;
            float again = h / step, hold = Mathf.Pow(.09f, h), calm = 1 - Mathf.Pow(.75f, h * 240);
            step = h; time += h;
            Vector3 g = Vector3.down * 9.81f * s.weight, to = chest.TransformDirection(back);
            to.y = 0; to = to.sqrMagnitude > .09f ? to.normalized : -s.transform.forward;
            for (int c = 0; c < C; c++) { old[c] = x[c]; x[c] = pin[c]; }
            for (int i = 0; i < N; i++) move[i] = (x[i] - old[i]) * again;
            for (int i = C; i < N; i++)
            {
                int c = i % C, l = c > 0 ? i - 1 : ring ? i + C - 1 : i, r = c < C - 1 ? i + 1 : ring ? i - C + 1 : i, u = i - C, d = i + C < N ? i + C : i;
                Vector3 n = Vector3.Cross(x[r] - x[l], x[d] - x[u]).normalized;
                float gust = Mathf.PerlinNoise(time * 1.9f - i / C * .35f, (ring ? Mathf.Abs(c - C / 2) : c) * .30f + 5) * 2 - 1;
                Vector3 rel = wind * (1 + s.gusts * gust * 1.4f) - move[i] / h;
                float f = Vector3.Dot(rel, n) * (rel.magnitude * s.capeAir + 1.3f);
                f = 12 * (float)System.Math.Tanh(f / 12);
                Vector3 v = Vector3.Lerp(move[i], (move[l] + move[r] + move[u] + move[d]) * .25f, calm) * hold;
                old[i] = x[i];
                x[i] += Vector3.ClampMagnitude(v + (n * f + g) * (h * h), 9 * h + (move[i % C]).magnitude);
            }
            int rounds = s.cheap ? 2 : 3;
            float top = .04f * size;
            for (int c = 0; c < C; c++) top += pin[c].y / C;
            if (ring) for (int e = 1; e < 3; e++) top = Mathf.Max(top, Mathf.Min(Mathf.Max(leg[e].position.y, leg[e + 2].position.y), leg[e].position.y + .10f * size) + .09f * size);
            for (int k = 0; k < rounds; k++)
            {
                for (int i = 0; i < links.Length; i++)
                {
                    ref var q = ref links[i];
                    Vector3 d = x[q.b] - x[q.a];
                    float m = Mathf.Max(d.magnitude, 1e-6f), e = (m - q.size) / m;
                    d *= e * (e > 0 ? q.pull : q.shove >= 0 ? q.shove : -q.shove * s.capeStiffness);
                    if (q.a < C) { if (q.b >= C) x[q.b] -= d; }
                    else { d *= .5f; x[q.a] += d; x[q.b] -= d; }
                }
                if (k == 0) continue;
                if (ring) for (int i = C; i < N; i++)                    // never inside the shape that the legs give a skirt
                {
                    Vector3 o = chest.TransformDirection(outward[i]), edge = new Vector3(-o.z, 0, o.x), p = Vector3.zero;
                    for (int e = 0; e < 2; e++) p += lean[e][i] * (Mathf.Max(0, Vector3.Dot(goal[e][i] - x[i] - p, lean[e][i])) * share[e][i]);
                    p += edge * (Vector3.Dot(Vector3.Lerp(goal[1][i], goal[0][i], left[i]) - x[i] - p, edge) * .1f);
                    p.y = Mathf.Min(p.y, Mathf.Min(top, Mathf.Max(goal[0][i].y, goal[1][i].y) + .06f * size) - x[i].y);      // a high kick does not turn it inside out, and it never stays up
                    x[i] += p; old[i] += p;
                }
                if (ring) Through(x, old, .02f);
                for (int j = 0; j < body.Length; j++)
                {
                    for (int i = C; i < N; i++)
                    {
                        float near = body[j].r + reach;
                        if (Away(j, x[i]).sqrMagnitude > near * near) continue;
                        if (ring) to = chest.TransformDirection(outward[i]);
                        Vector3 p = Push(j, x[i], room[j * N + i], to);
                        x[i] += p; old[i] += p;                          // touching the body stops the cloth, it does not throw it
                        Between(j, i, i - C, to);
                        if (i % C > 0) Between(j, i, i - 1, to); else if (ring) Between(j, i, i + C - 1, to);
                    }
                }
                if (under != null) Outside();
                Ground(s);
            }
        }

        void Between(int j, int a, int b, Vector3 to)
        {
            int N = x.Length;
            Vector3 p = Push(j, (x[a] + x[b]) * .5f, Mathf.Min(room[j * N + a], room[j * N + b]), to);
            x[a] += p; old[a] += p;
            if (b >= cols) { x[b] += p; old[b] += p; }
        }

        // Where a leg has gone through the skirt, bring that piece of cloth back in front of the leg: _through() in rig.py.
        int Through(Vector3[] v, Vector3[] was, float most)
        {
            int found = 0;
            if (body.Length != 6) return 0;
            for (int j = 0; j < body.Length; j++)
            {
                int first = j - j % 3, part = j % 3;                     // thigh, shin, foot
                Vector3 u = body[j].p, d = body[j].d, knee = body[first + 1].p, bend = knee - (body[first].p + knee + body[first + 1].d) * .5f;
                bool bent = bend.magnitude > body[j].r * .5f;
                for (int i = 0; i < rows * cols; i++)
                {
                    int k = i % cols < cols - 1 ? i + 1 : i + 1 - cols;
                    for (int half = 0; half < 2; half++)
                    {
                        int b = half == 0 ? k : k + cols, c = half == 0 ? k + cols : i + cols;
                        float t = Hits(u, d, v[i], v[b], v[c]);
                        if (t < 0) continue;
                        found++;
                        // A knee, the heel or the toes stick out: the cloth goes over them. Else it goes to the front of the leg.
                        bool over = true; Vector3 tip = u + d, w = d;
                        if (bent && (part == 0 && t > .5f || part == 1 && t < .4f)) { tip = knee; w = bend; }
                        else if (part == 0 || part == 1 && t <= .5f) over = false;
                        w.Normalize();
                        Front(v, was, j, i, over, tip, w, most); Front(v, was, j, b, over, tip, w, most); Front(v, was, j, c, over, tip, w, most);
                    }
                }
            }
            return found;
        }

        static float Hits(Vector3 u, Vector3 d, Vector3 p, Vector3 q, Vector3 r)
        {
            Vector3 e1 = q - p, e2 = r - p, h = Vector3.Cross(d, e2), o = u - p;
            float det = Vector3.Dot(e1, h);
            if (Mathf.Abs(det) < 1e-12f) return -1;
            float a = Vector3.Dot(o, h) / det;
            if (a < 0 || a > 1) return -1;
            Vector3 g = Vector3.Cross(o, e1);
            float b = Vector3.Dot(d, g) / det, t = Vector3.Dot(e2, g) / det;
            return b >= 0 && a + b <= 1 && t > 0 && t < 1 ? t : -1;
        }

        void Front(Vector3[] v, Vector3[] was, int j, int i, bool over, Vector3 tip, Vector3 w, float most)
        {
            if (i < cols) return;
            if (!over) w = lean[j / 3][i];
            Vector3 p = w * Mathf.Clamp(body[j].r - Vector3.Dot(over ? v[i] - tip : Away(j, v[i]), w), 0, (over ? 2 : 1) * most * size);
            v[i] += p;
            if (was != null) was[i] += p;
        }

        void Wider(float by)                                                     // stubborn poses: start from a wider skirt
        {
            for (int i = cols; i < show.Length; i++)
            {
                Vector3 d = x[i] - middle[i / cols]; d.y = 0;
                show[i] = x[i] + d.normalized * (by * size * (i / cols));
            }
            Tight();
        }

        void Tight()                                                     // the bones cannot stretch
        {
            for (int i = cols; i < show.Length; i++) show[i] = show[i - cols] + (show[i] - show[i - cols]).normalized * down[i - cols];
        }

        // Whatever is in front of a limb goes to its back.
        Vector3 Push(int j, Vector3 p, float r, Vector3 to)
        {
            Vector3 d = Away(j, p);
            if (d.sqrMagnitude >= r * r) return Vector3.zero;
            Vector3 e = d + to * Mathf.Max(0, .5f * r - Vector3.Dot(d, to));
            return e.normalized * r - d;
        }

        void Ground(BlendsmithSway s)
        {
            if (!s.floor) return;
            Vector3 up = s.transform.up, side = s.transform.right, o = s.transform.position;
            float thick = .010f * size, R = s.roundFloor * size;
            for (int i = cols; i < x.Length; i++)
            {
                Vector3 p;
                if (R > 0)
                {
                    float a = Vector3.Dot(x[i] - o, side), b = Vector3.Dot(x[i] - o, up) + R, l = Mathf.Sqrt(a * a + b * b);
                    if (l >= R + thick || l < 1e-5f) continue;
                    p = (side * a + up * b) * ((R + thick) / l - 1);
                }
                else
                {
                    float low = Vector3.Dot(x[i] - o, up) - thick;
                    if (low >= 0) continue;
                    p = up * -low;
                }
                x[i] += p; old[i] += p;
            }
        }
    }
}
