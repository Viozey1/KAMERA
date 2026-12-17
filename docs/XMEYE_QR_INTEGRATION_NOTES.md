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

Bu izler QR çözme, doğrulama ve paylaşım işlemlerinin APK'da bulunduğunu gösterir. **İşlemlerin sırası ve birbirlerine aktardıkları gerçek nesneler/değerler henüz çıkarılmadı.**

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

### Henüz çözülmemiş teknik riskler

1. Yama, Java tarafında statik, tek String parametreli ve String döndüren metot imzasını varsayıyor. APK'nın gerçek Java imzası/call-site akışı henüz doğrulanmadı.
2. `shareInfo` değerini doğrudan native QR çözümleyiciye vermek, paylaşım sunucusu doğrulamasının tamamlandığını göstermez.
3. Mevcut sonuç penceresi, istenen mevcut **Kamera Ekle** formunu doldurma davranışı değildir.
4. Paylaşım kabulü, paylaşılan cihaz listesini alma ve görüntü erişimi birbirinden ayrı işlemler olabilir; gerçek çağrı zinciri görülmeden bunları rastgele sırayla çağırmak doğru değildir.
5. Kullanıcının bildirdiğine göre paylaşım QR'si yaklaşık 30 dakika sonra geçersiz oluyor; süre dolmuş token yeniden kullanılamaz.

## Sonraki entegrasyon için güvenli sıra

1. `ScanQRCodeActivity` içindeki gerçek çağrıyı ve çağrı parametrelerini çıkar.
2. QR metninin `DecQRCodeDevInfo` / `DecDevInfo` üzerinden nasıl çözüldüğünü, ardından doğrulama ve paylaşım metotlarına hangi nesne/değerlerin aktarıldığını takip et.
3. XMEye'nin cihazı ekleme formunu hangi alanlarla doldurduğunu belirle.
4. Bulut Kamera'da yalnızca XMEye QR sonucunu mevcut kamera ekleme formuna bağla.
5. Otomatik kayıt/otomatik bağlanma tetikleme; son onayı kullanıcıya bırak.
6. Native çözümleyici ayrı süreçte ve hata koruması altında kalsın.

## Değişiklik sınırı

Bu aşamada yalnızca bu araştırma belgesi eklendi. Uygulama kaynakları, QR yamaları, workflow, P2P, oynatıcı, logo ve ekran tasarımı değiştirilmedi. Derleme veya GitHub Actions çalıştırması başlatılmadı.
