# Third-party notices

## Code included in this project

- Existing Dahua Rust P2P implementation: see `rust/LICENSE-dh-p2p` (MIT, copyright notice attributed to khoanguyen-3fc, 2023).
- AndroidX / Media3 dependencies retain their upstream licenses; dependency metadata is published by their respective projects.
- No source code from the research candidates below was copied into this update.

## Research-only candidates and license notes

- `voidnullvalue/Icsee-android` – MIT. Its current repository describes DVRIP-Web login, LAN discovery, RTSP playback, keepalive/reconnect, and additional device functions, with real-device verification documented by its author. Its security notes also disclose weaknesses in the tested camera firmware; those claims are not evidence that all XMEye/iCSee models behave identically.
- `sproctor/ONVIF-Camera-Kotlin` – Kotlin Multiplatform ONVIF library candidate. It advertises WS-Discovery, device information, media profiles, stream and snapshot URIs. Maven Central metadata identifies the Android artifact as MIT. The current library docs note Android API 26 or core-library desugaring for lower minSdk versions; this app currently has minSdk 24, so compatibility must be addressed before adding the dependency.
- `thxgp/OnvifCameraViewer` – MIT Android reference app using Kotlin, Media3, and ONVIF discovery/client layers. It is an application architecture reference, not yet imported.
- `khoanguyen-3fc/dh-p2p` – MIT; source lineage for the existing Rust P2P implementation. Upstream describes it as a proof of concept and documents instability/limitations.
- `blackjid/dahua-p2p` – MIT Go implementation candidate. Its README describes per-device credential signing and an updated handshake path; it is research material, not imported.
- `ludufre/dahua-p2p` – its repository states personal/research use only and prohibits commercial use. It was not copied.
- `jackblk/hikvision-isapi-py` – MIT Python reference; not a native Android/Kotlin library.
- `Iakovosv/hikvision-isapi` – PolyForm Strict License 1.0.0; private non-commercial use only under its stated terms, with redistribution and commercial use restricted. Not copied.

License and compatibility checks must be repeated against the exact commit/tag selected for any future integration. Repository-level licenses do not grant rights to Hikvision, Dahua, XMEye, or other vendors' proprietary protocols, SDKs, trademarks, or cloud services.


## 1.5-dev çoklu RTSP araştırması (kod alınmadı)

- Android Developers Media3 RTSP dokümanı: `androidx.media3:media3-exoplayer-rtsp` RTSP canlı/isteğe bağlı oynatma ve RTP-over-RTSP/TCP desteğini açıklar; dokümanda listelenen örnek medya biçimleri H.264, AAC ve AC-3'tür. Uygulama mevcut Media3 RTSP modülünü kullanmaya devam eder. Çoklu oturum sayısı cihaz ve kamera sınırlarına bağlıdır.
- `warren-bank/Android-RTSP-IPCam-Viewer` (GPL-2.0): RTSP/IP kamera akışları için grid ve tam ekran UI referansı; GPL-2.0 nedeniyle kaynak kodu bu projeye kopyalanmadı.
- `stekrdzavac/rtsp-native` (Apache-2.0): saf Kotlin RTSP istemcisi; depo kendi durumunu pre-1.0 olarak belirtir. Bu sürümde Media3 yerine alınmadı.
- `voidnullvalue/Icsee-android` (MIT): Xiongmai/iCSee/XMEye için yerel DVRIP ve RTSP uygulaması; README gerçek cihazda test iddiası ve güvenlik notları içerir. Bu sürümde kod kopyalanmadı.
- `sproctor/ONVIF-Camera-Kotlin`: WS-Discovery, medya profilleri ve stream URI özellikleri olan Kotlin kütüphanesi. Proje `minSdk 24` kullandığından API 26 / core-library-desugaring koşulu çözülmeden eklenmedi.
- `blackjid/dahua-p2p` (MIT): Dahua/KBVision P2P Go uygulaması; mevcut Rust P2P koduna aktarılmadan önce protokol farkları ve cihaz testleri incelenmeli.

Lisanslar ve teknik durumlar 16 Aralık 2026 tarihinde görülebilen depo/dokümantasyon bilgilerine göre kaydedilmiştir; entegrasyon öncesinde seçilecek kesin commit'in lisans dosyası tekrar kontrol edilmelidir.
