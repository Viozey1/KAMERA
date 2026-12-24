package com.bulut.kamera

/**
 * Engine-neutral description of the local RTSP sockets exposed by a P2P engine.
 *
 * dh-fwd exposes one local RTSP port per channel. The Rust JNI tunnel currently
 * exposes one shared local port and opens a separate PTCP realm per RTSP client.
 * Both layouts feed the same Media3 player; only the local port mapping differs.
 */
internal data class P2pStreamRoute private constructor(
    val host: String,
    val firstRtspPort: Int,
    val channelCount: Int,
    private val dedicatedPortPerChannel: Boolean
) {
    init {
        require(host.isNotBlank()) { "P2P RTSP host cannot be blank" }
        require(firstRtspPort in 1..65535) { "P2P RTSP port is invalid" }
        require(channelCount in 1..32) { "P2P channel count must be between 1 and 32" }
        if (dedicatedPortPerChannel) {
            require(firstRtspPort + channelCount - 1 <= 65535) {
                "P2P RTSP port range exceeds the valid port range"
            }
        }
    }

    fun rtspPortForChannelIndex(index: Int): Int {
        require(index in 0 until channelCount) {
            "P2P channel index $index is outside 0 until $channelCount"
        }
        return if (dedicatedPortPerChannel) firstRtspPort + index else firstRtspPort
    }

    companion object {
        /** Current Go/dh-fwd layout: each channel has its own local forwarding port. */
        fun dhFwd(
            channelCount: Int,
            host: String = "127.0.0.1",
            firstRtspPort: Int = 1554
        ): P2pStreamRoute = P2pStreamRoute(
            host = host,
            firstRtspPort = firstRtspPort,
            channelCount = channelCount,
            dedicatedPortPerChannel = true
        )

        /**
         * Shared-port layout for engines that accept multiple RTSP clients on one
         * listener and create an independent remote PTCP realm for each client.
         */
        fun sharedPort(
            channelCount: Int,
            host: String = "127.0.0.1",
            rtspPort: Int
        ): P2pStreamRoute = P2pStreamRoute(
            host = host,
            firstRtspPort = rtspPort,
            channelCount = channelCount,
            dedicatedPortPerChannel = false
        )
    }
}
