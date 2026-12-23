package com.bulut.kamera

import java.util.Base64
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class DahuaQrPayloadDecoderTest {
    @Test fun parsesPlainDahuaSerial() {
        val result = DahuaQrPayloadDecoder.decode("ABC123456789012")
        assertNotNull(result)
        assertEquals("ABC123456789012", result?.serial)
        assertEquals(DahuaQrPayloadDecoder.Kind.DEVICE_SERIAL, result?.kind)
    }

    @Test fun parsesSerialFromJson() {
        val result = DahuaQrPayloadDecoder.decode("""{"deviceInfo":{"serialNumber":"ABC123456789012"}}""")
        assertEquals("ABC123456789012", result?.serial)
    }

    @Test fun parsesSerialFromUrlQuery() {
        val result = DahuaQrPayloadDecoder.decode("https://example.invalid/device?sn=ABC123456789012")
        assertEquals("ABC123456789012", result?.serial)
    }

    @Test fun decodesBase64JsonInsideShareParameter() {
        val json = """{"sn":"ABC123456789012"}"""
        val encoded = Base64.getUrlEncoder().withoutPadding().encodeToString(json.toByteArray())
        val result = DahuaQrPayloadDecoder.decode("https://example.invalid/share?shareInfo=$encoded")
        assertEquals("ABC123456789012", result?.serial)
    }

    @Test fun keepsEncryptedShareTokenOpaque() {
        val result = DahuaQrPayloadDecoder.decode("https://example.invalid/share?shareInfo=opaque-encrypted-token")
        assertNotNull(result)
        assertEquals(null, result?.serial)
        assertEquals(DahuaQrPayloadDecoder.Kind.DEVICE_SHARE, result?.kind)
    }

    @Test fun rejectsUnrelatedText() {
        assertNull(DahuaQrPayloadDecoder.decode("hello world"))
    }
}
