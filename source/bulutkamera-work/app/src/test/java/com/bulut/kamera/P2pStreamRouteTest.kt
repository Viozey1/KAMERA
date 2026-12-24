package com.bulut.kamera

import org.junit.Assert.assertEquals
import org.junit.Test

class P2pStreamRouteTest {
    @Test
    fun dhFwdMapsEachChannelToItsOwnLocalPort() {
        val route = P2pStreamRoute.dhFwd(channelCount = 4)

        assertEquals(1554, route.rtspPortForChannelIndex(0))
        assertEquals(1555, route.rtspPortForChannelIndex(1))
        assertEquals(1556, route.rtspPortForChannelIndex(2))
        assertEquals(1557, route.rtspPortForChannelIndex(3))
    }

    @Test
    fun sharedPortRouteUsesOneLocalPortForEveryChannel() {
        val route = P2pStreamRoute.sharedPort(channelCount = 4, rtspPort = 1654)

        repeat(4) { index ->
            assertEquals(1654, route.rtspPortForChannelIndex(index))
        }
    }

    @Test(expected = IllegalArgumentException::class)
    fun rejectsChannelIndexOutsideRoute() {
        P2pStreamRoute.dhFwd(channelCount = 2).rtspPortForChannelIndex(2)
    }

    @Test(expected = IllegalArgumentException::class)
    fun rejectsDedicatedPortRangeOverflow() {
        P2pStreamRoute.dhFwd(channelCount = 2, firstRtspPort = 65535)
    }
}
