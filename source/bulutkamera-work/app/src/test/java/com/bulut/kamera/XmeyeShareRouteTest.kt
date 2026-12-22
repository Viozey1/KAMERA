package com.bulut.kamera

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class XmeyeShareRouteTest {
    @Test fun knownShareEndpointIsRecognizedWithoutDecodingSecret() {
        assertTrue(XmeyeShareRoute.recognizes("https://d.jfapp.net/XMEye?shareInfo=a+b/%"))
        assertTrue(XmeyeShareRoute.recognizes("HTTP://D.JFAPP.NET/xmeye/?shareInfo=example"))
        assertTrue(XmeyeShareRoute.recognizes("https://d.jfapp.net/XMEye"))
    }

    @Test fun unrelatedQrCodesAreNotIntercepted() {
        listOf("WIFI:S:Home;", "rtsp://camera.local/XMEye", "https://d.jfapp.net.example.org/XMEye",
            "https://d.jfapp.net/Other?shareInfo=example", "https://example.org/?url=https://d.jfapp.net/XMEye",
            "https://d.jfapp.net@example.org/XMEye", "ABCD1234", "").forEach {
            assertFalse(XmeyeShareRoute.recognizes(it))
        }
    }
}
