package com.bulut.kamera

/** Only known connectivity or protocol failures may select another engine. */
internal object DahuaEnginePolicy {
    private val deniedCode = Regex("(?i)\\b(?:(?:HTTP|DHP2P|DHHTTP)(?:/[\\d.]+)?\\s*|code\\s*[:=]\\s*|error\\s*[:=]?\\s*|status\\s*[:=]?\\s*)(401|403)\\b")
    private val deniedText = listOf(
        "401 Unauthorized", "403 Forbidden", "device requires authentication",
        "device authentication failed", "authentication failed", "authorization denied",
        "access denied", "permission denied", "yetkilendirme", "kimlik doğrulaması reddedildi",
        "AUTHORIZATION_DENIED", "missing auth data", "invalid credentials", "wrong password"
    )
    private val connectivityText = listOf(
        "P2P_LEGACY_PROTOCOL_UNSUPPORTED", "P2P_DISCOVERY_TRANSPORT_FAILURE", "timeout", "timed out", "zaman aşımı",
        "i/o timeout", "deadline exceeded", "network is unreachable", "connection reset",
        "connection refused"
    )

    fun authorizationDenied(details: String): Boolean =
        deniedCode.containsMatchIn(details) || deniedText.any { details.contains(it, ignoreCase = true) }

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

    fun mayTrySecond(details: String, deadlineReached: Boolean = false): Boolean =
        !authorizationDenied(details) &&
            (deadlineReached || connectivityText.any { details.contains(it, ignoreCase = true) })
}
