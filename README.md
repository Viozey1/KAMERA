# Bulut Kamera

Bu depoda Bulut Kamera 1.5-dev Android kaynak paketi, uzaktan değiştirilebilir arayüz ayarları ve isteğe bağlı APK derleme iş akışı bulunur.

## Kamera desteği

- ONVIF ile yerel ağda cihaz keşfi
- RTSP üzerinden doğrudan canlı görüntü
- Dahua / Imou, Hikvision / HiLook, XMEye / iCSee, Uniview, Reolink, Axis ve TP-Link Tapo için RTSP yol ön ayarları
- Kamera profillerini ve parolalarını cihazda güvenli saklama
- En fazla 9 RTSP akışını ızgarada açma
- XMEye / iCSee cihazları için DVRIP bağlantı/giriş testi
- Dahua P2P tüneli (uyumluluk gerçek kamera ile ayrıca doğrulanmalıdır)

RTSP ön ayarları marka/model/firmware farklılıklarını garanti etmez. Kamera RTSP'yi etkinleştirmeli ve kullanıcı hesabının görüntüleme izni olmalıdır. Özel RTSP yolu gerekiyorsa elle girilebilir. Bulut paylaşımı ve P2P erişimi cihaz sahibinin yetkilendirmesini gerektirir.

## Derleme yapmadan arayüz güncelleme

Uygulama açılırken `remote-ui.json` dosyasını GitHub'dan alır ve son ayarları cihazda önbelleğe alır. Bu dosyadaki desteklenen değerler değiştirilince APK derlemeden şu ayarlar güncellenebilir:

- Uygulama başlığı ve ekrandaki bazı buton yazıları
- Kanal ızgarasının sütun sayısı
- Aynı anda açılacak kanal sayısı (1–9)
- Izgara kutularının yüksekliği
- Kayıtlı kamera, marka seçimi ve gelişmiş alanların görünürlüğü

İnternet yoksa son indirilen ayarlar, o da yoksa uygulamanın varsayılanları kullanılır. Kamera bağlantı motoru, yeni ekran bileşenleri veya Android yerel kodu değişiklikleri uzaktan değiştirilemez; bunlar APK gerektirir.

## APK derleme ve uygulama içi güncelleme

**Build Bulut Kamera APK** GitHub Actions iş akışı artık otomatik çalışmaz. Geliştirme ve arayüz ayarları tamamlandığında GitHub Actions içinden elle başlatılır. Başarılı derleme APK'yı GitHub Release olarak yayımlar. Uygulamadaki **Güncellemeleri kontrol et** düğmesi en son yayımlanan sürümü denetler.

- Kaynak: `BulutKamera-1.5-dev-kaynak.zip`
- Yama betikleri: `scripts/`
- İş akışı: `.github/workflows/build-apk.yml`
- Uzaktan arayüz: `remote-ui.json`
- Actions artifact: `bulut-kamera-1.5-dev-debug-apk`

Fiziksel kamera testi, gerçek cihaz testi yerine geçmez; APK derlemesinin başarılı olması protokol uyumluluğunu tek başına kanıtlamaz.

## Kaynak ağacı ve CI

Android proje kaynakları artık depoda doğrudan `bulutkamera-work/` altında tutulur. GitHub Actions, hem P2P kaynak inceleme işinde hem APK derleme işinde bu klasörü `source/bulutkamera-work/` konumuna kopyalar. Böylece tüm yama betiklerinin beklediği `source/bulutkamera-work/...` yolu değişmeden kalır; workflow ZIP açma adımına bağlı değildir.

`BulutKamera-1.5-dev-kaynak.zip` aktarımın bayt düzeyinde doğrulanmış yedeği olarak korunur. Bu ZIP, workflow tarafından artık kullanılmaz. Yalnızca kaynak ağacı ve yeni workflow doğrulandıktan sonra ayrı ve son bir adımda kaldırılabilir.
