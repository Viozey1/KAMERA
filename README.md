# Bulut Kamera

Bu depoda Bulut Kamera 1.5-dev kaynak paketi bulunur.

## APK derleme

GitHub Actions içindeki **Build Bulut Kamera APK** iş akışı, kaynak ZIP dosyasını açar; Rust Android yerel kütüphanesini derler, Android unit testlerini çalıştırır ve debug APK üretir.

- Kaynak: `BulutKamera-1.5-dev-kaynak.zip`
- İş akışı: `.github/workflows/build-apk.yml`
- Başarılı derlemede APK, Actions run içindeki `bulut-kamera-1.5-dev-debug-apk` artifact'i olarak yayımlanır.

Fiziksel kamera testi, gerçek cihaz testi yerine geçmez; APK derlemesinin başarılı olması protokol uyumluluğunu tek başına kanıtlamaz.
