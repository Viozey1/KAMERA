package com.bulut.kamera

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class QrCameraParserTest {
    @Test
    fun dahuaDmssShareJsonUsesIpAsP2pSerialOnlyWithDahuaSignature() {
        val raw = """{"name":"Alara optik","ip":"8M07F8APAZ8C15A","port":37777,"channel":4,"type":0}"""
        val parsed = QrCameraParser.parseDahuaSharePayload(raw)
        assertTrue(parsed is QrCamera.DahuaShare)
        parsed as QrCamera.DahuaShare
        assertEquals("8M07F8APAZ8C15A", parsed.serial)
        assertEquals("Alara optik", parsed.name)
        assertEquals(37777, parsed.port)
        assertEquals(4, parsed.channels)
    }

    @Test
    fun arbitraryJsonIpUidIsNotAssumedToBeDahua() {
        val raw = """{"name":"Other device","ip":"8M07F8APAZ8C15A","port":554,"channel":4}"""
        assertTrue(QrCameraParser.parseDahuaSharePayload(raw) == null)
    }

    @Test
    fun fifteenCharacterUidIsNotAssumedToBeDahua() {
        val parsed = QrCameraParser.classifyJsonDeviceId("uid", "8M07F8APAZ8C15A")
        assertTrue(parsed is QrCamera.Did)
        assertEquals("8M07F8APAZ8C15A", (parsed as QrCamera.Did).did)
    }

    @Test
    fun explicitDahuaSerialFieldKeepsDahuaShortcut() {
        val parsed = QrCameraParser.classifyJsonDeviceId("sn", "8M07F8APAZ8C15A")
        assertTrue(parsed is QrCamera.DahuaSerial)
        assertEquals("8M07F8APAZ8C15A", (parsed as QrCamera.DahuaSerial).serial)
    }

    @Test
    fun genericDeviceIdRemainsGenericEvenWhenFifteenCharactersLong() {
        val parsed = QrCameraParser.classifyJsonDeviceId("deviceid", "8M07F8APAZ8C15A")
        assertTrue(parsed is QrCamera.Did)
    }
}
