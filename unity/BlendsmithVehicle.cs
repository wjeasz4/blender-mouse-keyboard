// Optional. Add to a car, truck, plane or ship made with scripts/vehicles.py.
// Wheels roll with the distance covered, front wheels and steering wheel turn, doors open and close, propellers spin.
//   v.steer = .5f;  v.Open("Door_L", true);  v.propeller = 1200;
// It only moves the visible parts: driving and flying (Rigidbody, WheelCollider, NavMesh ...) stay your own.
using System.Collections.Generic;
using UnityEngine;

public class BlendsmithVehicle : MonoBehaviour
{
    [Range(-1, 1)] public float steer;
    public float steerAngle = 32;
    [Tooltip("Turns per minute.")] public float propeller;
    [Tooltip("Planes: ailerons, elevator and rudder, -1 to 1.")] public Vector3 stick;
    public float doorSpeed = 2.5f;

    class Part { public Transform t; public Quaternion rest; public string name; public float radius, turn, open, goal, angle; public Vector3 axis; }
    readonly Dictionary<string, Part> parts = new Dictionary<string, Part>();
    Vector3 last;
    bool ready;

    void Awake() { if (!ready) Find(); }
    void Update() { Tick(Time.deltaTime); }

    public IEnumerable<string> Names { get { if (!ready) Find(); return parts.Keys; } }

    /// <summary>Door_L, Door_R, Tailgate, BackDoor_L, Hatch, Door_Cabin, Canopy ...</summary>
    public void Open(string part, bool open) { if (!ready) Find(); if (parts.TryGetValue(part, out var p)) p.goal = open ? 1 : 0; }
    public void Toggle(string part) { if (!ready) Find(); if (parts.TryGetValue(part, out var p)) p.goal = 1 - p.goal; }

    public void Find()
    {
        ready = true; parts.Clear(); last = transform.position;
        foreach (var r in GetComponentsInChildren<MeshRenderer>())
        {
            var t = r.transform;
            if (t == transform) continue;
            var p = new Part { t = t, rest = t.localRotation, name = t.name, axis = Vector3.up };
            Vector3 mid = Local(r.GetComponent<MeshFilter>().sharedMesh.bounds.center, t) - Origin(t);   // from the hinge to the middle of the part
            if (p.name.StartsWith("Wheel")) { var b = r.GetComponent<MeshFilter>().sharedMesh.bounds; p.radius = t.TransformVector(b.extents).magnitude; p.radius = Mathf.Max(.01f, Tall(b, t)); }
            else if (p.name == "Tailgate") { p.axis = Vector3.right; p.angle = Away(p.axis, 95, mid, new Vector3(0, -1, -.2f)); }
            else if (p.name == "Hatch") { p.axis = Vector3.forward; p.angle = Away(p.axis, 80, mid, Vector3.up); }
            else if (p.name == "Canopy") { p.axis = Vector3.right; p.angle = Away(p.axis, 55, mid, Vector3.up); }
            else if (p.name.StartsWith("BackDoor")) p.angle = Away(p.axis, 110, mid, new Vector3(Origin(t).x, 0, -.3f));
            else if (p.name == "Door_Cabin") p.angle = Away(p.axis, 80, mid, Vector3.forward);
            else if (p.name.StartsWith("Door")) p.angle = Away(p.axis, 62, mid, new Vector3(Origin(t).x, 0, 0));
            parts[p.name] = p;
        }
    }

    Vector3 Local(Vector3 v, Transform t) { return transform.InverseTransformPoint(t.TransformPoint(v)); }
    Vector3 Origin(Transform t) { return transform.InverseTransformPoint(t.position); }
    static float Tall(Bounds b, Transform t)
    {
        float y = 0;
        for (int i = 0; i < 3; i++) { Vector3 e = Vector3.zero; e[i] = b.extents[i]; y += Mathf.Abs(t.TransformVector(e).y); }
        return y;
    }
    // The turning direction that moves the part towards "to".
    static float Away(Vector3 axis, float angle, Vector3 mid, Vector3 to)
    {
        return Vector3.Dot(Quaternion.AngleAxis(angle, axis) * mid, to) > Vector3.Dot(Quaternion.AngleAxis(-angle, axis) * mid, to) ? angle : -angle;
    }

    void Turn(Part p, Quaternion q)
    {
        // q is meant in the axes of the vehicle, whatever the axes of the part are
        Quaternion to = Quaternion.Inverse(p.t.parent.rotation) * transform.rotation;
        p.t.localRotation = to * q * Quaternion.Inverse(to) * p.rest;
    }

    public void Tick(float dt)
    {
        float way = Vector3.Dot(transform.position - last, transform.forward);
        last = transform.position;
        foreach (var p in parts.Values)
        {
            if (p.radius > 0)
            {
                p.turn = Mathf.Repeat(p.turn + way / p.radius * Mathf.Rad2Deg, 360);
                float s = p.name.StartsWith("Wheel_F") ? steer * steerAngle : 0;
                Turn(p, Quaternion.Euler(0, s, 0) * Quaternion.Euler(p.turn, 0, 0));
            }
            else if (p.angle != 0)
            {
                p.open = Mathf.MoveTowards(p.open, p.goal, dt * doorSpeed);
                Turn(p, Quaternion.AngleAxis(p.angle * Mathf.SmoothStep(0, 1, p.open), p.axis));
            }
            else if (p.name == "Propeller") { p.turn = Mathf.Repeat(p.turn - propeller * 6 * dt, 360); Turn(p, Quaternion.Euler(0, 0, p.turn)); }
            else if (p.name == "Steering" || p.name == "Helm")
            {
                Vector3 shaft = p.name == "Helm" ? Vector3.forward : new Vector3(0, .5f, -.87f);
                Turn(p, Quaternion.AngleAxis((p.name == "Helm" ? -1 : 1) * steer * 270, shaft));
            }
            else if (p.name == "Rudder") Turn(p, Quaternion.Euler(0, -25 * Mathf.Clamp(stick.z + steer, -1, 1), 0));
            else if (p.name == "Elevator") Turn(p, Quaternion.Euler(22 * stick.y, 0, 0));
            else if (p.name == "Aileron_L" || p.name == "Aileron_R") Turn(p, Quaternion.Euler((p.name.EndsWith("L") ? 1 : -1) * 20 * stick.x, 0, 0));
        }
    }
}
