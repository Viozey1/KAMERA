# Bulut Kamera — Geliştirme Defteri

Bu dosya, yeni konuşmalarda geliştirme bağlamını kaybetmemek için tutulur. Her anlamlı geliştirme sonunda güncellenmelidir.

## Ürün hedefi
## Zorunlu merkezi tema mimarisi (yeni çalışma)

- Tek görsel kaynak: `BulutThemeStudio.kt` içindeki `BulutThemeProfile`, `BulutThemeColors`, `BulutThemeStore` ve `BulutThemeComponents`. Yeni UI, renk/font/şekil değerlerini ekran içinde tanımlamak yerine bu katmandan almalı.
- Ortak fabrika kapsamı: buton, metin, kart, giriş alanı, menü öğesi, ikon; yeni eklenen dialog/popup, durum rozeti ve kamera aksiyon kontrolleri de aynı profile bağlandı.
- Ekran giriş kapısı: uygulama Activity'leri `BulutVisualSystem` üzerinden aktif temayı uygulamalı. Tema doğrulayıcısı manifestteki Activity'leri tarar; ortak görsel sisteme bağlanmayan yeni ekran CI kontrolünü geçemez.
- Görsel sistem kamera akış yüzeylerini ve QR/P2P/XMEye/RTSP/ONVIF işlevlerini değiştirmek için kullanılmaz. Tema yalnızca sunum katmanını yönetir.
- Sınır: mevcut eski ekranların her özel çizilmiş görünümü henüz tamamen ortak fabrikalara taşınmış değildir. Bu ekranlar aşamalı taşınacak; yeni ekranlar için zorunlu giriş denetimi devrededir.

Bulut Kamera'yı mümkün olduğunca kapsamlı, güvenilir ve profesyonel bir Android kamera yönetim uygulamasına dönüştürmek. Benzer kamera uygulamalarının ve açık kaynak GitHub projelerinin özellikleri düzenli incelenir; uygun özellikler kendi mimarimize uyarlanır.

## Değişmez koruma kuralları
- Mevcut Bulut Kamera teması ve görsel kimliği korunur.
- Çalışan özellikler sırf alternatif bulundu diye değiştirilmez.
- QR çözümleme, P2P bağlantı/tünel ve XMEye FunSDK bağlantı akışları korumalıdır. Kullanıcı açıkça izin vermedikçe bu kodlara müdahale edilmez.
- Yeni alternatifler mümkünse ayrı, varsayılan olarak kapalı/deneysel modül olarak eklenir. Kararlı özellikler etkilenmez.
- Her değişiklikte önce kaynak/bağımlılık/etki analizi; sonra küçük ve izole yama; ardından derleme, test ve korumalı dosya karşılaştırması yapılır.
- Başarısız veya devam eden derleme başarılı diye sunulmaz. APK, artefakt ve sürüm adı doğrulanmadan hazır denmez.
- Ücretli servis/altyapı gerektiren çözümlerden kaçınılır; ücretsiz ve cihaz üzerinde çalışan çözümler tercih edilir.

## Açık kaynak ve kod kullanımı
GitHub projeleri, uygulamalar ve protokoller özellik keşfi için araştırılır. Kod doğrudan kopyalanmadan önce lisans, atıf, telif, bağımlılık, güvenlik ve uyumluluk kontrol edilir. Lisansın izin verdiği kod uygun bildirimlerle alınabilir; izin vermeyen kod kopyalanmaz, aynı işlev temiz biçimde yeniden uygulanır. Güvensiz, terk edilmiş veya kaynağı belirsiz kod eklenmez.

## Uygulamada mevcut olduğu bilinen altyapı
- QR kamera ekleme/çözümleme
- P2P bağlantı
- XMEye FunSDK bağlantısı
- Dahua/DMSS desteği ve kanal keşfi
- ONVIF WS-Discovery
- DVRIP test istemcisi
- V380 protokol modülü
- RTSP canlı görüntü ve çoklu kamera görünümü
- RTSP TCP/UDP bağlantı kurtarma (doğrudan IP akışında; P2P/XMEye yolundan ayrı)
- Genel RTSP bağlantı tanılama ekranı
- Kamera profili/ayar altyapısı ve OTA güncelleme

Bu liste kaynakta doğrulanmadan yeni özellik var/yok kararı için tek başına yeterli sayılmaz.

## Son değişiklikler ve gerekçeleri
### RTSP tanılama ekranı
Genel RTSP kameralarında host, port, yol ve kimlik bilgileriyle TCP/RTSP OPTIONS/DESCRIBE kontrolü ve SDP bilgisi göstermek için eklendi. Amaç, kamera bağlantı sorunlarını ana canlı yayın motorundan bağımsız teşhis etmek.

### Doğrudan IP RTSP için TCP → UDP yedekleme
Bazı ağlarda TCP taşıma başarısızken UDP'nin çalışabilmesi nedeniyle eklendi. Yalnızca genel doğrudan IP akış yolunda; P2P ve XMEye akış yolları korunur.

### Şifreli kamera yedeği
Kamera profillerini ve parolaları taşımak için AES-GCM ve PBKDF2 tabanlı parola korumalı yedekleme/geri yükleme ekranı eklendi. Amaç cihaz değişiminde kamera ayarlarını güvenli taşımak.

### Deneysel ONVIF PTZ kontrolü (yeni)
Ayrı bir ekran eklendi. Kamera IP/HTTP portu ve kimlik bilgileriyle ONVIF Device/Media/PTZ servislerini sorgular; medya profilini bulduğunda pan/tilt/zoom ve Stop SOAP komutları gönderir. Ana canlı görüntü motoruna, QR, P2P veya XMEye yollarına dokunmaz. WS-Security UsernameToken PasswordDigest (nonce + zaman damgası + SHA-1) kullanır; bazı üreticilerin ek kimlik doğrulama/özel servis davranışları ayrıca uyarlanmalıdır. Kamera uyumluluğu cihaz üzerinde test edilmelidir.

### ONVIF PTZ preset yönetimi (yeni)
PTZ ekranına kameranın preset noktalarını listeleme/yenileme, seçili preset konumuna gitme ve mevcut konumu isim vererek kaydetme eklendi. ONVIF GetPresets, GotoPreset ve SetPreset SOAP işlemlerini kullanır. Kamera modelinin preset desteği ve kullanıcı yetkisi gerekir.

### Deneysel görüntü tabanlı hareket algılama (yeni)
Canlı kamera görüntüsündeki PixelCopy örneklerini 1,2 saniyede bir düşük çözünürlüklü örneklerle karşılaştıran aç/kapat kontrollü bir hareket algılama eklendi. Değişen örnek oranı eşik üstüne çıkınca ekranda uyarı verir ve son olay zamanını yerel tercihlere yazar; tekrar uyarı için 12 saniye bekler. Sadece ekranda render edilen görüntüyü analiz eder, RTSP/P2P/XMEye akış protokollerine dokunmaz. Gürültü/ışık değişimi yalancı alarm üretebilir; cihaz üzerinde hassasiyet testi gerekir. Uygulama önizlemesi açıkken çalışır; tam zamanlı arka plan CCTV analizi değildir.

### Ekran tabanlı video kaydı ve arşiv (445 derlemesinde başarılı)
Canlı kamera görüntüsü açıkken Kayıt düğmesi Android MediaProjection onay ekranını açar; izin verilirse foreground service H.264/MP4 ekran kaydı başlatır. Dosyalar Movies/Bulut Kamera konumuna yazılır. Ayrı Kayıtlar ekranı videoları tarih, süre ve dosya boyutuyla listeler; harici oynatıcıda açar, Android paylaşım menüsüyle paylaşır ve silebilir. Süre bilgisi MediaStore DURATION alanından okunur. Bu ilk sürüm RTSP paketlerini doğrudan kaydetmez; Android ekranını kaydeder, dolayısıyla uygulama kontrolleri de videoda görünebilir. Android 10+ gerekir ve kullanıcı onayı zorunludur. Cihazda gerçek kayıt/oynatma testi yapılmadan çalışıyor kabul edilmez.

### Doğrudan RTSP kayıt mimarisi araştırması

Mevcut Media3 ExoPlayer RTSP oynatımı orijinal sıkıştırılmış RTP/NAL paketlerini doğrudan dosyaya sunmadığından, ekran kaydı gerçek akış kaydı yerine geçmez. İncelenen aday: [alexeyvasilyev/rtsp-client-android](https://github.com/alexeyvasilyev/rtsp-client-android), Apache-2.0 lisanslı, aktif ve 7.3.0 sürümü 13 Aralık 2026 tarihinde yayımlanmış. Kütüphane RTSP Basic/Digest kimlik doğrulama, TCP/UDP ve ham H.264/H.265 NAL ile AAC örnek callback'leri sunuyor. Bakımcısı [#136 numaralı tartışmada](https://github.com/alexeyvasilyev/rtsp-client-android/issues/136) ham NAL seviyesinde AndroidX Media3 Mp4Muxer/MediaMuxerCompat kullanılmasını öneriyor. Bu, ana ExoPlayer motorunu değiştirmeden ayrı RTSP oturumu + MP4 muxer kurmak için daha olgun aday. Ancak MediaMuxer için SPS/PPS, codec/çözünürlük, NAL erişim birimi birleştirme ve zaman damgası doğrulaması gerekir; yalnızca H.264/AAC ile başlayıp cihaz testinden sonra codec kapsamı genişletilmelidir. Alternatif [rtsp-native](https://github.com/stekrdzavac/rtsp-native) Apache-2.0 ve yerleşik RtspRecorder sunuyor, fakat pre-1.0 ve çok az kullanıldığı için şu an doğrudan bağımlılık olarak seçilmedi. Kütüphane bağımlılığı eklenmeden önce mevcut app Gradle/Media3 sürümü ve JitPack uyumluluğu doğrulanacak.

### Kamera görüntüsü kaydetme (geliştirme/derleme doğrulaması bekliyor)
Canlı görüntü ekranındaki Fotoğraf düğmesi için Android PixelCopy ve kullanıcı tarafından seçilen dosya konumuna JPEG kaydı eklendi. Kamera akış motoruna dokunmadan ekrandaki görüntüyü yakalamayı hedefler. Cihazda test edilmeden tam çalışıyor kabul edilmez.

- 443: ekran kaydı arşivindeki `dp` fonksiyon referansı nedeniyle Kotlin derlemesi başarısız oldu; APK üretilmedi.
- 444: `dp` → `::dp` düzeltmesi sonrası birim testleri, Kotlin derlemesi, APK oluşturma, artifact yükleme ve GitHub Release yayımlama başarılı. APK: `Bulut-Kamera-1.5-bk-444.apk`.
- 445: aynı düzeltilmiş kaynak ve geliştirme defteri commit'iyle birim testleri, APK oluşturma, artifact ve Release yayımlama başarılı. APK: `Bulut-Kamera-1.5-bk-445.apk`.
- 446 (run 50353165804): kayıt arşivine video süresi bilgisi eklendi; derleme, birim testleri, APK ve Release başarılı.
- 447 (run 50353191344): 446 ile aynı kaynak değişiklikleri; derleme ve Release başarılı.
- 448 (run 50353460613): kayıt arşivine Android paylaşım menüsü eklendi; derleme ve Release başarılı.
- 449 (run 50353486213): kayıt paylaşımı ve süre bilgisi dahil güncel kaynak; derleme ve Release başarılı. APK: `Bulut-Kamera-1.5-bk-449.apk`.
- 450 (run 50353545412): geliştirme defteri biçim düzeltmesi; Kotlin derlemesi ve APK assemble başarılı, son tanılama/yükleme/Release adımları hâlâ devam ediyor.


## Son bilinen derlemeler
- 435: başarılı; run 50350552309. ONVIF/PTZ yamaları, testler ve APK yükleme adımları geçti.
- 437–438: hareket algılama patch adımı geçti; run 438 son kontroller aşamasındaydı. Nihai APK sonucu ayrıca doğrulanmalı.
- 433–435: ONVIF PTZ + preset yamaları workflow adımlarını geçti; genel Android/Rust derlemeleri devam ediyor. Sonuçlar henüz tamamlanmadı.
- 422: ilk PTZ taslağında port alanı argüman tipi hatası nedeniyle Kotlin derlemesi başarısız oldu; hata 423 öncesi yamada düzeltildi.
- 422: ilk PTZ taslağında port alanı argüman tipi hatası nedeniyle Kotlin derlemesi başarısız oldu; 423 öncesi yamada düzeltildi.
- 427–431: ONVIF preset yama betiğinde Python üçlü tırnak çakışması ve Kotlin regex kaçışları nedeniyle adım başarısız oldu; Python string sınırı ve regex kaçışları düzeltildi.
- 433: düzeltilmiş preset yaması adımları başarıyla geçti; Android NDK kurulumu/derleme devam ediyor. Nihai Kotlin derleme ve APK sonucu bekleniyor.
- 418: başarılı (Actions run 50348757943); PixelCopy ekran görüntüsü kodu derleme zincirinden geçti.
- 414: başarılı.
- 416: başarılı; şifreli kamera yedeği yamaları derleme zincirinden geçti.
- 417: başarılı (Actions run 50348750137).

- 417 ve 418'in nihai sonuçları doğrulandı: ikisi de başarılı.

## Bilinen çalışma deposu
- GitHub: https://github.com/Viozey1/KAMERA
- Ana dal: main
- Derleme: .github/workflows/build-apk.yml
- Yama betikleri: scripts/

## Geliştirme öncelikleri
1. 450 Actions sonucunu takip et; 449 APK ve Release doğrulandı, 450 henüz tamamlanmadı.
2. Ekran kaydını, arşiv süresini, paylaşmayı ve fotoğraf yakalamayı gerçek Android cihazda test et.
3. Yeni deneysel doğrudan RTSP kayıt servisini doğrula: H.264 video-only MP4, ayrı RTSP/TCP oturumu, MediaMuxer; H.265/ses kapsamı ve gerçek cihaz testi sonraki aşama.
4. ONVIF PTZ için Digest/PasswordDigest kimlik doğrulaması ve preset desteği.
5. Hareket algılama, olay zaman çizelgesi ve bildirimler.
6. Çoklu kamera düzenleri, gruplar, favoriler ve kolay yerleşim.
7. Kamera keşfi ve protokol kapsamını genişletme.
8. Güvenli cihaz paylaşımı, yedekleme/geri yükleme ve bağlantı tanılama.
9. PiP/arka plan izleme, ağ ve performans iyileştirmeleri.
10. Erişilebilirlik, yerelleştirme, pil/veri tüketimi ve güvenlik sertleştirmesi.

## Her konuşmanın çalışma raporu
Her yeni konuşmada önce bu dosyayı ve son GitHub Actions durumunu kontrol et. Her çalışma sonunda kullanıcıya şu başlıklarla kısa ama somut rapor ver:
- **Ne yaptım:** dosya/özellik/arayüz değişikliği.
- **Neden yaptım:** kullanıcıya sağladığı işlev veya çözdüğü sorun.
- **Neye dokunmadım:** özellikle QR/P2P/XMEye ve diğer çalışan yollar.
- **Test/derleme:** başarılı, başarısız veya devam ediyor; kanıt/link.
- **Sıradaki iş:** tek net sonraki geliştirme.
Bu rapor, yeni konuşmada bağlamı sürdürmeye yardımcı olacak şekilde bu dosyaya da işlenir.


### Doğrudan RTSP kayıt prototipi (yeni, deneysel)
`patch_direct_rtsp_recording.py` eklendi. Üçüncü taraf Apache-2.0 lisansı uygulama assets klasörüne de kopyalanır. Bu yama, Apache-2.0 lisanslı `alexeyvasilyev/rtsp-client-android` 3.1.0 sürümünü JitPack üzerinden ayrı bir kayıt oturumu için kullanır; mevcut Media3 1.3.1 sürümünü korur. Yeni `DirectRtspRecordingService` doğrudan IP/RTSP profiliyle ikinci bir TCP RTSP oturumu açar, H.264 NAL erişim birimlerini MediaMuxer ile MP4'e yeniden kodlamadan yazar ve `Movies/Bulut Kamera` arşivine aktarır. Canlı ExoPlayer oturumu kullanılmaz/değiştirilmez. İlk prototip H.264 video-only'dir; H.265, ses, P2P ve XMEye profilleri kapsam dışıdır. Kamera aynı anda ikinci RTSP oturumunu kabul etmeyebilir; H.264 SPS/PPS ve zaman damgaları cihazda doğrulanmalıdır. Bu özellik derleme geçse bile gerçek kamera testi yapılana kadar deneysel kabul edilir.


### RTSP kayıt yama düzeltmesi
Run 454, `settings.gradle` içinde hem pluginManagement hem dependencyResolutionManagement altında `mavenCentral()` bulunduğundan korumalı depo ekleme adımında durdu. Run 455 bu kapsamı dependencyResolutionManagement bloğuna daralttı ve yama adımı geçti. JitPack çok modüllü proje koordinatı `com.github.alexeyvasilyev.rtsp-client-android:library-client-rtsp:3.1.0` olarak düzeltildi; RTSP kullanıcı bilgileri URL authority alanından ayrılarak servise ayrı aktarılır. Build sonucu bekleniyor.


### 460 derleme hatası ve düzeltme (18 Aralık 2026)
Run 460 (50365844529) `checkDebugAarMetadata` aşamasında `com.github.alexeyvasilyev.rtsp-client-android:library-client-rtsp:3.1.0` koordinatı Google Maven, Maven Central ve JitPack'te çözümlenemediği için başarısız oldu. Bu deneysel doğrudan RTSP kayıt prototipi ana canlı görüntü, QR, P2P veya XMEye için gerekli değildir. Kararlı APK derlemesini yeniden açmak ve korumalı akışları riske atmamak için workflow'daki `patch_direct_rtsp_recording.py` çağrısı geçici olarak devre dışı bırakıldı (commit 3a25d683c6fa0e93432e826c7e6114932f076451). Bu, RTSP prototipinin APK'ya eklenmeyeceği anlamına gelir; mevcut ekran kaydı/arşivi ayrı kalır. Yeni derleme sonucu doğrulanmalıdır.

### Görsel geliştirme durumu
`patch_premium_ui.py` ana ekrandaki ortak buton yüzeyini daha kompakt mavi stile taşır; ana yerleşim, buton eylemleri ve kamera bağlantı kodlarına dokunmaz. Bu yalnızca ilk görsel düzenlemedir; tüm ekranların görsel geliştirmesi tamamlanmış değildir. Sonraki aşama MainActivity ve diğer Activity/Fragment ekranlarının kaynaklarını inceleyip mevcut tema ve sabit kullanıcı yerleşimi korunarak tutarlı görsel iyileştirmeleri küçük gruplar halinde eklemek, ardından APK derlemesi ve ekran görüntüsü/cihaz testi yapmaktır.


## 2026-12-18 — Tek seferlik kapsamlı arayüz yenilemesi
- Kullanıcının talebi: tüm yerel Android ekranlarının tek bir tamamlanmış tasarım diliyle yenilenmesi; Bulut Kamera kimliği ve mavi palet korunurken beyaz yüzeylerin kaldırılması.
- Yeni `scripts/patch_visual_finish.py`, CI'da tüm özellik yamalarından sonra çalışacak şekilde eklendi.
- Yama, `BulutVisualSystem.kt` ortak görsel katmanını üretir ve kaynakta bulunan Activity tabanlı ekranlara `onContentChanged` üzerinden uygular.
- Metinler açık maviye, giriş alanları koyu lacivert yüzeylere, düğmeler orta maviye, paneller derin mavi tonlarına geçirilir; durum ve gezinme çubukları da koyu mavi olur.
- Kamera görüntüsü yüzeyleri (SurfaceView/TextureView/PlayerView) görsel dönüşümden hariç tutulur. Mevcut view ID'leri, tıklama dinleyicileri, görünürlükleri, yerleşim koordinatları ve bağlantı mantığı değiştirilmez.
- QR, P2P ve XMEye kodlarına dokunulmaz. Ortak katman yalnızca görünümü değiştirmeyi hedefler.
- Doğrulama: yeni CI derlemesi bekleniyor. APK ancak testler, Kotlin derlemesi ve artifact/Release adımları başarılı olduktan sonra hazır sayılacak; gerçek cihaz görünümü ayrıca kontrol edilmelidir.


### Görsel yenileme derlemesi — 466
- `scripts/patch_visual_finish.py` eklendi ve workflow'da tüm özellik yamalarından sonra çalışacak şekilde bağlandı.
- Ortak `BulutVisualSystem.kt`, kaynakta bulunan Activity tabanlı ekranlara uygulanıyor; ana ekran, kamera detayları ve ayrı araç ekranları aynı mavi görsel sisteme geçiriliyor.
- Koyu lacivert/mavi yüzeyler, mavi kenarlıklar ve düğmeler, açık mavi metinler ve giriş alanları uygulandı. Beyaz/açık renkli panel yüzeyleri koyu maviye dönüştürülüyor.
- Dairesel sağ-alt + düğmesi özel olarak korunuyor. Video görüntü yüzeyleri (SurfaceView/TextureView/PlayerView) dönüşüm dışında.
- 466 (run 50368326512): ortak görsel yama adımı başarılı; birim testleri başarılı; APK assemble başarılı; APK artifact yükleme başarılı; GitHub Release yayımlandı.
- APK: `Bulut-Kamera-1.5-bk-466.apk`; Release: https://github.com/Viozey1/KAMERA/releases/tag/build-466
- QR/P2P/XMEye korumalı motorları değişmedi. Görsel dönüşüm yalnızca sunum katmanına yöneliktir.
- Fiziksel Android cihazında ekran ekran görsel ve etkileşim testi henüz yapılmadı; derleme başarısı cihaz testi yerine geçmez.


## 2026-12-18 — Kapsamlı arayüz yenilemesi (build 471)
- Kullanıcının isteğiyle ana ekran ve kamera kartları yeniden tasarlandı; açık/yoğun mavi geçişlerin yerine koyu lacivert yüzeyler, kontrollü elektrik mavisi vurgular ve daha net metin hiyerarşisi kullanıldı.
- Sahte kamera canlı önizleme çizimi kaldırıldı. Kayıtlı kameralar artık tek sütunda, kompakt yatay kartlarda; ad, gerçek kayıtlı bağlantı türü (IP/P2P/marka) ve uygulamanın mevcut canlı bağlantı durumuna göre durum göstergesi sunuyor.
- Kartların üç nokta menüsünden favori ekleme/çıkarma ve silme işlemleri korunarak erişilebilir bırakıldı. Kamera kartlarının özel görsel stili genel BulutVisualSystem katmanından korundu.
- Ana ekran başlığı, alt gezinme çubuğu, + kamera ekleme düğmesi, kamera görüntü ekranı ve Ayarlar paneli aynı koyu lacivert/mavi tasarım diline yaklaştırıldı. Mevcut Bulut Kamera logosu ve uygulama simgesi korundu.
- Uygulama davranışına ve protokol motorlarına müdahale edilmedi: QR çözümleme, P2P/DMSS, XMEye FunSDK, RTSP oynatma ve kamera kayıt akışları korundu. Workflow içindeki QR/P2P/XMEye koruma kontrolü başarılı geçti.
- Yeni yama scripts/patch_modern_ui.py içinde tutuluyor ve .github/workflows/build-apk.yml içinde kaynak yamalarının sonrasında çalışıyor. Böylece sonraki APK derlemeleri de aynı tasarımı uygular.
- Doğrulama: 471 numaralı GitHub Actions çalıştırması başarılı (run ID 50379138213); Go/DMSS ve Rust yerel kütüphane derlemeleri, birim testleri, imzalama, APK assemble, artifact yükleme ve Release yayımlama adımları geçti.
- APK: https://github.com/Viozey1/KAMERA/releases/download/build-471/Bulut-Kamera-1.5-bk-471.apk
- Release: https://github.com/Viozey1/KAMERA/releases/tag/build-471
- SHA-256: 8105b8f6ac2c0a6dc75172b63871d9f5767d00bef3fa570008310af75d8db4c0
- Gerçek Android cihazında ekran ekran görsel/etkileşim testi henüz yapılmadı. Derleme başarısı cihaz testi yerine geçmez; kullanıcı 471'i mevcut uygulamanın üzerine kurup kontrol etmeli.


## 2026-12-18 — Yeni görsel kimlik denemesi (build 472)
- Kullanıcı arayüz tasarımında eski renk/yerleşim düzenine bağlı kalınmamasını, belirgin biçimde farklı bir tasarım yapılmasını istedi.
- `scripts/patch_modern_ui.py` son aşamada yeni görsel paleti uygular: grafit/orman yeşili yüzeyler, mineral yeşil vurgu ve sıcak açık metinler. Önceki koyu lacivert/mavi görünümden ayrılır.
- Kamera kartları daha yüksek ve geniş ikon alanlı hale getirildi; ana bölüm başlığı ve marka üst etiketi yeniden adlandırıldı. Kayıtlı kamera adı, bağlantı göstergesi ve seçenek menüsü korunur.
- Değişiklik sunum katmanındadır. QR, P2P/DMSS, XMEye FunSDK, RTSP bağlantı/oynatma ve kayıt motorları değiştirilmedi.
- Kaynak yama commit'i: 62a62bf06241847854f855672d13480ba133b322.
- GitHub Actions build 472 başlatıldı: https://github.com/Viozey1/KAMERA/actions/runs/50380688593. Derleme sonucu henüz doğrulanmadı; APK yayımlandığı veya cihazda test edildiği iddia edilmez.


## 2026-12-19 — Uygulama geneli arayüz yenileme kapsamı
- Kullanıcı, onaylanan açık mavi ana ekran konseptinin yalnızca ana ekrana değil uygulamadaki bütün ekranlara ve akışlara uygulanmasını istedi; tek bir yerin atlanmaması açık kabul kriteridir.
- `docs/UI_DESIGN_SYSTEM.md` oluşturuldu. Ana ekran düzeni, açık mavi tasarım dili, kapsama alınacak ekran/akış envanteri, koruma kuralları ve kabul kriterleri yazıldı.
- Repo yapısı incelendi: Android kaynakları doğrudan dosya ağacında değil `BulutKamera-1.5-dev-kaynak.zip` arşivinde; Actions workflow bu arşivi açıp çok sayıda Python yaması uyguluyor. Bu nedenle yalnızca preview veya tek bir ortak renk yaması uygulama geneli tamamlandı sayılmaz.
- Workflow sıralamasında `patch_visual_finish.py` sonrasında `patch_modern_ui.py` çalıştığı ve son adımın koyu lacivert/yeşil palet/ana ekran düzeni getirdiği görüldü. Onaylanan açık mavi tasarımla çelişen bu son katman, kaynak ekranları denetledikten sonra yeniden ele alınmalıdır.
- Bu aşamada Android kaynakları, kamera bağlantı motorları veya `main` dalı değiştirilmedi; henüz APK derlemesi başlatılmadı.
- Sıradaki iş: kaynak arşivinden gerçek Activity/Fragment, özel view, diyalog ve menü envanterini çıkarmak; ekran ekran stil kapsamını belirlemek; ardından ayrı geliştirme dalında küçük ve doğrulanabilir değişiklikler yapmak.


## 2026-12-19 — Onaylanan açık mavi tasarımın uygulama geneline uygulanması (ayrı dal)
- Kullanıcının onayıyla `ui-full-app-refresh` dalında gerçek Android kaynaklarına yönelik uygulama başladı; `main` dalı henüz değiştirilmedi.
- `scripts/patch_approved_light_ui.py` eklendi ve workflow'da mevcut koyu tema yamalarından sonra çalışacak son görsel adım olarak bağlandı. Böylece önceki `patch_modern_ui.py` tarafından tekrar koyulaştırılma önleniyor.
- Ortak `BulutVisualSystem` açık mavi/beyaz yüzey, koyu okunabilir metin, mavi buton, giriş alanı, durum çubuğu ve gezinme çubuğu stiline geçiriliyor. QR tarama, kamera yedeği, kayıt arşivi, ONVIF PTZ, RTSP tanılama ve ana ekran Activity'leri aynı ortak sistemle biçimlendiriliyor.
- Ana ekrandaki eski tek sütun kamera listesi eşit genişlikte iki sütunlu kamera kutularına dönüştürülüyor. Kamera adı, bağlantı durumu, IP/P2P türü, favori/silme menüsü ve karta dokunarak canlı görüntüyü açma eylemi korunuyor. Sahte canlı görüntü üretilmiyor.
- Ana ekranda onaylanan logo üst bölümü, sağ-alt + eylemi ve alttaki Ev/Ayarlar gezinmesi korunuyor. Kişisel his veren `KAMERALARIM` başlığı `KAMERALAR` olarak değiştiriliyor.
- Kamera canlı görüntü/denetim katmanı, gerçek video üzerinde okunabilirlik için koyu bırakılıyor; bu alanın arayüz dışındaki protokol/oynatma motorlarına müdahale edilmiyor.
- Özel kamera ekleme Dialog'ları da ortak stil fonksiyonuna bağlandı; BulutDialog teması, kayıt silme ve ONVIF preset onay pencereleri açık mavi stile alındı.
- Değişiklik kapsamı yalnızca UI dosyaları: `BulutVisualSystem.kt`, `MainActivity.kt`, `CameraBackupActivity.kt`, `RecordingLibraryActivity.kt`, `OnvifPtzActivity.kt` ve BulutDialog drawable/value kaynakları. QR/P2P/DMSS, XMEye FunSDK, RTSP istemci/oynatma, kayıt servisleri ve Rust/Go motor dosyaları yamada hedeflenmiyor.
- Workflow tetikleyicisine bu geliştirme dalı eklendi; commit `ec5c5a9c11ea859fe2d78dc6d81ccbc9a33bbc61`. İlk sorguda bu commit için Actions çalışması henüz görünmüyordu; APK derleme sonucu doğrulanmadı.
- Sıradaki iş: Actions çalışmasını takip etmek; Kotlin/Android derleme hatası varsa yalnızca UI yamasında düzeltmek; başarılı APK ve Release'i doğrulamak. Ardından gerçek cihazda her ekran ve etkileşimi kontrol etmek. Bu doğrulamalar olmadan tasarım tamamlandı veya APK hazır denmeyecek.


### İlk UI derleme denemesi ve düzeltme
- Build 474 (run 50400008771) koruma kontrollerini ve önceki tüm özellik yamalarını geçti; yeni UI yaması, mevcut `navItem` kodunun biçimi farklı olduğu için güvenli biçimde durdu. Kotlin derlemesine geçmedi ve APK üretmedi.
- Yama, sabit biçim metni aramak yerine gerçek `navItem` oluşturucusunu ve Ev/Ayarlar seçim bloğunu bulacak şekilde düzeltildi. Build 475 (run 50400165262) bu yamayı, son kaynak paketini yakalamayı ve kaynak artifact yüklemeyi başarıyla geçti; Android/NDK/Rust/Gradle derleme zinciri sürüyor.
- Kaynak artifact'ında gerçek ana ekran 2 sütunlu eşit kamera kutuları olarak doğrulandı. QR, P2P, XMEye, RTSP ve kayıt motorlarının kaynak dosyaları önceki patched-source artifact'ıyla aynı kaldı.
- Ek son rötuş: Material3 DayNight yerine açık Material3 tema ve açık sistem çubuklarında koyu ikonlar eklendi. Bu ek değişiklik için bir sonraki CI çalışması henüz başlatılmadı.


### Build 475 sonucu
- Build 475 başarılı: https://github.com/Viozey1/KAMERA/actions/runs/50400165262
- Birim testleri, APK assemble, artifact yükleme ve Release yayınlama adımları başarıyla tamamlandı.
- APK: `Bulut-Kamera-1.5-bk-475.apk`; Release: https://github.com/Viozey1/KAMERA/releases/tag/build-475
- Build 475; ortak açık mavi stil, özel dialog'lar ve eşit iki sütunlu kamera kartlarıyla derlendi. Bu build'in kaynak artifact'ında korunan QR/P2P/XMEye/RTSP/kayıt motor dosyalarının değişmediği doğrulandı.
- Sonraki CI adımı, aynı UI yamasına eklenen açık Material3 uygulama teması ve açık sistem çubukları için koyu ikon ayarını da doğrulayacak. Sonra dal ana dala birleştirilecek ve ana dal için son APK üretilecek.


### Son açık tema doğrulaması — build 478
- Açık Material3 tema (`Theme.Material3.Light.NoActionBar`) ve durum/gezinti çubuklarında koyu ikon ayarları son UI yamasına eklendi.
- Build 478'de yama, kaynak artifact yakalama, birim testleri ve APK assemble adımları başarıyla geçti. FunSDK tanı adımı ve APK Release yükleme adımı sürüyor.
- Build 478: https://github.com/Viozey1/KAMERA/actions/runs/50400360924
- Bu doğrulama tamamlandıktan sonra dal ana dala birleştirilecek; ana dalın kendi CI derlemesi ayrıca kontrol edilecek.


### Ana dala birleştirme — 2026-12-19
- Uygulama geneli açık mavi tasarım PR #5 ile ana dala birleştirildi: https://github.com/Viozey1/KAMERA/pull/5
- Squash merge commit: `7f14161bbac668703538673a94bcc05ffc2401d8`.
- Ana dal APK doğrulama derlemesi build 480 olarak kuyruğa alındı: https://github.com/Viozey1/KAMERA/actions/runs/50400896958
- Build 478 (aynı son açık Material3 UI yaması) birim testleri, APK assemble, artifact ve release adımlarını başarıyla tamamladı. Ana dal build 480 ayrıca doğrulanacak.
- Cihaz üzerinde gerçek kamera bağlantısı ve her ekranın etkileşim testi kullanıcı cihazında henüz yapılmadı.


### Ana dal build 480 — başarılı
- Build 480 tamamlandı: https://github.com/Viozey1/KAMERA/actions/runs/50400896958
- UI patch, kaynak artifact, Go/Rust motor derlemeleri, birim testleri ve APK assemble başarıyla geçti.
- Ana dal Release: https://github.com/Viozey1/KAMERA/releases/tag/build-480
- APK dosyası: `Bulut-Kamera-1.5-bk-480.apk`.
- Ana dala birleştirilen tam uygulama açık mavi tasarımı artık ana sürümde; cihaz üzerinde kamera bağlantısı ve ekran ekran görsel doğrulama kullanıcı tarafından yapılmayı bekliyor.


## 2026-12-19 — Tasarım sistemi hazırlık dalı
- Kullanıcının açık talebi: yalnızca tasarım sistemi altyapısı; mevcut ekran görünümü, akışlar ve işlevler bu adımda değişmeyecek.
- `yeni-tasarim` dalı `main` üzerinden açıldı. Çalışma yalnızca bu dalda yürütülüyor.
- Repo yapısı incelendi: Android kaynakları kökte ayrı Kotlin/XML dosyaları olarak tutulmuyor; `BulutKamera-1.5-dev-kaynak.zip` içinden CI sırasında `source/bulutkamera-work` dizinine çıkarılıyor ve ardından çok sayıda Python yaması uygulanıyor.
- Bu nedenle tasarım denetimi, tüm yama adımları tamamlandıktan sonra gerçek derleme kaynakları üzerinde çalışacak şekilde `scripts/audit_design_system.py` eklendi. Renk, dp/sp, radius, text size, font ve ortak bileşen kullanımlarını Markdown/JSON raporuna çıkarır; Android kaynaklarını değiştirmez.
- Repo köküne `AGENTS.md` eklendi: UI sabit değerlerini yasaklar ve yeni stilin önce merkezi tema kaynaklarına eklenmesini şart koşar.
- `docs/DESIGN_SYSTEM_FOUNDATION.md` merkezi colors/dimens/styles/themes kaynaklarının hedef yapısını ve görünüm eşitliğini koruyarak geçiş sırasını tanımlar.
- Workflow, `yeni-tasarim` dalında çalışacak ve denetim raporunu artifact olarak yayımlayacak şekilde güncellendi.
- Bu hazırlık commitlerinde Activity/Fragment/layout/drawable ekranlarının görünümü, gezinme akışı, tıklama davranışı veya kamera motorları değiştirilmedi. Henüz merkezi renk/boyut/stil kaynaklarına geçiş yapılmadı; bu işlem ilk gerçek kaynak envanteri görüldükten sonra, mevcut değerler aynen korunarak yapılacak.
- Derleme doğrulaması, dal workflow çalışmasıyla alınacak. CI sonucu gerçek cihaz testi yerine geçmez.

- Denetim betiğinin regex kaçışları kaynakta doğrulandı ve düzeltildi; en son dal commit'i `7040903eceb7e3ae1aa2e433eec1a626c4909f5c`. Güncel workflow koşusu bu sürümle tekrar doğrulanacak.

## 2026-12-19 — Merkezi tasarım değerlerine ilk taşıma
- Build 483'ün denetim artifact'i indirildi ve incelendi: gerçek, son yamalanmış kaynakta 26 Kotlin/XML dosyası taranmış; başlangıçta 145 Color.rgb/argb kullanımı, 55 programatik textSize, 33 radius ve tekrarlanan buton/metin kutusu/dialog örüntüleri bulunmuş.
- `scripts/patch_design_system.py` eklendi ve derleme akışında son UI yamasından sonra, salt okunur denetimden önce çalışacak şekilde bağlandı.
- Bu yama mevcut RGB/ARGB renklerini birebir ARGB tamsayı tokenlarına taşıyor; yaygın renkler semantik isim alıyor, diğerleri sabit değer kimliğiyle tutuluyor. `Color.WHITE/BLACK/TRANSPARENT` da tokenlara taşınıyor.
- Programatik TextView yazı boyutları aynı SP değerlerini koruyan ortak Kotlin tokenlarına bağlanıyor. Köşe yarıçapları için dp tokenları hazırlanıyor.
- Merkezi `colors.xml`, `dimens.xml`, `styles.xml`, `themes.xml` ve `BulutDesignTokens.kt` derleme sırasında üretiliyor. Dialog renkleri merkezi kaynaklara bağlanıyor; mevcut tema yalnızca aynı Material3 parent'ı kullanan isimlendirilmiş tema stiline yönlendiriliyor.
- Tekrar kullanılabilir metin, birincil/ikincil buton, ikon butonu, FAB, kart, toolbar, alt menü, chip, durum kapsülü, metin kutusu, dialog ve menü stilleri tanımlandı.
- İlk token uygulaması sonrası denetimde Color.rgb/argb sayısı sıfıra indi; rapor şu an token tanımlarını da ham literal olarak saydığı için denetim filtresi iyileştirilecek. Henüz tüm ekranların ortak component stillerini kullanacak şekilde bağlanması tamamlanmış sayılmıyor.
- Build 486: token üretim adımı ve denetim adımı başarılı; Rust native derlemesi sürüyor, unit test ve assembleDebug henüz başlamadı. Sonraki güncel patch commit'i: `2520114408d37b3a7b89cd92d338d064df5ba4d0`.
- Görsel değerler kasıtlı olarak değiştirilmedi. Kamera/protokol/recording/playback kodları hedeflenmedi.


## 2026-12-19 — Yeni ortak koyu tema çalışması (PR #6, devam ediyor)

- Çalışma yalnızca `yeni-tasarim` dalında yürütülüyor; `main` değiştirilmedi.
- Kök `AGENTS.md` içindeki zorunlu kural kullanıcı tarafından son verilen ifadeyle güncellendi: sabit renk/boyut/font yok; yalnızca tema rolleri ve ortak stiller.
- `scripts/patch_design_system.py`, kullanıcının istediği koyu mavi semantik renk paletini `colors.xml` ve `BulutDesignTokens.kt` içine üretmek üzere güncellendi: primary #3D8BFF, accent #6CB8FF, background #0B2266, surface #1A3F9E, %30 outline #4DA3FF, beyaz/açık mavi metin, error/online/offline durum renkleri.
- `themes.xml` artık Material 3 Dark NoActionBar temasını kullanıyor. `dimens.xml` için 12/16/24dp köşe, 48dp buton ve ortak metin ölçüleri garanti altına alındı.
- `styles.xml` ortak metin, birincil/ikincil buton, kart, ikon butonu, FAB, toolbar, alt gezinme, filtre çipi, durum kapsülü, metin girişi, dialog ve menü stillerini içeriyor.
- Dialog arka planı opak surface + ince outline + 24dp köşe olacak şekilde degrade olmadan üretiliyor.
- `scripts/patch_approved_light_ui.py` içindeki ortak Activity görünüm katmanı açık temadan istenen koyu mavi palete çevrildi; ana ekran arka planı `#0B2266 → #123A9C` degrade olarak güncellendi. Kamera görüntü yüzeyleri/akış motorları hedeflenmedi.
- `scripts/audit_design_system.py` mevcut kaynaklarda dosya ve satır numarasıyla renk, dp/sp, köşe, font ve bileşen envanteri üretiyor. Denetim filtresinin token referansları ile gerçek sabit değerleri ayrı raporlaması ve ekranların tümünün ortak stillere bağlandığının doğrulanması hâlâ gerekiyor.
- Derleme geçmişi: 495 ve öncesi, stil miras zincirindeki eksik kaynaklar nedeniyle başarısız oldu. 498/499, tasarım sistemi yama betiğindeki Python newline kaçışı nedeniyle başarısız oldu. Bu iki sorun düzeltildi. 500–504 çalıştırmaları eski ara commit'leri test ediyor; 505 (run 50406437819) son stil/dimens değişikliklerini test etmek üzere sırada.
- Henüz `assembleDebug` başarısı doğrulanmadı. Tüm Activity/Fragment ve popup'ların yeni tema ile eksiksiz görsel/etkileşim eşitliği tamamlanmış değil; PR taslak tutuluyor.
- QR, P2P/DMSS, XMEye FunSDK, RTSP, kayıt ve oynatma motorlarına bilerek dokunulmadı.
- Sıradaki adım: son Actions çalıştırmasında Python yama, AAPT kaynak bağlama, birim testleri ve `assembleDebug` sonuçlarını doğrulamak; sonra denetim raporundaki kalan ham değerleri ve ekran bağlarını tamamlamak.


### Ortak ölçü token'ları ve son denetim güncellemesi
- 511 numaralı audit 31 Android kaynak dosyasını taradı; doğrudan renk fonksiyonu/hex, sp, textSize ve font sabitleri sıfırdı. İlk dp taramasında 162 programatik `dp(n)`/ölçü kullanımı ve birkaç token referansı tespit edildi.
- `patch_design_system.py` bu sayısal dp çağrılarını ve density çarpımlarını `BulutDesignTokens.DP_n` sabitlerine taşıyacak şekilde genişletildi; karşılıkları `dimens.xml` içine de ekleniyor.
- Audit filtresi token referanslarını sabit değer gibi saymamak ve density çarpımlarını da taramak üzere düzeltildi.
- Son doğrulama çalıştırması 514 (run 50407366834) bu yeni ölçü geçişini içeriyor; henüz test/assemble sonucu bekleniyor.


### 514 numaralı tasarım sistemi denetimi
- 31 Kotlin/XML/Java dosyası tarandı.
- Renk hex sabitleri: 0; doğrudan Color.rgb/argb/parseColor: 0; sp/textSize: 0; font sabitleri: 0; ham köşe yarıçapı: 0.
- 162 programatik dp()/density ölçüsü ortak DP token'larına taşındı. Son denetimde yalnızca 4 dp değeri yeni üretilen dialog/bubble drawable XML'lerinde kaldı (inset/stroke/corner); bunlar da `@dimen` kaynaklarına çevrildi.
- Son kod snapshot'ı için Actions run 516 (50407535329) beklemede. Birim testleri ve assembleDebug sonucu henüz doğrulanmadı.
- UI bileşenlerinin tekil özel davranışları (yükleniyor butonu, genişletilebilir durum/hata kartı, filled TextInputLayout/şifre görünürlüğü) ve logo başlık kırpılmasının cihaz üzerinde doğrulanması hâlâ açık işlerdir.


### Devam çalışması — derleme hatası düzeltildi ve ortak bileşenler genişletildi
- Run 516'da görülen Kotlin hatasının nedeni, `android.graphics.Color.WHITE/BLACK` gibi tam nitelikli renk sabitlerinin hatalı biçimde `android.graphics.BulutDesignTokens` olarak dönüştürülmesiydi.
- `patch_design_system.py` artık hem `Color.*` hem `android.graphics.Color.*` biçimlerini doğru şekilde merkezi token'a dönüştürüyor.
- Run 518 (commit `659dba82`) birim testlerini ve `assembleDebug` adımını başarıyla tamamladı. Bu, renk sabiti dönüşüm hatasının giderildiğini doğrulayan ara snapshot'tır; sonraki tema ve bileşen geliştirmeleri henüz bu build'e dahil değildi.
- İstenen ekran degrade bitişi `#123A9C` ayrı `color_background_gradient_end` rolüne taşındı.
- Poppins font dosyası projede bulunmadığından ortak tema Roboto/sans geri dönüşünü açıkça belirtiyor.
- Birincil bağlantı butonuna sol spinner, pasif yüklenme durumu ve "Bağlanılıyor..." metni eklendi; canlı görüntü hazır olduğunda "Durdur" durumuna dönüyor.
- Ortak durum/hata kartı eklendi: ikon, iki satır kısaltma, Detay aç/kapat, boş mesajda gizleme ve hata halinde kırmızı kenarlık. Ana kamera ekranındaki durum metni bu karta sarıldı.
- Filled TextInputLayout, şifre görünürlük anahtarı, cam kart, ortak buton ve dialog rolleri XML stillerine eklendi. Ham EditText alanları hâlâ dinamik stil katmanıyla çiziliyor; her alan henüz TextInputLayout'a dönüştürülmedi.
- Run 525 (commit `7090fe636b`) son denetimde 31 kaynak dosyada hex renk, doğrudan Color çağrısı, dp/sp, köşe, textSize ve font sabiti için sıfır eşleşme gösterdi. Birim testleri ve assembleDebug sonucu bu son snapshot için hâlâ bekleniyor.
- PR #6 taslak olarak açık tutuluyor; son snapshot'ın derlemesi ve cihaz testi tamamlanmadan hazır/merge edilmeyecek.


### Son derleme ve kapsamlı baseline taraması
- Run 525 (commit `7090fe636b`) **başarılı**: birim testleri geçti ve `assembleDebug` tamamlandı. Bu snapshot; koyu Material 3 tema, bağlantı yüklenme butonu, ortak durum/hata kartı, cam yüzeyler, dialog scrim/klavye ayarları ve degrade token'ını içeriyor.
- Run 530 (commit `266a1a7219`) logo başlık kırpılma düzeltmesini, primary button style düzeltmesini ve oval online/offline göstergelerini koruma değişikliğini içeriyor; derleme sonucu bekleniyor.
- İlk baseline adımı ham kaynak arşivinde yalnızca 8 dosya bulduğu için yetersizdi. Adım, tüm kaynak/ekran yamaları üretildikten hemen sonra ve merkezi token dönüşümünden önce çalışacak şekilde taşındı. Böylece gerçek 31 dosyalık arayüzün orijinal sabitleri dosya/satır numarasıyla raporlanacak.
- Run 531 (commit `30549b99cb`) bu tam baseline taramasını ve final taramasını ayrı klasörlerde artifact olarak yayınlayacak.


### Run 530 ve gerçek başlangıç envanteri
- Run 530 (commit `266a1a7219`) **başarılı**: birim testleri ve `assembleDebug` geçti. Bu snapshot; primary buton stilinin düzeltilmesini, başlık satırı genişliğini, online/offline dairesel göstergelerin korunmasını içerir.
- Run 531'de tam arayüz yamaları token dönüşümünden önce tarandı: 26 Kotlin/XML/Java dosyasında 10 hex renk, 149 Color.rgb/argb/parseColor, 300 dp/density ölçüsü, 27 köşe yarıçapı ve 58 textSize sabiti bulundu. Dosya/satır listesi baseline raporunda yer alıyor.
- Aynı run'ın final taraması 31 dosyada tüm bu sabit kategorilerinde 0 eşleşme gösterdi.
- Denetim paketi: `design-system-audit-run531.zip` (baseline ve final raporları birlikte).
- Başlık metni için gerçek kaynak varyantında önceki eşleşme başarısız olduğu fark edildi; raw kaynak satırına yönelik düzeltme yapıldı. Run 532 (commit `91ab136c59`) bu düzeltmeyi doğrulayacak; derleme bekleniyor.


### Başlık düzeltmesi ve gerçek filled input dönüşümü
- Run 532 (commit `91ab136c59`) **başarılı**: birim testleri ve `assembleDebug` geçti. Son kaynakta ana başlık ve alt başlık tek satır, font padding kapalı ve ellipsize ile korunuyor.
- Önceki 52 EditText alanı için gerçek Material TextInputLayout dönüşümü başlatıldı. Ortak görünüm katmanı artık iç içe ViewGroup'ları tarayıp EditText'i mevcut referansını koruyarak filled TextInputLayout içine alıyor; şifre alanlarında password toggle, odakta accent stroke uygulanıyor.
- Kamera ekleme, QR/XMEye, yedek parola ve ONVIF preset dialog'larındaki doğrudan setView(EditText) kullanımları da ortak wrapper'a geçiriliyor.
- Run 533–536 bu dönüşümün farklı adımlarını derliyor; son snapshot (536) test/assemble sonucu henüz bekleniyor.


### Filled Material TextInputLayout uygulaması doğrulandı
- Run 536 (commit `eb6dc50cb5`) **başarılı**: birim testleri ve `assembleDebug` geçti.
- Ortak `BulutVisualSystem`, iç içe layout'larda EditText kontrollerini referanslarını koruyarak filled `TextInputLayout` içine alıyor; hint floating label'a taşınıyor, odak rengi accent, parola alanlarında göster/gizle ikonu açılıyor.
- Kamera ekleme ve XMEye QR bilgi formları, parola/isim AlertDialog'ları, yedek parola ve ONVIF preset alanları da ortak input wrapper'a bağlandı.
- Son dp/px denetiminde kalan 7 ham piksel ölçüsü tespit edildi; run 539 için ortak DP token'larına taşındı. Audit font-family regex'inde setTypeface(BOLD) yanlış pozitifini ayıran düzeltme run 540'ta doğrulanacak.


### Son eksik ölçülerin ve audit yanlış pozitifinin kapatılması
- Ham `dp(activity, 12f)`, `px(12f)`, `setPadding`, `setMargins` ve sabit LayoutParams değerleri ortak `DP_n` token'larına taşındı.
- Audit, raw pixel padding/margin ölçülerini de tarayacak şekilde genişletildi. `setTypeface(null, Typeface.BOLD)` gerçek font ailesi sabiti olmadığı için font-family denetiminden ayrıldı.
- Run 540 final audit: 31 kaynak dosyasında hex renk, Color çağrısı, dp/density, raw pixel, sp, radius, textSize ve font-family literal eşleşmelerinin tamamı **0**.
- Run 540 baseline: 26 kaynak dosyasında 10 hex renk, 148 Color çağrısı, 327 dp/density ölçüsü, 33 radius, 58 textSize ve 32 raw pixel padding/margin/layout ölçüsü bulundu. Tüm eşleşmeler baseline inventory'de dosya/satır numarasıyla listelenir.
- Run 540'ın birim testleri ve assembleDebug sonucu hâlâ bekleniyor. Önceki run 536, filled TextInputLayout + password toggle + dialog input entegrasyonlarıyla başarılıydı.


## 2026-12-19 — Run 530 doğrulaması ve arayüz mimarisi kararı
- GitHub Actions run 50408881577, commit 266a1a721910d78f2ada7b897643425d87fc4780, `yeni-tasarim` dalında tamamen başarılı tamamlandı.
- Doğrulanan adımlar: QR/P2P/XMEye koruma kontrolü, kaynak çıkarma ve yamalar, Go/DMSS ve Rust yerel derlemeleri, birim testleri, imzalı APK assemble, APK artifact yükleme ve GitHub Release.
- APK artifact adı: `Bulut-Kamera-1.5-bk-530`; gerçek cihaz testi yapılmış değildir.
- Run 530 tasarım denetimi: yamalar sonrası 31 Kotlin kaynak dosyası tarandı; sabit renk, doğrudan Color çağrısı, dp/sp, köşe yarıçapı, metin boyutu ve font literal eşleşmesi sıfır. Bu sonuç yalnızca literal merkezileştirmesini kanıtlar; tam bir bileşen tasarım sistemi bulunduğunu kanıtlamaz.
- Denetimde ortak Button ve TextInput kullanımları görülüyor; Card, ListItem, Toolbar, BottomNavigation ve Chip aileleri için ortak bileşen kullanımı görünmüyor. Dolayısıyla ekranlar arası görsel tutarlılık hâlâ eksik.
- Teknik karar: Compose'a toplu geçiş veya uygulamayı sıfırdan yazma yapılmayacak. Mevcut Kotlin Views korunacak. Önce tek bir ortak View bileşen katmanı (BulutButton, BulutTextField, BulutCard, BulutToolbar, BulutBottomNavigation, BulutStatusPill) oluşturulacak; sonra ekranlar tek tek bu bileşenlere taşınacak.
- Risk azaltma: genel `onContentChanged` sonrası tüm görünüm ağacını türüne göre yeniden boyayan runtime stil yaklaşımı yeni ekranlar için kullanılmayacak. Bu yaklaşımın mevcut kaynaklarda geriye dönük etkisi ayrıca ölçülecek; ilk pilot ekran dışında değiştirilmeden bırakılacak.
- İlk pilot: ana ekranın yalnızca görsel bileşenleri. Kamera repository, click listener/işlemler, navigation, QR, P2P/DMSS, XMEye, RTSP, playback ve recording dosyaları koruma listesinde kalacak.
- Her pilot değişikliği öncesi/sonrası kaynak karşılaştırması, korumalı dosya hash kontrolü, unit test ve APK assemble yapılacak. Gerçek cihaz kontrolü ayrı kabul adımıdır.
- Bu kararın amacı: görünümü tek seferde zorla dönüştürmek yerine, çalışan uygulamanın davranışını koruyarak her ekranı aynı tasarım sistemine kontrollü biçimde taşımak.


## 2026-12-19 — Onay kilitli Tasarım Stüdyosu altyapısı (ilk temel)

Kullanıcının talebi: çok geniş bir tasarım kütüphanesinden tema ve tekil bileşenler (buton, yazı tipi, renk, kart, ikon, navigasyon, yoğunluk ve kamera ızgarası) seçebilmek; tüm uygulamaya uygulamak; son onaydan sonra temayı kilitlemek ve yeni ekranların da aynı standardı kullanmasını sağlamak.

- `scripts/patch_theme_studio.py` eklendi. CI kaynak ZIP'ini çıkardıktan ve mevcut tasarım token'larını ürettikten sonra `BulutThemeStudio.kt` dosyasını gerçek Android kaynak ağacına yerleştirir.
- `BulutThemeProfile`: renk rolleri, buton stili/şekli, yazı tipi/kalınlığı/ölçeği, kart stili/yarıçapı, ikon stili, navigasyon biçimi, ekran yoğunluğu, kamera ızgara sütunları ve hareket tercihini tek profil altında toplar.
- `BulutThemeStore`: taslak kaydetme, taslağı onaylama, onaylı temayı kilitleme, açık kullanıcı eylemiyle kilidi kaldırma ve taslağı onaylı sürüme geri döndürme API'lerini SharedPreferences içinde kalıcı tutar. Tema ayarları kamera profillerinden ayrı tutulur.
- `BulutThemeComponents`: yeni/migre edilen ekranların aynı profilden buton, kart, metin ve sistem çubuğu stili üretmesi için ortak native View fabrikaları sağlar.
- `app/src/main/assets/bulut-theme-catalog.json`: geniş tema aileleri ve bileşen seçenekleri için katalog başlangıcı eklendi. Katalogdaki her tasarımın seçim ekranında gösterilmesi, gerçek Android önizlemesinin eklenmesi ve cihazda doğrulanması sonraki aşamadır.
- `.github/workflows/build-apk.yml` içine `patch_theme_studio.py` adımı, mevcut `patch_design_system.py` sonrasına ve kaynak denetimi/APK derlemesi öncesine eklendi.
- Mevcut ekranlar bu ilk altyapı aşamasında yeniden biçimlendirilmedi. `patch_visual_finish.py` ile genel `onContentChanged` görünüm müdahalesi değiştirilmedi; bu altyapı yeni bir tema motoru ve ortak bileşen API'si ekler, eski ekranları otomatik boyamaz.
- QR, P2P/DMSS, XMEye FunSDK, RTSP, kayıt, oynatma, logo, gezinme ve mevcut ekran eylemlerine doğrudan değişiklik yapılmadı.
- **Durum:** GitHub kaynak değişiklikleri kaydedildi; CI derlemesi ve üretilen APK henüz doğrulanmadan başarılı kabul edilmez. Gerçek cihaz testi ayrıca gerekir.
- **Sonraki adım:** CI sonucunu kontrol et; ardından Tasarım Merkezi ekranını taslak/önizleme/onay/kilit akışına bağla. Sonra geniş katalogdaki tasarım ailelerini ve bileşen seçeneklerini çalışan Android önizlemeleriyle ekle. Son onay gelmeden varsayılan temayı değiştirme.


## 2026-12-19 — Tasarım Merkezi ilk yerel editör ekranı

- `scripts/patch_theme_studio_ui.py` eklendi ve APK workflow'una tema altyapısı adımının hemen arkasından bağlandı.
- Ayarlar paneline **Tasarım Merkezi** girişi ekleniyor; özel `ThemeStudioActivity` manifest'e kaydediliyor.
- İlk editör sürümünde hazır başlangıç stilleri, buton yüzeyi/şekli, sistem yazı tipi/kalınlığı, vurgu rengi/HEX girişi, kart stili/köşe yarıçapı, ikon ailesi, navigasyon biçimi, ekran yoğunluğu ve kamera ızgarası seçenekleri bulunuyor.
- Taslak değişiklikleri kalıcı kaydediliyor; kullanıcı açıkça onaylayınca onaylı profil kilitleniyor. Kilidi açma ayrı bir kullanıcı eylemi. Onaylanmamış taslak mevcut uygulama ekranlarına zorla uygulanmıyor.
- Önizleme, yeni ortak bileşen fabrikalarını kullanıyor. Mevcut eski ekranların tümüne otomatik tema uygulaması henüz tamamlanmadı; bunun için ekranların ortak bileşen/token sistemine kontrollü taşınması gerekiyor.
- Tema Merkezi yalnızca Ayarlar girişini ve yeni ekranı ekler. QR/P2P/DMSS, XMEye FunSDK, RTSP, kayıt/oynatma motorlarına müdahale edilmez.
- İlk CI run'larında patch adımları başarılı geçti; son editör düzeltmelerinden sonra güncel tam Kotlin derlemesi/assemble sonucu bekleniyor. APK ve fiziksel cihaz testi henüz onaylanmış değil.
- Sonraki adım: en güncel workflow run'ında Tema Merkezi Kotlin derlemesini doğrula; hata varsa yalnızca editör/tema dosyalarını düzelt. Ardından editörün tüm bileşen kategorileri için genişletilmiş önizleme kataloğunu geliştir ve mevcut ekranları sırayla tema motoruna bağla.


## 2026-12-19 — Tasarım Merkezi hazır tema kütüphanesi genişletildi
- Tasarım editöründeki hazır tema seçimi 6 aileden 15 aileye çıkarıldı: Glass Premium, Professional, Neon Blue, Minimal, Dark Control, Classic Blue, Material, Fluent, Neumorphism, Cyber, Midnight, Light Premium, Soft Gradient, Industrial ve High Contrast.
- Her yeni aile için merkezi `BulutThemeProfile` alanlarına eşlenen başlangıç renk/yüzey/buton/kart profili tanımlandı. Kullanıcı bunları seçtikten sonra tekil bileşen ayarlarını değiştirmeye devam edebilir.
- Açık tema (Light Premium) ve yüksek kontrast (High Contrast) profilleri de eklendi. Bu seçeneklerin tüm mevcut ekranlara otomatik uygulandığı iddia edilmez; mevcut ekranların merkezi tema sistemine taşınması ayrı aşamadır.
- Yalnızca `scripts/patch_theme_studio_ui.py` değiştirildi. Kamera kaynak ZIP'i, QR, P2P/DMSS, XMEye, RTSP, kayıt/oynatma, logo ve mevcut ekranların işlev kodları değiştirilmedi.
- Commit: `60fc721b371421797c6d40dc86e20826cddfcee5`.
- CI sonucu yeni commit için bekleniyor; APK başarısı ve fiziksel cihaz doğrulaması henüz yok.
- Sonraki adım: yeni presetlerin Kotlin derlemesini doğrula; ardından kütüphane ailelerini yalnızca isim seçimi olmaktan çıkarıp gerçek bileşen varyantları ve kapsamlı önizlemelerle genişlet. Tema onayı verilmeden hiçbir preset mevcut uygulamanın varsayılan görünümüne uygulanmayacak.


## 2026-12-19 — Tasarım Merkezi bileşen kütüphanesi ve ince ayar kontrolleri
- Hazır tema aileleri 15 seçeneğe genişletildi: Glass Premium, Professional, Neon Blue, Minimal, Dark Control, Classic Blue, Material, Fluent, Neumorphism, Cyber, Midnight, Light Premium, Soft Gradient, Industrial, High Contrast.
- Tema editörüne ayrı renk rolleri eklendi: arka plan, kart yüzeyi, ikincil yüzey, ana metin, ikincil metin ve kenarlık HEX düzenlemesi. Önceden var olan vurgu rengi paleti korunuyor.
- Yazı ölçeği, buton köşe yarıçapı ve buton yüksekliği için kaydırıcı kontroller eklendi. Var olan buton yüzeyi/şekli, font ailesi/kalınlığı, kart, ikon, navigasyon, yoğunluk ve kamera ızgarası ayarları korundu.
- Kotlin View fabrika çağrılarındaki Activity Context alıcıları açıkça `this@ThemeStudioActivity` olarak düzeltildi; iç içe LinearLayout receiver'ının Context sanılması önlendi.
- Değişiklikler yalnızca `scripts/patch_theme_studio_ui.py` üzerinde. Kamera kaynak ZIP'i ve QR/P2P/DMSS/XMEye/RTSP/kayıt/oynatma motorlarına müdahale edilmedi.
- İlgili commitler: `60fc721b371421797c6d40dc86e20826cddfcee5`, `d562780bbeb7a1bcbf27f635137eb8e669642e9a`, `b80ea44533507531d1f5543410729915d58d4385`.
- Workflow run 50416378497, önceki temel commit `bf127cadd54f9576ce2845d1844fa08ae21448b7` için hâlâ Rust yerel kütüphane derleme adımındaydı; yeni commit için henüz push workflow run kaydı dönmedi. Dolayısıyla yeni editör değişikliklerinin Kotlin derlemesi ve APK sonucu doğrulanmış değildir.
- Sonraki adım: güncel branch commit'ine ait CI doğrulamasını al; hata varsa yalnızca Theme Studio üretim betiğini düzelt. Ardından katalogdaki her bileşen seçeneği için gerçek Android önizlemesi ekle ve onaylanmış tema tüm ekranlara uygulanmadan önce ekran bazlı adaptasyonu başlat.


## 2026-12-19 — Tasarım Merkezi için CI sözleşme denetimi
- `scripts/validate_theme_studio.py` eklendi. Editörün 15 hazır tasarım ailesinin hem seçim listesinde hem profil eşlemesinde bulunduğunu; temel editör bölümlerinin, taslak/onay/kilit akışının ve ortak bileşen API'lerinin kaynak üretim betiklerinde mevcut olduğunu doğrular.
- APK workflow'una tema ekranı üretildikten hemen sonra statik sözleşme denetimi eklendi. Böylece tema editörüyle ilgili eksik seçenekler, Android Gradle derlemesine geçmeden önce anlaşılır bir hata ile durdurulacak.
- Workflow dosyası ve denetim betiği değişti; kamera motorları ve uygulama ekranlarının çalışma mantığına müdahale edilmedi.
- Commitler: `bc999bd6b18e5cd0b5b7f7376e7dd771ca269d4a` (denetim betiği), `b89d9f74b2fe35103c161fee711d6c042137365e` (workflow entegrasyonu).
- Önceki Run 557 (`50416667040`) kontrolünde P2P kaynak incelemesi başarılı, Android build işi NDK kurulum aşamasında çalışıyordu; henüz Kotlin/Gradle/assemble sonucu yoktu.
- Yeni workflow tetiklenmesi ve APK sonucu bekleniyor. Statik sözleşme denetimi, gerçek Android derlemesinin veya cihaz testinin yerine geçmez.
- Sonraki adım: yeni run'da statik kontrol ve Android derlemesini doğrula; ardından her bileşen kategorisi için seçilebilir/önizlenebilir örnekleri artır ve merkezi temayı mevcut ekranlara aşamalı bağla.

## 2026-12-19 — Theme Studio CI doğrulama hatası ve düzeltme
- Run 561 (50416830933), Theme Studio üretim adımlarını başarıyla geçti; ancak statik doğrulayıcı 15 preset ailesinden yalnızca **Classic Blue** için açık bir `when` eşlemesi bulamadığı için durdu. Bu nedenle Android SDK/Gradle, Kotlin testleri ve APK assemble adımlarına geçilmedi; bu run'da APK üretilmedi.
- Sorun gerçek bir Kotlin derleme hatası veya kamera motoru hatası değildi; doğrulama sözleşmesi, Classic Blue'ın `else` varsayılanına düşmesini kabul etmiyordu.
- `scripts/patch_theme_studio_ui.py` içine Classic Blue için açık renk/yüzey/buton/kart eşlemesi eklendi. Böylece katalogdaki 15 seçeneğin her biri kendi profil eşlemesine sahip.
- Düzeltme commit'i: `a5afc5e5bbbfc4568f0d08b674c6636fde56be09`.
- Düzeltme commit'ine ait yeni Actions run kaydı kontrol anında henüz görünmüyordu. Bu nedenle statik kontrolün yeniden geçtiği, Gradle derlemesi veya APK üretildiği henüz doğrulanmış değildir.
- QR, P2P/DMSS, XMEye FunSDK, RTSP, kayıt/oynatma ve mevcut kamera ekranı davranış kodlarına dokunulmadı.
- Sonraki adım: düzeltme commit'inin PR Actions run'ını doğrula; statik kontrolden sonra Kotlin derlemesini çalıştır. Derleme geçerse gerçek Android önizlemesini buton/kart/metin/ikon/navigasyon/giriş alanları için genişlet; daha sonra pilot ekran entegrasyonuna geç.

## 2026-12-19 — Tasarım Merkezi canlı bileşen önizlemesi genişletildi
- Ortak `BulutThemeComponents` içine taslak profiliyle çalışan `textField()` ve `icon()` View fabrikaları eklendi. Giriş alanı yüzey/kenarlık/yuvarlaklık/metin renklerini; ikon önizlemesi outline/filled/rounded/sharp/duotone görünümlerini profilden alır.
- Tasarım Merkezi'nin canlı örneği artık yalnızca buton/metin değil; kamera kartı, kamera simgesi, düzenlenebilir örnek giriş alanı ve seçili navigasyon biçimine göre yatay/dikey düzenlenen gezinme örneğini de gösterir.
- Bu önizleme, seçili taslak değerlerinin Android View üzerinde nasıl çizildiğini gösterir. **Mevcut ana ekranın ve diğer eski ekranların tamamına temanın otomatik uygulandığı anlamına gelmez.** Ekran bazlı ortak bileşen adaptasyonu hâlâ ayrı iştir.
- Statik sözleşme denetimi, yeni `textField` ve `icon` API'lerini ve canlı örnekteki kullanımlarını da kontrol edecek şekilde genişletildi.
- Geliştirme sırasında önizleme için mevcut olmayan bir boyut kaynağı ve doğrulayıcıdaki kaçışlı satır sonu sorunu tespit edilip düzeltildi; ikon ölçüsü mevcut ortak spacing token'larından oluşturuldu.
- Son ilgili commitler: `24e83012b8fe3108361b78e0514abf1cc4fbad01` (ortak input/icon fabrikaları), `a98ac825708e8286c5b05d16a1b2d77884ead084` (önizleme), `72fd33b93e4fa9f7a2e39e6730bf77450cad10d6` ve `797e75aaf2d07523dca1b87b27d6e41f8f2669ec` (ölçü ve Kotlin metni düzeltmeleri), `8dd53371716a153fdc3d8c07e7f674bc1955a436` (validator Python satır düzeltmesi), `4fdbd9504c55c9252fd37b310d0bc197c4c8ce06` (son ikon ölçüsü).
- Son kontrol anında bu commit için GitHub Actions run kaydı henüz görünmüyordu. Python statik kontrolünün, Kotlin derlemesinin, APK assemble'ın ve cihaz testinin sonucu bekleniyor.
- Kamera kaynak ZIP'i, QR/P2P/DMSS, XMEye FunSDK, RTSP, kayıt/oynatma motorları ve logo değiştirilmedi.
- Sonraki adım: en güncel Actions çalışmasını doğrula; hata çıkarsa yalnızca Theme Studio yama/önizleme betiklerini düzelt. Build geçtikten sonra pilot ana ekranı merkezi bileşenlere taşıma planına başla.

## 2026-12-19 — Onaylı tema ile ana ekran pilot entegrasyonu
- `scripts/patch_theme_studio_home.py` eklendi. Bu adım, Tasarım Merkezi üretiminden sonra ve doğrulayıcıdan önce çalışır; yalnızca `MainActivity` ana ekranını hedefler.
- Ana ekran zemini ve sistem çubukları onaylı `BulutThemeStore.active()` profilinden beslenir.
- Kayıtlı kamera kartları; kart yüzeyi, kenarlık, ikon yüzeyi/vurgu rengi, başlık/metin rengi, kart köşe yarıçapı ve metin ölçeğini onaylı temadan alır.
- Ana ekrandaki kamera ızgarası sütun sayısı `cameraGridColumns` tercihine bağlandı (1–4). Eksik hücreler satır düzenini korumak için boş alanla tamamlanır.
- Kamera kartlarının tıklama, kamera açma, favori, silme ve veri deposu işlemleri değiştirilmedi. QR/P2P/DMSS/XMEye/RTSP, kayıt ve oynatma kodlarına dokunulmadı.
- Workflow'a yeni home pilot adımı eklendi; statik doğrulayıcı bu entegrasyonun tema API'lerini kullandığını kontrol edecek şekilde genişletildi.
- İlgili commitler: `bb392143db83a2b8e607bf63f90a382039088699` (ana ekran tema pilot yaması), `b452b26c0e6773b2fbbbbac667387848e3d845fc` (workflow adımı), `f234bd17c5068e477d39ae36c3f0b93a2e747b98` ve `51c0981f9823cfa73cebba3f1d33609f10523913` (doğrulayıcı sözleşmesi).
- Güncel workflow run 576 (50417417522), commit `51c0981f9823cfa73cebba3f1d33609f10523913`, çalışıyor. Statik doğrulama, Kotlin derlemesi, unit test ve APK assemble sonuçları henüz alınmadı.
- Bu, ana ekran için ilk kontrollü pilot entegrasyondur; Ayarlar, kamera detay/izleme, QR formları ve diğer ekranlar henüz onaylı tema motoruna taşınmadı. Ekranlar arası geniş geçiş, bu pilotun derleme ve cihaz testi doğrulandıktan sonra yapılacak.

## 2026-12-19 — Ana ekran tema pilotu: gerçek kaynak çıktısı ve ince ayar
- Run 582'nin `bulut-kamera-patched-source` artifact'i incelendi. Üretilen `MainActivity.kt` içinde onaylı tema arka planı, kart yüzeyi/kenarlığı, kart köşe yarıçapı, başlık metni, çevrimiçi/çevrimdışı renk rolleri ve 1–4 sütun kamera ızgarası gerçekten üretilmiş durumda.
- Kaynak artifact incelemesi, ilk home patch'in eski renk literal'larını değil merkezi `BulutDesignTokens` isimlerini hedeflemesi gerektiğini gösterdi. Yama bu nedenle token sonrası gerçek kaynak biçimine göre düzeltildi; artık kart stili (solid/glass/outlined/soft/elevated), ikon varyantları ve kart font/ölçek rolleri de profil üzerinden üretiliyor.
- Ana ekran başlığı, boş durum metinleri, logo çevresi, kaydırma göstergesi ve ekleme düğmesinin renkleri de onaylı tema rollerine bağlandı. Orijinal logo dosyası ve çizimi değişmedi.
- Doğrulayıcı, yeni ikon ve başlık tema bağlarını da kontrol edecek şekilde genişletildi.
- Düzeltme/geliştirme commitleri: `26f1e44c575ebc554e7f388f190c4cdd16d5e513`, `f5ba8a48fa0a93b70069d2d8a0ed8d7ba22cdfe3`, `48816542ec4199ca2c76c5e769c5bb93b7079152`, `a68f85e5101fbef84e3677b91b4a96bbde2212df`, `189f21f312d2403168aa616f96e34c237b26500d`, `84d9b7b4f4bd20c960464494cd103e2ce3c047b4`.
- Run 575 eski doğrulayıcı ifadesi nedeniyle başarısız oldu; bu hata kod derlemesine ulaşmadan önce oluştu. Kontrol ifadesi düzeltildi. Run 576 ve 582'de home patch + Theme Studio statik doğrulama adımları başarıyla tamamlandı.
- Run 582 (50417678611) şu an Go/DMSS ve Rust yerel derleme adımlarından sonra Gradle aşamasına ilerliyor; Kotlin/unit test/assembleDebug sonucu henüz tamamlanmış değil.
- En güncel run 583 (50417844819), son başlık ve ikon varyantı düzeltmelerini içeriyor; hâlâ kaynak patch aşamasında. Bu son snapshot için APK/cihaz testi henüz yok.
- Korumalı kamera protokolleri, repository işlemleri, kart click listener'ları, QR/P2P/DMSS/XMEye/RTSP, kayıt ve oynatma davranışları değiştirilmedi.
- Sonraki kabul kapısı: run 583'te statik doğrulama, Kotlin derleme, unit test ve assembleDebug; ardından cihazda ana ekran, 1/2/3/4 sütun ve her kart varyantı görsel/işlev testi. Başarılı olmadan diğer ekranlara toplu tema geçişi yapılmayacak.


## 2026-12-19 — Kayıt arşivi ve şifreli yedek ekranları tema sistemine bağlandı
- Run 585 (50417904179, commit 0eb14f2accc6b1cc567535a4035ad9f485b541c5) başarıyla tamamlandı: Theme Studio statik doğrulaması, P2P/Rust yerel derlemeleri, Gradle unit testleri, assembleDebug, APK yeniden adlandırma ve artifact yükleme adımları başarılı. APK artifact adı Bulut-Kamera-1.5-bk-585. Bu sonuç gerçek cihaz testi değildir.
- Yeni scripts/patch_theme_studio_library.py, Kayıt Arşivi ve Kamera Yedeği ekranlarının arka plan, kart yüzeyi/kenarlık, başlık/metin renkleri, metin ölçeği, buton rengi ve sistem çubuklarını onaylı Theme Studio profilinden almasını sağlar.
- Kayıt arşivinin MediaStore sorgusu, video oynatma/paylaşma/silme işlemleri; yedekleme ekranının JSON formatı, AES-GCM/PBKDF2 şifreleme ve içe/dışa aktarma akışları değiştirilmedi.
- Workflow adımına ve statik doğrulayıcıya iki ekran için kontrol eklendi. Bu commit henüz derlenmedi; yeni CI sonucu bekleniyor.
- Henüz tema entegrasyonu yapılmayan alanlar: Ayarlar paneli, kamera ekleme/QR formları, canlı görüntü kontrolleri, ONVIF/PTZ, RTSP tanılama ve diğer yardımcı ekranlar. Ana ekran + Kayıt Arşivi + Kamera Yedeği entegrasyonu kaynakta bulunuyor; cihaz doğrulaması bekliyor.
- QR, P2P/DMSS, XMEye FunSDK, RTSP akış/oynatma motorları, kamera repository işlemleri ve logo kaynakları bu değişiklikte hedeflenmedi.
- Sonraki adım: yeni CI run'da patch/validator/Kotlin/Gradle/assemble sonuçlarını doğrula; başarılıysa Ayarlar paneli ve kamera ekleme formlarına geç. Tasarım kullanıcı açıkça onaylayana kadar taslak kalır.


## 2026-12-19 — Ayarlar paneli ve alt gezinme tema sistemine bağlandı
- Run 586 (50418879851, commit f6d054810d0c898d6df9afab2b7bf50bf11e60fb) başarıyla tamamlandı: P2P kaynak kontrolü, DMSS arm64 yerel derlemesi, Rust yerel derlemesi, Theme Studio patch/validator, Gradle unit testleri, assembleDebug ve APK artifact yüklemesi başarılı. Fiziksel cihaz testi değildir.
- Yeni scripts/patch_theme_studio_settings.py, Ayarlar paneli arka planını, başlık/açıklama metinlerini, güncelleme/yedek/Tasarım Merkezi kartlarını, alt gezinme çubuğunu ve aktif sekme durumunu etkin onaylı tema profiline bağlar.
- Ayarlar içindeki güncelleme kontrolü, kamera yedeği ve Tasarım Merkezi açma click handler'ları korunmuştur; alt sekme seçimi ve kamera detayından çıkış davranışı değiştirilmemiştir.
- Workflow ve statik doğrulayıcıya Ayarlar/alt gezinme sözleşmesi eklendi. Bu yeni commit 586'nın başarılı kaynak durumundan sonra oluşturuldu; henüz derlenmedi.
- Tema entegrasyonu halen eksik: kamera ekleme formları, QR tarama/sonuç ekranları, canlı görüntü/oynatıcı kontrolleri, ONVIF/PTZ ve RTSP tanılama ekranları. Ana ekran, Kayıt Arşivi, Kamera Yedeği, Ayarlar ve alt gezinme tema sistemine bağlanmış kaynak yamalarına sahip; cihaz doğrulaması bekleniyor.
- QR, P2P/DMSS, XMEye FunSDK, RTSP motorları, kayıt/oynatma davranışı ve logo kaynakları bu değişiklikte hedeflenmedi.
- Tasarım, kullanıcı açıkça onaylayana kadar taslak kalır. Sonraki adım: Ayarlar entegrasyonunu CI ile derlemek; ardından kamera ekleme/QR ekranlarının yalnızca görsel katmanını tema sistemine bağlamak.


## 2026-12-19 — Ayarlar tema denetimi düzeltmesi
- Run 587 (50419390282), Ayarlar tema yaması başarıyla uygulandıktan sonra statik doğrulayıcıda durdu; Android Gradle/Kotlin derlemesine geçilmedi ve APK üretilmedi.
- Hata, doğrulayıcının yama betiğinde bulunmayan `mainNavBar` ve `themeStudioSetting` metinlerini aramasından kaynaklandı. Gerçek alt gezinme değişkenleri `homeNav` ve `settingsNav`; Tasarım Merkezi girişinin oluşturulması ayrı UI yama adımında gerçekleşiyor.
- `scripts/validate_theme_studio.py` sözleşmesi, Ayarlar yama betiğinin gerçekten ürettiği `homeNav` ve `settingsNav` işaretlerini kontrol edecek şekilde düzeltildi. Ayarlar tıklama eylemleri ve kamera bağlantı kodları değiştirilmedi.
- Düzeltme commit'i: 60e341dde3c5ad24a042ebcb3fef6aab6c71f3ed. Yeni Actions run'ı bekleniyor; APK başarısı henüz doğrulanmadı.
- QR tarama/çözümleme, P2P/DMSS, XMEye FunSDK, RTSP, kayıt/oynatma ve logo kaynaklarına dokunulmadı.
- Sonraki adım: düzeltme run'ında statik doğrulama ve tam APK derlemesini doğrula; başarılıysa kamera ekleme ve QR ekranlarının yalnızca görsel katmanını tema profiline bağla.


## 2026-12-19 — Theme Studio doğrulayıcı kapsamı iyileştirildi
- Run 588 (50419658823), ilk sözleşme düzeltmesinden sonra bu kez `checkForAppUpdate()` metnini tema yama betiğinde aradığı için durdu; APK oluşturma adımlarına geçilmedi.
- Doğrulayıcı artık tema yama betiğinde yalnızca kendi sorumluluğundaki tema bağlarını arıyor. Güncelleme kontrolü, Kamera Yedeği/Tasarım Merkezi açılışları, ana gezinme ve Ayarlar girişinin korunmasını ise üretilen `MainActivity.kt` içinde ayrı kontrol ediyor.
- Düzeltme commit'i: 8510a52a7940e3558f13f112d18077d4a047433a. Yeni Actions run'ı bekleniyor.
- Bu değişiklik yalnızca statik doğrulama betiğinde; kamera ekranı/QR/P2P/DMSS/XMEye/RTSP/kayıt/oynatma kaynakları değişmedi.
- Sonraki adım: doğrulayıcının ve APK derlemesinin başarılı olduğunu doğrula; ardından kamera ekleme ve QR arayüzlerini görsel katmanda tema profiline bağla.


## 2026-12-19 — Kamera ekleme ve QR giriş ekranları tema entegrasyonu
- 590 numaralı Actions derlemesi başarıyla tamamlandı: Gradle birim testleri, Rust yerel kitaplığı, APK derlemesi, APK yeniden adlandırma ve Release yayımlama adımları başarılı. APK: Bulut-Kamera-1.5-bk-590.
- Yeni görsel yama, IP ve P2P kamera ekleme formlarını onaylı Theme Studio profilindeki arka plan/yüzey, metin, yazı ölçeği, giriş alanı, buton şekli ve renkleriyle eşleştiriyor.
- QR tarayıcıdaki Geri, Flaş ve Galeriden Seç kontrolleri tema profiline bağlandı. XMEye QR bilgi formunun görünümü de tema profilini kullanıyor.
- Yalnızca görsel katman hedeflendi. QR parser/decoder, galeri QR çözümleme, kamera kayıt işlemleri, P2P/DMSS, XMEye FunSDK, RTSP/ONVIF, kayıt/oynatma ve mevcut buton eylemleri değiştirilmedi.
- Yeni yama önce 590 numaralı gerçek üretilmiş Android kaynak paketi üzerinde denendi; başarıyla uygulandı ve ikinci çalıştırmada idempotent olduğu doğrulandı. Kotlin/Gradle derlemesi yeni yama için henüz yapılmadı.
- Tema hâlâ taslak/onay kapılıdır; PR #6 taslak olarak kalır ve birleştirilmez.
- Sonraki adım: yeni Actions derlemesinde statik kontrol, birim testleri ve APK derlemesini doğrula; ardından canlı görüntü oynatıcı, ONVIF/PTZ ve RTSP tanılama ekranlarına aynı görsel katman yaklaşımıyla geç.


## 2026-12-19 — Theme Studio bileşen kataloğu genişletildi
- Tasarım Merkezi'ne ayrı **giriş alanı stili** seçenekleri eklendi: filled, outlined, soft ve minimal.
- Ayrı **menü stili** seçenekleri eklendi: list, cards, compact ve pill.
- Seçimler BulutThemeProfile içine eklenip JSON taslak/onaylı tema saklamasına dahil edildi; eski profiller yeni alanlar için güvenli varsayılanlarla açılır.
- BulutThemeComponents.textField artık seçilen giriş alanı stilini çizer; yeni menuItem ortak bileşeni seçilen menü stilini ve seçili öğe vurgusunu uygular.
- Tasarım Merkezi canlı örneğine menü öğeleri eklendi; değişiklik kaydedilmeden önce gerçek Android View örneklerinde görülebilir.
- Statik Theme Studio doğrulayıcısı yeni seçenekleri ve ortak bileşen sözleşmesini kontrol edecek şekilde genişletildi.
- Bu tur görsel tema altyapısı ve Theme Studio içindir. QR çözümleme, P2P/DMSS, XMEye FunSDK, RTSP/ONVIF, kayıt ve oynatma motorları değiştirilmedi.
- Önceki 593 derlemesi (run 50420521197) doğrulandı: workflow ve iki job başarılı; Bulut-Kamera-1.5-bk-593 APK artifact'i üretildi. Bu yeni tasarım kataloğu değişiklikleri henüz yeni CI derlemesinden geçmedi.
- Tema tasarımı hâlâ taslaktır; kullanıcı açıkça onaylamadan kilitlenmez.


## 2026-12-19 — Ortak tema bütün ekranlara yayıldı
- Yeni `patch_theme_studio_all_screens.py` adımı, Theme Studio profili onaylandıktan sonra bütün yerel Android Activity ekranlarına aynı görsel sistemi uygular.
- Kapsam: Ana ekran ve kamera kartları, kamera ekleme formları ve QR tarayıcı, canlı görüntü/oynatıcı çevresindeki mevcut kontroller, ONVIF PTZ, RTSP tanılama, kayıt arşivi, kamera yedeği, ayarlar/alt gezinme ve Tema Studio.
- Ortak katman; arka plan, sistem çubukları, yazı tipi/ölçeği, buton biçimi, kart yüzeyi, giriş alanları, seçim kontrolleri, ilerleme göstergeleri ve ekleme menüsü satırlarını aktif tema profiline bağlar.
- Tema Studio kendi ekranında onaylı tema yerine düzenlenebilir taslağı kullanır; ana ekrana dönüldüğünde onaylanmış profil yeniden uygulanır.
- Video yüzeyleri ve kamera önizleme katmanları genel arka plan yeniden boyamasından korunur.
- QR çözümleme, P2P/DMSS, XMEye FunSDK, RTSP/ONVIF ağ/iletişim mantığı, kamera kayıt/oynatma işlemleri ve mevcut tıklama eylemleri değiştirilmedi.
- CI doğrulaması bu yeni bütün-ekran geçişi eklendikten sonra yapılacak; fiziksel cihaz testi henüz yapılmış sayılmaz.
- Tema hâlâ taslaktır; kullanıcı açıkça onaylamadan kilitlenmez.


## 2026-12-19 — Tema bileşen kataloğu genişletmesi
- Tema Studio canlı önizlemesine taslak profille çalışan yerel Android bileşen örnekleri ekleniyor: normal/devre dışı buton, metin hiyerarşisi, giriş alanı, checkbox/switch, ilerleme çubuğu, bağlantı durumları, kamera kontrol araç çubuğu, kamera kartı ve bilgi/onay yüzeyi.
- Bu katalog yalnızca Tema Studio içinde önizlemedir; gerçek ekranların davranışlarını, kamera tıklamalarını veya bağlantı motorlarını değiştirmez.
- CI 598 doğrulandı: QR/P2P/XMEye koruma denetimi, tema doğrulaması, birim testleri, DMSS Go derlemesi, Rust yerel kütüphanesi ve APK assemble/imzalama/yükleme adımları başarılı. APK artifact: Bulut-Kamera-1.5-bk-598.
- Yeni bileşen kataloğu bu commit ile eklendi; yeni CI derlemesi henüz çalıştırılmadı. Fiziksel Android cihaz testi yapılmış sayılmaz.


## 2026-12-19 — Gerçek kamera kontrol çubuğu Theme Studio profiline bağlandı
- Kamera detayındaki gerçek Ses, Fotoğraf, Hareket, Kayıt, Kayıtlar ve Kalite kontrollerinin görünümü artık onaylı Theme Studio profiline göre çizilir.
- Buton stili/şekli, renkler, yazı tipi ve ölçeği, yükseklik ve dokunma ripple geri bildirimi ortak tema profilinden okunur.
- Theme Studio'dan geri dönüldüğünde kontrol çubuğu yeniden stillenir; tıklama dinleyicileri korunur.
- Ortak görsel ağaç tarayıcısı bu özel kamera kontrol yüzeylerini genel kart stiliyle ezmez.
- Bu yama yalnızca gerçek kontrol çubuğunun görsel katmanını değiştirir. Fotoğraf yakalama, ses aç/kapat, hareket algılama, ekran kaydı, kayıt arşivi, kalite/akış değiştirme, canlı görüntü ve P2P/DMSS/XMEye/RTSP motorlarına dokunmaz.
- Bileşen kataloğundaki kamera araç çubuğu örneğinden farklı olarak bu adım gerçek kamera detay ekranındaki kontrolleri hedefler.
- Yeni CI doğrulaması ve APK henüz bekleniyor; cihaz üzerinde kamera testi yapılmış sayılmaz.


## 2026-12-19 — ONVIF PTZ çoklu kontrol yöntemleri
- PTZ ekranına beş seçilebilir gerçek kontrol yerleşimi eklendi: 8 yönlü tuş takımı (çapraz yönler dahil), analog joystick, dairesel yön kontrolü, geniş dokunmatik yön paneli ve hız ayarlı profesyonel konsol.
- Analog joystick sürükleme yönünü ve hızını ONVIF ContinuousMove komutlarına aktarır; parmak kaldırma/iptal olayında ONVIF Stop gönderir. Basılı yön/zoom düğmeleri de bırakılınca Stop yollar.
- Profesyonel konsolda hassasiyet/hız kaydırıcısı bulunur. Son seçilen kontrol yöntemi SharedPreferences içinde saklanır.
- Kontrol yöntemi seçimi yalnızca PTZ arayüzünü değiştirir; mevcut WS-Security PasswordDigest bağlantısı, ONVIF servis keşfi, profil token'ı, preset listeleme/kaydetme/çağırma ve SOAP taşıma kodu korunur.
- Yeni yama: `scripts/patch_ptz_control_modes.py`; workflow'da ONVIF PTZ ve preset yamalarından sonra çalışır. Statik doğrulayıcı, beş yöntemi, joystick bırakma/iptal durdurmasını ve workflow bağlantısını denetler.
- QR, P2P/DMSS, XMEye FunSDK, RTSP ve kayıt motorları bu değişiklikte hedeflenmedi.
- Derleme/cihaz durumu: Bu değişiklikler henüz yeni bir APK derlemesiyle doğrulanmadı. CI sonucu ayrıca kontrol edilecek; gerçek ONVIF kamera/joystick testi yapılmış sayılmaz.
- Sıradaki iş: CI Kotlin derleme sonucunu kontrol etmek; hata varsa PTZ arayüz yamasında düzeltmek; başarılı APK'yı yayımlamak ve ardından cihazda yön, çapraz yön, hız, zoom ve bırakınca dur davranışını test etmek.


## 2026-12-19 — PTZ kontrol düzeni Tema Stüdyosu profiline bağlandı
- Önceki PTZ geliştirmesinin CI run 607 sonucu kontrol edildi: workflow ve iki job başarıyla tamamlandı; ONVIF PTZ çoklu kontrol ekranı Kotlin/Gradle derlemesinden geçti ve APK üretildi.
- Tema profil modeline `ptzControlStyle` eklendi. JSON taslak/onaylı tema kaydı, eski profiller için `dpad` varsayılanı ve geçerli değer kontrolü dahil edildi.
- Tasarım Merkezi'ne PTZ kontrol düzeni bölümü eklendi: 8 yönlü tuş takımı, analog joystick, dairesel kontrol, geniş dokunmatik panel ve profesyonel konsol.
- PTZ ekranı ilk açılışta onaylanmış tema profilindeki kontrol düzenini seçer. Kullanıcı PTZ ekranında ayrıca yöntem değiştirebilir; bu seçim önceki yerel tercihle saklanmaya devam eder.
- Bu bağlantı ONVIF hareket/stop komutlarını, WS-Security, profil keşfi ve preset akışını değiştirmez. QR, P2P/DMSS, XMEye FunSDK, RTSP, kayıt/oynatma ve logo dosyaları hedeflenmedi.
- Yeni Tema Stüdyosu entegrasyonu CI run 610 (50423953171) ile doğrulandı: PTZ tema profili alanı, Tasarım Merkezi bölümü, statik sözleşme doğrulaması, birim testleri, APK assemble, yeniden adlandırma ve Release yayımlama adımları başarılı. APK: Bulut-Kamera-1.5-bk-610.
- Sonraki adım: yeni CI çalışmasında statik doğrulama, Kotlin derlemesi ve APK üretimini kontrol et; ardından joystick ve yön kontrollerini gerçek ONVIF kamera üzerinde doğrula.

- Run 610 APK SHA-256: `6a0b8e6c096b3e492bc55206f06b244e30eb2f2ef8e65f03511f4ba653cd709d`. Bu sonuç CI derlemesidir; fiziksel cihaz ve gerçek ONVIF kamera doğrulaması değildir.


## 2026-12-19 — PTZ görünüm ve hız ayarları Tema Stüdyosu'na eklendi
- Tema profiline PTZ kontrol boyutu (48–96 dp), tuş köşe yuvarlaklığı (0–40 dp), varsayılan hız (%10–100) ve panel stili (surface/transparent/outlined/glass) eklendi.
- Bu alanlar taslak/onaylı profil JSON kaydına ve doğrulama kurallarına bağlandı; eski profiller varsayılan değerlerle açılır.
- Tasarım Merkezi'nde PTZ kontrol düzeni yanında boyut, köşe ve hız kaydırıcıları ile panel yüzeyi seçimi bulunuyor.
- ONVIF PTZ ekranı onaylı profilden boyut, tuş stili ve başlangıç hızını alıyor. Yön/stop komutlarının gönderim yolu değiştirilmedi.
- Yeni kaynak yamaları CI tarafından doğrulanacak; fiziksel kamera testi henüz yapılmadı.

## 2026-12-19 — PTZ görünüm geliştirmesi CI sonucu
- PTZ görünüm geliştirmesi CI run 617 (50424465044) ile başarılı: statik sözleşme doğrulaması, birim testleri, Android APK assemble, APK yeniden adlandırma ve Release yayımı tamamlandı. APK: `Bulut-Kamera-1.5-bk-617.apk`; SHA-256: `d55c22a7ea5108f6b6add75f9c8da653d263c592d7ae153f733ac04a2f48a723`. Fiziksel kamera testi henüz yapılmadı.


## 2026-12-19 — Tema seçiminden sonra kaydırma konumu korunuyor
- Tema Stüdyosu'nda seçenek seçilince ekranın tamamı yeniden oluşturulduğu için ScrollView sıfır konumuna dönüyordu.
- ThemeStudioActivity.render() artık yeniden çizimden önce mevcut dikey kaydırma konumunu alıyor ve yeni içerik yerleştikten sonra aynı konuma geri dönüyor.
- Böylece hazır tema, buton/font, renk, kart, navigasyon, giriş/menü ve PTZ seçenekleri değiştirildiğinde kullanıcı bulunduğu bölümde kalmalı.
- Değişiklik yalnızca Tasarım Merkezi ekranının yeniden çizim/kaydırma davranışıdır; kamera motorları ve diğer ekran akışları hedeflenmedi.
- Kaynak commit: 78be022f1f77c770bc783be0bf8756e3d2119680. Yeni CI derlemesi bekleniyor; APK ve cihaz doğrulaması henüz yok.


### Tema Stüdyosu — ayrıntılı bileşen kontrolleri (yeni)
- Yeni `scripts/patch_theme_studio_advanced_controls.py` yaması, onaylı tema profiline ayrı bileşen ayarları ekler: buton yazı boyutu/yükseltisi, kart iç boşluğu, ikon kutusu ve sembol boyutu, giriş alanı köşe yarıçapı, menü köşe yarıçapı/satır yüksekliği.
- Dokunma animasyonu için none/subtle/spring/fade seçenekleri ve 0–600 ms süre ayarı eklendi. Bu animasyonlar ortak Theme Studio buton bileşeninde uygulanır.
- Bileşen durum kontrastı için minimal/standard/high-contrast tercihi eklendi; özel erişilebilirlik ve gerçek disabled/pressed state davranışlarının tüm ekranlarda tamamlanması ayrı bir takip işidir.
- Yeni alanlar JSON profilinde saklanır, eski profiller için varsayılan değerlerle geriye dönük uyumludur ve sınır kontrollerinden geçer.
- Workflow'a yeni patch ve statik sözleşme doğrulaması eklendi. CI derlemesi henüz bekleniyor; fiziksel cihaz testi yapılmadı.
- Yalnızca Theme Studio tasarım profili ve ortak görsel bileşenler hedeflendi. QR, P2P/DMSS, XMEye FunSDK, RTSP ve ONVIF motorlarına dokunulmadı.


### 2026-12-19 — Tema Stüdyosu hızlı erişim, canlı taslak ve renk paleti
- Tema Stüdyosu için Ayarlar panelindeki eski kısayol kaldırılacak; Ana Sayfa/Ayarlar alt gezinme alanına ayrı Studio kısayolu ekleniyor.
- Tema Stüdyosu penceresi, uygulamanın arkasındaki ekranı görünür bırakan kompakt/yüzen Activity penceresi olarak ayarlanıyor.
- Taslak seçimleri geçici canlı önizleme profili olarak BulutThemeStore.active() üzerinden sunuluyor. MainActivity yayın alıcısı, seçim değiştiğinde mevcut ekranın ortak tema katmanını yeniliyor. Pencere kapatılınca geçici önizleme kapatılıyor; kullanıcı onaylamadıkça taslak kalıcı/onaylı tema olmuyor.
- Renk alanları için görsel renk ızgarası eklendi; seçilen renk HEX kodu profile otomatik kaydediliyor. Ana ve ikincil vurgu renkleri ile renk rolleri görsel paletten seçiliyor.
- + kamera ekleme menüsündeki IP/P2P formu geçişinde, menü kapatıldıktan sonra yeni pencere ana iş parçacığı kuyruğunda açılacak şekilde güvenli geçiş eklendi. Korunan patch_p2p_profiles.py dosyası eski hâline döndürüldü; güvenlik düzeltmesi yeni tema/UI yamasına taşındı.
- Yeni yama: scripts/patch_theme_studio_live_palette.py; workflow'da tema ekranı yamalarından sonra ve statik doğrulamadan önce çalışır.
- Run 633 (50426853279): tema/UI yamaları ve Theme Studio statik doğrulaması başarılı; APK derlemesi henüz tamamlanmadı.
- Run 635 (50426892355): korunan kaynak kontrolü geçti; APK aşaması devam ediyor.
- Sonraki commit'ler canlı önizleme kapanış geri alma ve ana vurgu paleti değişikliklerini içerir; son APK sonucu ayrıca doğrulanmalıdır.
- Gerçek Android cihazında dokunma/ekran davranışı ve + menüsü çökme testi henüz yapılmadı. CI başarısı fiziksel cihaz testi yerine geçmez.


### 2026-12-19 — Tema Stüdyosu ikon kütüphanesi
- Tema Stüdyosu'na kategorili ikon kütüphanesi eklendi: Gezinme, Kamera, İşlemler, Bağlantı ve Güvenlik.
- Kullanıcı ikon ailesini (outline/filled/rounded/sharp/duotone) seçip ortak ikon bileşeninin gerçek önizlemelerini görebilir; ikon kutusu ve sembol boyutları profil ayarlarına bağlıdır.
- Yeni yama: scripts/patch_theme_studio_icon_catalog.py; workflow statik doğrulamasından önce çalıştırılır ve validate_theme_studio.py ikon kataloğu işaretlerini kontrol eder.
- Bu aşama ikon kataloğu ve ortak ikon görünümü önizlemesidir; tüm sabit metin/emoji ikonlarının otomatik vektör ikonlara dönüştürüldüğü anlamına gelmez. Ekran bazlı ikon değişimi ayrı entegrasyon işidir.
- Runs 638/639/640 devam ediyor veya sırada; son APK sonucu henüz doğrulanmadı.
- Tema Stüdyosu canlı önizleme, renk paleti ve + menü geçişi gerçek cihazda henüz test edilmedi.


## 2026-12-19 — Tema Stüdyosu son entegrasyon turu
- Tema Stüdyosu artık Ayarlar sekmesinin içine yanlışlıkla eklenen bir kısayol değil; ana ekranın alt gezinme çubuğunda Ev ve Ayarlar ile aynı seviyede üçüncü bir sekme olarak yer alır. Çubuk genişliği üç eşit hedefe göre ayarlanır.
- Tema düzenleyicisi küçük, ortalanmış ve arka planı karartan kayan pencere olarak kalır; kullanıcı ana uygulama bağlamını kaybetmeden düzenleme yapabilir.
- Renk rolleri hem görsel renk paletinden hem de doğrudan HEX girişinden ayarlanır. Seçilen renk HEX alanında görünür ve taslağa yazılır.
- Ortak görsel katmanın görünüm önbelleği tema profilinin imzasına göre çalışır. Tema değişince daha önce biçimlendirilmiş kontroller yeni profili alır; metin boyutları her yenilemede üst üste çarpılmaz.
- Mevcut TextInputLayout alanları, butonlar, metinler, kartlar, menü satırları ve ortak ikon bileşenleri canlı tema profiline göre yeniden biçimlendirilir. Buton metin boyutu/yüksekliği/yükseltisi, kart iç boşluğu, ikon ailesi ve ölçüsü, giriş alanı köşesi, menü köşesi ve satır yüksekliği ilgili profil değerlerinden beslenir.
- Yeni yama `scripts/patch_theme_studio_finish.py` ile uygulanır ve APK workflow'unda canlı önizleme adımından hemen sonra, statik doğrulamadan önce çalışır. `scripts/validate_theme_studio.py` yeni navigasyon ve gerçek token uygulama sözleşmelerini kontrol eder.
- Değişiklikler yalnızca arayüz ve tema sunum katmanındadır. QR çözümleme, P2P/DMSS, XMEye FunSDK, RTSP oynatma, kayıt ve ONVIF komut mantığına müdahale edilmez.
- Yeni CI çalıştırması: commit `59f0b0d543e083249fd89d7defd0c89357081f42` ve takip eden workflow güncellemeleriyle başlatılacak. Derleme/Release sonucu ve cihaz testi ayrı ayrı doğrulanmalıdır.


### Tema Stüdyosu kişisel tema koleksiyonu
- Kullanıcı taslağına isim vererek birden fazla özel tema profili kaydedebilir; kayıtlı profilleri yükleyebilir ve silebilir.
- Koleksiyon SharedPreferences içinde JSON olarak saklanır; taslak ve onaylı profil kayıtlarından ayrıdır. Böylece deneme profilleri onaylı görünümün üzerine yazılmaz.
- scripts/patch_theme_studio_finish.py bu işlevleri üretilen Kotlin tema deposuna ve Tema Stüdyosu ekranına ekler; scripts/validate_theme_studio.py sözleşmeyi doğrular.

- Etkileşim animasyonu ayarı da gerçek buton ve tıklanabilir metinlere bağlandı: none/subtle/spring/fade profilleri ve süre değeri yerel dokunma durum animatörlerini yönetir; mevcut tıklama dinleyicileri değiştirilmez.

- Tema penceresi neredeyse tam ekran görünümünden daha kompakt yüzen pencereye alındı (%88 genişlik, %82 yükseklik); ikon önizlemesinde çift yazı boyutu ataması da temizlendi.


### Tema Stüdyosu tamamlandı — build 661
- Son entegrasyon: üçüncü alt gezinme sekmesi, kompakt yüzen pencere, görsel renk paleti + HEX girişi, kişisel tema profili kaydetme/yükleme/silme, gerçek ortak bileşenlerde tasarım tokenları ve dokunma animasyonları.
- Taslak/önizleme ile onaylı tema ayrıdır. Kullanıcı açıkça onaylamadan tema kilitlenmez; kilit açma ve taslağı geri alma seçenekleri korunur.
- 661 (Actions run 50428732247): tüm tema yamaları ve statik sözleşme doğrulaması başarılı; birim testleri, APK derlemesi, APK yüklemesi ve GitHub Release yayımlaması başarılı.
- APK: https://github.com/Viozey1/KAMERA/releases/download/build-661/Bulut-Kamera-1.5-bk-661.apk
- Release: https://github.com/Viozey1/KAMERA/releases/tag/build-661
- SHA-256: 7b028186d12cfb1337e82cd7a725dd7e33510e0da8b2aee0bf2f2dd57ea819c3
- Kaynak commit: 18d3cfd1cc6cb1a3c72a97dab4071c7857c4d56a (sonraki commit yalnızca geliştirme defterini güncelledi).
- Gerçek Android cihazında dokunma, farklı çözünürlük ve bütün ekranlar arası görsel kontrol henüz yapılmadı; CI başarısı cihaz testi yerine geçmez.

### Tema Stüdyosu gerçek gezinme ve yoğunluk uygulaması
- Alt gezinme seçimi yalnızca önizleme olarak kalmasın diye bottom/tabs/rail/drawer düzenleri MainActivity gerçek yerleşimine bağlandı. Drawer aç/kapa kontrolü ve onay sonrası gezinme düzeninin yeniden kurulması eklendi.
- Compact/comfortable/spacious ekran yoğunluğu; gerçek buton, menü satırı ve kart boşluklarında kullanılır. Disabled bileşen görünümü minimal/standard/high-contrast profiline bağlandı.
- Bu ek entegrasyonun CI doğrulaması yeni 662 numaralı derlemede yapılacaktır; 661 APK'sı bu son gezinme/yoğunluk uygulamasını içermez.


### Tema Stüdyosu gerçek gezinme/yoğunluk entegrasyonu — build 665
- bottom/tabs/rail/drawer gezinme düzenleri gerçek MainActivity yerleşimine bağlandı; drawer açma/kapatma, sekme ve yan menü yerleşimleri eklendi. Onaylanan gezinme düzeniyle ana ekran geri açıldığında yerleşim yeniden kurulur.
- compact/comfortable/spacious yoğunluk ayarı gerçek buton, menü satırı ve kart boşluklarını ölçekler. Disabled bileşenlerin görünümü minimal/standard/high-contrast seçimine göre değişir.
- 665 (Actions run 50429263285): güncellenmiş statik tema doğrulaması, birim testleri, Android APK assemble, artifact yükleme ve GitHub Release adımları başarılı.
- Son APK: https://github.com/Viozey1/KAMERA/releases/download/build-665/Bulut-Kamera-1.5-bk-665.apk
- Release: https://github.com/Viozey1/KAMERA/releases/tag/build-665
- SHA-256: dd8c6a674f854b38f6db439e61b30998ac14756b0086e795e619520e316b5cb4
- Fiziksel cihaz testi hâlâ yapılmadı; özellikle dört gezinme düzeni, farklı ekran boyutları, drawer aç/kapa ve gerçek kamera detay kontrolleri cihazda doğrulanmalı.


## 2026-12-19 — Tema Stüdyosu kullanıcı geri bildirimi düzeltmeleri
- Kullanıcı geri bildirimi: yüzen Tema Stüdyosu penceresi fazla büyük olduğu için ana ekran görünmüyor; taslak önizlemesi başka sekmeye geçince kayboluyor; ana ekrandaki + kamera menüsü çöküyor; renk paleti yetersiz.
- scripts/patch_theme_studio_bugfixes.py eklendi ve APK workflow'una bağlandı.
- Tema penceresi %78 genişlik / %68 yükseklik ve daha hafif arka plan karartmasıyla küçültülüyor; ana uygulama bağlamının görünür kalması hedefleniyor.
- Taslak canlı önizlemesi editör Activity kapanınca otomatik kapatılmıyor. Kullanıcı için açık bir “Canlı önizlemeyi kapat” eylemi eklendi; taslağı onaylı temaya geri alma da önizlemeyi kapatıyor.
- Sabit 36 renkli palet, HSV üzerinden üretilen 216 renk + gri tonlarından oluşan kaydırılabilir paletle değiştiriliyor; HEX girişi korunuyor.
- + menüsündeki üst üste özel Dialog açma akışı tek platform AlertDialog'a dönüştürülüyor; IP/P2P formu menü kapandıktan sonra ve Activity hâlâ geçerliyse açılıyor.
- QR, P2P/DMSS, XMEye FunSDK, RTSP, ONVIF, kayıt ve oynatma motorlarına müdahale edilmedi.
- Bu kayıt kaynak değişikliklerini açıklar; CI sonucu ve gerçek Android cihaz testi henüz doğrulanmadı.


## Kullanıcının belirlediği ana ekran referansı (2026-12-19)
- Ana ekran için son gönderilen üçüncü ekran görüntüsü temel referans kabul edilecek: Bulut Kamera başlığı/logo alanı üstte, kamera kartları sol üstte iki sütunlu düzen, sağ altta büyük dairesel + düğmesi, alt kısımda Ev/Ayarlar gezinmesi.
- İlk ekran görüntüsü kamera detay ekranı; ikinci ekran görüntüsü kamera ekleme formu olarak ayrı ekran referanslarıdır. Bunlar ana ekranla karıştırılmayacak.
- Bundan sonraki görsel değişiklikler üçüncü görseldeki ana ekran düzeni üzerine, kullanıcının adım adım talepleriyle yapılacak. Bulut Kamera'nın mavi görünümü ve mevcut kamera bağlantı/işlevleri korunacak.
- Bu kayıt bir tasarım referansı kararıdır; bu konuşmada Android kaynak kodunda görünüm değişikliği veya APK derlemesi yapılmadı.


## Ana ekran referansına göre tüm butonların görsel eşlemesi (2026-12-19)
- Kullanıcının son ana ekran görselindeki yarı saydam beyaz dolgulu, ince beyaz konturlu, yuvarlatılmış buton görünümü tüm Android Activity görünüm ağaçlarındaki gerçek Button kontrollerine uygulandı.
- Ortak `BulutVisualSystem` içindeki buton stili güncellendi; yazılar beyaz, köşeler 20dp, minimum yükseklik en az 48dp ve yatay iç boşluk 18dp.
- Ana ekrandaki özel buton stil yardımcı kodu zaten aynı cam/beyaz kontur yaklaşımını kullanıyor.
- Yeni derleme adımı `scripts/patch_global_glass_buttons.py` workflow'a eklendi.
- Sadece görsel özellikler değişti; click listener'lar, menü yönlendirmeleri, PTZ hareketleri, kamera protokolleri ve bağlantı motorları değiştirilmedi.
- Kod commitleri: `5c8c73d` (patch script), `f54d5b2` (workflow). CI sonucu henüz doğrulanmadı; APK hazır olduğu iddia edilmemelidir.


## Referans görselin mavi/cam renk paletinin uygulama geneline taşınması (2026-12-19)
- Tema varsayılanları referans ekrana yaklaştırıldı: koyu mavi üstten açık maviye dikey arka plan geçişi, yarı saydam açık mavi cam yüzeyler, açık mavi vurgu/kenarlıklar ve beyaz/açık metinler.
- Ortak Android sistem çubukları koyu lacivert tonlara alındı; tüm Activity ekranlarının koyu kök yüzeyleri ortak mavi gradient zeminle stillendiriliyor.
- Kartların varsayılan stili glass, butonların varsayılan stili glass olarak ayarlandı. Önceki commitlerde ortak butonlar yarı saydam beyaz dolgulu/beyaz konturlu hale getirilmişti.
- `scripts/patch_global_blue_glass_palette.py` workflow'a eklendi. Renkler ekran ekran değil, ortak tema profili ve BulutVisualSystem üzerinden uygulanıyor.
- Kullanıcının daha önce kaydettiği/onayladığı özel tema profilleri otomatik ezilmiyor. Kamera/video yüzeyleri, click listener'lar, menü yönlendirmeleri ve bağlantı protokolleri değiştirilmedi.
- Kod commitleri: `4a99030` (palette patch), `70fa8dd` (workflow). CI ve cihaz testi henüz doğrulanmadı; APK hazır değildir.


### + menüsü geri yükleme (690 sonrası)
- Tema arayüzü hata düzeltme yaması, eski özel mavi-cam + menüsünü yanlışlıkla iki seçenekli AlertDialog ile değiştiriyordu.
- + menüsü orijinal özel alt pencere görünümüne döndürüldü; PTZ, RTSP bağlantı testi, P2P ile ekle ve IP ile ekle seçenekleri tekrar aynı menüye bağlandı.
- Seçim sırasında pencere önce kapatılır, işlem anchor görünümünün kuyruğunda başlatılır; böylece üst üste pencere açma kaynaklı çakışma azaltılır.
- QR/P2P/XMEye/RTSP/ONVIF kamera motorlarına müdahale edilmedi. Yalnızca menü sunumu ve menüden ekranlara yönlendirme düzenlendi.
- CI doğrulaması bekleniyor; APK henüz doğrulanmadı.

## 2026-12-19 — Tüm açılır pencereler için ortak gradyan ve hap satır stili
- Yeni çalışma dalı: `ortak-popup-stili`; taban dalı `yeni-tasarim`. Ana dal ve `yeni-tasarim` değiştirilmedi.
- İncelenen üretim noktaları: özel kamera işlemleri `Dialog` penceresi; IP/P2P kamera ekleme `Dialog` formları; kamera silme ve profil işlemleri `AlertDialog` pencereleri; Ayarlar yönetim/tercih/tanı diyalogları; QR ve XMEye sonuç pencereleri; yedekleme parolası ve kayıt silme onayları; ONVIF preset diyalogu; kamera/FAB/güncelleme `PopupMenu` menüleri.
- Kod taramasında `BottomSheetDialog` veya uygulama tarafından doğrudan oluşturulan `PopupWindow` üretim noktası bulunmadı. Kamera işlemleri alt penceresi Android `Dialog` kullanıyor.
- Kaynak dalında `backgroundGradientStart`, `backgroundGradientEnd` ve `surfaceAlpha` alanları mevcut değildi. Eski profil JSON'ları için varsayılan geri dönüşlerle bu üç görsel alan `BulutThemeProfile` içine eklendi; eski kayıtların okunması ve yeni alanların yazılması korunuyor.
- `BulutThemeComponents.dialogSurface()`, `dialog()`, `popupItem()` ve `menuItem()` ortak gradyan yüzeyini ve yarı saydam hap satırlarını üretiyor. Kamera işlemleri menüsünün başlığı ve iki satırlı seçenekleri artık bu fabrikaları kullanıyor.
- `scripts/patch_theme_studio_popups.py` son UI yama adımına eklendi: oluşturulan Kotlin UI kaynaklarındaki AlertDialog/özel Dialog/PopupMenu gösterimlerine merkezi stil uygulamasını bağlar; mevcut click listener, öğe sırası ve kapatma davranışını yeniden yazmaz.
- `BulutVisualSystem` Activity yerleşim yenilemesinde açık diyalogları da yeniden stillendirir; her diyalog kendi DecorView global-layout dinleyicisiyle yeniden boyutlandığında görünümünü korur. Video SurfaceView/TextureView ve `bulut-video-overlay` hariç tutulur.
- Tema Stüdyosu bileşen kataloğuna ortak gradyan popup ve iki satırlı hap seçenek örneği eklendi. `validate_theme_studio.py` ve `audit_design_system.py` merkezi popup fabrikası kapsamını kontrol edecek şekilde güncellendi.
- Koruma kapsamı: ana ekran Monitör Merkezi paneli, kamera kartları, alt navigasyon, + düğmesinin davranışı, QR çözümleme, P2P/DMSS, XMEye, RTSP, ONVIF, kimlik doğrulama, kayıt ve oynatma mantığı değiştirilmedi.
- Bu kayıt kaynak ve CI kapsamını açıklar; APK üretimi, derleme sonucu ve gerçek cihaz görsel testi tamamlanmadan başarı olarak işaretlenmemelidir.

### CI doğrulaması — build 759
- GitHub Actions run: [50474428576](https://github.com/Viozey1/KAMERA/actions/runs/50474428576) — başarılı. Kaynak yama adımı, Theme Studio doğrulayıcısı, son tasarım sistemi denetimi, birim testleri, Kotlin/Gradle APK derlemesi, APK yükleme ve Release yayımlama adımları geçti.
- Son popup denetimi: 5 Dialog üretim dosyası, 1 PopupMenu üretim dosyası, **0 merkezi stile bağlanmamış popup**.
- Dialog kapsamı: `CameraBackupActivity.kt`, `MainActivity.kt`, `OnvifPtzActivity.kt`, `RecordingLibraryActivity.kt`, `ThemeStudioActivity.kt`. PopupMenu kapsamı: `MainActivity.kt`. Wi-Fi tarama `ProgressDialog` penceresi de MainActivity içindeki Dialog stiliyle eşleştirildi.
- APK: [Bulut-Kamera-1.5-bk-759.apk](https://github.com/Viozey1/KAMERA/releases/download/build-759/Bulut-Kamera-1.5-bk-759.apk) — 43,370,850 bayt.
- SHA-256: `ef22da8775197a6f50f5ca0cf37fb0ce31b51e5cd66be2450085c9eda3c5727a`.
- Değiştirilen dosyalar:
  - `.github/workflows/build-apk.yml` — yeni dalda CI ve popup yama adımı.
  - `scripts/patch_theme_studio.py` — profil alanları ve merkezi dialog/popup/menu fabrikaları.
  - `scripts/patch_theme_studio_popups.py` — üretilen tüm Dialog, AlertDialog, ProgressDialog ve PopupMenu noktalarına ortak görünüm bağlama.
  - `scripts/patch_theme_studio_bugfixes.py` — Kamera işlemleri penceresini ortak dialog/popupItem fabrikalarına taşıma.
  - `scripts/patch_theme_studio_advanced_controls.py` — eski profillerle uyumlu 24–32 dp köşe ve 72–80 dp satır profili.
  - `scripts/patch_theme_studio_component_catalog.py` — yeni popup örneğini Tema Stüdyosu kataloğuna ekleme.
  - `scripts/patch_theme_studio_ui.py` — Bulut Cam Mavi hazır tema örneğini kataloğa ekleme.
  - `scripts/validate_theme_studio.py` — fabrika ve pencere kapsamı doğrulaması.
  - `scripts/audit_design_system.py` — popup üretim noktalarını tarama ve açık kalanları hata sayma.
  - `PROJECT_STATUS.md` — geliştirme ve doğrulama kaydı.
- Fiziksel Android cihazında görsel/etkileşim testi henüz yapılmadı; CI derlemesi cihaz üzerinde görsel doğrulama yerine geçmez.
