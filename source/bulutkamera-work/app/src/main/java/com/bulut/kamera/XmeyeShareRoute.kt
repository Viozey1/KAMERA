package com.bulut.kamera

import java.net.URI

/** Classify only the known XMEye share endpoint, never by token contents. */
internal object XmeyeShareRoute {
    fun recognizes(raw: String): Boolean {
        // The native share token may contain unescaped characters. Only inspect the URL header.
        val header = raw.trim().substringBefore('?').substringBefore('#')
        val uri = runCatching { URI(header) }.getOrNull() ?: return false
        return (uri.scheme.equals("http", true) || uri.scheme.equals("https", true)) &&
            uri.host.equals("d.jfapp.net", true) &&
            uri.rawPath?.trimEnd('/')?.equals("/XMEye", true) == true
    }
}
