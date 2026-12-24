package com.bulut.kamera

import org.junit.Assert.*
import org.junit.Test

class ConnectionRouteMemoryTest {
    private val now = 2_000_000_000_000L
    private val route = SavedRoute("p2p", 1, 0, "dmss", "", 1554, "tcp", now, 0)

    @Test fun freshnessAndClockRollback() {
        assertTrue(ConnectionRouteMemory.isFresh(route, now))
        assertTrue(ConnectionRouteMemory.isFresh(route, now + ConnectionRouteMemory.MAX_AGE_MS - 1))
        assertFalse(ConnectionRouteMemory.isFresh(route, now + ConnectionRouteMemory.MAX_AGE_MS))
        assertFalse(ConnectionRouteMemory.isFresh(route, now - 1))
        assertFalse(ConnectionRouteMemory.isFresh(route.copy(verifiedAt = 0), now))
    }

    @Test fun twoFailuresDisableFastPathAndSuccessResetsIt() {
        val once = ConnectionRouteMemory.onFailure(route)
        val twice = ConnectionRouteMemory.onFailure(once)
        assertTrue(ConnectionRouteMemory.shouldUseFastPath(once, now))
        assertFalse(ConnectionRouteMemory.shouldUseFastPath(twice, now))
        val verified = ConnectionRouteMemory.onSuccess(twice, route.copy(p2pMode = 1), now + 1)
        assertEquals(0, verified.failCount)
        assertEquals(1, verified.p2pMode)
        assertEquals(now + 1, verified.verifiedAt)
        assertTrue(ConnectionRouteMemory.shouldUseFastPath(verified, now + 1))
        assertNull(ConnectionRouteMemory.invalidate())
    }

    @Test fun keyIsCredentialAndRouteSpecific() {
        fun key(pass: String, mode: Int = 0, count: Int = 9, serial: String = "SN123", user: String = "admin") =
            ConnectionRouteMemory.tunnelKey(serial, user, ConnectionRouteMemory.sha256(pass), 1, mode, count)
        val base = key("pw1")
        assertEquals(base, key("pw1", serial = "sn123"))
        assertNotEquals(base, key("pw2"))
        assertNotEquals(base, key("pw1", mode = 1))
        assertNotEquals(base, key("pw1", count = 4))
        assertNotEquals(base, key("pw1", serial = "SN456"))
        assertNotEquals(base, key("pw1", user = "viewer"))
    }

    @Test fun channelsRefreshAfter24Hours() {
        assertTrue(ConnectionRouteMemory.channelsStale(0, now))
        assertFalse(ConnectionRouteMemory.channelsStale(now, now))
        assertTrue(ConnectionRouteMemory.channelsStale(now, now + ConnectionRouteMemory.CHANNEL_MAX_AGE_MS))
        assertTrue(ConnectionRouteMemory.channelsStale(now, now - 1))
    }

    @Test fun onlyValidRoutesAreFast() {
        assertFalse(ConnectionRouteMemory.shouldUseFastPath(null, now))
        assertFalse(ConnectionRouteMemory.shouldUseFastPath(route.copy(p2pType = 2), now))
        assertFalse(ConnectionRouteMemory.shouldUseFastPath(route.copy(p2pMode = 3), now))
        assertFalse(ConnectionRouteMemory.shouldUseFastPath(route.copy(p2pApp = ""), now))
        val direct = route.copy(kind = "direct", rtspPort = 554, rtspPath = "/cam/realmonitor?channel=1&subtype=0", transport = "udp")
        assertTrue(ConnectionRouteMemory.shouldUseFastPath(direct, now))
        assertFalse(ConnectionRouteMemory.shouldUseFastPath(direct.copy(rtspPort = 0), now))
        assertFalse(ConnectionRouteMemory.shouldUseFastPath(direct.copy(rtspPath = "/user=admin_password=secret"), now))
        assertFalse(ConnectionRouteMemory.shouldUseFastPath(direct.copy(rtspPath = "/live?pass%77ord%3Dsecret"), now))
        assertFalse(ConnectionRouteMemory.shouldUseFastPath(direct.copy(transport = "unknown"), now))
    }

    @Test fun inferOnlyConfirmedModes() {
        assertEquals(0, ConnectionRouteMemory.effectiveP2pMode(0, "TCP relay attach failed"))
        assertEquals(1, ConnectionRouteMemory.effectiveP2pMode(0, "Relay path active — using on-demand BIND"))
        assertEquals(2, ConnectionRouteMemory.effectiveP2pMode(0, "TCP relay channel attached (fallback)"))
        assertEquals(0, ConnectionRouteMemory.effectiveP2pMode(1, "link switch: direct punch confirmed — pausing relay path"))
        assertEquals(0, ConnectionRouteMemory.effectiveP2pMode(0, "direct RTSP data path silent; switching to relay"))
    }

    @Test fun authorizationFailuresAreRecognized() {
        for (message in listOf("HTTP 403", "401 Unauthorized", "AUTHORIZATION_DENIED", "wrong password", "RTSP/1.0 401 Unauthorized", "DESCRIBE 401", "SETUP 403", "PLAY 401")) {
            assertTrue(message, ConnectionRouteMemory.authorizationDenied(message))
        }
        assertFalse(ConnectionRouteMemory.authorizationDenied("PTCP sync timeout; port 403"))
    }

    @Test fun profileDefaultsAndInvalidationAreIsolated() {
        val profile = CameraProfile("id", "Camera", host = "192.168.1.20")
        assertEquals(0L, profile.routeVerifiedAt)
        assertEquals(0L, profile.channelsFetchedAt)
        assertFalse(ConnectionRouteMemory.shouldUseFastPath(profile.savedRoute(), now))
        val learned = profile.copy(routeVerifiedAt = now, directPath = "/live", directTransport = "tcp")
        assertTrue(learned.sameConnection(profile.copy(name = "Other", isFavorite = true)))
        assertFalse(learned.sameConnection(profile.copy(host = "192.168.1.21")))
        assertFalse(learned.sameConnection(profile.copy(username = "viewer")))
        assertFalse(learned.sameConnection(profile.copy(rtspPort = 8554)))
        assertFalse(ConnectionRouteMemory.shouldUseFastPath(learned.clearRouteMemory().savedRoute(), now))
        assertFalse(profile.copy(brand = "XMEye").supportsRouteMemory())
    }
}
