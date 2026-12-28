"""Many different people in one go.

python crowd.py village 20 --out folder [--seed 1] [--realistic] [--clips Idle,Walk,Run]

Themes: village, city, army, fantasy. Every person gets another body, face, hair, clothes and colors; no two look the same.
Stylized people share ONE small palette texture and one set of clips (Humanoid, so in Unity every person can play them).
--realistic makes them with human.py instead (setup_human.py first): slower, with textures of their own.
Writes <Theme>_01.fbx ... and a picture of the whole group. In a script: crowd.person(), crowd.build().
"""
import os
import random
import sys

SKIN = ["#f3cdb0", "#ecc0a0", "#e3a985", "#d3966e", "#c98d68", "#a86f4a", "#8a5638", "#6b402a"]
HAIR = ["#1d1613", "#2c211c", "#4a2d1c", "#6b4429", "#8f4a26", "#b5532a", "#c99a4e", "#e0bf78"]
GREY = ["#8f8a84", "#b8b3ab", "#d9d5cf"]
EYES = ["#5a4632", "#3f2e22", "#4a7fa5", "#4f8a4c", "#7a8a94"]
# tops, second colors, trousers, boots
THEMES = {
    "village": dict(top=["#8c7a4f", "#6f7d4a", "#9a6b45", "#7a5a4a", "#a8905f", "#5f7466", "#8a4f3c", "#b09a72", "#5c6b80", "#7d6a86"], top2=["#d8c9a4", "#5a4632", "#c7a867", "#46513a", "#e0d6bd", "#6b3b30"],
                    pants=["#5b4a3c", "#6a5a44", "#4a4238", "#7a6a50", "#3f4438"], boots=["#4a3324", "#5a3b26", "#33261d"], outfit=["tunic"] * 5 + ["shirt"] * 3 + ["robe"], hats=["strawhat"] * 3 + ["hood"] * 2 + [None] * 5),
    "city": dict(top=["#3d5a80", "#c44536", "#2a9d8f", "#e9c46a", "#6d597a", "#f1efe9", "#2b2d42", "#84a98c", "#e07a5f", "#577590"], top2=["#22223b", "#f2e9e4", "#9a8c98", "#264653", "#eeeeee"],
                 pants=["#2f3e5c", "#33343a", "#5c6470", "#8a7a62", "#1f2430"], boots=["#26262b", "#f0efeb", "#6b4a34", "#8c2f2b"], outfit=["shirt"], hats=[None] * 6 + ["cap"] * 2 + ["beanie"] * 2),
    "army": dict(top=["#59613f", "#4f5a44"], top2=["#39402b"], pants=["#4d5538", "#454d36"], boots=["#2b2822"], outfit=["shirt"], hats=["combathelm"] * 4 + ["cap"]),
    "fantasy": dict(top=["#4f7d4a", "#2f4f86", "#5a4aa8", "#8e2f35", "#3f7f6a", "#8c7a4f", "#40455a"], top2=["#d8c08a", "#d9b25a", "#c9d0d8", "#35563c"],
                    pants=["#6a5340", "#3a3f4c", "#40376e", "#5b4a3c"], boots=["#5a3b26", "#3b3e48", "#40302a"], outfit=["tunic", "armor", "robe", "armor", "tunic"], hats=["nasal", "visor", "horned", "wizardhat", "crown", "hood", None, None, None]),
}


def person(rng, theme="village", used=None):
    """Random settings for character.make() plus "wear", a hat from gear.py or this file. used: a set that prevents doubles."""
    T = THEMES[theme]
    for _ in range(200):
        old, skin = rng.random() < .25, rng.choice(SKIN)
        hair = (rng.choice(["short", "short", "spiky", "ponytail", "bun", "bob", "long", "bald"]), rng.choice(GREY if old else HAIR[:4] if skin in SKIN[5:] else HAIR))
        wear = rng.choice(T["hats"])
        outfit = rng.choice(T["outfit"])
        if wear == "wizardhat":
            outfit = "robe"
        if wear in ("nasal", "visor"):
            outfit = "armor"
        top = rng.choice(T["top"])
        key = (hair, outfit, top, wear)
        if used is None or not any(sum(a == b for a, b in zip(key, u)) > 2 for u in used):
            break
    if used is not None:
        used.add(key)
    top2 = rng.choice([c for c in T["top2"] if c != top])
    colors = dict(top=top, top2=top2, pants=rng.choice(T["pants"]), boots=rng.choice(T["boots"]), belt=rng.choice(["#33241a", "#4a3324", "#5a4632"]))
    if theme == "fantasy" and rng.random() < .45:
        colors["cape"] = rng.choice(["#35563c", "#a8343a", "#2f4f86", "#4a3f6b"])
    face = dict(eye_size=rng.uniform(.86, 1.12), nose=rng.uniform(.75, 1.45), smile=rng.uniform(-.01, .035), mouth=rng.uniform(.08, .12), brow_angle=rng.uniform(-9, 14))
    if hair[0] in ("short", "bald", "spiky", "long") and rng.random() < .42:
        face["beard"] = hair[1]
    return dict(height=rng.uniform(1.5, 1.84), head=rng.uniform(.182, .212), build=rng.choice(["slim", "normal", "normal", "strong", "stout"]), skin=skin, eyes=rng.choice(EYES[:2] if skin in SKIN[5:] else EYES),
                hair=hair, outfit=outfit, colors=colors, face=face, wear=wear)


def real_person(rng, theme="village"):
    """Random settings for human.make()."""
    man = rng.random() < .5
    old = rng.random() < .3
    age = rng.randint(55, 80) if old else rng.randint(20, 50)
    color = rng.choice(GREY if old else HAIR[:7])
    cloth = rng.choice(["#a98f62", "#7b7f57", "#8b6a4c", "#6f7f86", "#9a8a70", "#84594a", "#c2b28c", "#5f6b4e"])
    outfit = {"village": "villager" if man else "maid", "army": "soldier", "fantasy": rng.choice(["knight", "ranger", "mage", "villager" if man else "maid"])}.get(theme)
    colors = {"villager": dict(cloth=cloth, vest=rng.choice(["#6b4a30", "#4c4a3a", "#5a2f2a", "#3f4a52"]), hood=rng.choice(["#5a5f3c", "#6a3f33", "#46505c", "#7a6a48"]), pants=rng.choice(["#5b4a36", "#4a4a44", "#6a5a48"])),
              "maid": dict(skirt=rng.choice(["#5d6b4a", "#6b4a4a", "#4a5a6b", "#7a6248", "#5a4a66"]), vest=rng.choice(["#7a3b34", "#3f5a4a", "#4a4666", "#6b5030"]), apron=rng.choice(["#e6decb", "#cbbd9c", "#b7bfae"]))}.get(outfit)
    race = rng.choice([{"caucasian": 1}, {"caucasian": .6, "asian": .4}, {"caucasian": .6, "african": .4}, {"african": 1}, {"asian": 1}])
    return dict(gender="male" if man else "female", age=age, height=rng.uniform(1.64, 1.90) if man else rng.uniform(1.53, 1.76), muscle=rng.uniform(.3, .8), weight=rng.uniform(.3, .8), race=race,
                seed=rng.randint(1, 10 ** 6), eyes=rng.choice(["brown", "brown", "blue", "green"]), hair=(rng.choice(["crop", "messy", "part", "slick", "curly", "buzz"] if man else ["bob", "long", "curly", "slick"]), color),
                beard=(rng.choice(["stubble", "short", "full", "moustache"]), color) if man and rng.random() < .6 else None, outfit=outfit, colors=colors, mobile=True)


def _hat(name, m, s):
    """Soft hats that gear.py does not have."""
    import math
    import kit as k
    import gear
    if name == "hood":
        P = [gear._shell("hood", s, [(-1.05, 1.02), (-.6, 1.14), (.0, 1.17), (.4, 1.14), (.75, .97), (1.0, .66), (1.16, .28)], m.cap, .012)]
        c = k.ball("c", (s.w * 1.62, s.d * 2.4, (s.t + s.c) * .80), (0, -s.d * 1.12, -s.c * .12), m=m.cap, sides=16)
        return [gear._cut(P[0], c), k.limb("point", [(0, s.d * .55, s.t * .95, .06), (0, s.d * 1.05, s.t * .85, .04), (0, s.d * 1.4, s.t * .45, .008)], m.cap, 8, 6)]
    if name == "beanie":
        return [gear._shell("beanie", s, [(.22, 1.08), (.5, 1.07), (.8, .95), (1.02, .66), (1.14, .25)], m.cap, .01), gear._band(s, s.t * .16, s.t * .42, 1.08, m.cap2, .012)]
    P = [gear._shell("cap", s, [(.30, 1.06), (.55, 1.04), (.8, .90), (1.0, .60), (1.08, .2)], m.cap, .008), k.ball("button", (.02, .02, .012), (0, 0, s.t * 1.08), m=m.cap2, sides=8)]
    P.append(k.prism("peak", [(s.w * .92 * math.sin(a), s.d * .5 + s.d * 1.02 * math.cos(a)) for a in (math.pi * (i / 10 - .5) for i in range(11))], .010, (0, -s.d * .42, s.t * .34), (102, 0, 0), m.cap2, .003))
    return P


NAMES = {"village": "Villager", "city": "Citizen", "army": "Trooper", "fantasy": "Adventurer"}


def build(theme="village", count=20, seed=1, out=".", clips=("Idle", "Walk", "Run", "Talk")):
    """Stylized crowd. Returns [(armature, mesh)]."""
    import bpy
    import kit as k
    import rig
    import gear
    import motions
    import character
    from mathutils import Matrix
    rng, used, crowd = random.Random(seed), set(), []
    tag = NAMES[theme]
    os.makedirs(out, exist_ok=True)
    for i in range(count):
        s = person(rng, theme, used)
        wear, name = s.pop("wear"), f"{tag}_{i + 1:02}"
        arm, body = character.make(name, hat=bool(wear) and wear != "crown", **s)
        if wear:
            hs = gear.head_size(arm)
            m = gear._Mats({"cap": s["colors"]["top2"], "cap2": s["colors"]["pants"], "paint": s["colors"]["top"], "cloth": s["colors"]["top2"]}, True, 0)
            P = gear.make(wear, m, True, 0, hs) if wear in gear.PIECES else _hat(wear, m, hs)
            h = k.join("hat", P)
            h.data.transform(Matrix.Translation(hs.at))
            h.vertex_groups.new(name="head").add(list(range(len(h.data.vertices))), 1.0, "REPLACE")
            bpy.ops.object.select_all(action="DESELECT")
            h.select_set(True)
            body.select_set(True)
            bpy.context.view_layer.objects.active = body
            bpy.ops.object.join()
        for x in body.data.materials:                       # the next person must not repaint this one
            x.name = f"{i + 1}_{x.name}"
        arm.name = arm.data.name = name + "_Rig"
        body.name = body.data.name = name
        crowd.append((arm, body))
    lead = crowd[0][0]
    make = {"Idle": lambda: rig.idle(lead), "Walk": lambda: motions.play(lead, "Walk_Loop"), "Run": lambda: motions.play(lead, "Jog_Fwd_Loop", "Run"), "Talk": lambda: motions.play(lead, "Idle_Talking_Loop", "Talk")}
    for c in clips:
        make[c]() if c in make else motions.play(lead, c)
    rig.rest(lead)
    k.atlas([b for _, b in crowd], os.path.join(out, tag + "_palette.png"), tag + "_palette")
    for i, (arm, body) in enumerate(crowd):
        k.export_fbx(os.path.join(out, body.name + ".fbx"), [arm, body], clips=i == 0)
    tris = [sum(len(f.vertices) - 2 for f in b.data.polygons) for _, b in crowd]
    cols = max(4, round(count ** .5 * 1.7))
    for i, (arm, body) in enumerate(crowd):
        r, c = divmod(i, cols)
        arm.location = ((c - (cols - 1) / 2) * 1.15 + (.5 if r % 2 else 0), r * 1.5, 0)
    k.save(os.path.join(out, tag + ".blend"))
    print(f"INFO crowd: {count} people, {min(tris)}-{max(tris)} triangles each, one shared texture, clips in {tag}_01.fbx")
    return crowd


if __name__ == "__main__" and "bpy" not in sys.modules:
    import argparse
    import subprocess
    import tempfile
    from concurrent.futures import ThreadPoolExecutor
    HERE = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser()
    ap.add_argument("theme", choices=THEMES)
    ap.add_argument("count", type=int)
    ap.add_argument("--out", default=".")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--realistic", action="store_true")
    ap.add_argument("--clips", default="Idle,Walk,Run,Talk")
    a = ap.parse_args()
    out, tag = os.path.abspath(a.out), NAMES[a.theme]
    os.makedirs(out, exist_ok=True)
    head = f"import sys, random; sys.path.insert(0, {HERE!r})\nimport crowd, kit as k\nk.reset()\n"

    def go(text, *more):
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as f:
            f.write(head + text)
        p = subprocess.run([sys.executable, os.path.join(HERE, "make.py"), f.name, *more], capture_output=True, text=True, encoding="utf-8", errors="replace")
        os.remove(f.name)
        print("\n".join(ln for ln in p.stdout.splitlines() if ln.startswith(("INFO crowd", "WARN", "SHEET", "SPEED", "HUMAN", "CHECK", "DONE", "BUILD")) or "Error" in ln))
        return p.returncode
    if not a.realistic:
        sys.exit(go(f"crowd.build({a.theme!r}, {a.count}, {a.seed}, {out!r}, {tuple(a.clips.split(','))!r})\n", "--views", "hero,front", "--clips", "none"))
    rng = random.Random(a.seed)
    jobs = []
    for i in range(a.count):
        name, s = f"{tag}_{i + 1:02}", real_person(rng, a.theme)
        play = "import motions, rig\n" + "".join(f"motions.play(arm, {c!r}, {n!r})\n" for n, c in (("Idle", "Idle_Loop"), ("Walk", "Walk_Loop"), ("Run", "Jog_Fwd_Loop"), ("Talk", "Idle_Talking_Loop")) if n in a.clips.split(",")) if i == 0 else ""
        jobs.append(f"import os, human, rig\nos.chdir({out!r})\narm = human.make({name!r}, path={name!r}, **{s!r})\n{play}rig.rest(arm)\nk.save({name + '.blend'!r})\nk.export_fbx({name + '.fbx'!r}, clips={i == 0})\n")
    with ThreadPoolExecutor(2) as pool:
        sys.exit(max(pool.map(lambda j: go(j, "--views", "hero", "--clips", "none"), jobs)))
