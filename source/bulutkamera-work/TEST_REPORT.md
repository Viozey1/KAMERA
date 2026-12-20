# Bulut Kamera 1.5-dev – test ve doğrulama raporu

Tarih: 2026-12-16

## Kaynak kodunda bulunanlar

- `CameraProfile.kt`: RTSP kamera profili veri modeli ve temel alan doğrulamaları.
- `CameraRepository.kt`: profil listesi, ekleme/güncelleme, silme, favori sıralaması ve kamera başına parola saklama.
- `CameraRepository`: parolaları ayrı Android Keystore AES-GCM anahtarlarıyla şifreler; profil JSON'una parola yazmaz.
- `MainActivity.kt`: kayıtlı RTSP kamera profillerini seçme, kaydetme, favorileme ve silme arayüzü.
- `CameraProfileTest.kt`: profil varsayılanları ve geçersiz RTSP portu için birim testleri.
- `MainActivity.kt`: en fazla dört kayıtlı RTSP profili için bağımsız ExoPlayer oturumları ve 2×2 `GridLayout` eklendi.
- Her çoklu görünüm karesinde ayrı durum/hata metni bulunur; ilk kameranın sesi dışındaki sesler kapatılır.
- Çoklu oynatıcılar durdurma ve Activity `onStop()` sırasında serbest bırakılır.
- Dahua P2P çoklu görünüme dahil değildir; otomatik yeniden bağlanma da eklenmemiştir.

## Otomasyon / derleme

| Test | Sonuç | Açıklama |
|---|---|---|
| ZIP bütünlük kontrolü | Başarılı | Üç girdi arşivi ve oluşturulan 1.5-dev arşivi `testzip` kontrolünden geçti. |
| Android Gradle assembleDebug | Çalıştırılamadı | Bu ortamda Gradle çalıştırılabilir dosyası yok. |
| Android unit testleri | Çalıştırılamadı | Gradle çalıştırılamadığı için JUnit testleri yürütülmedi.
| Rust cargo test | Çalıştırılamadı | Bu ortamda Cargo/Rust araçları yok. |
| Android SDK / NDK | Doğrulanamadı | Yerel Android SDK/NDK kurulu değil. |
| APK üretimi | Üretilmedi | APK derlemesi doğrulanmadı. |

## Fiziksel cihaz testleri

Fiziksel kamera ve Android cihaz testi yapılmadı. Bu nedenle aşağıdakiler doğrulanmış özellik değildir:

- ONVIF keşfi ve kimlik doğrulamalı medya profili alma
- RTSP canlı görüntü
- Dahua P2P doğrudan/relay bağlantısı ve HTTP 403 davranışı
- Hikvision ISAPI
- XMEye/iCSee DVRIP gerçek cihaz oturumu
- Kamera profili saklama ve Android Keystore anahtar yaşam döngüsü
- Mobil veri, CGNAT ve uzaktan erişim
- Aynı anda 2–4 RTSP canlı akışı ve cihaz kaynak sınırları
- Çoklu akışta Activity yaşam döngüsü, ses ve oynatıcı kaynaklarının fiziksel cihaz doğrulaması
- Otomatik yeniden bağlanma (henüz uygulanmadı)

Kaynak koduna eklenen özellikler, derlenip cihazda test edilene kadar "kod eklendi, doğrulanmadı" statüsündedir.


## 1.5-dev kaynak kontrolü

- ZIP arşivi oluşturulmadan önce kaynak ağacı statik olarak gözden geçirildi.
- Gradle, Kotlin derleyicisi, Android SDK/NDK, Cargo ve Rust derleyicisi bu çalışma ortamında bulunmadığından derleme veya test sonucu üretilemedi.
- Gerçek RTSP kameralar ve Android cihaz bulunmadığından eşzamanlı akış, codec uyumluluğu, donanım decoder kapasitesi ve yeniden bağlanma davranışı test edilmedi.
- APK üretilmedi.
