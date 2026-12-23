package com.bulut.kamera

import org.junit.Assert.*
import org.junit.Test

class XmeyePtzPolicyTest {
    @Test fun zoomConstantsMatch1744Sdk() {
        assertEquals(9, XmeyePtzCommand.ZOOM_IN.command)
        assertEquals(8, XmeyePtzCommand.ZOOM_OUT.command)
    }
    @Test fun eachMovementRequiresItsOwnConfirmedCapability() {
        for (command in XmeyePtzCommand.values())
            assertFalse(command.permitted(false, false, false))
        assertTrue(XmeyePtzCommand.LEFT.permitted(true, false, false))
        assertFalse(XmeyePtzCommand.UP.permitted(true, false, false))
        assertFalse(XmeyePtzCommand.ZOOM_IN.permitted(true, true, false))
        assertTrue(XmeyePtzCommand.ZOOM_OUT.permitted(false, false, true))
    }
}
