package com.bulut.kamera

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test

class QrPayloadDecoderTest {
    @Test
    fun decodesHikvisionQrcExportMetadataWithoutDecryptingCredentials() {
        val qr = "QRC03010003eJwrKnNNzC0vNy/yLogwD041LTUocg13tLW1ijRyK4mK8MpQM1DzDcmu9MlyNfJ3NqkA0rZqFgYGBmpqySWGuSYp5iEVwc5eHkZJHpnhWcFBQK04JVSsjJO8g5IC0gMSU6KcqsxczEuzjfQNA21tAQ4rKR0="
        val decoded = QrPayloadDecoder.decodeHikvisionExport(qr)
        assertNotNull(decoded)
        assertEquals("QRC03010003", decoded!!.header)
        assertEquals(1, decoded.devices.size)
        val device = decoded.devices.single()
        assertEquals("camera", device.name)
        assertEquals("192.168.1.1", device.ip)
        assertEquals(8000, device.port)
        assertTrue(device.usernameEncrypted.isNotBlank())
        assertTrue(device.passwordEncrypted.isNotBlank())
        assertFalse(device.usernameEncrypted == "admin")
        assertFalse(device.passwordEncrypted == "admin")
    }

    @Test
    fun decodesDeviceGeneratedHikvisionQrFormat() {
        val qr = "QRC01010001eJyLNHIriYrwytAx0PENya70yXI18nc2qQDStjoWBgYGOjrJJYa5JinmIRXBzl4eRkkemeFZwUGOtrY4JawBLcYZSQ=="
        val decoded = QrPayloadDecoder.decodeHikvisionExport(qr)
        assertNotNull(decoded)
        assertEquals("QRC01010001", decoded!!.header)
        assertEquals("camera", decoded.devices.single().name)
        assertEquals("192.168.1.1", decoded.devices.single().ip)
        assertEquals(8000, decoded.devices.single().port)
    }

    @Test
    fun decodesDvrNvrExportHeader() {
        val qr = "DVR/NVR010001eJyL8oiq1DHQ8Q3JrvTJcjXydzap8MnytNWxMDAw0NFJLjHMNUkxD6kIdvbyMEryyAzPCg5ytLXFKWENAMsiGBk="
        val decoded = QrPayloadDecoder.decodeHikvisionExport(qr)
        assertNotNull(decoded)
        assertEquals("DVR/NVR010001", decoded!!.header)
        assertEquals("dvr", decoded.devices.single().name)
        assertEquals("192.168.1.2", decoded.devices.single().ip)
        assertEquals(8000, decoded.devices.single().port)
    }

    @Test
    fun expandsGzipAndZlibBase64Layers() {
        val plain = """{"uid":"8M07F8APAZ8C15A"}""".toByteArray(Charsets.UTF_8)

        val gzipBytes = java.io.ByteArrayOutputStream().use { output ->
            java.util.zip.GZIPOutputStream(output).use { it.write(plain) }
            output.toByteArray()
        }
        val gzipQr = java.util.Base64.getEncoder().encodeToString(gzipBytes)
        assertTrue(QrPayloadDecoder.expand(gzipQr).any { it.contains("8M07F8APAZ8C15A") })

        val zlibBytes = java.io.ByteArrayOutputStream().use { output ->
            java.util.zip.DeflaterOutputStream(output).use { it.write(plain) }
            output.toByteArray()
        }
        val zlibQr = java.util.Base64.getEncoder().encodeToString(zlibBytes)
        assertTrue(QrPayloadDecoder.expand(zlibQr).any { it.contains("8M07F8APAZ8C15A") })
    }

    @Test
    fun rejectsUnknownAndOversizedPayloads() {
        assertEquals(null, QrPayloadDecoder.decodeHikvisionExport("QRC99999999abc"))
        assertTrue(QrPayloadDecoder.expand("x".repeat(70 * 1024)).size == 1)
    }
}
