# blender-mouse-klavye

Claude'un Blender'ı mouse ve klavyeyle kullanarak **3D model** ve **animasyon** yapması için bir skill.

> Durum: ilk sürüm. Henüz gerçek bir Blender projesinde test edilmedi.

## Ne yapar?

- Python kodu yazmak yerine Blender arayüzünü kullanır: tıklar, kısayollara basar, değerleri sayıyla girer.
- Aşama aşama ilerler: plan, kaba form veya ana pozlar, detay, kontrol.
- Her aşamada ekran görüntüsüne bakar, hataları bulur ve düzeltir.
- Sonucu Unity için hazırlar (FBX).

## Gerekenler

- Blender
- Claude'da bilgisayar kontrolü (computer use)

## Kurulum

**Claude uygulaması:** Bu klasörü `SKILL.md` ile birlikte zip yap ve skill olarak yükle.

**Claude Code:**

```bash
git clone https://github.com/wjeasz4/blender-mouse-klavye ~/.claude/skills/blender-mouse-klavye
```

## Örnek istekler

- "Bu görseldeki stilde low-poly bir kule yap, mouse ve klavye kullan."
- "Bu karaktere 30 FPS yürüme döngüsü yap."
- "Bu animasyon robotik duruyor, düzelt."

## Sınırlar

- Python'dan daha yavaştır.
- Gerçekçi insan, yüz ve hayvan modellerinde zayıftır. Bunlarda hazır model veya mocap düzenlemek daha iyidir.
- Skill çalışırken mouse ve klavyeye dokunmayın.

## Dosyalar

| Dosya | İçerik |
|---|---|
| `SKILL.md` | Ana talimatlar |
| `references/modelleme.md` | Modelleme aşamaları |
| `references/animasyon.md` | Animasyon aşamaları |
| `references/kisayollar.md` | Blender kısayolları |
