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
        "P2P_LEGACY_PROTOCOL_UNSUPPORTED", "timeout", "timed out", "zaman aşımı",
        "i/o timeout", "deadline exceeded", "network is unreachable", "connection reset",
        "connection refused"
    )

    fun authorizationDenied(details: String): Boolean =
        deniedCode.containsMatchIn(details) || deniedText.any { details.contains(it, ignoreCase = true) }

    fun mayTrySecond(details: String, deadlineReached: Boolean = false): Boolean =
        !authorizationDenied(details) &&
            (deadlineReached || connectivityText.any { details.contains(it, ignoreCase = true) })
}
