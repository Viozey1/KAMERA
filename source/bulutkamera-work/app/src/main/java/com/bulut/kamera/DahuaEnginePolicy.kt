package com.bulut.kamera

/** Only known connectivity or protocol failures may select another engine. */
internal object DahuaEnginePolicy {
    // Match explicit status fields, not arbitrary numbers in device IDs,
    // addresses or log counters. A real denial always takes precedence.
    private val deniedCode = Regex(
        """(?i)\b(?:(?:HTTP|RTSP|DHP2P|DHHTTP)(?:/[\d.]+)?\s*[:=]?\s*|(?:code|error|status|terminal)\s*[:=]?\s*)(401|403)\b"""
    )
    private val deniedStatus = Regex("""(?i)\b(?:401\s*[:=-]?\s*Unauthorized|403\s*[:=-]?\s*Forbidden)\b""")
    private val deniedText = listOf(
        "device requires authentication", "device authentication failed",
        "authentication failed", "authorization denied", "access denied",
        "permission denied", "yetkilendirme reddi", "yetkilendirme reddedildi", "yetkilendirme başarısız",
        "erişim reddedildi", "erişim yetkisi reddedildi", "kimlik doğrulaması reddedildi",
        "kimlik doğrulaması başarısız", "AUTHORIZATION_DENIED", "missing auth data",
        "invalid credentials", "wrong password"
    )
    private val connectivityText = listOf(
        "P2P_LEGACY_PROTOCOL_UNSUPPORTED", "P2P_DISCOVERY_TRANSPORT_FAILURE", "timeout", "timed out", "zaman aşımı",
        "i/o timeout", "deadline exceeded", "network is unreachable", "connection reset",
        "connection refused"
    )

    fun authorizationDenied(details: String): Boolean =
        deniedCode.containsMatchIn(details) ||
            deniedStatus.containsMatchIn(details) ||
            deniedText.any { details.contains(it, ignoreCase = true) }

    // Called only for the application's own loopback HTTP discovery request.
    // Examine every nested cause before identifying a transport failure.
    fun discoveryTransportFailure(error: Throwable): Boolean {
        val causes = generateSequence(error) { current ->
            current.cause?.takeIf { it !== current }
        }.take(16).toList()
        if (causes.any { it is DahuaChannelDiscovery.AuthorizationDenied || authorizationDenied(it.message.orEmpty()) }) return false
        return causes.any {
            it is java.net.ConnectException || it is java.net.SocketTimeoutException ||
                it is java.net.NoRouteToHostException || it is java.io.EOFException ||
                (it is java.net.SocketException && listOf("connection reset", "connection refused", "broken pipe")
                    .any { fragment -> it.message.orEmpty().contains(fragment, ignoreCase = true) })
        }
    }

    // Legacy player assigns ports by index, so only the consecutive prefix is usable.
    // Do not infer port 1557 is listening just because four arbitrary ports are open.
    fun contiguousRtspPortCount(portStatus: String, basePort: Int): Int {
        val active = portStatus.substringAfter("Ayakta portlar: ", "")
            .substringBefore(" | ").split(',').mapNotNull { it.trim().toIntOrNull() }.toSet()
        return (0 until 9).takeWhile { basePort + it in active }.size
    }

    enum class FailureKind { AUTHORIZATION_DENIED, CONNECTIVITY_OR_PROTOCOL, UNKNOWN }

    fun classifyFailure(details: String, deadlineReached: Boolean = false): FailureKind = when {
        authorizationDenied(details) -> FailureKind.AUTHORIZATION_DENIED
        deadlineReached || connectivityText.any { details.contains(it, ignoreCase = true) } ->
            FailureKind.CONNECTIVITY_OR_PROTOCOL
        else -> FailureKind.UNKNOWN
    }

    fun mayTrySecond(details: String, deadlineReached: Boolean = false): Boolean =
        classifyFailure(details, deadlineReached) == FailureKind.CONNECTIVITY_OR_PROTOCOL
}
