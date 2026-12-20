# Kaynak karşılaştırma notu

Üç yüklenen kaynak arşivi ve önceki 1.4-dev kaynak paketi karşılaştırıldı. ZIP bütünlük kontrolleri başarılıdır.

## 1.5-dev değişiklikleri

- 1.4-dev'de bulunan kamera profili kaydetme, favori ve Android Keystore parola saklama korunmuştur.
- `MainActivity.kt` içine en fazla dört kayıtlı RTSP profili için 2×2 canlı görünüm eklendi.
- Her profil için bağımsız Media3 ExoPlayer oturumu ve PlayerView oluşturulur.
- İlk akışın sesi açık, diğer akışların sesi kapalıdır.
- Durdurma ve Activity `onStop()` sırasında tüm çoklu oynatıcılar serbest bırakılır.
- `app/build.gradle` sürümü `1.5-dev` / versionCode 6 olarak güncellendi.
- Rust P2P, DVRIP ve ONVIF kaynakları değiştirilmedi; çalışan eski kodu silinmedi.

## Bilinçli olarak yapılmayanlar

- Dahua P2P profilleri çoklu RTSP ızgarasına eklenmedi.
- Hikvision ISAPI, tam ONVIF medya profili çözümleme ve DVRIP canlı oturumu eklenmedi.
- Otomatik yeniden bağlanma eklenmedi.
- Gradle/Cargo derlemesi, APK ve fiziksel kamera testi yapılmadı.
