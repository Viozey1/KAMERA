package com.bulut.kamera

/** Android FunSDK event/error codes from the vendor's published API documentation.
 * Unknown login errors are not retried, to avoid repeated authentication failures.
 */
internal object XmeyeSessionPolicy {
    const val NET_DISCONNECT = 5513
    const val BUFFER_END = 5517
    const val PLAY_ERROR = 5518

    enum class NetworkAction { NONE, WAIT, RECONNECT }

    /** Only genuine default-route changes may reset the retry budget; terminal login errors never do. */
    fun networkTransition(previous: Any?, next: Any?, recoveryAllowed: Boolean): NetworkAction =
        when {
            !recoveryAllowed || previous == next -> NetworkAction.NONE
            next == null -> NetworkAction.WAIT
            else -> NetworkAction.RECONNECT
        }

    private val transientLogin = setOf(-99988, -99987, -10005, -11307, -79004,
        -79005, -79008, -79020, -79022, -79023, -79024, -79025, -79026, -79027)

    fun isTransientLoginFailure(code: Int) = code in transientLogin

    /** DEV_LOGIN reports the operation result in Message.arg1, not MsgContent.arg3. */
    fun isLoginAccepted(arg1: Int) = arg1 >= 0

    const val MAX_OPENING_STREAMS = 3
    const val MIN_OPEN_INTERVAL_MS = 350L

    /** null means no handshake slot or no queued stream; ready channels are not counted. */
    fun gridOpenDelay(opening: Int, readyAtMs: Long?, lastOpenedMs: Long, nowMs: Long, reducedLoad: Boolean = false): Long? {
        if (opening >= (if (reducedLoad) 1 else MAX_OPENING_STREAMS) || readyAtMs == null) return null
        val earliest = if (lastOpenedMs == 0L) readyAtMs else maxOf(readyAtMs, lastOpenedMs + (if (reducedLoad) 1000L else MIN_OPEN_INTERVAL_MS))
        return (earliest - nowMs).coerceAtLeast(0L)
    }

    /** A missing/incompatible Java or native SDK symbol cannot be repaired by a network retry. */
    fun isSdkLinkageFailure(error: Throwable): Boolean =
        generateSequence(error) { it.cause }.take(8).any {
            it is LinkageError || it is ClassNotFoundException
        }

    /** SysGetDevState documents arg1 > 0 as online; all other states remain unconfirmed. */
    fun isDeviceOnline(code: Int) = code > 0

    fun loginError(code: Int): String = when (code) {
        -11301, -11314, -11318, -200003 -> "Kamera şifresi hatalı ($code)"
        -11302, -70113 -> "Kamera kullanıcısı bulunamadı ($code)"
        -11303 -> "Kamera kullanıcısı kilitli ($code)"
        -11300, -11304 -> "Kamera giriş izni yok ($code)"
        -70126 -> "Çok sık giriş isteği; daha sonra tekrar dene ($code)"
        -11307, -79004 -> "Cihaza ulaşılamıyor ($code)"
        else -> "Cihaz girişi başarısız ($code). UID, kullanıcı adı, şifre ve erişimi kontrol edin."
    }
}
