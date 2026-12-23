package com.bulut.kamera

import com.sun.net.httpserver.HttpServer
import java.net.InetSocketAddress
import java.util.concurrent.atomic.AtomicInteger
import org.junit.Assert.*
import org.junit.Test

class DahuaChannelDiscoveryTest {
    @Test fun explicit403IsNotRetriedInP2pVerification() {
        val requests = AtomicInteger()
        val server = HttpServer.create(InetSocketAddress("127.0.0.1", 0), 0)
        server.createContext("/") { exchange ->
            requests.incrementAndGet()
            exchange.sendResponseHeaders(403, -1)
            exchange.close()
        }
        server.start()
        try {
            try {
                DahuaChannelDiscovery.fetch("127.0.0.1", server.address.port, "dummy", "dummy", true)
                fail("Expected explicit authorization denial")
            } catch (_: DahuaChannelDiscovery.AuthorizationDenied) { }
            assertEquals(1, requests.get())
        } finally { server.stop(0) }
    }

    @Test fun digestChallengeThen403IsTerminal() {
        val requests = AtomicInteger()
        val server = HttpServer.create(InetSocketAddress("127.0.0.1", 0), 0)
        server.createContext("/") { exchange ->
            val count = requests.incrementAndGet()
            if (count == 1) {
                exchange.responseHeaders.set("WWW-Authenticate", "Digest realm=\"test\", nonce=\"dummy\", qop=\"auth\"")
                exchange.sendResponseHeaders(401, -1)
            } else {
                exchange.sendResponseHeaders(403, -1)
            }
            exchange.close()
        }
        server.start()
        try {
            try {
                DahuaChannelDiscovery.fetch("127.0.0.1", server.address.port, "dummy", "dummy", true)
                fail("Expected explicit authorization denial")
            } catch (_: DahuaChannelDiscovery.AuthorizationDenied) { }
            assertEquals(2, requests.get())
        } finally { server.stop(0) }
    }
}
