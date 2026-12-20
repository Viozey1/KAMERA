package com.bulut.kamera

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.io.ByteArrayInputStream

class DvripProtocolTest {
    @Test fun emptyPasswordSofiaHashMatchesDocumentedVector() {
        assertEquals("tlJwpbo6", SofiaHash.hash(""))
    }

    @Test fun frameRoundTripsLittleEndianHeaderAndPayload() {
        val bytes = DvripFrame.encode(1001, 0x1b, 7, "{\"Ret\":100}")
        val packet = DvripFrame.read(ByteArrayInputStream(bytes))
        assertEquals(1001, packet.messageId)
        assertEquals(0x1bL, packet.sessionId)
        assertEquals(7L, packet.sequence)
        assertEquals("{\"Ret\":100}\n\u0000", packet.payload)
    }

    @Test fun rejectsInvalidMagic() {
        val bytes = DvripFrame.encode(1001, 0, 0, "{}")
        bytes[0] = 0
        assertThrows(IllegalArgumentException::class.java) { DvripFrame.read(ByteArrayInputStream(bytes)) }
    }
}
