# XMEye / iCSee geliştirme ve doğrulama listesi

Bu dal deneyseldir. main ile birleştirilmemiştir. "Kod" işaretli maddeler uygulanmış, fakat gerçek cihaz ve Android derlemesiyle doğrulanmamıştır. "Açık" maddeler tamamlanmış sayılmaz. SDK 2.1 sürümü ve mevcut paket kimliği değiştirilmemiştir.

| # | Kontrol | Durum / kabul ölçütü |
|---|---|---|
| 1 | SDK başlatma sırası | İncelendi; fiziksel cihazda başlangıç doğrulanmalı. |
| 2 | P2P şifreleme | Mevcut ayarlar korundu; üretici SDK uyumu doğrulanmalı. |
| 3 | Oturum ve callback ayrımı | Kod: nesil/sequence kontrolü; eski callback yeni oturumu etkilememeli. |
| 4 | Native ABI uyumu | Kısmi: test dalında APK/AAR ELF mimarisi ve eksik native kitaplık denetimi, ARM64 16 KiB segment uyumu raporu; JNI bağlantı hatalarında gereksiz yeniden giriş durdurulur. Gerçek APK / Android 16 kurulum ve açılış testi açık. |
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
| 15 | Tam ekran / çoklu kamera | Kod: aynı kayıt cihazındaki kanallar otomatik grid ile gösterilir, mevcut büyütme düğmesi korunur. Birden fazla bağımsız XMEye cihazını aynı anda izleme açık. |
| 16 | QR yönlendirme | Kod: tanınan paylaşım adresi yalnız XMEye yoluna gider; diğer QR akışlarını test et. |
| 17 | QR paylaşım süresi | Açık: infoTime alanının anlamı / üreticinin gerçek yetkilendirme davranışı; süre atlatılmamalı. |
| 18 | Ekleme formu | Kod: kamera adı, UID, cihaz kullanıcı adı, cihaz şifresi. |
| 19 | Elle UID ekleme | Kod: kamera ekleme menüsünde ayrı XMEye / iCSee seçeneği. |
| 20 | Yinelenen UID | Kod: aynı UID için ikinci XMEye profili oluşturulmaz. |
| 21 | Son görüntü önizlemesi | Kod: seçili veya ilk hazır kanalın video yüzeyinden PixelCopy, AtomicFile; eski kare üstüne yazılır. PixelCopy olmazsa SDK MediaSnapImage ile geçici JPEG kullanılır, temizlenir. SDK ve SurfaceView uyumu açık. |
| 22 | Fotoğraf | Kod: seçili kanalda MediaSnapImage ile yerel JPEG öncelikli, PixelCopy yedek; dosya seçiciden önce kare alınır. İptal ve kayıt testi gerekli. |
| 23 | Video kaydı | Kod: seçilen kanal için MediaStartRecord / MediaStopRecord ile MP4; dosya MediaMetadataRetriever ve MediaExtractor ile doğrulanır, sonra MediaStore arşivine alınır. Kesilen kayıt ayrı etiketlenir. SDK ve gerçek kayıt testi gerekli. |
| 24 | PTZ | Kısmi: cihaz düzeyinde SystemFunction/OtherFunction üzerinden bildirilen PTZ yeteneği okunur; eksik/yanlış biçimli alan destek yok sayılmaz. EPTZCMD yön sabitleri bulundu; SDK 2.1 hareket/durdurma davranışı ve seçili kanalın fiziksel yeteneği doğrulanmadan hareket komutu gönderilmez. |
| 25 | Geçmiş kayıtlar | Kod: seçili kanal ve cihazın yerel tarihiyle DevFindFile sorgusu (en fazla 128 sonuç), SDK kendi struct serileştiricisi ile doğrulama ve MediaNetRecordPlay ile uzaktan oynatma. Canlı yayın geçici kapatılır, diyalog kapanınca yeniden açılır; aktif MP4 kayıt kesilmez. SDK 2.1 wrapper, cihaz tarihi, sonuç yapısı ve gerçek oynatma testi gerekli. |
| 26 | Cihaz / kanal bilgisi | Kod: DevGetChnName dönüşünden kanal sayısı; SystemInfo callback NetType üzerinden P2P/aktarım/doğrudan IP bilgisi; kanal adları varsayılan, 1/4/8/16/32 otomatik grid kodu; 64 kanallı cihazda ilk 32 gösterilir. |
| 27 | Native çökme koruması | QR ayrı süreci korundu; canlı yayın JNI çökmesi ayrı süreçte izole değil. |
| 28 | Gizli veri günlüğü | Kod: XMEye günlüklerinde ham QR, kimlik bilgisi ve hata metni azaltıldı; SDK'nın kendi logları açık. |
| 29 | Kaynak sızıntısı | Kod: tek oturum temizliği, callback iptali, görüntü bitmap geri dönüşümü; uzun süreli test gerekli. |
| 30 | Arka plan ve geri dönüş | Kod: onStop temizliği, görünür detay aynıysa onResume yeniden bağlanır. |
| 31 | Pil ve ağ | Kısmi: kademeli açılış 350 ms aralık ve en fazla 3 eşzamanlı açılış/decoder handshake ile sınırlandı; canlı kanal kapasitesi 32 olarak korundu. Pil, RAM, ağ ve 32 kanal uzun süreli ölçümleri açık. |
| 32 | Tema kapısı | Değiştirilmedi; tüm ilgili depodaki kaynaklarda strict kontrol başarılı; Android derlemesi gerekli. |
| 33 | Android derlemesi | Açık: testDebugUnitTest ve assembleDebug. |
| 34 | Gerçek XMEye/iCSee | Açık: her iki markadan en az bir cihaz. |
| 35 | Wi-Fi / mobil veri | Kod: Android 24+ varsayılan ağ değişimi izlenir; ağ yoksa beklenir, yeni ağ geldiğinde oturum tek sefer yenilenir. Otomatik bağlantı kapalıysa veya giriş hatası kalıcıysa uygulanmaz. Wi-Fi/mobil geçişi ve gerçek cihazda kayıt kesintisi testi gerekli. |
| 36 | Dahua, RTSP, diğer QR regresyonları | Kısmi: main referansına karşı deney dalının değişen dosya izin listesi kontrolü ve otomatik testler eklendi. Ortak MainActivity/QR kodu ve gerçek Dahua/RTSP/QR cihaz regresyon testleri açık. |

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
