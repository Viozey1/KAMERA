package com.bulut.kamera

import android.content.Context
import android.graphics.Color
import android.graphics.Bitmap
import android.view.PixelCopy
import android.view.SurfaceView
import android.view.View
import android.os.Build
import android.os.Message
import android.os.Handler
import android.os.Looper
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
    private val onDisconnected: () -> Unit,
    private val onChannelCount: (Int) -> Unit,
    private val useSubStream: Boolean = false,
    private val reconnectEnabled: Boolean = true,
    initiallyMuted: Boolean = true
) : FrameLayout(context) {

    private val appContext = context.applicationContext
    private val callbackHandler = Handler(Looper.getMainLooper())
    private var requestSeq = 0
    private var stateSeq = 0
    private var channelSeq = 0
    private var channelMessage: Int? = null
    private var userHandle = -1
    private var playerHandle = -1
    private var loginRequested = false
    private var loginComplete = false
    private var stopped = false
    private var playAccepted = false
    private var muted = initiallyMuted
    val isConnecting: Boolean get() = !stopped && (loginRequested || retryPending) && !isStreamStarted
    private var retryCount = 0
    private var attempt = 0
    private var retryPending = false
    private var sdkCallback: IFunSDKResult? = null
    var isStreamStarted = false
        private set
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
        channelSeq = (requestSeq xor 0x365A5A5A).coerceAtLeast(1)
        callbackHandler.postDelayed({
            if (isCurrent(currentAttempt) && !loginComplete) retry("Cihaz girişi zaman aşımı")
        }, 20_000L)
        onStatus("XMEye oturumu başlatılıyor…")
        try {
            ensureLocalSdk()
            if (!::videoSurface.isInitialized) {
                videoSurface = GLSurfaceView20(context)
                // bulut:video-begin
                videoSurface.setBackgroundColor(Color.BLACK)
                // bulut:video-end
                removeView(background)
                addView(videoSurface, LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
            }

            // Each registration owns its generation, including callbacks with no sequence.
            val receiver = object : IFunSDKResult {
                override fun OnFunSDKResult(msg: Message, msgContent: MsgContent?): Int {
                    val what = msg.what
                    val code = msg.arg1
                    val seq = msgContent?.seq
                    val result = msgContent?.arg3
                    callbackHandler.post { handleResult(currentAttempt, what, code, seq, result) }
                    return 0
                }
            }
            sdkCallback = receiver
            userHandle = FunSDK.RegUser(receiver)
            if (userHandle < 0) throw IllegalStateException("SDK registration: $userHandle")
            FunSDK.SetFunIntAttr(EFUN_ATTR.FUN_MSG_HANDLE, userHandle)
            // State lookup is informational; failure must not block an actual login.
            runCatching { FunSDK.SysGetDevState(userHandle, deviceId, stateSeq) }
            onStatus("XMEye cihazına giriş yapılıyor…")
            val result = FunSDK.DevLogin(userHandle, deviceId, username, password, requestSeq)
            if (result != 0) fail("Cihaz giriş isteği reddedildi: $result")
        } catch (error: Throwable) {
            retry("SDK başlatma hatası: ${error.javaClass.simpleName}")
        }
    }

    private fun isCurrent(generation: Int) =
        !stopped && loginRequested && generation == attempt

    private fun handleResult(generation: Int, what: Int, code: Int, seq: Int?, result: Int?) {
        if (!isCurrent(generation)) return
        if (seq == stateSeq) return
        if (seq == channelSeq && what == channelMessage) {
            if (code in 1..64) onChannelCount(code)
            return
        }
        if (seq != null && seq != 0 && seq != requestSeq) return
        when (what) {
            EUIMSG.DEV_LOGIN -> {
                if (loginComplete || seq != requestSeq || result == null) return
                if (result < 0) {
                    // Do not repeatedly send rejected credentials; the error-code mapping is SDK-specific.
                    val message = XmeyeSessionPolicy.loginError(result)
                    if (XmeyeSessionPolicy.isTransientLoginFailure(result)) retry(message) else fail(message)
                    return
                }
                loginComplete = true
                queryChannelCount()
                onStatus("XMEye girişi başarılı; canlı yayın açılıyor…")
                try {
                    playerHandle = FunSDK.MediaRealPlay(
                        userHandle, deviceId, channelIndex.coerceAtLeast(0),
                        if (useSubStream) 1 else 0, videoSurface, requestSeq
                    )
                    if (playerHandle < 0) {
                        retry("Yayın isteği reddedildi: $playerHandle")
                        return
                    }
                    callbackHandler.postDelayed({
                        if (isCurrent(generation) && !isStreamStarted) retry("Yayın zaman aşımı")
                    }, 15_000L)
                } catch (error: Throwable) {
                    retry("Yayın başlatılamadı: ${error.javaClass.simpleName}")
                }
            }
            EUIMSG.START_PLAY -> {
                if (!loginComplete || playAccepted || isStreamStarted) return
                if (code == 0) {
                    playAccepted = true
                    onStatus("XMEye yayın isteği kabul edildi; görüntü bekleniyor…")
                    setMuted(muted)
                } else if (code < 0) {
                    retry("Yayın başlatılamadı ($code)")
                }
                // An unexpected positive code does not disable the timeout.
            }
            XmeyeSessionPolicy.BUFFER_END -> {
                if (!loginComplete || playerHandle < 0 || isStreamStarted) return
                playAccepted = true
                isStreamStarted = true
                retryCount = 0
                setMuted(muted)
                onStatus("XMEye yayın verisi hazır.")
                onReady()
            }
            XmeyeSessionPolicy.NET_DISCONNECT, XmeyeSessionPolicy.PLAY_ERROR -> {
                if (loginComplete && playerHandle >= 0) retry("Yayın bağlantısı kesildi ($code)")
            }
        }
    }

    private fun releaseAttempt() {
        ++attempt
        callbackHandler.removeCallbacksAndMessages(null)
        val wasStarted = isStreamStarted
        isStreamStarted = false
        if (playerHandle >= 0) runCatching { FunSDK.MediaStop(playerHandle) }
        playerHandle = -1
        if (loginComplete && userHandle >= 0) runCatching { FunSDK.DevLogout(userHandle, deviceId, requestSeq) }
        if (userHandle >= 0) runCatching { FunSDK.UnRegUser(userHandle) }
        userHandle = -1
        sdkCallback = null
        loginRequested = false
        loginComplete = false
        playAccepted = false
        retryPending = false
        if (wasStarted) onDisconnected()
    }

    private fun fail(reason: String) {
        releaseAttempt()
        onStatus("XMEye: $reason")
    }

    private fun retry(reason: String) {
        if (stopped || retryPending) return
        releaseAttempt()
        if (!reconnectEnabled || retryCount >= 3) {
            onStatus("XMEye: $reason")
            return
        }
        retryPending = true
        val delay = (++retryCount * 2000L)
        onStatus("XMEye: $reason. Yeniden bağlanılıyor ($retryCount/3)…")
        callbackHandler.postDelayed({ if (!stopped && retryPending) start() }, delay)
    }

    fun stop() {
        if (stopped) return
        stopped = true
        releaseAttempt()
        if (::videoSurface.isInitialized) runCatching { removeView(videoSurface) }
    }

    // DEV_GET_CHN_NAME returns the channel count in Message.arg1, not the channel name length.
    // Resolve the installed wrapper constant and method; absence leaves the count unknown.
    private fun queryChannelCount() {
        runCatching {
            channelMessage = EUIMSG::class.java.getField("DEV_GET_CHN_NAME").getInt(null)
            val intType = Int::class.javaPrimitiveType!!
            val method = FunSDK::class.java.getMethod("DevGetChnName", intType, String::class.java,
                String::class.java, String::class.java, intType)
            method.invoke(null, userHandle, deviceId, username, password, channelSeq)
        }
    }

    // The documented Android API takes a playback handle, sound value and sequence.
    // Resolve at runtime because the actual bundled 2.1 wrapper may omit this method.
    fun setMuted(value: Boolean): Boolean {
        if (playerHandle < 0 || !playAccepted) return false
        return runCatching {
            val intType = Int::class.javaPrimitiveType!!
            val method = FunSDK::class.java.getMethod("MediaSetSound", intType, intType, intType)
            val result = method.invoke(null, playerHandle, if (value) 0 else 1, requestSeq)
            if (result is Number && result.toInt() < 0) return false
            muted = value
            true
        }.getOrDefault(false)
    }

    // Copy the video surface itself, excluding all UI overlays.
    fun captureFrame(maxWidth: Int, callback: (Bitmap?) -> Unit) {
        if (Build.VERSION.SDK_INT < 24 || !isStreamStarted || !::videoSurface.isInitialized) {
            callback(null)
            return
        }
        val view: View = videoSurface
        val surface = view as? SurfaceView
        if (surface == null || !surface.holder.surface.isValid || surface.width <= 0 || surface.height <= 0) {
            callback(null)
            return
        }
        val generation = attempt
        val width = surface.width.coerceAtMost(maxWidth.coerceAtLeast(1))
        val height = (surface.height.toLong() * width / surface.width).toInt().coerceIn(1, 2160)
        val bitmap = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
        try {
            PixelCopy.request(surface, bitmap, { result ->
                if (result == PixelCopy.SUCCESS && isCurrent(generation) && isStreamStarted) callback(bitmap)
                else {
                    bitmap.recycle()
                    callback(null)
                }
            }, Handler(Looper.getMainLooper()))
        } catch (_: Exception) {
            bitmap.recycle()
            callback(null)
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
