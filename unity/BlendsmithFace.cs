// Optional. Add to a character made with scripts/human.py: blinking, moods, eye movement and talking.
// Works with any model that has ARKit-named blend shapes.
using System.Collections.Generic;
using UnityEngine;

public class BlendsmithFace : MonoBehaviour
{
    public enum Mood { Neutral, Smile, Angry, Sad, Surprised }

    public SkinnedMeshRenderer face;
    public Mood mood;
    [Range(0, 1)] public float strength = 1;
    public bool blink = true;
    public bool lookAround = true;
    [Tooltip("Moves the mouth without sound.")] public bool talking;
    [Tooltip("Optional: the mouth follows the loudness of this voice.")] public AudioSource voice;
    public float voiceGain = 12;

    static readonly Dictionary<Mood, string> Moods = new Dictionary<Mood, string>
    {
        { Mood.Neutral, "" },
        { Mood.Smile, "mouthSmileLeft .8 mouthSmileRight .8 cheekSquintLeft .5 cheekSquintRight .5 eyeSquintLeft .25 eyeSquintRight .25" },
        { Mood.Angry, "browDownLeft 1 browDownRight 1 noseSneerLeft .5 noseSneerRight .5 mouthPressLeft .5 mouthPressRight .5 eyeSquintLeft .4 eyeSquintRight .4" },
        { Mood.Sad, "browInnerUp .9 mouthFrownLeft .8 mouthFrownRight .8 eyeSquintLeft .2 eyeSquintRight .2" },
        { Mood.Surprised, "browInnerUp .8 browOuterUpLeft .8 browOuterUpRight .8 eyeWideLeft .8 eyeWideRight .8 jawOpen .3" },
    };

    static readonly Dictionary<Mood, KeyValuePair<string, float>[]> parsed = new Dictionary<Mood, KeyValuePair<string, float>[]>();
    readonly Dictionary<string, int> index = new Dictionary<string, int>();
    bool[] lids, wide;
    float[] now, goal;
    readonly float[] samples = new float[256];
    float time, nextBlink = 1.5f, shut, nextLook = 1, lookX, lookY, mouth;

    void Awake() { Find(); }
    void LateUpdate() { Tick(Time.deltaTime); }

    public void Find()
    {
        if (!face)
            foreach (var r in GetComponentsInChildren<SkinnedMeshRenderer>())
                if (r.sharedMesh && r.sharedMesh.GetBlendShapeIndex("eyeBlinkLeft") >= 0) { face = r; break; }
        if (!face) { enabled = false; return; }
        now = new float[face.sharedMesh.blendShapeCount];
        goal = new float[now.Length];
        lids = new bool[now.Length];
        wide = new bool[now.Length];
        index.Clear();
        for (int i = 0; i < now.Length; i++)
        {
            string n = face.sharedMesh.GetBlendShapeName(i);
            index[n] = i;
            lids[i] = n.StartsWith("eyeBlink");
            wide[i] = n.StartsWith("eyeWide");
        }
    }

    static KeyValuePair<string, float>[] Shapes(Mood m)
    {
        if (parsed.TryGetValue(m, out var list)) return list;
        var p = Moods[m].Split(' ');
        list = new KeyValuePair<string, float>[p.Length / 2];
        for (int i = 0; i < list.Length; i++)
            list[i] = new KeyValuePair<string, float>(p[2 * i], float.Parse(p[2 * i + 1], System.Globalization.CultureInfo.InvariantCulture));
        return parsed[m] = list;
    }

    void Add(string shape, float v)
    {
        if (index.TryGetValue(shape, out int i)) goal[i] = Mathf.Clamp01(goal[i] + v);
    }

    public void Tick(float dt)
    {
        if (!face || goal == null) return;
        time += dt;
        System.Array.Clear(goal, 0, goal.Length);
        foreach (var s in Shapes(mood)) Add(s.Key, strength * s.Value);

        if (lookAround)
        {
            if (time > nextLook) { nextLook = time + Random.Range(.8f, 3f); lookX = Random.Range(-.3f, .3f); lookY = Random.Range(-.15f, .15f); }
            Add(lookX > 0 ? "eyeLookOutLeft" : "eyeLookInLeft", Mathf.Abs(lookX));
            Add(lookX > 0 ? "eyeLookInRight" : "eyeLookOutRight", Mathf.Abs(lookX));
            Add(lookY > 0 ? "eyeLookUpLeft" : "eyeLookDownLeft", Mathf.Abs(lookY));
            Add(lookY > 0 ? "eyeLookUpRight" : "eyeLookDownRight", Mathf.Abs(lookY));
        }

        float open = 0;
        if (voice && voice.isPlaying)
        {
            voice.GetOutputData(samples, 0);
            float e = 0; foreach (float s in samples) e += s * s;
            open = Mathf.Clamp01(Mathf.Sqrt(e / samples.Length) * voiceGain);
        }
        else if (talking) open = Mathf.Clamp01(Mathf.PerlinNoise(time * 7, 0) * 1.5f - .3f);
        mouth = Mathf.Lerp(mouth, open, 1 - Mathf.Exp(-25 * dt));
        float round = Mathf.PerlinNoise(0, time * 4);
        Add("jawOpen", mouth * .45f);
        Add("mouthFunnel", mouth * round * .5f);
        Add("mouthLowerDownLeft", mouth * .4f); Add("mouthLowerDownRight", mouth * .4f);
        Add("mouthStretchLeft", mouth * (1 - round) * .3f); Add("mouthStretchRight", mouth * (1 - round) * .3f);

        float k = 1 - Mathf.Exp(-12 * dt);
        for (int i = 0; i < now.Length; i++) now[i] = Mathf.Lerp(now[i], goal[i], k);

        if (blink && time > nextBlink) { shut = .16f; nextBlink = time + Random.Range(2f, 5.5f); }
        shut = Mathf.Max(0, shut - dt);
        float lid = shut > 0 ? Mathf.Clamp01(Mathf.Sin(shut / .16f * Mathf.PI) * 1.4f) : 0;
        for (int i = 0; i < now.Length; i++)
        {
            float v = lids[i] ? Mathf.Max(now[i], lid) : wide[i] ? now[i] * (1 - lid) : now[i];
            face.SetBlendShapeWeight(i, v * 100);
        }
    }
}
