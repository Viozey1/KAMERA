package com.bulut.kamera

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class QrCameraParserTest {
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
