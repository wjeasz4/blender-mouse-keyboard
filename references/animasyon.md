# Animasyon

Önce pozlar, sonra geçişler, en son canlılık. Hepsini aynı anda yapma.

## 1. Hazırlık

- FPS'i Output panelinden kontrol et (oyun için genelde 30).
- Animation çalışma alanına geç.
- Karakterde iskelet (armature) yoksa önce kur ve modele Automatic Weights ile bağla. Kemik adları .L ve .R ile bitsin, yoksa aynalı yapıştırma çalışmaz.
- Her ana kemiği biraz döndür, hangi eksenin ne yaptığını gör, `Ctrl+Z`.
- Diz ters bükülüyor veya mesh bozuluyorsa önce rig'i düzelt. Animasyon bozuk rig'i kurtarmaz.
- Action Editor'da yeni action oluştur ve ad ver. Eski action'ın üstüne yazma.

## 2. Plan

Kısa bir tablo yaz: kare, poz, ağırlık hangi ayakta.

30 FPS yürüme döngüsü için başlangıç:

| Kare | Poz |
|---|---|
| 1 | Temas: ön topuk yerde, bacaklar açık |
| 5 | Alçak: ağırlık ön bacakta, kalça en aşağıda |
| 9 | Geçiş: arka bacak öne geçiyor |
| 13 | Yüksek: kalça en yukarıda |
| 17 | Karşı temas: 1. karenin aynası |
| 21, 25, 29 | 5, 9 ve 13. karelerin aynası |
| 33 | 1. kareyle aynı (döngü 1-32 oynar) |

Saldırı: hazırlık (yavaş), vuruş (2-4 kare), kısa duraklama, toparlanma.

## 3. Ana pozlar

1. Timeline'daki kare alanına çift tıkla, kareyi yaz.
2. Pozu ver. Sıra: kalça, omurga, bacaklar, kollar, baş, parmaklar. Döndürmeyi sayıyla yap: `R` `X` `X` `25` `Enter`.
3. `A` ile tüm kemikleri seç, `K` menüsünden Location & Rotation keyframe'i ekle. İskelette ölçek de kullanılıyorsa Location, Rotation & Scale seç.
4. Aynası gereken pozda: tüm kemikleri seç, `Ctrl+C`, yeni kareye git, `Ctrl+Shift+V`, keyframe ekle.
5. Dope Sheet'te tüm keyframe'leri seç, `T` > Constant.

Her pozun görüntüsünü al: siluet açık mı, denge doğru mu? Pozları kullanıcıya göster. İyi değilse devam etme.

## 4. Geçişler

- Dope Sheet'te tüm keyframe'leri seç, `T` > Bezier, `V` > Auto Clamped.
- Mekanik sabit hareketler dışında Linear kullanma.
- Büyük hareketlerin arasına yay çizen ara poz koy.
- Döngüde Graph Editor'da kanalları seç, `Shift+E` > Make Cyclic.

## 5. Canlılık

- Kalça önce hareket etsin. Göğüs 1-2 kare, baş ve kollar 2-4 kare sonra gelsin. Bunun için o kemiklerin keyframe'lerini Dope Sheet'te `G` `2` `Enter` ile kaydır. Döngüde baş ve sondaki boşluğu kontrol et.
- Kalça ve omuzlar ters yöne dönsün.
- Vuruş ve inişte hafif aşma, sonra yerine oturma ekle.
- Durağan pozda bile küçük nefes hareketi olsun.

## 6. Kontrol

Oynatırken alınan görüntü yeterli değildir. Önden ve yandan eşit aralıklı en az 8 karede dur ve bak. Hızlı bölümlerde her kareye bak.

- Yerdeki ayak kayıyor mu, zemine giriyor mu?
- Diz veya dirsek ters dönüyor veya fırlıyor mu?
- Uzuvlar gövdenin içinden geçiyor mu?
- El, ayak ve baş yumuşak bir yay çiziyor mu?
- Ağırlık hissi var mı?
- Döngünün son geçişinde atlama var mı?

Sorunları kare numarasıyla yaz ve düzelt.

## 7. Unity

- File > Export > FBX. Add Leaf Bones kapalı, Bake Animation açık.
- Her hareket ayrı ve anlaşılır adlı action olsun.
- IK kullanıldıysa bake edilmiş sonucu kontrol et.

## Mocap

Gerçekçi yürüyüş, koşu, dans veya dövüşte önce hazır hareket öner. Kullanıcı hesabına kendisi girer ve dosyayı kendisi indirir. Sonra içe aktar, ayak kaymasını temizle, 5. ve 6. bölümleri uygula.
