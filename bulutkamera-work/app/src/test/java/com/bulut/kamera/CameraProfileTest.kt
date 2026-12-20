package com.bulut.kamera

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class CameraProfileTest {
    @Test
    fun profileDefaultsAreSuitableForRtspCamera() {
        val profile = CameraProfile(
            id = "cam-1",
            name = "Depo",
            host = "192.168.1.64"
        )
        assertEquals(554, profile.rtspPort)
        assertEquals(1, profile.channel)
        assertTrue(profile.useSubStream)
        assertFalse(profile.isFavorite)
    }

    @Test(expected = IllegalArgumentException::class)
    fun rejectsInvalidRtspPort() {
        CameraProfile(
            id = "cam-1",
            name = "Depo",
            host = "192.168.1.64",
            rtspPort = 70000
        )
    }
}
