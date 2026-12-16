# Bulut Kamera

Bu depoda Bulut Kamera 1.5-dev Android kaynak paketi ve otomatik APK derleme iş akışı bulunur.

## Kamera desteği

- ONVIF ile yerel ağda cihaz keşfi
- RTSP üzerinden doğrudan canlı görüntü
- Dahua / Imou, Hikvision / HiLook, XMEye / iCSee, Uniview, Reolink, Axis ve TP-Link Tapo için RTSP yol ön ayarları
- Kamera profillerini ve parolalarını cihazda güvenli saklama
- En fazla 9 RTSP akışını 3x3 görünümde açma
- XMEye / iCSee cihazları için DVRIP bağlantı/giriş testi
- Dahua P2P tüneli (uyumluluk gerçek kamera ile ayrıca doğrulanmalıdır)

RTSP ön ayarları marka/model/firmware farklılıklarını garanti etmez. Kamera RTSP'yi etkinleştirmeli ve kullanıcı hesabının görüntüleme izni olmalıdır. Özel RTSP yolu gerekiyorsa elle girilebilir. Bulut paylaşımı ve P2P erişimi cihaz sahibinin yetkilendirmesini gerektirir.

## APK derleme ve uygulama içi güncelleme

GitHub Actions içindeki **Build Bulut Kamera APK** iş akışı, kaynak ZIP dosyasını açar; Android kaynaklarına gerekli yamaları uygular, yerel kütüphaneleri derler ve Android unit testlerini çalıştırır. Başarılı derleme APK'yı GitHub Release olarak yayımlar. Uygulamadaki **Güncellemeleri kontrol et** düğmesi en son yayımlanan sürümü denetler.

- Kaynak: `BulutKamera-1.5-dev-kaynak.zip`
- İş akışı: `.github/workflows/build-apk.yml`
- Actions artifact: `bulut-kamera-1.5-dev-debug-apk`

Fiziksel kamera testi, gerçek cihaz testi yerine geçmez; APK derlemesinin başarılı olması protokol uyumluluğunu tek başına kanıtlamaz.
