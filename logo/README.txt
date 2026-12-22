Tek logo kaynağı: logo/logo.jpg

logo/logo.jpg dosyasına kullanıcının verdiği ORİJİNAL fotoğraf yüklenir. Bu dosya hiçbir zaman değiştirilmez.

Otomatik üretim (tek üretici: scripts/generate_logo_assets.py):
- Android ana ekranı / uygulama simgesi: Ayarlar ekranındakiyle aynı arka planı temizlenmiş logo işareti, açık Bulut tema zemini üzerinde. Adaptive ikonun ön planı şeffaf kalır.
- Açılış ekranı: aynı arka planı temizlenmiş işaretin Android açılış alanına ortalanmış kopyası.
- Uygulama içi logo: aynı arka planı temizlenmiş işaret.

Üç görünüm de logo/logo.jpg kaynağından üretilir. Kaynak fotoğraf değiştirilmez. Eski elle çizilmiş vektör ikonlar ve alternatif logo üreticileri kullanılmaz; scripts/check_logo_gate.py bunların yeniden eklenmesini derleme sırasında hata yapar.

Derleme iş akışı üreticiyi Android derlemesinden önce çalıştırır ve ardından kaynak/APK logo kapısını çalıştırır. Kaynak görsel yoksa veya logo kaynakla eşleşmiyorsa derleme durur.
