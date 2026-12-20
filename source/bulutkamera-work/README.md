# Bulut Kamera

## 1.5-dev – bu kaynak paketindeki gerçek durum

Bu sürüm, 1.3 tabanının üzerine kayıtlı RTSP kamera profilleri ve favori yönetimi için
kamera profilleri ve ilk çoklu RTSP görüntüleme katmanını ekler:

- Birden fazla IP/RTSP kamera profili yerel olarak kaydedilebilir.
- Kamera profilleri listelenebilir, seçilerek bağlantı alanlarına yüklenebilir ve silinebilir.
- Favori durumu saklanır; favoriler listede üstte gösterilir.
- Her kamera parolası ayrı bir Android Keystore AES-GCM anahtarıyla şifrelenir.
- Parola, profil JSON verisine yazılmaz.
- Kayıtlı RTSP profilleri için en fazla dört bağımsız Media3/ExoPlayer oturumuyla 2×2 canlı görüntüleme ızgarası eklendi.
- Her karonun kendi oynatıcı durumu ve hata metni vardır; bir akışın oynatma hatası diğer karoları otomatik olarak kapatmaz.
- Çoklu görünümden çıkışta oynatıcılar serbest bırakılır; ekran arka plana geçince de mevcut `onStop()` yaşam döngüsü temizliği uygulanır.
- Çoklu görünümde ses karışmasını önlemek için yalnızca ilk kameranın sesi açık tutulur.

**Önemli sınırlar:** Bu görünüm yalnızca kayıtlı doğrudan RTSP profillerini kullanır; Dahua P2P profilleri henüz çoklu ızgaraya dahil değildir. Dört akışın aynı anda çalışması cihazın donanım kod çözücü, bellek, ağ ve kamera oturum sınırlarına bağlıdır. Otomatik yeniden bağlanma henüz uygulanmadı. Fiziksel kamera testi yapılmadı.

Derleme ve test durumu, `TEST_REPORT.md` dosyasında ayrıca belirtilir. Bu geliştirme gerçek kamera üzerinde doğrulanmış sayılmaz.

Android uygulaması: mevcut Dahua Easy4ip P2P tüneli ve RTSP oynatıcı korunarak güvenli parola saklama ve ilk ONVIF yerel ağ keşfi eklendi.

## Bu sürümde gerçekten bulunanlar

- Dahua Easy4ip P2P için mevcut Rust/JNI tüneli (`rust/`, `P2pTunnel.kt`).
- Doğrudan RTSP oynatma: varsayılan Dahua `cam/realmonitor` şablonu korunur; IP bağlantısında RTSP yolu elle girilerek Hikvision/HiLook (`/Streaming/Channels/101`) veya üreticiye özgü yollar denenebilir. Bu, otomatik marka tanıma değildir.
- Yerel ağda WS-Discovery multicast Probe ile ONVIF cihazı arama; bulunan ilk cihazın IP'si doğrudan bağlantı alanına aktarılır.
- Kamera parolaları Android Keystore AES-256/GCM anahtarıyla şifrelenir. Önceki sürümdeki düz metin `pass` alanı okunduğunda bir defaya mahsus şifrelenerek taşınır ve eski alan silinir.
- Android yedeklemesi kapalıdır; Keystore anahtarıyla şifreli tercihlerin başka cihaza kopyalanıp açılamaması amaçlanır.
- Rust P2P akışında kapanmış kanal / bilinmeyen realm durumlarının bazı `unwrap()` kaynaklı panic noktaları güvenli kontrole çevrildi.

## Şu an desteklenmeyen / tamamlanmamış özellikler

- Hikvision / HiLook için RTSP yolu manuel girilebilir (ör. `/Streaming/Channels/101`); ISAPI istemcisi ve otomatik marka/profil algılama henüz eklenmedi. ONVIF keşfi cihazı bulabilir; kimlik doğrulamalı ONVIF medya profili alma ve RTSP URI çözümleme henüz yok.
- XMEye / iCSee için yalnızca temel DVRIP-Web giriş denemesi ve protokol frame işleme kodu var; tam oturum yönetimi, cihaz keşfi ve video taşıması entegre değil.
- Birden fazla RTSP kamera profilini kaydetme/seçme ve favoriler 1.4-dev ile eklendi; 1.5-dev ile en fazla dört akış için eşzamanlı 2×2 görünüm kodu eklendi. Kamera başına otomatik yeniden bağlanma henüz yok.
- Dahua P2P HTTP 403 kanal yetkilendirmesi mevcut Rust protokolünde desteklenmiyor. Artık bu hata açık ve kullanıcıya dönük şekilde raporlanır; relay denemesiyle tekrar edilmez. Bu, 403'ü çözmez.
- Hikvision üretici P2P / HCNetSDK entegrasyonu yok.
- P2P tünel şu anda tek uygulama oturumu / tek kamera mantığıyla çalışır.
- Bağlantı kopmasında RTSP otomatik yeniden bağlanma henüz yok. Çoklu canlı görünüm kodu eklendi ancak gerçek cihazlarda eşzamanlı dört akış doğrulanmadı.

## Uzaktan erişim gerçekleri

- Dahua Easy4ip P2P mevcut uygulamada üreticinin Easy4ip sunucularına bağımlıdır; kullanıcı hesabı/cihaz yetkisi ve cihaz firmware davranışı belirleyicidir. Ücretsiz ve sürekli hizmet garantisi verilmez.
- `dh-fwd` benzeri açık kaynak istemciler Easy4ip protokolünü uygular; kendi başına üretici sunucusunu ortadan kaldırmaz.
- IPv6 üzerinden doğrudan erişim yalnızca kamera ve mobil operatörün yönlendirilebilir IPv6 sunması, güvenlik duvarı izinleri ve cihaz servisinin uygun olması halinde çalışır.
- CGNAT altında rastgele RTSP portuna bağlanmak mümkün değildir. Genel amaçlı NAT traversal için iki uçta uyumlu protokol ve çoğu senaryoda sinyalizasyon/relay gerekir. Bu proje kendi TURN sunucusu işletmez.
- XMEye/iCSee yerel DVRIP desteği, üretici P2P bulut desteği anlamına gelmez.

## Derleme

Gereksinimler: JDK 17, Android SDK, Android NDK, Gradle 8.7 ve Rust stable. Rust Android hedefleri ve `cargo-ndk` kurulu olmalıdır.

```bash
rustup target add aarch64-linux-android armv7-linux-androideabi x86_64-linux-android
cargo install cargo-ndk --locked
cd rust
cargo ndk --platform 24 -t arm64-v8a -t armeabi-v7a -t x86_64 \
  -o ../app/src/main/jniLibs build --release
cd ..
gradle assembleDebug
```

APK: `app/build/outputs/apk/debug/app-debug.apk`.

GitHub Actions workflow `.github/workflows/build-apk.yml` de Rust JNI kütüphanesini ve debug APK'yı üretmek üzere yapılandırılmıştır.

## Araştırılan açık kaynaklar ve lisans değerlendirmesi

- [khoanguyen-3fc/dh-p2p](https://github.com/khoanguyen-3fc/dh-p2p): mevcut `rust/src` kodunun kaynak projesi olarak README'de belirtilmiştir; arşivde MIT lisans metni (`rust/LICENSE-dh-p2p`) bulunur.
- [undervolter/dh-fwd](https://github.com/undervolter/dh-fwd): MIT; Go tabanlı Easy4ip P2P istemcisi, Android Kotlin kütüphanesi değildir. Kaynak kodu bu sürüme kopyalanmadı.
- [ludufre/dahua-p2p](https://github.com/ludufre/dahua-p2p): Node.js/TypeScript; upstream sayfası kişisel/araştırma amaçlı kullanım ve ticari kullanım yasağı belirtiyor. Projenin hedef dağıtım/lisans koşulları netleşmeden kopyalanmadı. Bu kaynakta daha güvenilir PTCP ve 403 davranışı ele alınmış; mevcut Rust P2P'nin yerine doğrudan takılamaz.
- [AlexxIT/go2rtc](https://github.com/AlexxIT/go2rtc): MIT; Go medya gateway/server. Uygulama içine gömülmesi ayrı ikili dosya, yaşam döngüsü ve kaynak tüketimi entegrasyonu gerektirir; bu sürümde eklenmedi.
- [voidnullvalue/Icsee-android](https://github.com/voidnullvalue/Icsee-android): MIT; bağımsız Android DVRIP uygulaması ve protokol araştırması. Kendi uygulaması olarak kapsamlı; doğrudan kütüphane değil. Bu sürüme kaynak kodu kopyalanmadı.
- [codextde/opencctv](https://github.com/codextde/opencctv): MIT; Bun/TypeScript sunucu ve gateway mimarisi. Tek APK + harici sunucu istememe koşuluyla çeliştiğinden eklenmedi.
- [OpenIPC/viewer](https://github.com/OpenIPC/viewer): MIT; .NET/Avalonia çapraz platform uygulaması, doğrudan Kotlin kitaplığı değil.
- [thxgp/OnvifCameraViewer](https://github.com/thxgp/OnvifCameraViewer): MIT; Kotlin/Media3 ONVIF Android uygulaması, entegrasyon için ek araştırma adayı. Bu sürümde kaynak kodu alınmadı.
- [Tedyst/hikvisionapi](https://github.com/Tedyst/hikvisionapi): MIT ancak Python ve arşivlenmiş; Android Kotlin entegrasyonu değil.
- [loozhengyuan/hikvision-sdk](https://github.com/loozhengyuan/hikvision-sdk): GPL-3.0 ve arşivlenmiş; lisans ve teknoloji uyumsuzluğu nedeniyle kopyalanmadı.

`NeiroNx/xmplayer` deposu için bu araştırma oturumunda kaynak kodu/lisansı doğrulanabilir içerik elde edilemedi; bu nedenle lisansı uygunmuş gibi kabul edilmedi ve kodu alınmadı.

## Test durumu

Aşağıdaki geliştirme ortamında derleme denemesi yapılamadı: `gradle` ve `cargo` çalıştırılabilir dosyaları kurulu değil; Android SDK/NDK yolu da tanımlı değildi. Dolayısıyla APK üretilmedi ve Kotlin/Rust derlemesi doğrulanmadı.

Fiziksel kamera bulunmadığından ONVIF keşif yanıtı, RTSP akışı, Dahua P2P, Hikvision/HiLook, DVRIP, mobil veri/uzaktan erişim ve çoklu kamera testleri yapılmadı. Kaynak kodu değişiklikleri cihaz üzerinde doğrulanmış özellik olarak sunulmaz.


## 1.2 devam düzeltmeleri

- Easy4ip HTTP 403 artık özel bir yetkilendirme hatası olarak gösterilir. Relay modu aynı yetki hatasını aşamayacağı için otomatik relay tekrarına sokulmaz.
- Android Keystore'a eski parola taşıması başarısız olursa uygulama açılışını çökertmez; eski değer yalnızca geçiş başarısız olduğu oturumda okunabilir kalır.
- XMEye/iCSee araştırmasında `voidnullvalue/Icsee-android` kaynağının MIT lisansı, DVRIP-Web/TCP 34567 kapsamı ve gerçek cihaz test iddiaları ayrıca incelendi. Bu kod tabanı doğrudan entegre edilmedi; mevcut projeye aktarım için protokol katmanı portu ve fiziksel cihaz doğrulaması gerekiyor. Kaynak: https://github.com/voidnullvalue/Icsee-android (README, PROTOCOL_NOTES.md, PROTOCOL_STATUS.md).

- Doğrudan IP moduna özel RTSP yol alanı eklendi; boş bırakılırsa eski Dahua/Imou şablonu kullanılır. Hikvision/HiLook için kullanıcı yol bilgisini elle girebilir.

## 1.5-dev – çoklu canlı görüntüleme

- Kayıtlı doğrudan RTSP profillerinden en fazla dört tanesi aynı anda 2×2 ızgarada başlatılır.
- Her kamera için bağımsız `ExoPlayer` ve `PlayerView` oluşturulur; her karonun bağlantı/hata durumu ayrı gösterilir.
- Yalnızca ilk karonun sesi açık bırakılır; diğer kamera sesleri sessize alınır.
- Durdurma ve Activity `onStop()` sırasında tüm çoklu oynatıcılar serbest bırakılır.
- Bu değişiklikte Gradle/Cargo derlemesi ve cihaz testi yapılamadı; çoklu oynatma özelliği kod seviyesinde eklendi, çalışma durumu doğrulanmadı.

## 1.3 – DVRIP-Web temel oturum doğrulama

- `DvripClient.kt` eklendi: Xiongmai/XMEye/iCSee ailesinde TCP `34567` üzerinden DVRIP-Web `1000/1001` giriş denemesi yapar.
- `DvripFrame` 20 bayt little-endian başlığı işler; uzunluk sınırı ve eksik frame/EOF kontrolleri vardır.
- `SofiaHash` için bilinen boş parola test vektörü (`tlJwpbo6`) ve frame round-trip birim testleri eklendi.
- Arayüzde doğrudan IP modunda “XMEye / iCSee DVRIP girişini test et” düğmesi bulunur. Başarılı giriş yalnızca DVRIP kontrol kanalının kimlik doğrulamasını doğrular; video için cihazın RTSP servisi ve doğru RTSP URL'si ayrıca gerekir.
- DVRIP protokolü üreticiye özgüdür; firmware sürümüne göre plaintext DVRIP-Web yolu reddedilebilir (`Ret 205` vb.). Bu durumda bu istemci uyumlu değildir; başka bir giriş şeması uydurulmaz.
- DVRIP-Web parola özeti MD5 tabanlıdır ve protokol taşıması yerel ağda şifreli değildir. Yalnızca güvendiğiniz LAN/VLAN üzerinde kullanın; internet üzerinden TCP 34567 portunu açmayın.

### XMEye/iCSee RTSP notu

Bazı Xiongmai firmware'lerinde RTSP yolu ` /user=<user>&password=<pass>&channel=<n>&stream=<0|1>.sdp` biçimindedir; başka modeller farklı yol/kimlik bilgisi kullanabilir. Uygulamadaki RTSP yolu alanına cihazınızın doğrulanmış yolunu girin. DVRIP başarılı olması RTSP kimlik bilgilerinin de aynı olduğu anlamına gelmez.

### 1.3 doğrulama sınırı

Bu kaynak paketinde JUnit testleri eklendi ancak bu yürütme ortamında JDK dışındaki Gradle, Android SDK/NDK ve Cargo araçları bulunmadığından testleri/derlemeyi çalıştırmak mümkün olmadı. Gerçek XMEye/iCSee cihazı olmadığı için canlı giriş testi yapılmadı.
