package com.bulut.kamera

import java.net.InetAddress
import java.net.ServerSocket
import java.util.concurrent.atomic.AtomicInteger
import java.util.concurrent.atomic.AtomicReference
import org.junit.Assert.*
import org.junit.Test

class DahuaChannelDiscoveryTest {
    // Only standard Java/Android socket APIs: no JDK-only HTTP server module.
    private fun withHttpReplies(replies: List<String>, test: (Int, AtomicInteger) -> Unit) {
        val requests = AtomicInteger()
        val server = ServerSocket(0, 8, InetAddress.getByName("127.0.0.1"))
        val failure = AtomicReference<Throwable?>()
        val worker = Thread {
            try {
                while (!server.isClosed) {
                    server.accept().use { client ->
                        client.soTimeout = 3000
                        val reader = client.getInputStream().bufferedReader(Charsets.US_ASCII)
                        while (true) {
                            val line = reader.readLine() ?: break
                            if (line.isEmpty()) break
                        }
                        val index = requests.getAndIncrement()
                        val reply = replies.getOrElse(index) { replies.last() }
                        client.getOutputStream().write(
                            (reply + "Content-Length: 0\r\nConnection: close\r\n\r\n").toByteArray(Charsets.US_ASCII)
                        )
                        client.getOutputStream().flush()
                    }
                }
            } catch (error: Throwable) {
                if (!server.isClosed) failure.set(error)
            }
        }.apply { isDaemon = true; start() }
        try {
            test(server.localPort, requests)
        } finally {
            server.close()
            worker.join(3000)
        }
        failure.get()?.let { throw AssertionError("Local HTTP server failed", it) }
    }

    @Test fun explicit403IsNotRetriedInP2pVerification() {
        withHttpReplies(listOf("HTTP/1.1 403 Forbidden\r\n")) { port, requests ->
            try {
                DahuaChannelDiscovery.fetch("127.0.0.1", port, "dummy", "dummy", true)
                fail("Expected explicit authorization denial")
            } catch (_: DahuaChannelDiscovery.AuthorizationDenied) { }
            assertEquals(1, requests.get())
        }
    }

    @Test fun digestChallengeThen403IsTerminal() {
        withHttpReplies(listOf(
            "HTTP/1.1 401 Unauthorized\r\nWWW-Authenticate: Digest realm=\"test\", nonce=\"dummy\", qop=\"auth\"\r\n",
            "HTTP/1.1 403 Forbidden\r\n"
        )) { port, requests ->
            try {
                DahuaChannelDiscovery.fetch("127.0.0.1", port, "dummy", "dummy", true)
                fail("Expected explicit authorization denial")
            } catch (_: DahuaChannelDiscovery.AuthorizationDenied) { }
            assertEquals(2, requests.get())
        }
    }
}
