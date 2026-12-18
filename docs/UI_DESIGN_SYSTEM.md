# Bulut Kamera — Ortak Açık Mavi Arayüz Standardı

Bu belge, onaylanan ana ekran konseptinin uygulamanın tamamına yayılması için zorunlu tasarım standardıdır.

## Onaylanan ürün görünümü
- Genel görünüm: açık mavi, beyaz ve çok açık soğuk gri yüzeyler; Bulut Kamera'nın mevcut mavi vurgusu.
- Marka: onaylı `1000063709.png` logosu ve Bulut Kamera adı.
- Ana ekran: üstte logo/marka; hemen altında eşit boyutlu kamera ızgarası; sağ altta yuvarlak `+` kamera ekleme eylemi; altta Ev ve Ayarlar gezinmesi.
- Kamera kutuları: tüm kameralar eşit öncelikte ve aynı boyutta; kullanıcı seçmedikçe bir kamera diğerinden büyük gösterilmez.
- Yazı, ikon, buton, alan, kart, diyalog, açılır menü, sekme, boş durum, hata ve yükleme durumları aynı mavi/açık renk sistemine uyar.

## Kapsam — ekran atlanmayacak
Tasarım denetimi ve uygulama kapsamı en az aşağıdaki akışları kapsar:
1. Açılış/splash ve izin ekranları.
2. Ana ekran, kamera ızgarası, boş kamera durumu ve kamera ekleme `+` eylemi.
3. Kamera ekleme yöntemleri: QR tarama, galeriden QR, IP/RTSP, marka/model profili, P2P/DMSS, XMEye/FunSDK ve desteklenen diğer yöntemler.
4. Kamera listesi, kamera kartı menüleri, favoriler, silme/onay diyalogları.
5. Canlı izleme, çoklu ızgara, tek kanal/tam ekran, yatay görünüm, ses ve görüntü kontrolleri.
6. Kamera ayrıntıları, bağlantı durumu, kanal keşfi ve bağlantı tanılama ekranları.
7. Kayıt başlatma/izin akışı, kayıt arşivi, kayıt ayrıntısı, paylaşma/silme ve oynatma.
8. Fotoğraf yakalama ve galeri/dosya seçicisi akışları.
9. ONVIF keşif, PTZ ve preset ekranları.
10. Hareket algılama ve deneysel özellik ekranları.
11. Kamera yedekleme/dışa aktarma/içe aktarma.
12. Ayarlar, uygulama bilgisi, sürüm ve OTA güncelleme ekranları.
13. Bildirim, izin, hata, boş, yükleniyor, çevrimdışı ve bağlantı başarısız durumları.

## Uygulama kuralları
- Görsel sistem mevcut ekranların eylemlerini, view ID'lerini, gezinme davranışını ve veri bağlarını değiştirmez.
- QR çözümleme, P2P/DMSS, XMEye FunSDK, RTSP oynatma, kayıt/oynatma ve OTA işlevleri yalnızca görsel değişiklik bahanesiyle yeniden yazılmaz.
- Video yüzeyleri, TextureView, SurfaceView ve PlayerView arka plan/renk dönüşümünden hariç tutulur.
- Kamera akışları ve tüm kamera kartları eşit ızgara kuralına uyar.
- Karanlık temaya veya yeşil/grafit palette geri dönüş yapılmaz; onaylanan açık mavi konsept esas alınır.
- Ortak stil yardımcıları tek başına yeterli sayılmaz: her ekranın özel çizilmiş bileşenleri, diyalogları, menüleri, spinner/listeleri ve sistem çubukları ayrıca denetlenir.
- Her ekran için kaynak envanteri, görsel değişiklik ve regresyon kontrolü tutulur.

## Kabul kriterleri
- Ekran envanterindeki her ekran/akış kontrol edilmiş olmalı.
- Ana ekran düzeni onaylanan konsepte uymalı.
- Tüm ekranlar aynı açık mavi tasarım dilini kullanmalı.
- Kamera motorları ve kullanıcı eylemleri değişmeden kalmalı.
- Korunan kaynak karşılaştırma kontrolleri geçmeli.
- Birim testleri ve APK derlemesi başarılı olmalı.
- Gerçek cihazda ekran ekran doğrulama ayrıca yapılmalı; CI başarısı cihaz testi olarak sunulmamalı.
