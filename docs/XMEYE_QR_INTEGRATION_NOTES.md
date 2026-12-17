# XMEye / FunSDK QR entegrasyon notları

Durum: araştırma bulguları kayda alındı; **derleme yapılmadı**. Bu belge, doğrulanmış bulgularla henüz doğrulanmamış varsayımları birbirinden ayırır.

## Kullanıcının istediği davranış

1. XMEye paylaşım QR kodu okutulunca bilgiler Bulut Kamera'nın mevcut **Kamera Ekle** formuna doldurulmalı.
2. Kamera otomatik kaydedilmemeli. Kullanıcı formu kontrol edip **kendisi Ekle** demeli.
3. Mevcut P2P bağlantı sistemi ve diğer kamera türlerinin davranışı korunmalı.
4. QR çözümleme hatası uygulamanın ana sürecini/arayüzünü çökertmemeli.

## APK'dan doğrulanan bulgular

İncelenen XMEye paketi: `XMEye-1.6.6.7.apk` ve ARM64 split paketi.

### Native FunSDK sembolleri

ARM64 `libFunSDK.so` içinde aşağıdaki dışa aktarılan semboller bulundu:

- JNI: `Java_com_lib_FunSDK_DecQRCodeDevInfo`
- JNI: `Java_com_lib_FunSDK_DecDevInfo`
- JNI: `Java_com_lib_FunSDK_InitNetSDK`
- JNI: `Java_com_lib_FunSDK_UnInitNetSDK`
- C++: `FUN_DecQRCodeDevInfo`
- C++: `FUN_DecDevInfo`
- C++: `FUN_InitNetSDK`
- C++: `FUN_UnInitNetSDK`
- Paylaşım: `FUN_GetShareDevList`
- Paylaşım: `FUN_ShareDevVideo`
- Paylaşım: `FUN_CancelShareDevVideo`
- Paylaşım: `Fun_AddSharedDevMaUserId`

Bu semboller ilgili native işlevlerin kütüphanede bulunduğunu kanıtlar. **Tek başlarına Java metotlarının parametre/geri dönüş imzalarını veya XMEye'nin gerçek çağrı sırasını kanıtlamazlar.**

### APK içinde bulunan sınıf ve metin izleri

DEX içinde aşağıdaki sınıf/metot/metin adları bulundu:

- `com.mobile.myeye.activity.ScanQRCodeActivity`
- `com.mobile.myeye.setting.QRCodeActivity`
- `com.mobile.myeye.device.adddevice.view.AddDeviceActivity`
- `com.mobile.myeye.device.adddevice.view.AddDeviceFragment`
- `DecQRCodeDevInfo`, `DecDevInfo`, `DecGeneralDevInfo`
- `MyInitNetSDK`
- `GetVerifyQRCode`, `VerifyQRCode`, `QuestionORVerifyQRCode`
- `GetShareDevList`, `ShareDevVideo`, `CancelShareDevVideo`
- `SCAN_SHARE_QRCODE_MSG_CODE_INVALID`, `TR_QRCode_Is_Expired`
- `https://d.jfapp.net/XMEye?shareInfo=`

Bu izler QR çözme, doğrulama ve paylaşım işlemlerinin APK'da bulunduğunu gösterir. Aşağıdaki gerçek çağrı zinciri, DEX içindeki `AddDeviceFragment` metotlarının bytecode çağrılarından çıkarılmıştır.

## Resmî SDK belgelerinden doğrulananlar

Xiongmai DevShareManager belgelerinde şu ayrı işlemler tanımlanıyor:

- `accpetShare(OtherShareDevUserBean)`: paylaşımı kabul etme.
- `addDevFromShared(String devId, String userId, String devPwd)`: arkadaş tarafından paylaşılan cihazı ekleme.
- `getOtherShareDevList()`: başkalarının paylaştığı cihazları listeleme.

Belge: https://oppf.xmcsrv.com/static/md/docs/javadoc/com/manager/share/DevShareManager.html

Bunların XMEye'nin QR tarama ekranında hangi sırayla çağrıldığı henüz doğrulanmış değildir.

## Mevcut Bulut Kamera yamasının durumu

`scripts/patch_xmeye_funsdk_qr.py` şu an:

- FunSDK Gradle bağımlılığını ekliyor.
- Native çağrıları ayrı Android sürecindeki ContentProvider üzerinden çalıştırıyor; amaç native çöküşün ana kamera arayüzünü kapatmaması.
- `d.jfapp.net/XMEye?shareInfo=...` bağlantısından `shareInfo` parametresini ayıklıyor.
- `DecQRCodeDevInfo` ve `DecDevInfo` metotlarını yansıma (reflection) ile arıyor.
- Çözülen alanları ayrı bir sonuç penceresinde gösterip kopyalatıyor.

### APK içinden çıkarılan gerçek çağrı zinciri

DEX `classes3.dex` içindeki `com.mobile.myeye.device.adddevice.view.AddDeviceFragment` sınıfı incelendi. Metot descriptor'ları ve invoke kayıtları doğrudan bytecode üzerinden takip edildi.

**1. Kamera QR taramasından dönen sonuç (`onActivityResult`)**

- Sonuç `core_result` Intent extra alanından okunuyor.
- Sonuç normal cihaz QR'si ise `FunSDK.DecQRCodeDevInfo(String)` çağrılıyor.
- Dönen metin `Map` olarak ayrıştırılıyor; `sn`, `user`, `pwd` alanları okunuyor.
- Bu değerler mevcut cihaz ekleme ekranındaki metin alanlarına `setText` ile yazılıyor. Varsayılan kullanıcı gerektiğinde `admin` olarak atanıyor.
- Paylaşım bağlantısı `https://d.jfapp.net` içeriyorsa `shareInfo` parametresi alınıyor ve `AddDeviceFragment.r0(String)` metoduna aktarılıyor.
- Alternatif `appsn` verisi varsa `n0(String)` metoduna gönderiliyor.

**2. XMEye paylaşım QR'si (`r0(String)`)**

- `FunSDK.DecGeneralDevInfo(String)` çağrısı yapılıyor.
- Dönen JSON içinde şu alanlar okunuyor: `userId`, `devId`, `pwd`, `loginName`, `shareTimes`, `devType`.
- Metot paylaşım süresi/geçerliliğiyle ilgili kontrol yapıyor ve süresi geçmiş durumda `TR_QRCode_Is_Expired` uyarısını gösteriyor.
- Geçerli sonuçta alanlar mevcut cihaz ekleme formunun metin alanlarına aktarılıyor; ayrı bir kopyalama penceresi açılmıyor.

**3. Alternatif seri/UID biçimi (`n0(String)`)**

- `FunSDK.DecDevInfo(String)` çağrılıyor.
- Çıktı virgülle ayrıştırılıyor; zaman/geçerlilik kontrolü yapılıyor ve cihaz bilgileri mevcut form alanlarına yazılıyor.

**4. Kaydetme davranışı**

- Formdaki gerçek ekleme işlemi ayrı kullanıcı etkileşiminde `onClick` içinden `FunSDK.SysAddDevice(...)` çağrısıyla yapılıyor.
- Bu nedenle QR çözme ve formu doldurma, cihazı kaydetme işleminden ayrıdır. Kullanıcının istediği gibi QR okuma tek başına otomatik kayıt yapmıyor.

**Önemli düzeltme:** XMEye paylaşım bağlantısında `DecQRCodeDevInfo` çağrısının ardından tahminî bir akış kurmak doğru değil. APK'nın bu bağlantı için açıkça izlenen yolu `shareInfo` → `r0(String)` → `DecGeneralDevInfo(String)` → JSON alanlarını mevcut forma yazma şeklindedir.

### Henüz çözülmemiş teknik riskler

1. `DecGeneralDevInfo(String)` çağrısı ve JSON alan adları APK bytecode'unda doğrulandı. Ancak native kütüphanenin tüm iç ağ/server doğrulama davranışı bu statik incelemeyle bütünüyle açıklanamıyor.
2. `shareTimes` alanının zaman birimi ve geçerlilik hesabının tüm ayrıntıları henüz tam çözümlenmedi; süre hesabını tahmin ederek yeniden yazmamak gerekir.
3. Resmî SDK'daki `accpetShare`, `addDevFromShared` ve `getOtherShareDevList` işlemlerinin bu QR akışında ayrıca hangi koşulda çağrıldığı henüz kanıtlanmadı. Bu metotlar rastgele eklenmemeli.
4. Mevcut Bulut Kamera yaması XMEye sonucunu ayrı pencerede gösteriyor; APK'nın yaptığı gibi mevcut Kamera Ekle formunu doldurmuyor.
5. Kullanıcının bildirdiğine göre paylaşım QR'si yaklaşık 30 dakika sonra geçersiz oluyor; süresi dolmuş token yeniden kullanılamaz.

## Sonraki entegrasyon için güvenli sıra

1. Bulut Kamera yamasında XMEye URL'sini ayır ve yalnızca `shareInfo` değerini `DecGeneralDevInfo(String)` çözümleyicisine ver.
2. Çıktı JSON'undan `userId`, `devId`, `pwd`, `loginName`, `shareTimes`, `devType` alanlarını çıkar.
3. Bu alanları mevcut Kamera Ekle formunun uygun alanlarına aktar; kopyalama penceresi yerine formu göster.
4. QR çözme ile `SysAddDevice`/kamera kaydetme işlemini ayrı tut; son onay kullanıcıda kalsın.
5. Paylaşım süresi kontrolünün birimini/hesabını tam doğrulamadan yeniden yazma; FunSDK'nin doğruladığı hata durumlarını koru.
6. Native çözümleyici ayrı süreçte ve hata koruması altında kalsın.

## Değişiklik sınırı

Bu güncellemede yalnızca araştırma belgesi, APK bytecode'undan çıkarılan gerçek çağrı zinciriyle genişletildi. Uygulama kaynakları, QR yamaları, workflow, P2P, oynatıcı, logo ve ekran tasarımı değiştirilmedi. Derleme veya GitHub Actions çalıştırması başlatılmadı.

## Bulut Kamera mevcut ekleme ekranıyla ilgili ek kaynak incelemesi

Build #276'nın `bulut-kamera-patched-source` artifact'ındaki gerçek `MainActivity.kt` ve `QrCameraParser.kt` incelendi.

- Mevcut `showAddCameraP2pScreen` formu Dahua / Imou P2P akışına bağlıdır. Kaydetme sırasında `P2pTunnel.start` ve `DahuaChannelDiscovery.fetch` çağrılır; bu, XMEye cihazının FunSDK bağlantı akışı değildir.
- Mevcut IP ekleme ekranı IP/RTSP adresi, port ve kanal bilgileri ister. XMEye paylaşım QR'sinden çıkan `devId` bir IP adresi değildir.
- Dolayısıyla XMEye `devId` değerini Dahua P2P seri numarası alanına koymak veya bu cihazı Dahua tünelinden bağlamaya çalışmak yanlış olur.
- APK'da QR'den sonra `SysAddDevice` çağrısı XMEye'nin kendi FunSDK cihaz ekleme katmanına aittir. Bulut Kamera'da bu XMEye kayıt/oturum/oynatma katmanı henüz bulunmuyor.

**Güvenli karar:** QR çözme kısmı `DecGeneralDevInfo(String)` ve doğrulanmış JSON alanlarıyla düzeltilebilir; fakat çözülen verileri mevcut Dahua P2P ya da IP formuna bağlamak XMEye kamerasını çalıştırmaz. Gerçek ekleme için ayrı bir XMEye/FunSDK cihaz ekleme ve oturum akışı gerekir. Bu akış tamamlanmadan QR taraması cihazı kaydetmemeli veya yanlış bağlantı başlatmamalıdır.

Bu ek incelemede uygulama kaynakları değiştirilmedi ve derleme başlatılmadı.
