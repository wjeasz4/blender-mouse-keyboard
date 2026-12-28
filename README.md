# blender-mouse-keyboard

![A floating island with a watchtower, trees and a running hero, all made by the skill](docs/cover.jpg)

**A Claude skill that makes 3D models and animations in Blender for you, in the background, while you keep using your computer.**

You describe what you want. Claude builds it in Blender without opening a window, looks at pictures of the result, fixes what is wrong, and gives you a `.blend` file and an `.fbx` ready for Unity.

![Watchtower made by the skill](docs/tower.jpg)

![Walk cycle made by the skill](docs/walk.jpg)

*Everything on this page, including the cover scene, was made with the scripts in [`examples/`](examples). Only the title text was added afterwards.*

## What you can ask for

- "Make a low-poly watchtower for my mobile game."
- "Make a hero character with walk, run, idle and attack animations."
- "Here is a picture. Make this chest in the same style."
- "This model looks crude. Improve it."

## Why use it

- **Your mouse and keyboard stay free.** Blender runs invisibly in the background.
- **Fast.** On a laptop with an RTX 5060, the tower above takes about 6 seconds to build, check and render. The character with four animations takes about 10. Claude's own thinking and writing time comes on top.
- **It checks its own work.** Claude looks at the model from several angles after every version and corrects it.
- **It measures what eyes miss.** Floating pieces, flickering surfaces, inside-out faces, sliding feet and loops that jump are detected automatically.
- **Game-ready.** One material with a small palette texture, separate animation clips, and the exact movement speed to use so feet do not slide.

## Requirements

- [Blender](https://www.blender.org/download/) 5.0 or newer (tested on 5.3, Windows 11)
- Python 3
- Claude Code, in the terminal or the desktop app

No Blender add-on or MCP server is needed.

## Installation

**Windows (PowerShell)**

```powershell
git clone https://github.com/wjeasz4/blender-mouse-keyboard "$env:USERPROFILE\.claude\skills\blender-mouse-keyboard"
```

**macOS and Linux**

```bash
git clone https://github.com/wjeasz4/blender-mouse-keyboard ~/.claude/skills/blender-mouse-keyboard
```

Start a new Claude session and ask for a model, or type `/blender-mouse-keyboard` followed by your request.

To update later, run `git pull` in that folder. If Blender is installed in an unusual place, set the `BLENDER` environment variable to its path.

## Tips for better results

1. **Give a reference picture.** Nothing improves the result more.
2. Say the style and where it will be used: "low-poly, for a mobile strategy game".
3. Say what you do not like about a version. Rebuilding takes seconds.

## What it is not good at

Realistic humans, faces, animals, cloth and free sculpting. For those, adapting a ready-made model or motion capture works better, and the skill will tell you so.

## Try it without Claude

```bash
python scripts/make.py examples/tower.py --ground
python scripts/make.py examples/hero.py
```

The files are written to the current folder.

## Files

| File | What it is |
|---|---|
| `SKILL.md` | Main instructions for Claude |
| `references/` | Guides for modeling, animation and working in an open Blender window |
| `scripts/kit.py` | Building blocks: beveled parts, roofs, arches, colors, FBX export |
| `scripts/rig.py` | Character skeleton, walk, run, idle, custom clips, motion checks |
| `scripts/review.py` | Renders the review pictures |
| `scripts/check.py` | Finds geometry defects |
| `scripts/make.py` | Runs everything with one command |
| `examples/` | A tower, an animated character and the cover scene |

The name comes from the first version, which worked by clicking through Blender. That mode still exists for when you want to change a scene in an open window.

## Türkçe

Bu skill, Claude'un Blender'da 3D model ve animasyon yapmasını sağlar. Blender arka planda, penceresiz çalışır; bu sırada bilgisayarını kullanmaya devam edebilirsin. Claude her sürümün görüntüsüne bakar, hataları düzeltir ve sana `.blend` ile Unity'ye hazır `.fbx` dosyasını verir. Kurmak için yukarıdaki komutu çalıştır, yeni bir oturum aç ve ne istediğini yaz: "Mobil oyunum için low-poly bir kule yap."
