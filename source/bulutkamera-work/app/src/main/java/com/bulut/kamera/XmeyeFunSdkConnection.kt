package com.bulut.kamera

import android.content.Context
import android.graphics.Color
import android.os.Message
import android.util.Log
import com.video.opengl.GLSurfaceView20
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.TextView
import com.basic.G
import com.lib.EFUN_ATTR
import com.lib.EUIMSG
import com.lib.FunSDK
import com.lib.IFunSDKResult
import com.lib.MsgContent
import com.lib.sdk.struct.SInitParam
import java.io.File

class XmeyeFunSdkConnection(
    context: Context,
    private val deviceId: String,
    private val username: String,
    private val password: String,
    private val channelIndex: Int,
    private val onStatus: (String) -> Unit,
    private val onReady: () -> Unit,
    private val useSubStream: Boolean = false,
    private val reconnectEnabled: Boolean = true
) : FrameLayout(context), IFunSDKResult {

    private val appContext = context.applicationContext
    private var requestSeq = (System.nanoTime().toInt() and 0x7fffffff).coerceAtLeast(1)
    private var stateSeq = (requestSeq xor 0x13579BDF).coerceAtLeast(1)
    private var userHandle = -1
    private var playerHandle = 0
    private var loginRequested = false
    private var loginComplete = false
    private var startPlayCallbackReceived = false
    private var stopped = false
    private var retryCount = 0
    private var attempt = 0
    private var retryPending = false
    private lateinit var videoSurface: GLSurfaceView20
    // bulut:video-begin (video yuzeyi; tema kapisi disi)
    private val background = TextView(context).apply {
        text = "XMEye FunSDK hazırlanıyor…"
        setTextColor(Color.WHITE)
        textSize = 13f
        gravity = android.view.Gravity.CENTER
        setBackgroundColor(Color.BLACK)
    }

    init {
        setBackgroundColor(Color.BLACK)
        addView(background, LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
    }
    // bulut:video-end

    fun start() {
        if (loginRequested || stopped) return
        loginRequested = true
        retryPending = false
        val currentAttempt = ++attempt
        requestSeq = (System.nanoTime().toInt() and 0x7fffffff).coerceAtLeast(1)
        stateSeq = (requestSeq xor 0x13579BDF).coerceAtLeast(1)
        postDelayed({ if (!stopped && attempt == currentAttempt && !loginComplete) retry("Cihaz girişi zaman aşımı") }, 20_000L)
        Log.i("XmeyeFunSDK", "DIAG_V298 start channel=$channelIndex")
        onStatus("XMEye tanılama v298: FunSDK oturumu başlatılıyor…")
        try {
            ensureLocalSdk()
            if (::videoSurface.isInitialized) removeView(videoSurface)
            videoSurface = GLSurfaceView20(context)
            // bulut:video-begin
            videoSurface.setBackgroundColor(Color.BLACK)
            // bulut:video-end
            removeView(background)
            addView(videoSurface, LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))

            userHandle = FunSDK.RegUser(this)
            if (userHandle < 0) throw IllegalStateException("FunSDK kullanıcı oturumu açılamadı: $userHandle")
            FunSDK.SetFunIntAttr(EFUN_ATTR.FUN_MSG_HANDLE, userHandle)

            // Vendor API: device state can be queried by UID without DevLogin.
            val stateRequest = FunSDK.SysGetDevState(userHandle, deviceId, stateSeq)
            Log.i("XmeyeFunSDK", "DIAG_DEVICE_STATE request=$stateRequest seq=$stateSeq")
            onStatus("XMEye cihaz durumu sorgulanıyor; durum isteği=$stateRequest. Ardından cihaz girişi başlatılıyor…")

            onStatus("XMEye cihazına giriş yapılıyor…")
            val result = FunSDK.DevLogin(userHandle, deviceId, username, password, requestSeq)
            if (result != 0) throw IllegalStateException("DevLogin isteği reddedildi: $result")
        } catch (error: Throwable) {
            onStatus("XMEye başlatılamadı: ${error.cause?.message ?: error.message ?: error.javaClass.simpleName}")
            retry("SDK başlatma hatası")
        }
    }

    override fun OnFunSDKResult(msg: Message, msgContent: MsgContent?): Int {
        if (stopped) return 0
        val diagnostic = "what=${msg.what}, arg1=${msg.arg1}, arg2=${msg.arg2}, seq=${msgContent?.seq}, arg3=${msgContent?.arg3}, playerHandle=${playerHandle}, requestSeq=${requestSeq}"
        Log.i("XmeyeFunSDK", "DIAG_CALLBACK $diagnostic")
        if (msg.what != EUIMSG.DEV_LOGIN && msg.what != EUIMSG.START_PLAY &&
            (msg.arg1 < 0 || (msgContent?.arg3 ?: 0) < 0)) {
            post {
                if (!stopped) onStatus("XMEye FunSDK hata/yanıtı: $diagnostic")
            }
        }
        if (msgContent?.seq == stateSeq) {
            val stateInfo = "cihaz durumu yanıtı alındı: what=${msg.what}, arg1=${msg.arg1}, arg2=${msg.arg2}, sonuç=${msgContent.arg3}, veriBayt=${msgContent.pData?.size}, seq=${msgContent.seq}"
            Log.i("XmeyeFunSDK", "DIAG_DEVICE_STATE $stateInfo")
            post { if (!stopped) onStatus("XMEye $stateInfo") }
        }
        when (msg.what) {
            EUIMSG.DEV_LOGIN -> {
                if (msgContent?.seq != requestSeq) return 0
                // FunSDK MsgContent.arg3 is the documented operation result; Message.arg1 is not the login result.
                val loginResult = msgContent.arg3
                if (loginResult >= 0) {
                    loginComplete = true
                    post {
                        if (stopped) return@post
                        onStatus("XMEye girişi başarılı; canlı yayın açılıyor…")
                        try {
                            // Official FunSDK API: MediaRealPlay(hUser, devId, channel, stream, hWnd, seq).
                            playerHandle = FunSDK.MediaRealPlay(
                                userHandle,
                                deviceId,
                                channelIndex.coerceAtLeast(0),
                                if (useSubStream) 1 else 0,
                                videoSurface,
                                requestSeq
                            )
                            Log.i("XmeyeFunSDK", "DIAG_V298 MediaRealPlay returned playerHandle=$playerHandle userHandle=$userHandle channel=$channelIndex seq=$requestSeq")
                            onStatus("XMEye tanılama v298: MediaRealPlay dönüşü=$playerHandle; START_PLAY bekleniyor…")
                            val playAttempt = attempt
                            postDelayed({
                                if (!stopped && attempt == playAttempt && !startPlayCallbackReceived) {
                                    onStatus("XMEye tanılama: MediaRealPlay çağrısından 15 saniye geçti ancak START_PLAY cevabı gelmedi. playerHandle=$playerHandle, userHandle=$userHandle, kanal=$channelIndex, stream=${if (useSubStream) 1 else 0}, seq=$requestSeq. FunSDK callback akışında yayın yanıtı yok.")
                                    retry("Yayın zaman aşımı")
                                }
                            }, 15_000L)
                            if (playerHandle < 0) {
                                retry("MediaRealPlay isteği reddedildi: $playerHandle")
                            }
                        } catch (error: Throwable) {
                            retry("Yayın başlatılamadı: ${error.javaClass.simpleName}")
                        }
                    }
                } else {
                    post {
                        if (!stopped) onStatus("XMEye cihaz girişi başarısız (sonuç $loginResult, mesaj arg1=${msg.arg1}, arg2=${msg.arg2}, seq=${msgContent?.seq}). UID/kullanıcı/şifre ve P2P erişimini kontrol edin.")
                    }
                }
            }
            EUIMSG.START_PLAY -> {
                if (msgContent?.seq != null && msgContent.seq != requestSeq) return 0
                startPlayCallbackReceived = true
                val callbackInfo = "what=${msg.what}, arg1=${msg.arg1}, arg2=${msg.arg2}, seq=${msgContent?.seq}, playerHandle=$playerHandle, requestSeq=$requestSeq"
                Log.i("XmeyeFunSDK", "DIAG_V298 START_PLAY $callbackInfo")
                if (msg.arg1 == 0) {
                    post {
                        if (!stopped) {
                            onStatus("XMEye START_PLAY başarılı (0). $callbackInfo")
                            retryCount = 0
                            onReady()
                        }
                    }
                } else if (msg.arg1 < 0) {
                    post {
                        if (!stopped) retry("START_PLAY başarısız: ${msg.arg1}")
                    }
                } else {
                    post {
                        if (!stopped) onStatus("XMEye START_PLAY beklenmeyen pozitif sonuç. $callbackInfo")
                    }
                }
            }
        }
        return 0
    }

    private fun retry(reason: String) {
        if (stopped || retryPending) return
        attempt++
        if (playerHandle > 0) runCatching { FunSDK.MediaStop(playerHandle) }
        playerHandle = 0
        if (loginComplete && userHandle >= 0) runCatching { FunSDK.DevLogout(userHandle, deviceId, requestSeq) }
        releaseSdkUser()
        loginRequested = false
        loginComplete = false
        startPlayCallbackReceived = false
        if (!reconnectEnabled || retryCount >= 3) {
            onStatus("XMEye: $reason")
            return
        }
        retryPending = true
        val delay = (++retryCount * 2000L)
        onStatus("XMEye: $reason. Yeniden bağlanılıyor ($retryCount/3)…")
        postDelayed({ if (!stopped && retryPending) start() }, delay)
    }

    fun stop() {
        if (stopped) return
        stopped = true
        if (playerHandle > 0) {
            runCatching { FunSDK.MediaStop(playerHandle) }
            playerHandle = 0
        }
        if (loginComplete && userHandle >= 0) {
            runCatching { FunSDK.DevLogout(userHandle, deviceId, requestSeq) }
        }
        releaseSdkUser()
        if (::videoSurface.isInitialized) runCatching { removeView(videoSurface) }
    }

    private fun releaseSdkUser() {
        if (userHandle >= 0) {
            runCatching { FunSDK.UnRegUser(userHandle) }
            userHandle = -1
        }
    }

    private fun ensureLocalSdk() {
        synchronized(SDK_LOCK) {
            if (sdkInitialized) return
            val initParam = SInitParam().apply {
                st_0_nAppType = SInitParam.LOGIN_TYPE_MOBILE
            }
            val initResult = FunSDK.Init(0, G.ObjToBytes(initParam))
            if (initResult != 0) throw IllegalStateException("FunSDK.Init başarısız: $initResult")
            FunSDK.MyInitNetSDK()

            // Match the XMEye app's own P2P/RPS encryption setup before local device sessions.
            // Reflection keeps this compatible with FunSDK 2.1 builds that may omit the optional wrapper.
            val p2pEncryptMethod = FunSDK::class.java.methods.firstOrNull { method ->
                method.name == "SetP2PDataEncryptEnable" && method.parameterTypes.size == 1 &&
                    (method.parameterTypes[0] == Int::class.javaPrimitiveType || method.parameterTypes[0] == Int::class.java)
            }
            if (p2pEncryptMethod != null) {
                runCatching { p2pEncryptMethod.invoke(null, 1) }
                    .onFailure { Log.w("XmeyeFunSDK", "SetP2PDataEncryptEnable failed", it) }
            } else {
                Log.w("XmeyeFunSDK", "SetP2PDataEncryptEnable is not exposed by this FunSDK build")
            }
            runCatching { FunSDK.SetFunIntAttr(26, 1) }
                .onFailure { Log.w("XmeyeFunSDK", "SET_RPS_DATA_ENCRYPT_ENABLE failed", it) }

            val appPath = File(appContext.filesDir, "funsdk").apply { mkdirs() }
            val configPath = File(appPath, "local").apply { mkdirs() }
            FunSDK.SetFunStrAttr(EFUN_ATTR.APP_PATH, appPath.absolutePath)
            FunSDK.SetFunStrAttr(EFUN_ATTR.CONFIG_PATH, configPath.absolutePath)
            val localResult = FunSDK.SysInitLocal(configPath.absolutePath)
            if (localResult != 0) throw IllegalStateException("SysInitLocal başarısız: $localResult")
            sdkInitialized = true
        }
    }

    companion object {
        private val SDK_LOCK = Any()
        @Volatile private var sdkInitialized = false
    }
}
