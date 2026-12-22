Tek logo kaynağı: logo/logo.jpg

Bu dosya kullanıcının seçtiği ORİJİNAL görseldir; hiçbir zaman değiştirilmez.

- Uygulama içi logo: orijinal JPEG'in tüm piksellerinin kayıpsız RGB PNG kopyası.
- Ana ekran simgesi: orijinal görselin yeniden boyutlandırılmış tam kopyası.
- Android adaptive ikon: aynı orijinal görsel, güvenli alana sığdırılmıştır.
- Açılış: aynı görsel, önceki küçük logo ölçüsü (yaklaşık 482 px bulut genişliği, 1152 px kaynak tuvali) korunarak ortalanır. Android 12+ gündüz/gece açılış temasında açıkça bu kaynak kullanılır.

Bulut, kamera gözü, özgün renkler, zemin ve gölge korunur; arka plan silme, kırpma veya başka bir logo çizme işlemi yoktur. İşletim sisteminin ikon şekli maskesi değişebilir.

Tek üretici scripts/generate_logo_assets.py, Android derlemesinden önce çalışır. scripts/check_logo_gate.py orijinal RGB piksellerini, tüm üretilen PNG'leri, açılış temalarını, manifest bağlantılarını ve APK'deki PNG kaynaklarını doğrular.
