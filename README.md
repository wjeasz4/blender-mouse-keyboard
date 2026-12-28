# Blendsmith

![A floating island with a watchtower, trees and a running hero, all made by the skill](docs/cover.jpg)

**A Claude skill that makes 3D models and animations in Blender for you, in the background, while you keep using your computer.**

You describe what you want. Claude builds it in Blender without opening a window, looks at pictures of the result, fixes what is wrong, and gives you a `.blend` file and an `.fbx` ready for Unity.

![A knight, a ranger, a wizard, a fox and a treasure chest in a forest, all made by the skill](docs/showcase.jpg)

Realistic people, from one sentence each:

![Four realistic people: a bearded man in a jacket, a woman in a striped blouse, an old man in a suit, a worker in overalls](docs/people.jpg)

In fantasy clothes, tailored to each body, with capes that swing in every animation:

![A ranger in green and leather, a knight in plate armor with a red cape, a mage in a blue robe](docs/fantasy.jpg)

Seven haircuts, laid lock by lock:

![Seven hairstyles from the front and the side](docs/hair.jpg)

![The same face neutral, smiling, angry and surprised](docs/face.jpg)

![Watchtower made by the skill](docs/tower.jpg)

![Walk cycle made by the skill](docs/walk.jpg)

![Fox running, frame by frame](docs/fox.jpg)

The same models inside Unity:

![Knight, wizard, fox and chest rendered in Unity](docs/unity.jpg)

*Everything on this page was made with the scripts in [`examples/`](examples). Only the title text on the first picture was added afterwards.*

## What you can ask for

- "Make a low-poly watchtower for my mobile game."
- "Make a hero character with walk, run, idle and attack animations."
- "Make a realistic man of 40, big, with a beard, who blinks and talks."
- "Make a realistic knight in plate armor with a red cape. He should attack, block and fall."
- "Make a wizard with a long beard, a pointed hat and a glowing staff."
- "Make a fox that walks and runs."
- "Make a realistic old treasure chest, wood and rusty iron."
- "Here is a picture. Make this chest in the same style."
- "This model looks crude. Improve it."

## Why use it

- **Your mouse and keyboard stay free.** Blender runs invisibly in the background.
- **Fast.** On a laptop with an RTX 5060, the characters, the fox and the trees above each take about 6 to 16 seconds to build, check and render. The realistic chest takes about 27, because its textures are baked. Claude's own thinking and writing time comes on top.
- **It checks its own work.** Claude looks at the model from several angles after every version and corrects it.
- **It measures what eyes miss.** Floating pieces, flickering surfaces, inside-out faces, sliding feet and loops that jump are detected automatically.
- **Game-ready.** One material per model in most cases, separate animation clips, a valid Humanoid avatar for people, and the exact movement speed to use so feet do not slide.
- **Tested in Unity.** If Unity is installed, Claude can import the result into a throwaway project and look at it there. Your own projects are not touched.

## Requirements

- [Blender](https://www.blender.org/download/) 5.0 or newer (tested on 5.3, Windows 11)
- Python 3
- Claude Code, in the terminal or the desktop app
- Optional: Unity, for the Unity test (tested on Unity 6000.7, Built-in and URP)

No Blender add-on or MCP server is needed, except for realistic people (next section).

## Installation

**Windows (PowerShell)**

```powershell
git clone https://github.com/wjeasz4/blendsmith "$env:USERPROFILE\.claude\skills\blendsmith"
```

**macOS and Linux**

```bash
git clone https://github.com/wjeasz4/blendsmith ~/.claude/skills/blendsmith
```

Start a new Claude session and ask for a model, or type `/blendsmith` followed by your request.

To update later, run `git pull` in that folder. If Blender is installed in an unusual place, set the `BLENDER` environment variable to its path.

Updating from the old name, `blender-mouse-keyboard`? Delete that folder and install again as above.

## Realistic people (optional)

They need one extra download of about 490 MB. Claude asks you first, or you can run it yourself:

```bash
python scripts/setup_human.py
```

It installs the free [MPFB](https://extensions.blender.org/add-ons/mpfb/) extension and the skin, eye, hair and clothes packs of the [MakeHuman community](https://static.makehumancommunity.org/assets/assetpacks.html) from their official sites. They are not stored in this repository because of their size, and because MPFB has its own licence (GPL). The packs are CC0: you may use the characters in commercial games.

You get adults of any age and build, clothed, with a full skeleton including fingers, three detail levels, and 52 face shapes with the standard ARKit names. They wear modern clothes or one of three fantasy outfits (knight, ranger, mage) in the colors you want. A light version for phones has about 25,000 triangles up close and 4,000 far away.

Thirteen clips are ready for every person: idle, walk, run, jump, attack, punch, hit, death, block, wave, cheer, talk and sit.

## Using the models in Unity

1. Copy [`unity/BlenderModelsImporter.cs`](unity/BlenderModelsImporter.cs) into a folder called `Editor` in your project. You do this once.
2. Create a folder called `BlenderModels` and copy the `.fbx` into it **together with the files of the same name beside it** (the textures and `_clips.txt`).

Textures, rig, looping and cape movement are then set up for you. Nothing outside `BlenderModels` is changed. Without the script it also works, but you have to make those settings by hand.

3. For realistic people, copy [`unity/BlendsmithFace.cs`](unity/BlendsmithFace.cs) anywhere in your project and add it to the character. It blinks, looks around, smiles, gets angry, and moves the mouth while an audio source plays.

## Tips for better results

1. **Give a reference picture.** Nothing improves the result more.
2. Say the style and where it will be used: "low-poly, for a mobile strategy game".
3. Say what you do not like about a version. Rebuilding takes seconds.

## What it is not good at

Film-quality humans, a likeness of a specific person, animal fur, simulated cloth and exact lip sync. Realistic people are at the level of a mobile or indie game: long hair looks a little stiff, and a cape follows the prepared clips but does not react to wind. Animals are stylized. For more, a ready-made model or motion capture works better, and the skill will tell you so.

## Try it without Claude

```bash
python scripts/make.py examples/tower.py --ground
python scripts/make.py examples/party.py
python scripts/make.py examples/fox.py
python scripts/make.py examples/chest.py
python scripts/make.py examples/human.py      # after setup_human.py
python scripts/make.py examples/fantasy.py    # after setup_human.py
python scripts/unity_check.py fox.fbx chest.fbx
```

The files are written to the current folder. `party.py` makes the ranger; set the environment variable `WHO` to `knight` or `wizard` for the others. `human.py` makes the guard; `WHO` can be `worker`, `officer` or `professor`. `fantasy.py` makes the knight; `WHO` can be `ranger` or `mage`, and `MOBILE=1` makes the light version.

## Files

| File | What it is |
|---|---|
| `SKILL.md` | Main instructions for Claude |
| `references/` | Guides for modeling, animation and working in an open Blender window |
| `scripts/kit.py` | Building blocks: beveled parts, roofs, arches, colors, FBX export |
| `scripts/character.py` | Complete characters: faces, hair, hands, clothes, armor |
| `scripts/human.py` | Realistic people: body, face, skin, beard, clothes, face shapes, detail levels |
| `scripts/hair.py` | Haircuts for realistic people, laid lock by lock |
| `scripts/wardrobe.py` | Armor, leather, robes and capes measured to the body |
| `scripts/setup_human.py` | One-time download for realistic people |
| `scripts/textures.py` | Realistic wood, stone, metal, leather and cloth, baked to textures |
| `scripts/rig.py` | Skeletons for people and four-legged animals, walk, run, idle, ten more ready-made clips, capes, custom clips, motion checks |
| `scripts/review.py` | Renders the review pictures |
| `scripts/check.py` | Finds geometry defects |
| `scripts/make.py` | Runs everything with one command |
| `scripts/unity_check.py` | Tests an FBX in a throwaway Unity project |
| `unity/` | Import script and face controller for your own Unity project |
| `examples/` | Everything shown on this page |

The first version worked by clicking through Blender with the mouse and keyboard. That mode still exists for when you want to change a scene in an open window.

## Türkçe

Blendsmith, Claude'un Blender'da 3D model ve animasyon yapmasını sağlar: binalar, eşyalar, yüzlü ve kıyafetli karakterler, hayvanlar, ağaçlar, gerçekçi dokulu nesneler ve gerçekçi insanlar. Blender arka planda, penceresiz çalışır; bu sırada bilgisayarını kullanmaya devam edebilirsin. Claude her sürümün görüntüsüne bakar, hataları düzeltir ve sana `.blend` ile Unity'ye hazır `.fbx` dosyasını verir. Unity kuruluysa sonucu ayrı bir deneme projesinde de kontrol edebilir.

**Kurulum:** yukarıdaki komutu çalıştır, yeni bir oturum aç ve ne istediğini yaz: "Mobil oyunum için kılıçlı bir şövalye yap, yürüsün ve koşsun."

**Unity'ye aktarma:** `unity/BlenderModelsImporter.cs` dosyasını projende `Editor` adlı bir klasöre bir kez kopyala. Sonra `BlenderModels` adlı bir klasör aç ve `.fbx` dosyasını yanındaki aynı adlı dosyalarla birlikte içine at. Doku, iskelet ve döngü ayarları kendiliğinden yapılır.

**Gerçekçi insanlar:** bir kereye mahsus `python scripts/setup_human.py` komutu gerekir (resmi sitelerden yaklaşık 490 MB indirir; Claude önce sana sorar). Sonra "40 yaşında, sakallı, iri bir adam yap" demen yeter. Karakter giyinik gelir, parmakları ve 52 yüz ifadesi vardır. Unity'de `unity/BlendsmithFace.cs` dosyasını karaktere eklersen göz kırpar, etrafa bakar, gülümser ve ses çalarken ağzını oynatır.

**Zırh ve pelerin:** "Kırmızı pelerinli, zırhlı gerçekçi bir şövalye yap" diyebilirsin. Şövalye, korucu ve büyücü kıyafeti her bedene kendi ölçüsünde dikilir, renkleri değişir. Pelerin her harekette sallanır. Yedi saç modeli ve 13 hazır hareket vardır: bekleme, yürüme, koşma, zıplama, saldırı, yumruk, darbe alma, ölüm, savunma, el sallama, sevinme, konuşma, oturma. Telefon için "hafif sürüm" istemen yeter.

**Zayıf olduğu işler:** film kalitesinde insan, belirli bir kişiye birebir benzetme, hayvan kürkü, kumaş simülasyonu, kelimesi kelimesine dudak senkronu.
