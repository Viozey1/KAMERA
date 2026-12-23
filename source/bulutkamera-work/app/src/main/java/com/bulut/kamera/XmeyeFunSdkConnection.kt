package com.bulut.kamera

import android.content.Context
import android.content.pm.PackageManager
import android.net.ConnectivityManager
import android.net.Network
import android.graphics.Color
import android.graphics.Bitmap
import android.view.PixelCopy
import android.view.SurfaceView
import android.view.View
import android.os.Build
import android.os.Message
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.util.Log
import com.video.opengl.GLSurfaceView20
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.GridLayout
import java.util.concurrent.atomic.AtomicInteger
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
    private val onDeviceReachability: (Boolean?) -> Unit,
    private val useSubStream: Boolean = false,
    private val reconnectEnabled: Boolean = true,
    initiallyMuted: Boolean = true,
    private val cachedChannelCount: Int? = null,
    private val onPtzCapability: (XmeyeDeviceCapabilities.Ptz) -> Unit = {},
    private val onNetworkRoute: (XmeyeDeviceCapabilities.Route) -> Unit = {},
    private val multiPreviewOnly: Boolean = false
) : FrameLayout(context) {

    private val appContext = context.applicationContext
    private val diagnostics = XmeyeSessionDiagnostics(appContext)
    private val callbackHandler = Handler(Looper.getMainLooper())
    private val nativeRecording = XmeyeNativeRecording(appContext) { nextSequence() }
    private val nativeSnapshot = XmeyeNativeSnapshot(appContext) { nextSequence() }
    private var requestSeq = 0
    private var stateSeq = 0
    private var channelSeq = 0
    private var capabilitySeq: Int? = null
    private var routeSeq: Int? = null
    private var ptzDirections = XmeyeDeviceCapabilities.Directions()
    private var channelMessage: Int? = null
    private var stateMessage: Int? = null
    private var userHandle = -1
    private var loginRequested = false
    private var loginDispatched = false
    private var loginComplete = false
    private var stopped = false
    private var muted = initiallyMuted
    private var retryCount = 0
    private var lastFailure = "Henüz yok"
    private var lastMediaEvent = "Henüz yok"
    private var lastPlayRequest = "Henüz yok"
    private val callbackTrace = java.util.ArrayDeque<String>()
    private var lastLoginResult = "Bekleniyor"
    private var lastLoginRequest = "Henüz yok"
    private var cloudInitStatus = "Henüz başlatılmadı"
    private var discoveryStarted = false
    private var attempt = 0
    private var retryPending = false
    private val networkHandler = Handler(Looper.getMainLooper())
    private val connectivity = appContext.getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager
    private var networkCallback: ConnectivityManager.NetworkCallback? = null
    private var currentNetwork: Network? = null
    private var waitingForNetwork = false
    private var networkRecoveryAllowed = true
    private val observeNetwork = Runnable { refreshNetwork() }
    private var sdkCallback: IFunSDKResult? = null
    private var knownChannelCount = cachedChannelCount?.takeIf { it in 1..64 }
    private var channelCountVerified = false
    private var selectedChannel = channelIndex.coerceAtLeast(0)
    private var gridEpoch = 0
    private var gridRebuilt = false
    private var lastStreamOpenMs = 0L
    private val gridPump = Runnable { pumpGrid() }
    private var activePlan: XmeyeGridPlan? = null
    private var archivePausedPlan: XmeyeGridPlan? = null
    private val ptzController = XmeyePtzController(
        context, deviceId, { if (loginComplete) userHandle else -1 }, { nextSequence() },
        { availablePtzTarget() }
    )
    private val remoteArchive = XmeyeRemoteArchive(
        context, deviceId, { if (loginComplete && !stopped) userHandle else -1 }, { nextSequence() },
        { pauseForArchive() }, { resumeAfterArchive() }
    )

    private enum class Phase { QUEUED, OPENING, ACCEPTED, READY, FAILED }
    private class Stream(val channel: Int, var sequence: Int, val tile: FrameLayout, val label: TextView) {
        var retries = 0
        var alternateTried = false
        var handle = -1
        var surface: GLSurfaceView20? = null
        var phase = Phase.QUEUED
        var readyAtMs = 0L
    }

    private val streams = linkedMapOf<Int, Stream>()
    var isStreamStarted = false
        private set
    val isConnecting: Boolean
        get() = !stopped && (loginRequested || retryPending || waitingForNetwork) && !isStreamStarted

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

    // Only the camera video layout is created here. The rest of the UI remains in BulutUi.
    private fun createGrid(plan: XmeyeGridPlan) {
        removeAllViews()
        val grid = GridLayout(context).apply {
            columnCount = plan.columns
            rowCount = plan.rows
            setBackgroundColor(Color.BLACK)
        }
        for (index in 0 until plan.capacity) {
            val channel = plan.channels.getOrNull(index)
            val tile = FrameLayout(context).apply { setBackgroundColor(Color.BLACK) }
            val params = GridLayout.LayoutParams(
                GridLayout.spec(index / plan.columns, 1f), GridLayout.spec(index % plan.columns, 1f)
            ).apply {
                width = 0
                height = 0
                setMargins(1, 1, 1, 1)
            }
            if (channel != null) {
                val label = TextView(context).apply {
                    text = "Kanal ${channel + 1} • Bekleniyor"
                    setTextColor(Color.WHITE)
                    textSize = if (plan.capacity >= 16) 9f else 11f
                    setBackgroundColor(0x88000000.toInt())
                    gravity = android.view.Gravity.CENTER
                    maxLines = 2
                }
                tile.addView(label, LayoutParams(-1, -2, android.view.Gravity.CENTER))
                val stream = Stream(channel, nextSequence(), tile, label)
                streams[stream.sequence] = stream
                tile.setOnClickListener {
                    selectChannel(stream.channel)
                    if (stream.phase == Phase.FAILED && loginComplete) reopenStream(stream, manual = true)
                }
            }
            grid.addView(tile, params)
        }
        addView(grid, LayoutParams(-1, -1))
    }

    private fun attachSurface(stream: Stream): GLSurfaceView20 {
        val surface = GLSurfaceView20(context)
        surface.setBackgroundColor(Color.BLACK)
        stream.tile.addView(surface, 0, LayoutParams(-1, -1))
        surface.setOnClickListener { selectChannel(stream.channel) }
        stream.surface = surface
        return surface
    }
    // bulut:video-end

    private fun startNetworkMonitor() {
        if (!reconnectEnabled || networkCallback != null || Build.VERSION.SDK_INT < 24) return
        val manager = connectivity ?: return
        val observer = object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: Network) = scheduleNetworkCheck()
            override fun onLost(network: Network) = scheduleNetworkCheck()
        }
        try {
            currentNetwork = manager.activeNetwork
            manager.registerDefaultNetworkCallback(observer)
            networkCallback = observer
            // Close the race between reading the initial network and registering the observer.
            scheduleNetworkCheck()
        } catch (_: Exception) {
            // Permission/service failures must not prevent ordinary SDK retries.
            networkCallback = null
        }
    }

    private fun scheduleNetworkCheck() {
        networkHandler.removeCallbacks(observeNetwork)
        networkHandler.postDelayed(observeNetwork, 1_000L)
    }

    private fun refreshNetwork() {
        if (stopped || networkCallback == null) return
        val next = try { connectivity?.activeNetwork } catch (_: Exception) { return }
        val action = XmeyeSessionPolicy.networkTransition(currentNetwork, next, networkRecoveryAllowed)
        currentNetwork = next
        when (action) {
            XmeyeSessionPolicy.NetworkAction.NONE -> Unit
            XmeyeSessionPolicy.NetworkAction.WAIT -> {
                releaseAttempt()
                waitingForNetwork = true
                onDeviceReachability(null)
                showStatus("XMEye: Ağ bağlantısı bekleniyor…")
            }
            XmeyeSessionPolicy.NetworkAction.RECONNECT -> {
                releaseAttempt()
                waitingForNetwork = false
                retryCount = 0
                onDeviceReachability(null)
                showStatus("XMEye: Ağ değişti, yeniden bağlanılıyor…")
                start()
            }
        }
    }

    fun start() {
        if (loginRequested || stopped || !networkRecoveryAllowed) return
        startNetworkMonitor()
        if (networkCallback != null && currentNetwork == null) {
            waitingForNetwork = true
            retryPending = false
            showStatus("XMEye: Ağ bağlantısı bekleniyor…")
            return
        }
        waitingForNetwork = false
        loginRequested = true
        retryPending = false
        val currentAttempt = ++attempt
        requestSeq = nextSequence()
        stateSeq = nextSequence()
        channelSeq = nextSequence()
        onStatus("XMEye oturumu başlatılıyor…")
        try {
            diagnostics.beginAttempt()
            ensureLocalSdk()
            val receiver = object : IFunSDKResult {
                override fun OnFunSDKResult(msg: Message, msgContent: MsgContent?): Int {
                    val what = msg.what
                    val code = msg.arg1
                    val detail = msg.arg2
                    val seq = msgContent?.seq
                    val result = msgContent?.arg3
                    val sender = msgContent?.sender
                    val path = msgContent?.str
                    val limit = when (what) {
                        5101 -> XmeyeArchiveCodec.MAX_PAYLOAD
                        XmeyeDeviceCapabilities.GET_CONFIG_JSON -> XmeyeDeviceCapabilities.MAX_PAYLOAD
                        else -> 0
                    }
                    val data = if (limit > 0 && msgContent != null) runCatching {
                        (msgContent.javaClass.getField("pData").get(msgContent) as? ByteArray)
                            ?.takeIf { it.size <= limit }?.copyOf()
                    }.getOrNull() else null
                    callbackHandler.post { handleResult(currentAttempt, what, code, detail, seq, result, sender, path, data) }
                    return 0
                }
            }
            sdkCallback = receiver
            userHandle = FunSDK.RegUser(receiver)
            if (userHandle < 0) throw IllegalStateException("SDK registration: $userHandle")
            // Multi-device mode uses explicit registration handles only; never reassign the global callback.
            if (!multiPreviewOnly) FunSDK.SetFunIntAttr(EFUN_ATTR.FUN_MSG_HANDLE, userHandle)
            stateMessage = runCatching { EUIMSG::class.java.getField("SYS_GET_DEV_STATE").getInt(null) }.getOrNull()
            // FunSDK's documented flow queries the device state before device login.
            // The query is asynchronous; do not race it with DevLogin. Older devices
            // that omit the callback still get one bounded login attempt.
            onStatus("XMEye cihaz durumu sorgulanıyor…")
            val stateRequest = runCatching { FunSDK.SysGetDevState(userHandle, deviceId, stateSeq) }.getOrNull()
            if (stateMessage == null || stateRequest == null || stateRequest < 0) {
                submitLogin(currentAttempt)
            } else {
                callbackHandler.postDelayed({ submitLogin(currentAttempt) }, 5_000L)
            }
        } catch (error: Throwable) {
            if (error is CloudSetupException) {
                cloudInitStatus = error.message ?: "XMEye bulut başlatma hatası"
                fail(cloudInitStatus)
            } else if (XmeyeSessionPolicy.isSdkLinkageFailure(error)) {
                fail("FunSDK kitaplığı bu Android/işlemci ile uyumlu değil veya eksik.")
            } else retry("SDK başlatma hatası: ${error.javaClass.simpleName}")
        }
    }

    private fun submitLogin(generation: Int) {
        if (!isCurrent(generation) || loginDispatched) return
        loginDispatched = true
        onStatus("XMEye cihazına giriş yapılıyor…")
        callbackHandler.postDelayed({
            if (isCurrent(generation) && !loginComplete) retry("Cihaz girişi zaman aşımı")
        }, 20_000L)
        try {
            val result = FunSDK.DevLogin(userHandle, deviceId, username, password, requestSeq)
            lastLoginRequest = "DevLogin dönüşü: $result"
            if (result != 0) {
                lastLoginResult = "DevLogin isteği başarısız: $result"
                val message = XmeyeSessionPolicy.loginError(result)
                if (XmeyeSessionPolicy.isTransientLoginFailure(result)) retry(message) else fail(message)
            }
        } catch (error: Throwable) {
            if (XmeyeSessionPolicy.isSdkLinkageFailure(error)) {
                fail("FunSDK kitaplığı bu Android/işlemci ile uyumlu değil veya eksik.")
            } else retry("SDK giriş hatası: ${error.javaClass.simpleName}")
        }
    }

    private fun isCurrent(generation: Int) =
        !stopped && loginRequested && generation == attempt

    private fun handleResult(generation: Int, what: Int, code: Int, detail: Int, seq: Int?, result: Int?, sender: Int?, path: String?, data: ByteArray?) {
        if (!isCurrent(generation)) return
        if (callbackTrace.size >= 24) callbackTrace.removeFirst()
        callbackTrace.addLast("what=$what arg1=$code arg2=$detail arg3=$result seq=$seq sender=$sender")
        if (ptzController.onEvent(what, code, seq)) return
        if (what == XmeyeDeviceCapabilities.GET_CONFIG_JSON) {
            if (seq != null && seq == capabilitySeq) {
                capabilitySeq = null
                val valid = code == 0 && path == XmeyeDeviceCapabilities.SYSTEM_FUNCTION
                ptzDirections = if (valid) XmeyeDeviceCapabilities.directions(data) else XmeyeDeviceCapabilities.Directions()
                onPtzCapability(if (valid) XmeyeDeviceCapabilities.ptz(data) else XmeyeDeviceCapabilities.Ptz.UNKNOWN)
            } else if (seq != null && seq == routeSeq) {
                routeSeq = null
                onNetworkRoute(if (code == 0 && path == XmeyeDeviceCapabilities.SYSTEM_INFO)
                    XmeyeDeviceCapabilities.route(detail) else XmeyeDeviceCapabilities.Route.UNKNOWN)
            }
            return
        }
        if (remoteArchive.onEvent(what, code, seq, sender, data)) return
        if (nativeRecording.onSdkEvent(what, code, seq, path) || nativeSnapshot.onSdkEvent(what, code, seq, path)) return
        if (seq == stateSeq) {
            // Vendor documents only positive arg1 as online; zero/negative is not proof of offline.
            if (what == stateMessage) {
                onDeviceReachability(if (XmeyeSessionPolicy.isDeviceOnline(code)) true else null)
                submitLogin(generation)
            }
            return
        }
        if (what == channelMessage && seq == channelSeq) {
            if (code in 1..64 && loginComplete) {
                knownChannelCount = code
                channelCountVerified = true
                onChannelCount(code)
                val discovered = planForDevice(code)
                val current = activePlan
                if (archivePausedPlan != null) {
                    archivePausedPlan = discovered
                    return
                }
                if (current == null || (current != discovered && discovered.channels.size > 1)) {
                    if (current != null) gridRebuilt = true
                    beginGrid(discovered)
                }
            }
            return
        }
        if (what == EUIMSG.DEV_LOGIN) {
            if (!loginDispatched || loginComplete || seq != requestSeq) return
            // DEV_LOGIN param1 is the device-login result (Message.arg1 on Android).
            // arg3 is not the result; an arg1 of -11307 with arg3=0 is still a failure.
            lastLoginResult = "DEV_LOGIN sonucu: $code (arg3=$result)"
            if (!XmeyeSessionPolicy.isLoginAccepted(code)) {
                val message = XmeyeSessionPolicy.loginError(code)
                if (XmeyeSessionPolicy.isTransientLoginFailure(code)) retry(message) else fail(message)
                return
            }
            loginComplete = true
            onStatus("XMEye girişi başarılı; canlı yayın açılıyor…")
            beginGrid(XmeyeGridPlan.previewChannel(knownChannelCount, channelIndex))
            return
        }

        if (!loginComplete || what !in setOf(EUIMSG.START_PLAY, XmeyeSessionPolicy.BUFFER_END,
                XmeyeSessionPolicy.NET_DISCONNECT, XmeyeSessionPolicy.PLAY_ERROR)) return
        lastMediaEvent = "Mesaj=$what, kod=$code, sıra=$seq, gönderici=$sender"
        val candidates = streams.values.filter { it.phase != Phase.QUEUED && it.phase != Phase.FAILED }
        val target = XmeyeMediaRoute.resolve(
            candidates.map { XmeyeMediaRoute.Target(it.sequence, it.handle) },
            seq, if (sender == userHandle || sender == 0) null else sender,
            allowSingleFallback = !multiPreviewOnly && activePlan?.channels?.size == 1 && !gridRebuilt
        ) ?: return
        val stream = streams[target.sequence] ?: return
        when (what) {
            EUIMSG.START_PLAY -> when {
                code == 0 && stream.phase == Phase.OPENING -> {
                    stream.phase = Phase.ACCEPTED
                    stream.label.text = "Kanal ${stream.channel + 1} • Görüntü bekleniyor"
                    applySound(stream)
                }
                code < 0 && stream.phase != Phase.READY -> failStream(stream, "Yayın reddedildi ($code)")
                else -> Unit
            }
            XmeyeSessionPolicy.BUFFER_END -> {
                if (stream.phase == Phase.OPENING || stream.phase == Phase.ACCEPTED) {
                    stream.phase = Phase.READY
                    stream.retries = 0
                    stream.label.text = "Kanal ${stream.channel + 1}"
                    stream.label.gravity = android.view.Gravity.CENTER
                    (stream.label.layoutParams as? FrameLayout.LayoutParams)?.let { lp ->
                        lp.gravity = android.view.Gravity.BOTTOM
                        stream.label.layoutParams = lp
                    }
                    applySound(stream)
                    updateGridState()
                    scheduleGridPump()
                }
            }
            XmeyeSessionPolicy.NET_DISCONNECT, XmeyeSessionPolicy.PLAY_ERROR ->
                failStream(stream, "Bağlantı kesildi ($code)")
        }
    }

    private fun planForDevice(count: Int?): XmeyeGridPlan =
        if (multiPreviewOnly) XmeyeGridPlan.previewChannel(count, channelIndex)
        else XmeyeGridPlan.forDevice(count, channelIndex)

    private fun beginGrid(plan: XmeyeGridPlan) {
        releaseStreams()
        activePlan = plan
        selectedChannel = if (selectedChannel in plan.channels) selectedChannel else plan.channels.first()
        createGrid(plan)
        lastStreamOpenMs = 0L
        scheduleGridPump()
        updateGridState()
    }

    /** Spread decoder initialization and cap concurrent handshakes without limiting live channels. */
    private fun scheduleGridPump() {
        callbackHandler.removeCallbacks(gridPump)
        if (!loginComplete || stopped || activePlan == null) return
        val opening = streams.values.count { it.phase == Phase.OPENING || it.phase == Phase.ACCEPTED }
        val next = streams.values.filter { it.phase == Phase.QUEUED }.minOfOrNull { it.readyAtMs }
        val delay = XmeyeSessionPolicy.gridOpenDelay(opening, next, lastStreamOpenMs, SystemClock.elapsedRealtime(), diagnostics.reducedLoad())
            ?: return
        callbackHandler.postDelayed(gridPump, delay)
    }

    private fun pumpGrid() {
        if (!loginComplete || stopped || activePlan == null) return
        val now = SystemClock.elapsedRealtime()
        val opening = streams.values.count { it.phase == Phase.OPENING || it.phase == Phase.ACCEPTED }
        val next = streams.values.filter { it.phase == Phase.QUEUED }.minByOrNull { it.readyAtMs } ?: return
        val delay = XmeyeSessionPolicy.gridOpenDelay(opening, next.readyAtMs, lastStreamOpenMs, now, diagnostics.reducedLoad()) ?: return
        if (delay > 0L) {
            scheduleGridPump()
            return
        }
        lastStreamOpenMs = now
        openStream(next, attempt, gridEpoch)
        scheduleGridPump()
    }

    private fun openStream(stream: Stream, generation: Int, epoch: Int) {
        stream.phase = Phase.OPENING
        stream.label.text = "Kanal ${stream.channel + 1} • Bağlanıyor"
        val surface = try { attachSurface(stream) } catch (error: Throwable) {
            failStream(stream, "Yüzey oluşturulamadı: ${error.javaClass.simpleName}")
            return
        }
        val sequence = stream.sequence
        val deadline = SystemClock.elapsedRealtime() + 5000L
        fun current() = isCurrent(generation) && gridEpoch == epoch &&
            stream.sequence == sequence && stream.phase == Phase.OPENING
        fun launchWhenReady() {
            if (!current()) return
            if (!surface.isAttachedToWindow || surface.width <= 0 || surface.height <= 0 ||
                !surface.holder.surface.isValid) {
                if (SystemClock.elapsedRealtime() >= deadline) {
                    failStream(stream, "Görüntü yüzeyi hazır değil")
                } else callbackHandler.postDelayed({ launchWhenReady() }, 100L)
                return
            }
            try {
                val sub = if (stream.alternateTried) !useSubStream else useSubStream
                val quality = if (sub) 1 else 0
                stream.handle = FunSDK.MediaRealPlay(userHandle, deviceId, stream.channel, quality, surface, sequence)
                lastPlayRequest = "Kanal=${stream.channel + 1}, akış=$quality, handle=${stream.handle}, seq=$sequence, yüzey=${surface.width}x${surface.height}"
                if (stream.handle < 0) {
                    failStream(stream, "Yayın isteği reddedildi (${stream.handle})")
                    return
                }
                callbackHandler.postDelayed({
                    if (isCurrent(generation) && gridEpoch == epoch && stream.sequence == sequence &&
                        (stream.phase == Phase.OPENING || stream.phase == Phase.ACCEPTED)) {
                        failStream(stream, "Yayın zaman aşımı")
                    }
                }, 15_000L)
            } catch (error: Throwable) {
                if (XmeyeSessionPolicy.isSdkLinkageFailure(error)) {
                    fail("FunSDK video kitaplığı uyumsuz veya eksik.")
                } else failStream(stream, "Yayın açılamadı: ${error.javaClass.simpleName}")
            }
        }
        callbackHandler.post { launchWhenReady() }
    }

    private fun failStream(stream: Stream, reason: String) {
        if (stream.phase == Phase.FAILED) return
        lastFailure = "Kanal ${stream.channel + 1}: $reason"
        stream.phase = Phase.FAILED
        if (stream.handle >= 0) closePlayer(stream.handle)
        stream.handle = -1
        stream.surface?.let { runCatching { stream.tile.removeView(it) } }
        stream.surface = null
        stream.label.text = "Kanal ${stream.channel + 1} • $reason"
        if (!stream.alternateTried && (reason.startsWith("Yayın zaman aşımı") || reason.startsWith("Yayın isteği reddedildi") || reason.startsWith("Yayın reddedildi"))) {
            stream.alternateTried = true
            reopenStream(stream, manual = false)
        } else if (reconnectEnabled && stream.retries < 3 && streams.values.any { it.phase == Phase.READY }) {
            reopenStream(stream, manual = false)
        }
        updateGridState()
        scheduleGridPump()
    }

    private fun reopenStream(stream: Stream, manual: Boolean) {
        if (stopped || !loginComplete || stream.phase != Phase.FAILED) return
        if (manual) stream.retries = 0 else stream.retries++
        streams.remove(stream.sequence)
        stream.sequence = nextSequence()
        streams[stream.sequence] = stream
        stream.phase = Phase.QUEUED
        stream.label.text = "Kanal ${stream.channel + 1} • Tekrar bağlanıyor"
        val delay = if (manual) 0L else stream.retries * 2000L
        stream.readyAtMs = SystemClock.elapsedRealtime() + delay
        scheduleGridPump()
    }

    private fun updateGridState() {
        if (streams.isEmpty()) return
        val ready = streams.values.count { it.phase == Phase.READY }
        val failed = streams.values.count { it.phase == Phase.FAILED }
        val waiting = streams.size - ready - failed
        if (ready > 0 && !isStreamStarted) {
            isStreamStarted = true
            diagnostics.ready()
            retryCount = 0
            onReady()
            if (!discoveryStarted) {
                discoveryStarted = true
                val generation = attempt
                callbackHandler.postDelayed({
                    if (isCurrent(generation) && isStreamStarted) {
                        queryDeviceCapabilities(generation)
                        queryChannelCount()
                    }
                }, 1000L)
            }
        } else if (ready == 0 && isStreamStarted) {
            isStreamStarted = false
            onDisconnected()
        }
        if (ready == 0 && waiting == 0) {
            retry("Hiçbir kanalın yayını açılamadı: $lastFailure")
            return
        }
        val count = knownChannelCount ?: streams.size
        val capped = if (count > streams.size) " • Cihaz $count kanal" else ""
        onStatus("XMEye: $ready/${streams.size} canlı • $waiting bekliyor • $failed açılamadı$capped")
    }

    private fun closePlayer(handle: Int) {
        nativeSnapshot.onPlayerClosing(handle)
        nativeRecording.onPlayerClosing(handle)
        runCatching { FunSDK.MediaStop(handle) }
    }

    private fun releaseStreams() {
        callbackHandler.removeCallbacks(gridPump)
        ++gridEpoch
        val wasStarted = isStreamStarted
        isStreamStarted = false
        streams.values.forEach { stream ->
            if (stream.handle >= 0) closePlayer(stream.handle)
            stream.handle = -1
            stream.phase = Phase.FAILED
        }
        streams.clear()
        activePlan = null
        removeAllViews()
        if (wasStarted) onDisconnected()
    }

    private fun releaseAttempt() {
        ++attempt
        callbackHandler.removeCallbacksAndMessages(null)
        ptzController.close()
        channelCountVerified = false
        ptzDirections = XmeyeDeviceCapabilities.Directions()
        remoteArchive.close()
        archivePausedPlan = null
        capabilitySeq = null
        routeSeq = null
        onPtzCapability(XmeyeDeviceCapabilities.Ptz.UNKNOWN)
        onNetworkRoute(XmeyeDeviceCapabilities.Route.UNKNOWN)
        releaseStreams()
        if (loginComplete && userHandle >= 0) runCatching { FunSDK.DevLogout(userHandle, deviceId, requestSeq) }
        if (userHandle >= 0) runCatching { FunSDK.UnRegUser(userHandle) }
        userHandle = -1
        sdkCallback = null
        loginRequested = false
        loginDispatched = false
        loginComplete = false
        retryPending = false
        gridRebuilt = false
        discoveryStarted = false
        diagnostics.endAttempt()
    }

    private fun showStatus(reason: String) {
        background.text = reason
        if (background.parent == null) addView(background, LayoutParams(-1, -1))
        onStatus(reason)
    }

    private fun fail(reason: String) {
        networkRecoveryAllowed = false
        waitingForNetwork = false
        releaseAttempt()
        showStatus("XMEye: $reason")
    }

    private fun retry(reason: String) {
        if (stopped || retryPending) return
        releaseAttempt()
        if (networkCallback != null && currentNetwork == null) {
            waitingForNetwork = true
            showStatus("XMEye: Ağ bağlantısı bekleniyor…")
            return
        }
        if (!reconnectEnabled || retryCount >= 3) {
            showStatus("XMEye: $reason")
            return
        }
        retryPending = true
        val delay = (++retryCount * 2000L)
        showStatus("XMEye: $reason. Yeniden bağlanılıyor ($retryCount/3)…")
        callbackHandler.postDelayed({ if (!stopped && retryPending) start() }, delay)
    }

    fun stop() {
        if (stopped) return
        stopped = true
        waitingForNetwork = false
        networkRecoveryAllowed = false
        networkCallback?.let { observer -> runCatching { connectivity?.unregisterNetworkCallback(observer) } }
        networkCallback = null
        networkHandler.removeCallbacksAndMessages(null)
        releaseAttempt()
    }

    private fun queryDeviceCapabilities(generation: Int) {
        // Optional read-only probes. Neither a missing callback nor an unsupported wrapper blocks live playback.
        val capability = nextSequence()
        val route = nextSequence()
        capabilitySeq = capability
        routeSeq = route
        val int = Int::class.javaPrimitiveType!!
        fun request(command: String, seq: Int): Boolean = runCatching {
            val method = FunSDK::class.java.getMethod("DevGetConfigByJson", int, String::class.java,
                String::class.java, int, int, int, int)
            val result = method.invoke(null, userHandle, deviceId, command,
                XmeyeDeviceCapabilities.MAX_PAYLOAD, 0, 5_000, seq)
            result is Number && result.toInt() >= 0
        }.getOrDefault(false)
        if (!request(XmeyeDeviceCapabilities.SYSTEM_FUNCTION, capability)) {
            capabilitySeq = null
            onPtzCapability(XmeyeDeviceCapabilities.Ptz.UNKNOWN)
        }
        if (!request(XmeyeDeviceCapabilities.SYSTEM_INFO, route)) {
            routeSeq = null
            onNetworkRoute(XmeyeDeviceCapabilities.Route.UNKNOWN)
        }
        callbackHandler.postDelayed({
            if (!isCurrent(generation)) return@postDelayed
            if (capabilitySeq == capability) {
                capabilitySeq = null
                onPtzCapability(XmeyeDeviceCapabilities.Ptz.UNKNOWN)
            }
            if (routeSeq == route) {
                routeSeq = null
                onNetworkRoute(XmeyeDeviceCapabilities.Route.UNKNOWN)
            }
        }, 8_000L)
    }

    private fun queryChannelCount(): Boolean = runCatching {
        channelMessage = EUIMSG::class.java.getField("DEV_GET_CHN_NAME").getInt(null)
        val intType = Int::class.javaPrimitiveType!!
        val method = FunSDK::class.java.getMethod("DevGetChnName", intType, String::class.java,
            String::class.java, String::class.java, intType)
        val result = method.invoke(null, userHandle, deviceId, username, password, channelSeq)
        result !is Number || result.toInt() >= 0
    }.getOrDefault(false)

    private fun selectChannel(channel: Int) {
        selectedChannel = channel
        streams.values.forEach { applySound(it) }
        onStatus("Kanal ${channel + 1} seçildi • Ses, PTZ, fotoğraf ve yeni kayıt bu kanalı kullanır")
    }

    private fun applySound(stream: Stream): Boolean {
        if (stream.handle < 0 || stream.phase !in setOf(Phase.ACCEPTED, Phase.READY)) return false
        return runCatching {
            val intType = Int::class.javaPrimitiveType!!
            val method = FunSDK::class.java.getMethod("MediaSetSound", intType, intType, intType)
            val value = if (muted || stream.channel != selectedChannel) 0 else 1
            val result = method.invoke(null, stream.handle, value, nextSequence())
            result !is Number || result.toInt() >= 0
        }.getOrDefault(false)
    }

    fun setMuted(value: Boolean): Boolean {
        val selected = streams.values.firstOrNull { it.channel == selectedChannel } ?: return false
        val previous = muted
        muted = value
        val accepted = applySound(selected)
        if (!accepted) muted = previous
        streams.values.filter { it !== selected }.forEach { applySound(it) }
        return accepted
    }

    private fun availablePtzTarget(): XmeyePtzTarget? {
        val count = knownChannelCount ?: return null
        if (multiPreviewOnly || !loginComplete || stopped || !channelCountVerified || selectedChannel !in 0 until count ||
            streams.values.none { it.channel == selectedChannel && it.phase == Phase.READY } ||
            nativeRecording.busy || archivePausedPlan != null) return null
        // Recorder-wide flags are not proof of per-camera capabilities; require explicit
        // operator confirmation on every multi-channel target.
        val reported = if (count == 1) ptzDirections else XmeyeDeviceCapabilities.Directions()
        return XmeyePtzTarget(selectedChannel, reported)
    }

    fun showPtzControl(): Boolean = ptzController.show()

    fun diagnosticReport(): String = diagnostics.report(
        ready = streams.values.count { it.phase == Phase.READY },
        queued = streams.values.count { it.phase == Phase.QUEUED },
        opening = streams.values.count { it.phase == Phase.OPENING || it.phase == Phase.ACCEPTED },
        failed = streams.values.count { it.phase == Phase.FAILED },
        total = knownChannelCount
    ) + "\nXMEye bulut başlatma: $cloudInitStatus\nSon giriş isteği: $lastLoginRequest\nSon giriş: $lastLoginResult\nSon yayın olayı: $lastMediaEvent\nSon kanal hatası: $lastFailure\nSon yayın isteği: $lastPlayRequest\nSDK olayları:\n" + callbackTrace.joinToString("\n")

    fun showRemoteArchive(): Boolean {
        if (multiPreviewOnly || !loginComplete || stopped || activePlan == null) return false
        remoteArchive.showSearch(selectedChannel)
        return true
    }

    private fun pauseForArchive(): Boolean {
        val plan = activePlan ?: return false
        if (!loginComplete || stopped || nativeRecording.busy) return false
        archivePausedPlan = plan
        releaseStreams()
        showStatus("XMEye: Geçmiş kayıt görüntüleniyor")
        return true
    }

    private fun resumeAfterArchive() {
        val plan = archivePausedPlan ?: return
        archivePausedPlan = null
        if (loginComplete && !stopped) beginGrid(plan)
    }

    fun toggleNativeRecording() {
        if (multiPreviewOnly) return
        val selected = streams.values.firstOrNull { it.channel == selectedChannel && it.phase == Phase.READY }
        nativeRecording.toggle(selected?.handle, selected?.channel)
    }

    // Explicit photos prefer native camera JPEG. Previews prefer PixelCopy and
    // use the native still API only if the SDK video surface can't be copied.
    fun captureFrame(maxWidth: Int, requireSelected: Boolean = false, callback: (Bitmap?) -> Unit) {
        if (!isStreamStarted) {
            callback(null)
            return
        }
        val stream = streams.values.firstOrNull { it.channel == selectedChannel && it.phase == Phase.READY }
            ?: if (requireSelected) null else streams.values.firstOrNull { it.phase == Phase.READY }
        if (stream == null || stream.handle < 0) {
            callback(null)
            return
        }
        val generation = attempt
        val epoch = gridEpoch
        fun valid() = isCurrent(generation) && gridEpoch == epoch && stream.phase == Phase.READY
        fun finish(bitmap: Bitmap?) {
            if (valid()) callback(bitmap)
            else {
                bitmap?.recycle()
                callback(null)
            }
        }
        fun nativeFallback() {
            if (!valid() || !nativeSnapshot.request(stream.handle, maxWidth, ::finish)) finish(null)
        }
        fun copySurface(fallbackToNative: Boolean) {
            fun failed() {
                if (fallbackToNative && valid()) nativeFallback() else finish(null)
            }
            val view: View? = stream.surface
            val surface = view as? SurfaceView
            if (!valid() || Build.VERSION.SDK_INT < 24 || surface == null || !surface.holder.surface.isValid ||
                surface.width <= 0 || surface.height <= 0) {
                failed()
                return
            }
            val width = surface.width.coerceAtMost(maxWidth.coerceIn(1, 1920))
            val height = (surface.height.toLong() * width / surface.width).toInt().coerceIn(1, 2160)
            val bitmap = try { Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888) }
                catch (_: Exception) { failed(); return }
            try {
                PixelCopy.request(surface, bitmap, { result ->
                    if (result == PixelCopy.SUCCESS) finish(bitmap)
                    else {
                        bitmap.recycle()
                        failed()
                    }
                }, Handler(Looper.getMainLooper()))
            } catch (_: Exception) {
                bitmap.recycle()
                failed()
            }
        }
        if (requireSelected) {
            val requested = nativeSnapshot.request(stream.handle, maxWidth) { bitmap ->
                if (bitmap != null) finish(bitmap) else copySurface(fallbackToNative = false)
            }
            if (!requested) copySurface(fallbackToNative = false)
        } else copySurface(fallbackToNative = true)
    }

    private class CloudSetupException(message: String) : IllegalStateException(message)

    private fun ensureLocalSdk() {
        synchronized(SDK_LOCK) {
            if (sdkInitialized) {
                cloudInitStatus = sdkMode
                return
            }
            // Local UID mode can be tested without configured application credentials.
            // Do not substitute third-party credentials or bypass a server rejection.
            val meta = appContext.packageManager.getApplicationInfo(
                appContext.packageName, PackageManager.GET_META_DATA
            ).metaData
            val uuid = meta?.getString("APP_UUID").orEmpty()
            val key = meta?.getString("APP_KEY").orEmpty()
            val secret = meta?.getString("APP_SECRET").orEmpty()
            val moveCard = meta?.get("APP_MOVECARD")?.toString()?.toIntOrNull() ?: -1
            val configured = listOf(uuid, key, secret).all { it.isNotBlank() && it != "XM_NOT_CONFIGURED" } && moveCard >= 0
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
                    .onFailure { Log.w("XmeyeFunSDK", "SetP2PDataEncryptEnable: ${it.javaClass.simpleName}") }
            } else {
                Log.w("XmeyeFunSDK", "SetP2PDataEncryptEnable is not exposed by this FunSDK build")
            }
            runCatching { FunSDK.SetFunIntAttr(26, 1) }
                .onFailure { Log.w("XmeyeFunSDK", "SET_RPS_DATA_ENCRYPT_ENABLE: ${it.javaClass.simpleName}") }

            val appPath = File(appContext.filesDir, "funsdk").apply { mkdirs() }
            val configPath = File(appPath, "local").apply { mkdirs() }
            FunSDK.SetFunStrAttr(EFUN_ATTR.APP_PATH, appPath.absolutePath)
            FunSDK.SetFunStrAttr(EFUN_ATTR.CONFIG_PATH, configPath.absolutePath)
            val localResult = FunSDK.SysInitLocal(configPath.absolutePath)
            if (localResult != 0) throw IllegalStateException("SysInitLocal başarısız: $localResult")
            if (configured) {
                val cloudResult = FunSDK.XMCloundPlatformInit(uuid, key, secret, moveCard)
                if (cloudResult < 0) throw CloudSetupException("XMEye bulut yetkilendirmesi başarısız ($cloudResult)")
                sdkMode = "Hazır (SDK dönüşü: $cloudResult)"
            } else {
                sdkMode = "Yerel UID modu; uygulama yetkisi yapılandırılmadı"
            }
            sdkInitialized = true
            cloudInitStatus = sdkMode
        }
    }

    companion object {
        private val SDK_LOCK = Any()
        private val sequenceCounter = AtomicInteger(100)
        private fun nextSequence(): Int = synchronized(sequenceCounter) {
            if (sequenceCounter.get() == Int.MAX_VALUE) sequenceCounter.set(100)
            sequenceCounter.incrementAndGet()
        }
        @Volatile private var sdkInitialized = false
        private var sdkMode = "Henüz başlatılmadı"
    }
}
