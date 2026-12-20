package com.bulut.kamera

/**
 * dh-p2p (Rust) kutuphanesine JNI koprusu.
 * Seri numarasi ile Dahua P2P bulutuna baglanir ve
 * 127.0.0.1:<localPort> uzerinde kameranin RTSP portuna giden bir tunel acar.
 */
object P2pTunnel {
    const val STATUS_IDLE = 0
    const val STATUS_CONNECTING = 1
    const val STATUS_READY = 2
    const val STATUS_ERROR = 3

    const val LOCAL_PORT = 1554
    const val REMOTE_RTSP_PORT = 554

    /** Native kutuphane (libdhp2p.so) APK'ya eklenmis mi? */
    val available: Boolean by lazy {
        try {
            System.loadLibrary("dhp2p")
            true
        } catch (e: UnsatisfiedLinkError) {
            false
        }
    }

    @JvmStatic private external fun nativeStart(serial: String, localPort: Int, remotePort: Int, relay: Boolean): Int
    @JvmStatic private external fun nativeStop()
    @JvmStatic private external fun nativeStatus(): Int
    @JvmStatic private external fun nativeError(): String

    fun start(serial: String, relay: Boolean): Boolean =
        available && nativeStart(serial, LOCAL_PORT, REMOTE_RTSP_PORT, relay) == 0

    fun stop() {
        if (available) nativeStop()
    }

    fun status(): Int = if (available) nativeStatus() else STATUS_ERROR

    fun lastError(): String = if (available) nativeError() else "P2P kutuphanesi yuklu degil"
}
