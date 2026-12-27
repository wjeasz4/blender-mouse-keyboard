---
name: blender-mouse-klavye
description: "Blender'ı mouse ve klavyeyle kullanarak 3D model ve animasyon yapar, düzeltir. Karakter, bina, eşya, yürüme, saldırı, idle, kamera işlerinde; sonuç kaba veya robotik göründüğünde de kullan."
---

# Blender: mouse ve klavye ile modelleme ve animasyon

Blender'ı bir insan gibi arayüzden kullan. Bu skill bilgisayar kontrolü (ekran görüntüsü, tıklama, tuş) ister. Yoksa bunu kullanıcıya söyle ve dur. Kullanıcı izin vermeden Python veya Blender MCP'ye geçme. Arayüzle çok uzun sürecek bir iş çıkarsa bunu söyle ve seçimi ona bırak.

Temel kural: yap, bak, düzelt. Ekran görüntüsüne bakmadan hiçbir aşamaya bitti deme.

Kullanıcıyla sade bir dille konuş ve aşama aşama ilerle.

## Hangi dosyayı oku

- Her işte: `references/kisayollar.md`
- Model yapılacaksa: `references/modelleme.md`
- Animasyon yapılacaksa: `references/animasyon.md`
- İkisi de isteniyorsa önce modeli bitir, sonra iskeleti (rig) kur, en son animasyona geç.

## Başlangıç

1. Blender için ekran erişimi iste. Kullanıcıya çalışırken mouse ve klavyeye dokunmamasını söyle.
2. Ekran görüntüsü al. Sürümü, açık dosyayı, modu ve panelleri not et.
3. Açık dosyada iş varsa File > Save As ile yeni adla kopya kaydet. Kullanıcının nesnelerini silme, orijinal dosyanın üstüne yazma.
4. Arayüz dilini kontrol et. Menü adları İngilizce değilse karşılığını ekrandan bul.
5. Eksikse tek soruda sor: ne yapılacak, hangi stil, nerede kullanılacak, referans görsel var mı.

## Arayüzü güvenilir kullanma

- Kısayol, imlecin altındaki panele gider. Tuşa basmadan önce imleci doğru panelin üstüne getir.
- Fareyle göz kararı sürükleme, sayı yaz: `G` `Z` `1.5` `Enter`.
- Kesin konum, dönüş ve boyut için `N` panelindeki alanlara çift tıkla, değeri yaz, `Enter`.
- Komutu bulamazsan `F3` ile adını ara. Menülerde kaybolmaktan hızlıdır.
- Son işlemin ayarını sol alttaki panelden veya `F9` ile değiştir.
- Küçük panelde çalışma: imleci panele getir, `Ctrl+Space` ile büyüt, işin bitince aynı tuşla küçült.
- Tıklamadan önce hedefi yakınlaştırılmış görüntüde doğrula.
- Yanlış mod en sık hatadır. Her aşamada sol üstteki moda bak: Object, Edit, Pose.
- Her 2-3 işlemden sonra ekran görüntüsü al. Yanlışsa hemen `Ctrl+Z`.
- Aynı işlem iki kez başarısız olursa tekrarlama, menüden başka yol dene.
- Her aşama sonunda `Ctrl+S` ile kopyayı kaydet.

## Kalite döngüsü

Her aşamadan sonra:

1. Görüntü al. Modelde birkaç açıdan, animasyonda birkaç kareden.
2. En önemli 3 sorunu yaz.
3. Düzelt ve aynı açıdan veya kareden tekrar bak.
4. En fazla 3 tur yap. Sorun sürüyorsa açıkça söyle ve hazır model veya hazır hareket öner.

## Sınırlar

- Serbest elle sculpt ve gerçekçi insan, yüz, hayvan bu yöntemle zayıf olur. Baştan söyle. Hazır model veya mocap alıp düzenlemeyi öner.
- Hazır dosyada lisansı kontrol et. Hesap açma, ödeme ve şifre girme işlerini kullanıcı yapar. Dosya indirmeden önce sor.

## Teslim

Yeni adla kaydet. Ne yapıldığını, dosyanın yerini ve kalan kusurları kısaca söyle.
