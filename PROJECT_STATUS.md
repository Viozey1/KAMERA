# Bulut Kamera — Geliştirme Defteri

Bu dosya, yeni konuşmalarda geliştirme bağlamını kaybetmemek için tutulur. Her anlamlı geliştirme sonunda güncellenmelidir.

## Ürün hedefi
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

## Özellik notları
- **RTSP tanılama:** Genel RTSP kameralarında host, port, yol ve kimlik bilgileriyle TCP/RTSP OPTIONS/DESCRIBE kontrolü ve SDP bilgisi gösterir; ana canlı yayın motorundan bağımsız teşhis içindir.
- **Doğrudan IP RTSP TCP → UDP yedekleme:** Yalnızca genel doğrudan IP akış yolunda kullanılır; P2P ve XMEye akış yollarından ayrıdır.
- **Şifreli kamera yedeği:** Kamera profilleri ve parolaları AES-GCM ve PBKDF2 tabanlı parola korumalı yedekleme/geri yükleme ile taşır.
- **ONVIF PTZ ve preset'ler:** Ayrı deneysel ekran; Device/Media/PTZ servisleri, pan/tilt/zoom/Stop ve GetPresets/GotoPreset/SetPreset işlemleri. Üretici uyumluluğu, kimlik doğrulama ve cihaz testi gerekir.
- **Görüntü tabanlı hareket algılama:** Render edilen görüntüyü PixelCopy ile örnekleyip değişimi eşik üzerinden algılar. Işık değişimleri yalancı alarm oluşturabilir; arka plan CCTV analizi değildir.
- **Ekran tabanlı video kaydı ve arşiv:** MediaProjection izni ve foreground service ile H.264/MP4 ekran kaydı yapar; Movies/Bulut Kamera arşivine yazar. RTSP paketlerini doğrudan kaydetmez; uygulama kontrolleri kayıtta görünebilir. Android 10+ ve kullanıcı izni gerekir.
- **Fotoğraf yakalama:** PixelCopy ile ekrandaki kamera görüntüsünü JPEG olarak kaydetmeyi hedefler; cihaz testi gerekir.
- **Doğrudan RTSP kayıt prototipi:** `patch_direct_rtsp_recording.py` ile ilişkili deneysel prototip, ayrı TCP RTSP oturumunda H.264 NAL birimlerini MediaMuxer ile MP4'e yazmayı hedefledi. H.265, ses, P2P ve XMEye kapsam dışıdır. Bağımlılık çözümlenemediği için workflow çağrısı devre dışı bırakıldı; ana ExoPlayer motoru değiştirilmedi. Bu dosya ve lisans klasörü bilerek korunur.

## Derleme geçmişi
| Derleme | Sonuç | Neden |
|---:|---|---|
| 414 | Başarılı | Dosyada ayrıntılı neden belirtilmemiş. |
| 416 | Başarılı | Şifreli kamera yedeği yamaları derleme zincirinden geçti. |
| 417 | Başarılı | Actions sonucu doğrulandı; ayrıntılı neden belirtilmemiş. |
| 418 | Başarılı | PixelCopy ekran görüntüsü kodu derleme zincirinden geçti. |
| 422 | Başarısız | PTZ taslağında port alanı argüman tipi Kotlin derlemesini durdurdu; 423 öncesi düzeltildi. |
| 427–431 | Başarısız | ONVIF preset yamasında Python üçlü tırnak ve Kotlin regex kaçış hataları; sonra düzeltildi. |
| 433 | Doğrulanmadı | Preset yama adımları geçti; nihai Kotlin/APK sonucu kayıtta doğrulanmamış. |
| 435 | Başarılı | ONVIF/PTZ yamaları, testler ve APK yükleme adımları geçti. |
| 437 | Doğrulanmadı | Hareket algılama yama adımı geçti; nihai sonuç kayıtta yok. |
| 438 | Doğrulanmadı | Hareket algılama yama adımı geçti; son kontrollerin nihai sonucu kayıtta yok. |
| 443 | Başarısız | Kayıt arşivindeki `dp` fonksiyon referansı Kotlin derlemesini durdurdu; APK üretilmedi. |
| 444 | Başarılı | `dp` → `::dp` düzeltmesi sonrası test, Kotlin, APK, artifact ve Release adımları geçti. |
| 445 | Başarılı | Düzeltilmiş kaynakla birim testleri, APK, artifact ve Release yayımlandı. |
| 446 | Başarılı | Kayıt arşivine video süresi bilgisi eklendi; test, APK ve Release başarılı. |
| 447 | Başarılı | 446 ile aynı kaynak değişiklikleri; derleme ve Release başarılı. |
| 448 | Başarılı | Kayıt arşivine Android paylaşım menüsü eklendi. |
| 449 | Başarılı | Kayıt paylaşımı ve süre bilgisi içeren kaynakla derleme ve Release başarılı. |
| 450 | Doğrulanmadı | Kotlin ve APK assemble geçti; son tanılama/yükleme/Release sonucu kayıtta tamamlanmış değil. |
| 454 | Başarısız | RTSP kayıt yaması, settings.gradle depo kapsamı nedeniyle durdu. |
| 455 | Doğrulanmadı | Depo kapsamı düzeltildi ve yama adımı geçti; nihai build sonucu kayıtta yok. |
| 460 | Başarısız | Deneysel RTSP kayıt bağımlılığı Google Maven, Maven Central ve JitPack'te çözümlenemedi. |
| 466 | Başarılı | Ortak görsel yama, test, APK assemble, artifact ve Release başarılı. |
| 471 | Başarılı | Koyu lacivert/mavi arayüz yenilemesi; Go/DMSS, Rust, test, APK, artifact ve Release adımları geçti. |
| 472 | Doğrulanmadı | Grafit/orman yeşili tasarım denemesi başlatıldı; nihai sonuç kayıtta doğrulanmamış. |
| 474 | Başarısız | UI yaması mevcut navItem biçimini bulamadı; güvenli biçimde durdu, Kotlin derlemesi ve APK üretimi olmadı. |
| 475 | Başarılı | Uygulama geneli açık mavi stil ve özel dialog'lar derlendi; APK ve Release yayımlandı. |
| 478 | Başarılı | Açık tema yaması, test, APK assemble, artifact ve Release adımları başarılı. |
| 480 | Başarılı | PR #5 ile main'e alınan açık mavi tasarımın ana dal doğrulama derlemesi tamamlandı. |
| 1526 | Başarılı | ZIP kaynak ağacı geçişinden sonraki main derlemesi tamamlandı; Actions sonucu success. |

## Tasarım geçmişi
- **2026-12-18 — Koyu lacivert/mavi:** Build 471'de koyu lacivert yüzeyler, elektrik mavisi vurgular ve açık metin hiyerarşisi kullanıldı.
- **2026-12-18 — Grafit/orman yeşili:** Build 472 denemesinde grafit ve orman yeşili yüzeyler, mineral yeşil vurgu ve sıcak açık metinler denendi; önceki lacivert/mavi görünümden ayrılıyordu.
- **2026-12-19 — Açık mavi:** Uygulama geneli açık mavi tasarım PR #5 ile main'e birleştirildi. Build 475 ve 478 bu tasarımın geliştirme/doğrulama derlemeleridir; main üzerindeki build 480 başarılıdır. Build 480 kaynak karşılaştırmasında 51 dosyanın 50'si bayt bayt aynı, tek fark çalıştırmaya özgü commit SHA içeren `BUILD-INFO.txt` idi. Bu karşılaştırma APK ikili eşitliği veya gerçek kamera testi anlamına gelmez.

Güncel durum: uygulama geneli açık mavi tema, PR #5 ile main'de, build 480 ve sonra build 1526

## Kaynak deposu geçişi — 2026-12-20
- ZIP içindeki 27 kaynak dosyası kullanıcı tarafından bayt bayt karşılaştırılarak 27/27 aynı doğrulandı.
- Kaynaklar `bulutkamera-work/` klasöründe tutuluyor; workflow bu klasörü `source/bulutkamera-work/` altına kopyalayarak yama yollarını koruyor.
- `inspect-p2p-source` ve APK derleme işi artık kaynak ZIP'ini açmıyor; klasörü kopyalıyor.
- `BulutKamera-1.5-dev-kaynak.zip` main dosya ağacından kaldırıldı. İki yedek dal korunuyor; ZIP Git geçmişinde ve yedek dallarda kalıyor.
- ZIP SHA-256: `b145b0b10a7e3ef4554a7a7c0cb05b7199fe8123fb019621cd2e2790158d495e`.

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

2026-12-20: ZIP kaynak arşivi kaldırıldı, kaynak bulutkamera-work/ klasöründe, main üzerinde build 1526 başarılı, cihazda açılış ve kamera listesi doğrulandı. Gerçek kamerayla canlı görüntü/QR/P2P testi henüz yapılmadı.


2026-12-23 — Delta APK güncelleme: mevcut imzalı APK, son üç uygun release için boyut avantajı olan BKDELTA1 yamaları ve tam APK ile yayımlanır. Güncelleme istemcisi eşleşen yama varsa SHA-256 doğrulamasıyla imzalı hedef APK'yı yeniden oluşturur; aksi halde tam APK indirir. Eski istemciler ilk geçişte tam APK indirir. Android kurulum onayı korunur. Yerel sentetik dosya tur testi ve yanlış kaynak reddi başarılı; Android CI/cihaz doğrulaması henüz tamamlanmadı.

## 2026-12-24 — Kamera bazlı başarılı bağlantı yolu hafızası (feature/connection-route-memory)

- **Ne yaptım:** İlk render edilen video karesinden sonra doğrulanan Dahua/DMSS type/mode/app ve doğrudan IP RTSP path/port (mevcut profil portu)/TCP-UDP oynatıcı tercihini kamera bazında sakladım. Eski kayıtlar için varsayılanlar bulunur. Tünelin seri no, kullanıcı, parola özeti, tip, mod, uygulama profili, port sayısı ve 1 sn yerel TCP kontrolü eşleşirse mevcut tünel kullanılır. Liste/arka plan bekletme süreleri 10/5 dk. Hızlı P2P denemesi 35 sn; ilk kare yoksa 12 sn sonra tek kez normal akış. İki başarısız hızlı yol hafızayı geçersiz kılar; yetkilendirme reddi hafızayı silmez. Doğrudan IP kanal listesi önbellekteyken HTTP beklenmez ve 24 saatte yenilenir. Kimlik bilgisi/adres/marka/port değişince hafıza temizlenir; silinen veya değiştirilen profile eski oturumun sonucu yazılmaz.
- **Neden yaptım:** Kart açılışında pahalı P2P keşfinin, gereksiz HTTP sorgusunun ve başarısı kanıtlanmış RTSP seçeneklerinin yeniden denenmesinin azaltılması; hata halinde önceki normal bağlantı akışına güvenli dönüş.
- **Neye dokunmadım:** P2pTunnel.kt, DVRIP, QR çözümleyici, XMEye kaynak dosyaları, Rust, vendor/dh-fwd, logo, tema ve görsel tasarım. Workflow yalnız test dalını çalıştırır ve genel OTA/Release yayımlamasını bu dalda engeller.
- **Test/derleme:** Yerelde strict tema kapısı başarılı, Gradle çalıştırılamadı (Gradle/Android SDK kurulu değil); GitHub Actions 1867 başarılı (aşağıda). Gerçek kamera/Android cihaz testi yapılmadı. Media3 1.3.1 UDP tercihi, gerektiğinde kendi TCP geçişini yapabilir; açık API gerçek RTP taşıma protokolünü bildirmediğinden kayıt oynatıcı tercihini ifade eder. Motorun kesin yol bildirimleri yoksa istenen mevcut mod korunur.
- **Sıradaki iş:** Test APK ile ilk açılış, 10 dk içinde kart yeniden açılışı, uygulama yeniden açılışı, bozuk yol ve yanlış parola senaryolarını fiziksel cihazda doğrula. Main'e birleştirme yok.
- **CI 1866 (ilk yama):** [Actions](https://github.com/Viozey1/KAMERA/actions/runs/51631815961) başarılı. `testDebugUnitTest`, APK assemble, tema ve motor koruma adımları geçti; APK artifact yüklendi, OTA/Release adımları atlandı. Sonraki küçük güvenlik düzeltmesi (kısa RTSP yetki hata metinleri, kamera bazlı marka seçimi ve profil/parola değişikliği kontrolü) 1867 ile doğrulandı.

- **CI 1867 (nihai kaynak):** [Actions — başarılı](https://github.com/Viozey1/KAMERA/actions/runs/51632461538), kaynak commit `d5ceba807f526beea625640948724649a65eae70`. Gradle `testDebugUnitTest` ve `assembleDebug` BUILD SUCCESSFUL; strict tema kapısı ve korumalı motor kontrolü başarılı. [Bulut-Kamera-1.5-bk-1867 APK artifact](https://github.com/Viozey1/KAMERA/actions/runs/51632461538/artifacts/17785714496) (ZIP, 38.667.927 bayt). Delta/OTA/Release adımları atlandı; bu APK yalnız test içindir. Main SHA `7f6d99701f37e55e8ed916a4be9364c1b47af9e6` değişmedi.
- **Fiziksel cihaz doğrulaması (henüz test edilmedi):** (1) İlk başarılı karede yol kaydı; (2) 10 dk içinde kartı kapatıp açarken mevcut tünel kullanımı; (3) uygulamayı kapatıp açınca kaydedilen type/mode/app ile kısa deneme; (4) bozuk yolda normal akışa tek dönüş ve başarılı yolun yeniden öğrenilmesi; (5) yanlış parola/yetki reddinde yol hafızasının korunması ve hata bildirimi.
