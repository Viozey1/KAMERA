package com.bulut.kamera

import java.io.ByteArrayOutputStream
import java.util.Base64
import java.util.zip.DeflaterOutputStream
import org.junit.Assert.*
import org.junit.Test

class HikvisionV380Test {
    private fun b64(s: String) = Base64.getEncoder().encodeToString(s.toByteArray(Charsets.UTF_8))
    private fun export(header: String, content: String): String {
        val out = ByteArrayOutputStream()
        DeflaterOutputStream(out).use { it.write(content.toByteArray(Charsets.UTF_8)) }
        return header + Base64.getEncoder().encodeToString(out.toByteArray())
    }
    private fun record(name: String, host: String, port: Int) =
        listOf(b64(name), "0", b64(host), port.toString(), "", "opaque-field", "opaque-field").joinToString("&")

    @Test fun recognizesTwoLocalExportRevisionsWithoutCredentials() {
        val record = record("Test NVR", "192.0.2.8", 8000)
        for (header in listOf("QRC03010002", "QRC03010003")) {
            val body = if (header.endsWith("02")) "opaque:$record" + "$" else "opaque:$record" + "$:opaque"
            val result = HikvisionLocalExport.decode(export(header, body))
            assertEquals(listOf(HikvisionLocalExport.Device("Test NVR", "192.0.2.8", 8000)), result)
            val match = CameraUidEnvelopeDecoder.inspect(export(header, body))
            assertTrue(match is CameraUidEnvelopeDecoder.Match.HikvisionLocal)
        }
    }

    @Test fun multipleDevicesRemainSeparateAndInvalidRecordsFailClosed() {
        val a = record("One", "192.0.2.8", 8000)
        val b = record("Two", "camera.example.invalid", 8080)
        assertEquals(2, HikvisionLocalExport.decode(export("QRC03010003", "opaque:$a" + "$" + b + "$:opaque")).size)
        assertTrue(HikvisionLocalExport.decode(export("QRC03010003", "opaque:$a" + "$" + "invalid" + "$")).isEmpty())
    }

    @Test fun rejectsMalformedAndOversizedExports() {
        assertTrue(HikvisionLocalExport.decode("QRC03010003synthetic").isEmpty())
        assertTrue(HikvisionLocalExport.decode(export("QRC03010003", "A".repeat(100000))).isEmpty())
    }

    @Test fun v380CloudAndLanUseCredentialsAndPreserveUid() {
        val cloud = V380Stream.Config("00123456", V380Stream.CLOUD_HOST, 8800, "test-user", "test-secret")
        val lan = cloud.copy(host = "192.0.2.10")
        assertEquals("cloud", cloud.environment()["V380_SOURCE"])
        assertEquals("00123456", cloud.environment()["V380_DEVICE_ID"])
        assertEquals("", cloud.environment()["V380_IP"])
        assertEquals("test-secret", cloud.environment()["V380_PASSWORD"])
        assertFalse(cloud.toString().contains("test-secret"))
        assertEquals("lan", lan.environment()["V380_SOURCE"])
        assertEquals("192.0.2.10", lan.environment()["V380_IP"])
    }

    @Test fun invalidV380ConfigurationFailsBeforeProcessStart() {
        for (id in listOf("0", "abc", "4294967296", "-1", "")) assertFalse(V380Stream.validUid(id))
        assertTrue(V380Stream.validUid("4294967295"))
        assertTrue(runCatching { V380Stream.Config("123", V380Stream.CLOUD_HOST, 8800, "admin", "") }.isFailure)
        assertTrue(runCatching { V380Stream.Config("123", "https://example.invalid", 8800, "admin", "test") }.isFailure)
    }
}
