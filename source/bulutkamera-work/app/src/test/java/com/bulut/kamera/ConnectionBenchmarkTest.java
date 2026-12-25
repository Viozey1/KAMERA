package com.bulut.kamera;

import org.junit.Test;
import static org.junit.Assert.*;

public class ConnectionBenchmarkTest {
    private ConnectionBenchmark.Trial trial(ConnectionBenchmark.Route route) {
        return new ConnectionBenchmark.Trial(route, 100);
    }
    @Test public void stableRequiresContinuingEvidence() {
        ConnectionBenchmark.Trial t = trial(ConnectionBenchmark.Route.DAHUA_AUTO_RTSP);
        t.connected(200);
        t.frame(500);
        assertNull(t.evaluate(500, 90_000));
        for (long i = 1500; i <= 20500; i += 1000) t.frame(i);
        assertEquals(ConnectionBenchmark.Outcome.STABLE, t.evaluate(20500, 90_000));
        assertEquals(400, t.firstMs());
        assertEquals(100, t.connectedMs());
    }
    @Test public void gapCannotBeErasedByLateFrame() {
        ConnectionBenchmark.Trial t = trial(ConnectionBenchmark.Route.IP_TCP);
        t.frame(200); t.frame(5301);
        assertEquals(ConnectionBenchmark.Outcome.STALLED, t.evaluate(5301, 90_000));
    }
    @Test public void noFrameTimesOut() {
        ConnectionBenchmark.Trial t = trial(ConnectionBenchmark.Route.IP_TCP);
        t.connected(200);
        assertEquals(ConnectionBenchmark.Outcome.NO_FRAME, t.evaluate(900, 900));
        assertEquals(-1, t.firstMs());
    }
    @Test public void authDenialIsTerminal() {
        ConnectionBenchmark.Trial t = trial(ConnectionBenchmark.Route.IP_TCP);
        t.finish(ConnectionBenchmark.Outcome.AUTH_DENIED);
        t.frame(200);
        assertEquals(0, t.samples);
        assertEquals(ConnectionBenchmark.Outcome.AUTH_DENIED, t.evaluate(300, 900));
    }
    @Test public void cancelledIsNotFailureAndDuplicateIsNotCounted() {
        ConnectionBenchmark b = new ConnectionBenchmark();
        ConnectionBenchmark.Trial t = trial(ConnectionBenchmark.Route.IP_TCP);
        t.finish(ConnectionBenchmark.Outcome.CANCELLED); b.add(t);
        ConnectionBenchmark.Trial f = trial(ConnectionBenchmark.Route.IP_TCP);
        f.finish(ConnectionBenchmark.Outcome.ERROR); b.add(f); b.add(f);
        assertTrue(b.report().contains("0/1 kararlı"));
        assertTrue(b.report().contains("iptal 1"));
    }
    @Test public void duplicateTimestampDoesNotCountAndMissingFramesStall() {
        ConnectionBenchmark.Trial t = trial(ConnectionBenchmark.Route.IP_TCP);
        t.frame(500); t.frame(500);
        assertEquals(1, t.samples);
        assertEquals(ConnectionBenchmark.Outcome.STALLED, t.evaluate(5501, 90000));
    }
}
