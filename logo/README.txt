Tek logo kaynağı: logo.jpg

logo/logo.jpg dosyasına kullanıcının verdiği ORİJİNAL fotoğraf yüklenir. Bu dosya hiçbir zaman değiştirilmez.

Otomatik üretim:
- Android ana ekranı / uygulama simgesi: logo.jpg fotoğrafının tamamı; arka planı kaldırılmaz ve görüntü kırpılmaz.
- Açılış ekranı: aynı fotoğraftan arka planı kaldırılmış şeffaf PNG.
- Uygulama içi logo: açılış ekranıyla aynı şeffaf PNG.

Üretim betiği: scripts/generate_logo_assets.py
Derleme iş akışı bu betiği Android derlemesinden önce çalıştırır. Kaynak fotoğraf yoksa derleme güvenli biçimde durur. Arka plan köşelerden güvenle ayrılamazsa betik hata verir; orijinal fotoğrafa dokunmaz.
