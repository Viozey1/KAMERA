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

    @Test fun preservesShareClassificationWhenNestedPayloadContainsSerial() {
        val json = """{"sn":"ABC123456789012","deviceId":"AABBCCDDEEFF00112233"}"""
        val encoded = Base64.getUrlEncoder().withoutPadding().encodeToString(json.toByteArray())
        val result = DahuaQrPayloadDecoder.decode("https://example.invalid/share?shareInfo=$encoded")
        assertEquals("ABC123456789012", result?.serial)
        assertEquals(DahuaQrPayloadDecoder.Kind.DEVICE_SHARE, result?.kind)
        assertNotNull(result?.shareToken)
    }

    @Test fun keepsEncryptedShareTokenOpaque() {
        val result = DahuaQrPayloadDecoder.decode("https://example.invalid/share?shareInfo=opaque-encrypted-token")
        assertNotNull(result)
        assertEquals(null, result?.serial)
        assertEquals(DahuaQrPayloadDecoder.Kind.DEVICE_SHARE, result?.kind)
    }

    @Test fun fingerprintsBinarySharePayloadWithoutExposingCiphertext() {
        val bytes = byteArrayOf(0xFB.toByte(), 0xFF.toByte(), 0xFE.toByte(), 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c)
        val encoded = Base64.getUrlEncoder().withoutPadding().encodeToString(bytes)
        val result = DahuaQrPayloadDecoder.decode("https://example.invalid/share?shareInfo=$encoded")
        assertEquals(DahuaQrPayloadDecoder.Kind.DEVICE_SHARE, result?.kind)
        assertEquals("BASE64URL", result?.sharePayloadEncoding)
        assertEquals("BINARY_OR_ENCRYPTED", result?.sharePayloadFormat)
        assertEquals(bytes.size, result?.sharePayloadByteLength)
        assertEquals(encoded, result?.shareToken)
    }

    @Test fun identifiesGzipContainerInsideShareToken() {
        val output = ByteArrayOutputStream()
        GZIPOutputStream(output).use { it.write("opaque".toByteArray()) }
        val encoded = Base64.getEncoder().encodeToString(output.toByteArray())
        val result = DahuaQrPayloadDecoder.decode("https://example.invalid/share?shareInfo=$encoded")
        assertEquals("GZIP", result?.sharePayloadFormat)
        assertEquals(output.size(), result?.sharePayloadByteLength)
    }

    @Test fun rejectsUnrelatedText() {
        assertNull(DahuaQrPayloadDecoder.decode("hello world"))
    }

    @Test fun genericDataAndContentFieldsAreNotMisclassifiedAsShareQr() {
        assertNull(DahuaQrPayloadDecoder.decode("""{"data":"ordinary-vendor-payload"}"""))
        assertNull(DahuaQrPayloadDecoder.decode("""{"content":"ordinary-vendor-payload"}"""))
        assertNull(DahuaQrPayloadDecoder.decode("""{"qrcode":"ordinary-vendor-payload"}"""))
    }

    @Test fun rejectsOversizedQrInputBeforeDecoding() {
        assertNull(DahuaQrPayloadDecoder.decode("x".repeat(16 * 1024 + 1)))
    }

    @Test fun boundsGzipExpansionFromSmallQrPayload() {
        val output = ByteArrayOutputStream()
        GZIPOutputStream(output).use { gzip ->
            val chunk = ByteArray(8192) { 'A'.code.toByte() }
            repeat(40) { gzip.write(chunk) } // 320 KiB, above the 256 KiB expansion limit.
        }
        val encoded = Base64.getEncoder().encodeToString(output.toByteArray())
        assertNull(DahuaQrPayloadDecoder.decode(encoded))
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

    @Test fun detectsExplicitDmssClientProfileSeparatelyFromQrKind() {
        val result = DahuaQrPayloadDecoder.decode(
            """{"source":"dmss","shareInfo":"opaque-token","sn":"ABC123456789012"}"""
        )
        assertEquals(DahuaQrPayloadDecoder.Kind.DEVICE_SHARE, result?.kind)
        assertEquals(DahuaQrPayloadDecoder.AppProfileHint.DMSS, result?.appProfileHint)
    }

    @Test fun detectsExplicitSmartPssClientProfile() {
        val result = DahuaQrPayloadDecoder.decode(
            """{"clientName":"SmartPSS","sn":"ABC123456789012"}"""
        )
        assertEquals(DahuaQrPayloadDecoder.AppProfileHint.SMARTPSS, result?.appProfileHint)
    }

    @Test fun leavesClientProfileUnknownWhenQrDoesNotEncodeItsOrigin() {
        val result = DahuaQrPayloadDecoder.decode(
            """{"sn":"ABC123456789012","shareInfo":"opaque-token"}"""
        )
        assertEquals(DahuaQrPayloadDecoder.AppProfileHint.UNKNOWN, result?.appProfileHint)
    }

    @Test fun keepsQrKindSeparateFromOriginatingAppProfile() {
        val local = DahuaQrPayloadDecoder.decode("""{"mode":"local","deviceId":"AABBCCDDEEFF"}""")
        assertEquals(DahuaQrPayloadDecoder.Kind.LOCAL_DEVICE, local?.kind)

        val dmss = DahuaQrPayloadDecoder.decode("""{"source":"dmss","deviceId":"AABBCCDDEEFF"}""")
        assertEquals(DahuaQrPayloadDecoder.Kind.DEVICE_ID, dmss?.kind)
        assertEquals(DahuaQrPayloadDecoder.AppProfileHint.DMSS, dmss?.appProfileHint)
    }


    @Test fun extractsDeviceCredentialsAndNetworkFieldsFromQrJson() {
        val result = DahuaQrPayloadDecoder.decode(
            """{"deviceInfo":{"serialNumber":"ABC123456789012","userName":"admin","pwd":"camera-pass","ip":"192.168.1.80","rtspPort":8554,"deviceType":"NVR","isCloud":false}}"""
        )
        assertEquals("ABC123456789012", result?.serial)
        assertEquals("admin", result?.username)
        assertEquals("camera-pass", result?.password)
        assertEquals("192.168.1.80", result?.host)
        assertEquals(8554, result?.port)
        assertEquals("NVR", result?.deviceType)
        assertEquals(false, result?.isCloud)
    }

    @Test fun recognizesOpaqueDeviceIdAndTemporaryPasswordSeparately() {
        val device = DahuaQrPayloadDecoder.decode("""{"deviceId":"AABBCCDDEEFF00112233"}""")
        assertEquals(DahuaQrPayloadDecoder.Kind.DEVICE_ID, device?.kind)
        assertEquals("AABBCCDDEEFF00112233", device?.deviceId)

        val temp = DahuaQrPayloadDecoder.decode("https://example.invalid/device?tempPassword=123456")
        assertEquals("123456", temp?.temporaryPassword)
        assertEquals(DahuaQrPayloadDecoder.Kind.TEMP_PASSWORD, temp?.kind)
    }

    @Test fun serialQrRoutePreservesExplicitAppProfileHint() {
        val payload = DahuaQrPayloadDecoder.decode(
            """{"source":"dmss","sn":"ABC123456789012"}"""
        )!!
        val camera = QrCameraParser.dahuaSerial(payload)
        assertEquals("ABC123456789012", camera?.serial)
        assertEquals(DahuaQrPayloadDecoder.AppProfileHint.DMSS, camera?.appProfileHint)
    }

    @Test fun serialQrRoutePreservesSmartPssProfileHint() {
        val payload = DahuaQrPayloadDecoder.decode(
            """{"clientName":"SmartPSS","sn":"ABC123456789012"}"""
        )!!
        val camera = QrCameraParser.dahuaSerial(payload)
        assertEquals(DahuaQrPayloadDecoder.AppProfileHint.SMARTPSS, camera?.appProfileHint)
    }
}
