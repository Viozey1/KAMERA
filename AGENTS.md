# Bulut Kamera — Agent Rules

- Hardcoded UI colors, dimensions, corner radii, and font declarations are prohibited in Android screens and components.
- New screens and components must use only the shared design-system resources and styles.
- If a new token or style is needed, add it to the central theme/resource files first.
- Do not change screen appearance, layout, navigation, actions, or behavior during design-system infrastructure/migration work unless explicitly requested.
- Preserve QR, P2P/DMSS, XMEye FunSDK, RTSP, recording, and playback implementations. UI refactors must not alter camera engines or protocol bridges.
- Keep video rendering surfaces and their overlays behaviorally intact.
- Run the design-system audit, unit tests, and `./gradlew assembleDebug` (or the repository's documented Gradle wrapper equivalent) before reporting completion.


## Zorunlu tasarım sistemi kuralı
Sabit renk/boyut/font yasak. Sadece tema rolleri ve ortak stiller. Yeni ekran/bileşen eklerken önce bu stillere bak, yeni stil gerekirse önce tema dosyasına ekle.
