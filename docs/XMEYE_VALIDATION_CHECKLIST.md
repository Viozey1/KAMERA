# XMEye / iCSee geliştirme ve doğrulama listesi

Bu dal deneyseldir. main ile birleştirilmemiştir. "Kod" işaretli maddeler uygulanmış, fakat gerçek cihaz ile doğrulanmamıştır. "Açık" maddeler tamamlanmış sayılmaz. SDK 2.1 sürümü ve mevcut paket kimliği değiştirilmemiştir.

| # | Kontrol | Durum / kabul ölçütü |
|---|---|---|
| 1 | SDK başlatma sırası | İncelendi; fiziksel cihazda başlangıç doğrulanmalı. |
| 2 | P2P şifreleme | Mevcut ayarlar korundu; üretici SDK uyumu doğrulanmalı. |
| 3 | Oturum ve callback ayrımı | Kod: nesil/sequence kontrolü; eski callback yeni oturumu etkilememeli. |
| 4 | Native ABI uyumu | Kısmi: test dalında APK/AAR ELF mimarisi ve eksik native kitaplık denetimi, ARM64 16 KiB segment uyumu raporu; JNI bağlantı hatalarında gereksiz yeniden giriş durdurulur. 1744 APK: ARM64 kütüphanelerinin ELF ABI ve 16 KiB segment kontrolü geçti; 32-bit ARM kitaplıkları 16 KiB hizalı değil. Android 16 gerçek kurulum ve açılış testi açık. |
| 5 | UID ile bağlantı | Kod: cihaz profili üzerinden login; gerçek cihazla test gerekli. |
| 6 | Cihaz çevrimiçi durumu | Kod: üretici belgesindeki pozitif cihaz durumu ayrı olarak gösterilir; diğer değerler çevrimdışı varsayılmaz, gerçek cihaz testi gerekli. |
| 7 | Kimlik doğrulama | Kod: bilinen kimlik hatalarını tekrar deneme; cihaz testi gerekli. |
| 8 | Zaman aşımı | Kod: giriş 20 sn, yayın 15 sn. |
| 9 | Yeniden bağlanma | Kod: 2/4/6 sn, en fazla 3; Wi-Fi kaybı testi. |
| 10 | MediaRealPlay | Kod: ayrı kanal ve akış parametreleri; gerçek yayın test edilmeli. |
| 11 | İlk görüntü | Kod: buffer-end bekleniyor; gerçek sahnenin ekranda görünmesi fiziksel olarak doğrulanmalı. |
| 12 | Görüntü kalitesi | Kod: akış değişince XMEye oturumu yeniden başlar, seçilen kalite tüm kanallara uygulanır. |
| 13 | Ses | Kod: belgelenmiş MediaSetSound API çağrısı; wrapper ve ses seviyesi cihazda doğrulanmalı. |
| 14 | Çok kanallı kayıt cihazı | Kod: tek cihaz girişi, kanal başına ayrı yayın handle/sequence, kademeli açılış ve kanal bazında hata/yeniden bağlantı; fiziksel cihaz ve 32 kanal yük testi gerekli. |
| 15 | Tam ekran / çoklu kamera | Kod: aynı cihazın otomatik grid'i ve ayrıca 2–4 ayrı XMEye cihazı için özel :funsdk_multi ekranı. Cihaz başına seçili tek kanal ve sessiz alt akış, farklı SDK kullanıcı handle'ları ve global callback'e dayanmayan sıkı olay eşlemesi. Fiziksel eşzamanlı yayın testi gerekli. |
| 16 | QR yönlendirme | Kod: tanınan paylaşım adresi yalnız XMEye yoluna gider; diğer QR akışlarını test et. |
| 17 | QR paylaşım süresi | Kısmi: tanınan shareInfo yalnız DecGeneralDevInfo ile çözülür; açık SDK reddi ve varsa expired/isExpired=true veya valid/isValid=false alanları reddedilir. İç içe hata alanları, çelişkili cihaz kayıtları ve aşırı uzun veri engellenir. infoTime birimi ve gerçek üretici geçerlilik davranışı doğrulanmadı; cihaz testi gerekli. |
| 18 | Ekleme formu | Kod: kamera adı, UID, cihaz kullanıcı adı, cihaz şifresi. |
| 19 | Elle UID ekleme | Kod: kamera ekleme menüsünde ayrı XMEye / iCSee seçeneği. |
| 20 | Yinelenen UID | Kod: aynı UID için ikinci XMEye profili oluşturulmaz. |
| 21 | Son görüntü önizlemesi | Kod: seçili veya ilk hazır kanalın video yüzeyinden PixelCopy, AtomicFile; eski kare üstüne yazılır. PixelCopy olmazsa SDK MediaSnapImage ile geçici JPEG kullanılır, temizlenir. SDK ve SurfaceView uyumu açık. |
| 22 | Fotoğraf | Kod: seçili kanalda MediaSnapImage ile yerel JPEG öncelikli, PixelCopy yedek; dosya seçiciden önce kare alınır. İptal ve kayıt testi gerekli. |
| 23 | Video kaydı | Kod: seçilen kanal için MediaStartRecord / MediaStopRecord ile MP4; dosya MediaMetadataRetriever ve MediaExtractor ile doğrulanır, sonra MediaStore arşivine alınır. Kesilen kayıt ayrı etiketlenir. SDK ve gerçek kayıt testi gerekli. |
| 24 | PTZ | Kod: 1744 APK DEX'inde yön 0–3, ZOOM_IN=9, ZOOM_OUT=8 ve ARM64 native kitaplık hash'i doğrulandı. Hazır ve keşfedilmiş kanal üzerinde 300 ms kısa hareket; tek kanallı bildirilen eksenler ön işaretli, çok kanallı cihaz ve optik zoom için kullanıcının donanım desteğini açıkça doğrulaması gerekir. Başlatma/durdurma aynı sabit kanal ve komuta yönlenir. Fiziksel duruş/hareket doğrulaması gerekli. |
| 25 | Geçmiş kayıtlar | Kod: seçili kanal ve cihazın yerel tarihiyle DevFindFile sorgusu (en fazla 128 sonuç), SDK kendi struct serileştiricisi ile doğrulama ve MediaNetRecordPlay ile uzaktan oynatma. Canlı yayın geçici kapatılır, diyalog kapanınca yeniden açılır; aktif MP4 kayıt kesilmez. SDK 2.1 wrapper, cihaz tarihi, sonuç yapısı ve gerçek oynatma testi gerekli. |
| 26 | Cihaz / kanal bilgisi | Kod: DevGetChnName dönüşünden kanal sayısı; SystemInfo callback NetType üzerinden P2P/aktarım/doğrudan IP bilgisi; kanal adları varsayılan, 1/4/8/16/32 otomatik grid kodu; 64 kanallı cihazda ilk 32 gösterilir. |
| 27 | Native çökme koruması | Kod: XMEye canlı yayın özel, dışarıya kapalı :funsdk_live Activity sürecine yönlendirilir; QR süreci korunur. Kamera bilgileri tek kullanımlık aynı UID Binder ile aktarılır, Intent veya kaydedilmiş Activity durumunda parola yoktur. Ana süreç SDK yayınını açmaz; gerçek native çökme ve ana ekrana dönüş testi gerekli. |
| 28 | Gizli veri günlüğü | Kod: XMEye günlüklerinde ham QR, kimlik bilgisi ve hata metni azaltıldı; SDK'nın kendi logları açık. |
| 29 | Kaynak sızıntısı | Kod: tek oturum temizliği, callback iptali, görüntü bitmap geri dönüşümü; uzun süreli test gerekli. |
| 30 | Arka plan ve geri dönüş | Kod: onStop temizliği, görünür detay aynıysa onResume yeniden bağlanır. |
| 31 | Pil ve ağ | Kod: normalde 350 ms aralık ve 3 eşzamanlı açılış; pil tasarrufu, ciddi termal durum veya önceki işaretli native çökme/ANR/düşük bellek durumunda 1 sn aralık ve tek eşzamanlı açılış. 32 canlı kanal sınırı korunur. Tanılama cihazın pil yük değişimi, uygulama ağ sayaçları, PSS ve kanal durumunu verir; gerçek yük ve pil ölçümü test edilmeli. |
| 32 | Tema kapısı | Değiştirilmedi; tüm ilgili depodaki kaynaklarda strict kontrol başarılı; GitHub Actions #1744 tema kapısı ve Android derlemesi başarılı. |
| 33 | Android derlemesi | Geçti: GitHub Actions #1746, testDebugUnitTest ve assembleDebug başarılı; imzalı test APK artifact oluşturuldu. |
| 34 | Gerçek XMEye/iCSee | Açık: her iki markadan en az bir cihaz. |
| 35 | Wi-Fi / mobil veri | Kod: Android 24+ varsayılan ağ değişimi izlenir; ağ yoksa beklenir, yeni ağ geldiğinde oturum tek sefer yenilenir. Otomatik bağlantı kapalıysa veya giriş hatası kalıcıysa uygulanmaz. Wi-Fi/mobil geçişi ve gerçek cihazda kayıt kesintisi testi gerekli. |
| 36 | Dahua, RTSP, diğer QR regresyonları | Kısmi: main referansına karşı deney dalının değişen dosya izin listesi kontrolü ve otomatik testler eklendi. MainActivity içindeki sekiz mevcut P2P/Dahua/RTSP yordamı ile Wi-Fi/RTSP/Dahua/UID QR ayrıştırma bölümü ayrıca birebir karşılaştırılır. Diğer ortak entegrasyon ve gerçek Dahua/RTSP/QR cihaz regresyon testleri açık. |

## SDK kaynakları
- https://github.com/xmeye/openplatform-docs/tree/master/docs/FunSDKAndroidInterfacedescription
- https://github.com/xmeye/openplatform-docs/tree/master/docs/FunSDKDevelopmentGuide
- https://github.com/xmcamera/libxmfunsdk
- https://github.com/jlinklab/jlink-funsdk-android-demo/blob/main/javadoc/com/lib/EPTZCMD.html
- https://github.com/jlinklab/jlink-funsdk-android-demo/blob/main/javadoc/com/lib/sdk/struct/H264_DVR_FINDINFO.html
- https://github.com/jlinklab/jlink-funsdk-android-demo/blob/main/javadoc/com/lib/sdk/struct/H264_DVR_FILE_DATA.html
- https://github.com/jlinklab/jlink-funsdk-android-demo/blob/main/wikis/EN/Device%20Management/PTZ.md
- https://github.com/xmeye-team/FunSDKDemo_iOS/blob/master/FunSDKDemo/XMFunSDKDemo/DeviceConfigManager/SystemFunctionConfig/SystemFunctionConfig.mm

Her cihaz testinde cihaz modeli, Android sürümü, beklenen ve gerçek sonucu not edin. QR metni, UID, parola ve erişim anahtarlarını test günlüğüne koymayın. Deneme dalındaki APK iş akışı elle çalıştırılır; bu dalda delta ve GitHub Release yayın adımları atlanır. APK yalnız Actions artifact olarak kalır. APK kimliği ve imzası değişmediği için telefondaki uygulamayı güncelleyebilir; test kurulumu öncesinde yedek alın.

## Telefon test sırası (APK başarılı derlendikten sonra)

1. RedMagic 10 Pro / Android 16: APK'yı güncelleme olarak kur; açılış, launcher, ayarlar ve kamera listesi aynı kalmalı. APK imzası/paket kimliği korunmalı.
2. XMEye DVR: gerçek UID ve cihaz hesabıyla ekle; doğru şifrede yayın, yanlış şifrede sınırlı/terminal hata. QR paylaşımını ayrı dene (geçerli ve süresi dolmuş kod; geçerlilik kontrolü üretici davranışıyla karşılaştırılır).
3. iCSee IP kamera: tek kanal, ses aç/kapat, kaliteli/akıcı akış, fotoğraf ve MP4. Kayıt dosyasının telefonda gerçekten açıldığını doğrula.
4. Çok kanallı DVR: 4/8/16/32 kanal düzeni, hazır/başarısız kanal sayısı, yeniden deneme ve tam ekran. 32 kanal testi ancak böyle bir cihazla geçer.
5. Kayıt cihazındaki geçmiş görüntüler: tarih seç, kayıtlı ve kayıtsız tarihleri dene, bir kayıt oynat; kapatınca canlı yayına dönmeli. Aktif MP4 kaydı arşiv açılırken kesilmemeli.
6. Önizleme: yeni kare eski dosyanın üstüne yazılmalı; büyütme ve diğer arayüz düğmeleri görüntüde olmamalı.
7. Wi-Fi → mobil veri → Wi-Fi, tamamen ağsız durum, geri dönüş, ekranı kilitle/aç. Kayıt kesilirse arşivdeki dosya geçerli ve kesilmiş olarak işaretlenmeli.
8. XMEye tanılama: başta ve 15 dakika sonra raporu kopyala; kanal durumları, ağ sayaçları ve bellek ölçümlerini karşılaştır. Bu ölçüm tüm uygulamaya aittir. Android pil tüketimi ayrıca sistem ayarlarından ölçülmeli.
9. Mevcut Dahua P2P, DMSS, RTSP, ONVIF ve diğer QR ekleme/oynatma akışlarını aynı cihazlarla önceki sürüme karşı dene.
10. PTZ: doğrulanmış ARM64 SDK, canlı seçili kanal ve açık donanım desteği ile güvenli yönde tek kısa hareket dene; cihaz fiziksel olarak durmalı. Ağ kesilirse komut teslimi garanti edilmez. Durdurma yanıtı belirsizse yeni hareket engellenmeli. Çok kanallı cihazda seçili kanalın uygun eksenlerini açıkça işaretle; optik zoom destekli kamerada yakınlaştır/uzaklaştır düğmelerini ayrı ayrı dene. Her hareket sonrası cihazın durduğunu doğrula.

Her adım için geçti/kaldı ve gözlenen hata not edilir. Donanım veya SDK davranışı test edilmeden 36/36 yazılmaz.

### 1742 APK içinden SDK doğrulaması
- GitHub Actions run 51179102209, artifact 17598932198; SHA-256 (ZIP) GitHub digest ile eşleşti.
- ARM64 libFunSDK.so SHA-256: 0e691cb9c7773c06bfc150635afd18f50e6e702e7b643128ddbeb9316015a858. DEX: DevPTZControl(int,String,int,int,int,int,int), EPTZCMD yön değerleri 0–3, DEV_PTZ_CONTROL=5105; JNI aynı int değerini sıfır dışı bool olarak aktarır.
- DevFindFile, MediaNetRecordPlay, MediaStartRecord, MediaStopRecord, MediaSnapImage, MediaSetSound, DevGetConfigByJson ve MsgContent.pData gerçek DEX'te görüldü. Bu eski APK'nın SDK arayüz kanıtıdır; deney dalı APK'sının derlenmiş veya test edilmiş olduğu anlamına gelmez.

### 1744 deney dalı derleme kanıtı (2026-12-23)
- https://github.com/Viozey1/KAMERA/actions/runs/51206876563 — başarı, testDebugUnitTest, assembleDebug, kapsam ve tema kapıları geçti.
- APK artifact: https://github.com/Viozey1/KAMERA/actions/runs/51206876563/artifacts/17609483808 (Bulut-Kamera-1.5-bk-1744).
- #1743 derlemesinde XmeyeSessionDiagnostics.kt içindeki üç nullable ActivityManager erişimi Kotlin derlemesini durdurdu; 4f61239cd1dcd4770a12903712b5a45368ff4061 commit'i üç erişimin yerel kararlı değer olarak yakalanmasını sağladı, #1744 başarılı oldu.
- OTA/delta ve release yayınları deney dalında atlandı. Gerçek kamera testleri yapılmadı; çok cihazlı PTZ, optik zoom ve canlı JNI ayrı süreç izolasyonu tamamlanmış değildir.

### 1744 SDK üzerinde ek geliştirmeler
- 1744 APK'sında libFunSDK.so ARM64 SHA-256 önceki doğrulanmış sürümle eşleşti. DEX EPTZCMD: ZOOM_IN=9, ZOOM_OUT=8, UP/DOWN/LEFT/RIGHT=0/1/2/3. SDK'nın kanal numarası alanı kullanıldı; kullanıcı donanım desteğini onaylamadan bilinmeyen eksen/zoom komutu gönderilmez.
- Pil yük değişimi cihaz geneline aittir; azaltılmış açılış yükü gerçek kamera performansıyla test edilmelidir. Java hata günlüklerinde SDK istisna metni/stack trace çıkarıldı; kapalı kaynak SDK'nın kendi günlükleri ve canlı JNI ayrı süreç izolasyonu hâlâ açık.

### 1745 deney dalı doğrulaması (2026-12-23)
- https://github.com/Viozey1/KAMERA/actions/runs/51209218778 — başarılı; kapsam, korunan QR/P2P, tema, Android birim testleri, APK oluşturma ve native paket kontrolü geçti.
- APK artifact: https://github.com/Viozey1/KAMERA/actions/runs/51209218778/artifacts/17610267991. OTA yayını yok, main değişmedi.
- Yeni PTZ, yük azaltma ve pil ölçümü birim testleri derlendi ve geçti. Optik/çok kanal hareketi ve pil davranışı gerçek donanımda doğrulanmadı; canlı JNI ayrı süreç izolasyonu ve paylaşım süresi semantiği hâlâ çözülmedi. 36/36 olarak işaretlenmez.

### Canlı FunSDK süreç izolasyonu — derleme bekliyor
- XMEye kamera kartı özel :funsdk_live izleme ekranını açar. Mevcut bağlantı motoru yeniden kullanılmaktadır. Tek kullanımlık 60 saniyelik aynı UID Binder ana süreçten bağlantı bilgilerini taşır. Kanal sayısı sonuç olarak ana süreçte kaydedilir. Eski önizleme aynı AtomicFile üzerine yazılır. Fotoğraf, yerel video kaydı, geçmiş kayıt, PTZ, ses, kalite, tam ekran, tanılama ve görüntü temelli hareket kontrolü yeni ekranda vardır.
- Manifest kapsam kontrolü yalnız sabit, exported=false XMEye Activity eklemesine izin verir; diğer manifest satırları birebir korunur. Tema kapısı ve 6 Python testi geçti. Android derlemesi, PIN/biometri, Android 16, yaşam döngüsü, işlem çökmesi ve gerçek cihaz testleri bekliyor. Yeni ekran tasarımı önceki detay ekranından farklıdır. Birden çok bağımsız cihaz eşzamanlı yayın hâlâ açık; QR paylaşım süresi ve SDK günlükleri konusunda kesin üretici doğrulaması yoktur.

### Bağımsız XMEye çoklu izleme
- Çoklu görüntüle düğmesinde XMEye/iCSee seçeneği, 2–4 farklı UID seçimi ve ayrı :funsdk_multi Activity eklendi. Cihaz başına bir alt akış, sessiz, 1200 ms aralıklı giriş. Aynı kayıt cihazına çift oturum açılmaz. Gerçek SDK'nın eşzamanlı RegUser/DevLogin davranışı henüz fiziksel olarak doğrulanmadı.
- Manifest kapsam kontrolü yalnız iki özel XMEye Activity satır grubunu kabul eder. Dokuz korunan MainActivity yordamından biri mevcut RTSP çoklu izleme yordamıdır; birebir korunmuştur. Yerel Python kontrolleri 6/6 ve strict tema kapısı geçti. Android derlemesi bekliyor.

### 1746 deney dalı derleme kanıtı
- https://github.com/Viozey1/KAMERA/actions/runs/51299412969 — başarı; Android derlemesi, birim testleri, tema kapısı, korunan motorlar, native paket ve kapsam denetimi geçti.
- APK: https://github.com/Viozey1/KAMERA/actions/runs/51299412969/artifacts/17647909569. OTA yayını yapılmadı ve main değişmedi.
- Ek fiziksel testler: XMEye tek cihaz ekranı, PIN ve biyometri, arka plan ve dönüş, fotoğraf ve kayıt, bağımsız 2–4 cihazın aynı anda canlı görüntüsü, bir cihazın ağını kesince diğerleri, süreç kapanınca ana ekranın çalışması. QR paylaşım süresinin üretici doğrulaması bulunmadı; gerçek testler ve bu eksik nedeniyle 36/36 olarak işaretlenmez.

### 1746 APK paket manifesti ve QR koruması
- 1746 test APK'sı Actions artifact 17647909569 olarak indirildi; Android binary manifestinde MainActivity ana süreçte, üç XMEye bileşeni ayrı süreçlerde ve exported=false olarak doğrulandı. APK manifest kontrolü mevcut deney dalı native paket denetimine eklendi; diğer süreçlerin yerleşimi korunuyor.
- QR paylaşımı için açık geçersiz/süresi doldu alanları, çelişkili cihaz kayıtları, yabancı UID'den provider çağrısı ve aşırı uzun QR/SDK yanıtı kontrolleri eklendi. Bu alanların SDK tarafından hangi cihazlarda döndürüldüğü bilinmiyor; infoTime yorumu yapılmıyor. Mevcut yerel 8/8 Python testi ve strict tema kapısı geçti; yeni Kotlin kodu Android derlemesi bekliyor.
