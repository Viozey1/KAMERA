package com.bulut.kamera

import java.io.ByteArrayOutputStream
import java.util.Base64
import java.util.zip.GZIPOutputStream
import org.junit.Assert.*
import org.junit.Test

class CameraUidEnvelopeDecoderTest {
    private fun inspect(s: String) = CameraUidEnvelopeDecoder.inspect(s)
    private fun uid(s: String) = inspect(s) as CameraUidEnvelopeDecoder.Match.Uid
    private fun gzip(s: String): String {
        val out = ByteArrayOutputStream()
        GZIPOutputStream(out).use { it.write(s.toByteArray(Charsets.UTF_8)) }
        return Base64.getEncoder().encodeToString(out.toByteArray())
    }
    @Test fun dmssPositionalExport() {
        val raw = "TEST12345678901:VGVzdCBOVlI=&NVR&MTkyLjAuMi4x&37777&unused&placeholder&unused"
        val device = uid(gzip(raw))
        assertEquals("TEST12345678901", device.id)
        assertEquals("Dahua", device.vendor)
        assertEquals("Test NVR", device.name)
        assertEquals("NVR", device.type)
        assertEquals("192.0.2.1", device.host)
        assertEquals(37777, device.port)
    }
    @Test fun v380PreservesNumericIdAndLeadingZero() {
        val device = uid("V380^00123456^placeholder^67^64^0000000000^20260101000000")
        assertEquals("00123456", device.id)
        assertEquals("V380", device.vendor)
    }
    @Test fun invalidV380IsNotReinterpretedAsDahua() {
        assertNull(inspect("V380^not-a-number^ABC123456789012"))
    }
    @Test fun explicitXmeyeAndIcseeAliasesPreserveCase() {
        for (key in listOf("device_uid", "dev_id", "p2p_id", "devSn", "uid")) {
            val device = uid("""{"manufacturer":"iCSee","$key":"abCdEf0123456789"}""")
            assertEquals("XMEye", device.vendor)
            assertEquals("abCdEf0123456789", device.id)
        }
        assertEquals("XMEye", uid("""{"app":"XMEye","sn":"AbC123456789012"}""").vendor)
    }
    @Test fun wrappedXmeyeShareOnlyRecognizesKnownRoute() {
        val share = "https://d.jfapp.net/XMEye?data=synthetic"
        assertEquals(CameraUidEnvelopeDecoder.Match.XmeyeShare(share), inspect(gzip(share)))
        assertEquals(CameraUidEnvelopeDecoder.Match.XmeyeShare(share), inspect(share))
        assertFalse(inspect("https://example.invalid/XMEye?data=synthetic") is CameraUidEnvelopeDecoder.Match.XmeyeShare)
    }
    @Test fun protectedHikvisionIsNotMistakenForUid() {
        for (header in listOf("QRC03010002", "QRC03010003"))
            assertEquals(CameraUidEnvelopeDecoder.Match.Protected("Hikvision"), inspect(header + "synthetic"))
    }
    @Test fun genericIdsAndNumericFieldsAreRecognized() {
        assertEquals("abcdEF0123456789", uid("abcdEF0123456789").id)
        assertEquals("AbC123456789012", uid("UID:AbC123456789012").id)
        assertEquals("00123456", uid("""{"device_id":"00123456"}""").id)
        assertEquals("12345678", uid("""{"p2p_id":12345678}""").id)
        assertEquals("ABC1234", uid("https://example.invalid/device?uid=ABC1234").id)
    }
    @Test fun retainsDahuaSerialAndExplicitShareRoute() {
        for (raw in listOf("ABC123456789012", "SN:ABC123456789012",
            """{"source":"dmss","sn":"ABC123456789012","shareInfo":"opaque"}""",
            """{"deviceInfo":{"serialNumber":"ABC123456789012"}}""",
            "https://example.invalid/device?sn=ABC123456789012")) {
            val match = inspect(raw) as CameraUidEnvelopeDecoder.Match.Dahua
            assertEquals("ABC123456789012", DahuaQrPayloadDecoder.decode(match.text)?.serial)
        }
    }
    @Test fun ambiguousOrUnknownInputDoesNotInventSerial() {
        assertEquals(CameraUidEnvelopeDecoder.Match.Ambiguous,
            inspect("""[{"uid":"first12345"},{"uid":"second12345"}]"""))
        assertNull(inspect("password=ABC123456789012"))
        assertNull(inspect("text ABC123456789012 suffix"))
        assertNull(inspect("""{"password":"ABC123456789012"}"""))
        assertNull(DahuaQrPayloadDecoder.decode("https://example.invalid/?password=ABC123456789012")?.serial)
        assertNull(DahuaQrPayloadDecoder.decode("""{"source":"dmss","shareInfo":"ABC123456789012"}""")?.serial)
    }
    @Test fun boundedAndBinaryPayloads() {
        assertNull(inspect(gzip("X".repeat(100_000))))
        assertNull(inspect("X".repeat(16385)))
        assertNull(inspect("[".repeat(100) + "]".repeat(100)))
        val binary = Base64.getEncoder().encodeToString(byteArrayOf(0, -1, 0, -2, 0, -3, 0, -4))
        assertNull(inspect(binary))
    }
}
