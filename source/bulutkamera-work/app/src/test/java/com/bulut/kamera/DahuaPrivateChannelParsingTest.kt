package com.bulut.kamera

import org.junit.Assert.*
import org.junit.Test

class DahuaPrivateChannelParsingTest {
    @Test fun readsOnlySuccessfulMatchingChannelTable() {
        val raw = """{"id":256,"result":true,"params":{"table":[{"Name":"Front"},{"Name":""}]}}"""
        assertEquals(listOf(DahuaChannelDiscovery.Channel(1,"Front"), DahuaChannelDiscovery.Channel(2,"Kanal 2")),
            DahuaChannelDiscovery.parsePrivateChannels(raw))
    }
    @Test fun rejectsWrongIdDenialAndMalformedTables() {
        for (raw in listOf(
            """{"id":512,"result":true,"params":{"table":[{"Name":"Front"}]}}""",
            """{"id":256,"result":false,"params":{"table":[{"Name":"Front"}]}}""",
            """{"id":256,"result":"true","params":{"table":[{"Name":"Front"}]}}""",
            """{"id":256,"result":true,"params":{"table":[]}}""",
            """{"id":256,"result":true,"params":{"table":[{}]}}""",
            "not-json"
        )) assertTrue(runCatching { DahuaChannelDiscovery.parsePrivateChannels(raw) }.isFailure)
    }
}
