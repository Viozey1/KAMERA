package com.bulut.kamera

import java.util.Base64
import java.io.ByteArrayOutputStream
import java.util.zip.GZIPOutputStream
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
    @Test fun decodesPercentEncodedNestedPayload() {
        val result = DahuaQrPayloadDecoder.decode("https://example.invalid/device?payload=%257B%2522sn%2522%253A%2522ABC123456789012%2522%257D")
        assertEquals("ABC123456789012", result?.serial)
    }

    @Test fun decodesGzipWrappedBase64() {
        val output = ByteArrayOutputStream()
        GZIPOutputStream(output).use { it.write("""{"sn":"ABC123456789012"}""".toByteArray()) }
        val encoded = Base64.getEncoder().encodeToString(output.toByteArray())
        val result = DahuaQrPayloadDecoder.decode(encoded)
        assertEquals("ABC123456789012", result?.serial)
    }

    @Test fun recognizesTemporaryPasswordPayload() {
        val result = DahuaQrPayloadDecoder.decode("https://example.invalid/device?tempPassword=123456")
        assertEquals(DahuaQrPayloadDecoder.Kind.TEMP_PASSWORD, result?.kind)
    }

    @Test fun recognizesLocalAndCloudPayloadKinds() {
        assertEquals(DahuaQrPayloadDecoder.Kind.LOCAL_DEVICE,
            DahuaQrPayloadDecoder.decode("""{"mode":"local","deviceId":"AABBCCDDEEFF"}""")?.kind)
        assertEquals(DahuaQrPayloadDecoder.Kind.CLOUD_DEVICE,
            DahuaQrPayloadDecoder.decode("""{"source":"dmss","deviceId":"AABBCCDDEEFF"}""")?.kind)
    }

}
