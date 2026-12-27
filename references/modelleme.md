# Modelleme

Küp ve silindirleri üst üste koyup bitti deme. Önce büyük form, sonra detay.

## 1. Plan

Başlamadan kısaca yaz:
- Gerçek ölçüler (metre) ve ana oranlar.
- Parça listesi ve her parçanın yapım yöntemi.
- 3-5 renklik palet.
- Modeli tanınır yapan 2-3 özellik.

Referans görsel varsa ön görünüme geç ve Add > Image > Reference ile ekle.

## 2. Kaba form

- `Shift+A` ile basit şekilleri ekle, ölçüleri `N` panelinden sayıyla gir.
- Detay ve malzeme yok.
- Ön, yan ve çapraz açıdan bak. Siluetten ne olduğu anlaşılıyor mu?
- Kullanıcıya göster. Oran kötüyse devam etme.

## 3. Asıl form

| Nesne | Yöntem |
|---|---|
| Simetrik | Yarısını sil, Mirror ekle, Clipping açık |
| Şişe, vazo, kule | Profil çiz, Screw modifier |
| Kablo, boru, dal | Curve ekle, Bevel Depth ver |
| İnce yüzey | Solidify |
| Tekrar eden parça | Array |
| Organik | Tek parça mesh, extrude ve loop cut, sonra Subdivision Surface |
| Delik, kesik | Boolean, ardından temizlik |

Modifier'lar Properties panelindeki mavi anahtar simgesinden eklenir. Önce Object Mode'da `Ctrl+A` > Scale uygula, yoksa Bevel ve Solidify eşit çalışmaz.

## 4. Detay

- Sert yüzeylerde kenarlara Bevel ekle (genelde 2-3 segment). Çok düşük poligonlu stilde az kullan.
- Detayı odak noktalarına topla, bazı yüzeyleri sade bırak.
- Doğal nesnelerde küçük eğim, boyut ve aralık farkı ver.
- Kapı, yaprak, kumaş ve çatıya kalınlık ver.
- Yumuşak yüzeyde sağ tık > Shade Smooth veya Shade Auto Smooth.

## 5. Malzeme ve ışık

- Principled BSDF kullan. Her malzemeye farklı Roughness ver. Metallic genelde 0 veya 1 olur.
- Tam siyah, tam beyaz ve aşırı doygun renkten kaçın.
- Kontrol için nötr zemin ve basit ışık kur.

## 6. Kontrol

Ön, yan, arka, üst ve çapraz açıdan bak. Bir de wireframe görüntüsü al.

- Oranlar referansa uyuyor mu?
- Havada duran veya iç içe geçen parça var mı?
- Siyah leke, ters normal, titreşen yüzey var mı?
- Hâlâ üst üste konmuş küpler gibi mi?
- Arka ve alt taraf unutulmuş mu?

## 7. Temizlik ve Unity

- Edit Mode'da `A`, `M` > By Distance, sonra `Shift+N`.
- Origin'i mantıklı yere koy (karakterde ayak arası, zeminde).
- Nesne ve malzemelere anlaşılır ad ver.
- Hareket edecek karakterde eklem çevresinde en az 3 loop olsun.
- Üçgen sayısını Overlays > Statistics ile gör. Mobil için kaba başlangıç: küçük eşya 100-1.000, bina 500-3.000, karakter 1.500-8.000. Ekranda çok birim varsa düşük tarafta kal.
- UV aç. Prosedürel malzemeler FBX ile geçmez, texture'a bake et veya düz renk kullan.
- File > Export > FBX.
