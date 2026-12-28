# Blendsmith

![A floating island with a watchtower, trees and a running hero, all made by the skill](docs/cover.jpg)

**A Claude skill that makes 3D models and animations in Blender for you, in the background, while you keep using your computer.**

You describe what you want. Claude builds it in Blender without opening a window, looks at pictures of the result, fixes what is wrong, and gives you a `.blend` file and an `.fbx` ready for Unity.

![A knight, a ranger, a wizard, a fox and a treasure chest in a forest, all made by the skill](docs/showcase.jpg)

A medieval village kit whose pieces snap together, and people to live in it:

![A street with timber-framed houses, a town gate, a market stall and a well](docs/village.jpg)

![Twenty different villagers in the street](docs/crowd.jpg)

![A knight in plate armor riding a brown horse through the village](docs/rider.jpg)

Animals and creatures with fur, feathers and scales, all animated:

![A bear, a wolf, a flying dragon, a skeleton with a shield, an orc in armor and an eagle](docs/creatures.jpg)

Vehicles whose wheels, doors, sails and propellers are separate parts:

![A truck, a car, a sailing ship and a propeller plane](docs/vehicles.jpg)

Realistic people, from one sentence each:

![Close-ups of a woman with long hair, a man with stubble and an old man with a white beard](docs/portraits.jpg)

![Four realistic people: a bearded man in a jacket, a woman in a striped blouse, an old man in a suit, a worker in overalls](docs/people.jpg)

In fantasy clothes, tailored to each body, with capes that swing in every animation:

![A ranger in green and leather, a knight in plate armor with a red cape, a mage in a blue robe](docs/fantasy.jpg)

And in six more outfits:

![A soldier, a villager, a maid, a king, a ninja and an astronaut walking](docs/outfits.jpg)

Seven haircuts, laid lock by lock:

![Seven hairstyles from the front and the side](docs/hair.jpg)

![The same face neutral, smiling, angry and surprised](docs/face.jpg)

![Watchtower made by the skill](docs/tower.jpg)

![Walk cycle made by the skill](docs/walk.jpg)

![Fox running, frame by frame](docs/fox.jpg)

The same models inside Unity:

![Knight, wizard, fox and chest rendered in Unity](docs/unity.jpg)

Capes, long skirts and robes are real cloth, in every animation and for stylized characters too:

![A running mage, a walking maid, a king kicking and a stylized wizard: each skirt swings around the legs](docs/skirt.jpg)

![Four characters from behind, running and walking, each cape folding in its own way](docs/cape.jpg)

Capes and long hair react live in Unity. From left to right: standing, running, wind from the side, standing again:

![A mage and a knight in Unity whose capes swing with speed and wind](docs/sway.jpg)

*Everything on this page was made with the scripts in [`examples/`](examples). Only the title text on the first picture was added afterwards.*

## What you can ask for

- "Make a low-poly watchtower for my mobile game."
- "Make a hero character with walk, run, idle and attack animations."
- "Make a realistic man of 40, big, with a beard, who blinks and talks."
- "Make a realistic knight in plate armor with a red cape. He should attack, block and fall."
- "Make a wizard with a long beard, a pointed hat and a glowing staff."
- "Make a fox that walks and runs."
- "Make a knight riding a black horse."
- "Make a dragon that flies and attacks."
- "Make a medieval village kit for my game, stone houses."
- "Make 20 different townspeople."
- "Make a yellow taxi with doors that open."
- "Make a realistic old treasure chest, wood and rusty iron."
- "Here is a photo. Make this and compare it with the photo."
- "This model looks crude. Improve it."

## Why use it

- **Your mouse and keyboard stay free.** Blender runs invisibly in the background.
- **Fast.** On a laptop with an RTX 5060, the characters, the fox and the trees above each take about 6 to 16 seconds to build, check and render. The realistic chest takes about 27, because its textures are baked. Claude's own thinking and writing time comes on top.
- **It checks its own work.** Claude looks at the model from several angles after every version and corrects it.
- **It measures what eyes miss.** Floating pieces, flickering surfaces, inside-out faces, sliding feet and loops that jump are detected automatically.
- **It can measure against your photo.** Claude puts your picture and the model side by side from the same angle and reads off what is too wide, too low or missing.
- **Natural motion.** 84 clips made by animators are included and fit every person: walking, sneaking, sword fights, dancing, swimming, sitting and more.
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

You get adults of any age and build, clothed, with a full skeleton including fingers, three detail levels, and 52 face shapes with the standard ARKit names. They wear modern clothes or one of nine tailored outfits (knight, ranger, mage, soldier, villager, maid, king, ninja, astronaut) in the colors you want. A light version for phones has about 25,000 triangles up close and 4,000 far away.

Without this download you still get everything else, including stylized people, crowds, animals, vehicles and the village. Only realistic people, the realistic orc and the realistic knight on the horse need it.

## Using the models in Unity

1. Copy [`unity/BlenderModelsImporter.cs`](unity/BlenderModelsImporter.cs) into a folder called `Editor` in your project. You do this once.
2. Create a folder called `BlenderModels` and copy the `.fbx` into it **together with the files of the same name beside it** (the textures and `_clips.txt`).

Textures, rig, looping and cape movement are then set up for you. Nothing outside `BlenderModels` is changed. Without the script it also works, but you have to make those settings by hand.

3. For realistic people, copy [`unity/BlendsmithFace.cs`](unity/BlendsmithFace.cs) anywhere in your project and add it to the character. It blinks, looks around, smiles, gets angry, and moves the mouth while an audio source plays. Copy [`unity/BlendsmithSkin.shader`](unity/BlendsmithSkin.shader) too: light then sinks into the skin a little, so faces stop looking like plastic. The import script assigns it by itself (Built-in and URP).

4. For a cape or long hair that reacts to movement and wind, add [`unity/BlendsmithSway.cs`](unity/BlendsmithSway.cs) to the character. `BlendsmithSway.globalWind = new Vector3(3, 0, 1);` sets the wind for everyone. Capes and long skirts are small live cloths. In the Unity Editor on a PC one character costs 0.3 to 0.6 ms per frame with `mobile=True` (about 1 ms in full quality), a quarter of that beyond `fullDistance`, and nothing far away or out of view, where the clip moves the cloth. In the settings `capeStiffness` goes from silk to leather, `capeAir` is how much wind it catches.
5. For vehicles, add [`unity/BlendsmithVehicle.cs`](unity/BlendsmithVehicle.cs). Wheels roll with the movement, `steer` turns the front wheels, `Open("Door_L", true)` opens a door. Driving itself stays your own code.

## Tips for better results

1. **Give a reference picture.** Nothing improves the result more.
2. Say the style and where it will be used: "low-poly, for a mobile strategy game".
3. Say what you do not like about a version. Rebuilding takes seconds.

## What it is not good at

Film-quality humans, a likeness of a specific person, close-up animal fur and exact lip sync. Realistic people hold up in a normal game view and in conversations, but not in a film close-up: hair is made of thin locks with painted strands and skin of a 2048 px photo. Capes, long skirts and robes are simulated as cloth; short tunics and jackets follow the legs. In very wild poses a boot can still slip through a hem. Matching a photo works for shape and proportions; fine detail still depends on Claude's eye. The scripts were tested in Unity on a PC, not yet on many phones, so measure a full village or a large crowd on your target device. For more, a ready-made model works better, and the skill will tell you so.

## Try it without Claude

```bash
python scripts/make.py examples/tower.py --ground
python scripts/make.py examples/party.py
python scripts/make.py examples/fox.py
python scripts/make.py examples/chest.py
python scripts/make.py examples/human.py      # after setup_human.py
python scripts/make.py examples/fantasy.py    # after setup_human.py
python scripts/make.py examples/garage.py     # WHO=car, truck, plane, ship
python scripts/make.py examples/bestiary.py   # WHO=wolf, bear, horse, eagle, dragon, skeleton, orc
python scripts/make.py examples/rider.py      # after setup_human.py
python scripts/make.py examples/costumes.py   # after setup_human.py
python scripts/village.py --out village --style plaster
python scripts/crowd.py village 20 --out crowd
python scripts/compare.py photo.jpg car.blend
python scripts/unity_check.py fox.fbx chest.fbx
```

The files are written to the current folder. `party.py` makes the ranger; set the environment variable `WHO` to `knight` or `wizard` for the others. `human.py` makes the guard; `WHO` can be `worker`, `officer` or `professor`. `fantasy.py` makes the knight; `WHO` can be `ranger` or `mage`, and `MOBILE=1` makes the light version.

## Files

| File | What it is |
|---|---|
| `SKILL.md` | Main instructions for Claude |
| `references/` | Guides for modeling, people, animation, the ready-made library and working in an open Blender window |
| `scripts/kit.py` | Building blocks: beveled parts, roofs, arches, colors, FBX export |
| `scripts/character.py` | Complete characters: faces, hair, hands, clothes, armor |
| `scripts/human.py` | Realistic people: body, face, skin, beard, clothes, face shapes, detail levels |
| `scripts/hair.py` | Haircuts for realistic people, laid lock by lock |
| `scripts/wardrobe.py` | Armor, leather, robes and capes measured to the body |
| `scripts/outfits.py` | Soldier, villager, maid, king, ninja, astronaut |
| `scripts/gear.py` | Swords, axes, bows, staffs, shields, helmets, crowns and hats |
| `scripts/crowd.py` | Many different people at once |
| `scripts/beasts.py`, `creatures.py`, `fur.py` | Horse, wolf, bear, eagle, dragon, skeleton, orc, riding and fur |
| `scripts/vehicles.py` | Car, truck, plane, ship |
| `scripts/village.py` | Medieval village kit |
| `scripts/motions.py`, `data/` | 84 recorded motions and the code that fits them to any person |
| `scripts/compare.py` | Compares a model with a photo |
| `scripts/setup_human.py` | One-time download for realistic people |
| `scripts/textures.py` | Realistic wood, stone, metal, leather and cloth, baked to textures |
| `scripts/rig.py` | Skeletons for people and four-legged animals, walk, run, idle, ten more ready-made clips, capes, custom clips, motion checks |
| `scripts/review.py` | Renders the review pictures |
| `scripts/check.py` | Finds geometry defects |
| `scripts/make.py` | Runs everything with one command |
| `scripts/unity_check.py` | Tests an FBX in a throwaway Unity project |
| `unity/` | Import script, and a skin shader, and controllers for faces, capes and hair, and vehicles |
| `examples/` | Everything shown on this page |

The first version worked by clicking through Blender with the mouse and keyboard. That mode still exists for when you want to change a scene in an open window.

## Credits

The motions in `data/motions.npz` come from [Quaternius](https://quaternius.com/)' Universal Animation Library 1 and 2 (Standard), released as CC0. Realistic people are built with [MPFB](https://extensions.blender.org/add-ons/mpfb/) and the asset packs of the MakeHuman community, which are downloaded separately.

## Türkçe

Blendsmith, Claude'un Blender'da 3D model ve animasyon yapmasını sağlar: binalar, eşyalar, yüzlü ve kıyafetli karakterler, hayvanlar, ağaçlar, gerçekçi dokulu nesneler ve gerçekçi insanlar. Blender arka planda, penceresiz çalışır; bu sırada bilgisayarını kullanmaya devam edebilirsin. Claude her sürümün görüntüsüne bakar, hataları düzeltir ve sana `.blend` ile Unity'ye hazır `.fbx` dosyasını verir. Unity kuruluysa sonucu ayrı bir deneme projesinde de kontrol edebilir.

**Kurulum:** yukarıdaki komutu çalıştır, yeni bir oturum aç ve ne istediğini yaz: "Mobil oyunum için kılıçlı bir şövalye yap, yürüsün ve koşsun."

**Unity'ye aktarma:** `unity/BlenderModelsImporter.cs` dosyasını projende `Editor` adlı bir klasöre bir kez kopyala. Sonra `BlenderModels` adlı bir klasör aç ve `.fbx` dosyasını yanındaki aynı adlı dosyalarla birlikte içine at. Doku, iskelet ve döngü ayarları kendiliğinden yapılır.

**Gerçekçi insanlar:** bir kereye mahsus `python scripts/setup_human.py` komutu gerekir (resmi sitelerden yaklaşık 490 MB indirir; Claude önce sana sorar). Sonra "40 yaşında, sakallı, iri bir adam yap" demen yeter. Karakter giyinik gelir, parmakları ve 52 yüz ifadesi vardır. Unity'de `unity/BlendsmithFace.cs` dosyasını karaktere eklersen göz kırpar, etrafa bakar, gülümser ve ses çalarken ağzını oynatır. `unity/BlendsmithSkin.shader` dosyasını da projeye atarsan ten plastik gibi değil, gerçek deri gibi ışık alır.

**Zırh ve pelerin:** "Kırmızı pelerinli, zırhlı gerçekçi bir şövalye yap" diyebilirsin. Dokuz kıyafet (şövalye, korucu, büyücü, asker, köylü, hizmetçi, kral, ninja, astronot) her bedene kendi ölçüsünde dikilir, renkleri değişir. Kılıç, balta, yay, asa, kalkan, miğfer ve taç gibi eşyalar ele ve başa oturur. Pelerin her harekette sallanır. Yedi saç modeli ve animatörlerin hazırladığı 84 doğal hareket vardır: yürüme, koşma, sinsice ilerleme, kılıç dövüşü, dans, yüzme, oturma ve daha fazlası. Telefon için "hafif sürüm" istemen yeter.

**Hayvanlar ve yaratıklar:** at, kurt, ayı, kartal, ejderha, iskelet ve ork; kürkleri, pulları ve hareketleriyle. "Ata binen bir şövalye yap" diyebilirsin.

**Araçlar:** araba, kamyon, uçak ve yelkenli. Tekerlekler, kapılar, pervane ve yelkenler ayrı parçalardır. Unity'de `unity/BlendsmithVehicle.cs` tekerlekleri döndürür, kapıları açar.

**Orta çağ köyü ve kalabalık:** 2 metrelik düzende birbirine oturan ev, sur, kapı, pazar ve sokak parçaları; sıva, taş veya ahşap. "20 farklı köylü yap" dersen hepsi birbirinden farklı olur ve tek küçük dokuyu paylaşır.

**Rüzgâr:** `unity/BlendsmithSway.cs` dosyasını karaktere eklersen pelerin, uzun etek ve cübbe gerçek kumaş gibi kıvrılır, dalgalanır, bacaklara ve yere takılır; uzun saç da harekete ve rüzgâra canlı tepki verir. `capeStiffness` kumaşın sertliğini, `capeAir` rüzgârı ne kadar tuttuğunu ayarlar.

**Fotoğrafla karşılaştırma:** fotoğraf verirsen Claude modeli aynı açıdan yan yana koyar ve neyin fazla geniş, alçak veya eksik olduğunu ölçer.

**Zayıf olduğu işler:** film kalitesinde insan, belirli bir kişiye birebir benzetme, yakından bakılan hayvan kürkü, kelimesi kelimesine dudak senkronu. Unity'de bilgisayarda denendi; büyük köyü ve kalabalığı kendi telefonunda ölçmek gerekir.
