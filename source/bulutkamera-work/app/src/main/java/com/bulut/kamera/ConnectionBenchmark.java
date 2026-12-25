package com.bulut.kamera;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/** Pure measurement logic. No free-form strings, camera identifiers, URLs or credentials. */
public final class ConnectionBenchmark {
    public static final long HOLD_MS = 20_000, MAX_GAP_MS = 5_000;
    public enum Route { DAHUA_AUTO_RTSP, DAHUA_AUTO_HTTP, DAHUA_UDP_RTSP, DAHUA_TCP_RTSP,
        IP_TCP, IP_UDP_PREFERRED, V380, XMEYE_HD, XMEYE_SD }
    public enum Transport { UNKNOWN, DIRECT, UDP, TCP, AUTO, RELAY, P2P }
    public enum Outcome { STABLE, NO_FRAME, STALLED, ERROR, AUTH_DENIED, CANCELLED, UNAVAILABLE }
    public static final class Trial {
        public final Route route;
        public final long start;
        public long connected = -1, first = -1, last = -1;
        public int samples;
        public int deviceType = -1, remotePort = -1;
        public enum Profile { UNKNOWN, DEFAULT, EASY4IP, SMARTPSS, DMSS }
        public Profile profile = Profile.UNKNOWN;
        public Transport observed = Transport.UNKNOWN;
        public Outcome outcome;
        public Trial(Route route, long start) { this.route = route; this.start = start; }
        public void connected(long now) { if (outcome == null && connected < 0) connected = now; }
        public void frame(long now) {
            if (outcome != null || now < start || (last >= 0 && now <= last)) return;
            if (first < 0) first = now;
            // A later frame cannot erase an already-observed prolonged freeze.
            if (last >= 0 && now - last > MAX_GAP_MS) { outcome = Outcome.STALLED; return; }
            last = now;
            samples++;
        }
        public Outcome evaluate(long now, long deadline) {
            if (outcome != null) return outcome;
            if (first < 0 && now >= deadline) outcome = Outcome.NO_FRAME;
            else if (first >= 0 && now - last > MAX_GAP_MS) outcome = Outcome.STALLED;
            else if (first >= 0 && now - first >= HOLD_MS && samples >= 2
                    && last - first >= HOLD_MS - MAX_GAP_MS) outcome = Outcome.STABLE;
            return outcome;
        }
        public void finish(Outcome reason) { if (outcome == null) outcome = reason; }
        public long firstMs() { return first < 0 ? -1 : first - start; }
        public long connectedMs() { return connected < 0 ? -1 : connected - start; }
    }
    private final List<Trial> results = new ArrayList<>();
    public void add(Trial trial) {
        if (trial.outcome == null) throw new IllegalArgumentException("Unfinished trial");
        if (!results.contains(trial)) results.add(trial);
    }
    public String report() {
        StringBuilder out = new StringBuilder("Bulut Kamera • bağlantı benchmark v1\n");
        out.append("STABLE = 20 sn gözlem, en fazla 5 sn örnek aralığı.\n");
        out.append("Bağlantı = Dahua tüneli hazır, diğerleri oynatıcı/SDK hazır. IP_UDP_PREFERRED TCP’ye dönebilir.\n");
        out.append("XMEye: örneklenmiş görüntü; sürekli kare ilerlemesi ve donma kesin ölçülemez.\n");
        for (Route route : Route.values()) {
            List<Long> first = new ArrayList<>();
            int total = 0, stable = 0, cancelled = 0, withFrame = 0;
            for (Trial t : results) if (t.route == route) {
                if (t.outcome == Outcome.CANCELLED) { cancelled++; continue; }
                total++;
                if (t.outcome == Outcome.STABLE) stable++;
                if (t.firstMs() >= 0) { first.add(t.firstMs()); withFrame++; }
            }
            if (total == 0 && cancelled == 0) continue;
            first.sort(Long::compareTo);
            out.append(String.format(Locale.US, "\n%s: %d/%d kararlı", route, stable, total));
            if (total > 0) out.append(String.format(Locale.US, " (%.0f%%)", stable * 100.0 / total));
            out.append(" | görüntü ").append(withFrame).append("/").append(total);
            if (!first.isEmpty()) {
                int mid = first.size() / 2;
                long median = first.size() % 2 == 0 ? (first.get(mid - 1) + first.get(mid)) / 2 : first.get(mid);
                out.append(" | ilk kare medyan ").append(median).append(" ms");
            }
            if (cancelled > 0) out.append(" | iptal ").append(cancelled);
            out.append('\n');
            for (Trial t : results) if (t.route == route) out.append("  ")
                .append(t.outcome).append(" | bağlantı ").append(ms(t.connectedMs()))
                .append(" | ilk kare ").append(ms(t.firstMs())).append(" | örnek ")
                .append(t.samples).append(" | gözlenen yol ").append(t.observed)
                .append(" | profil ").append(t.profile)
                .append(" | tip ").append(t.deviceType < 0 ? "?" : t.deviceType)
                .append(" | RTSP port ").append(t.remotePort < 0 ? "?" : t.remotePort).append('\n');
        }
        return out.toString();
    }
    private static String ms(long value) { return value < 0 ? "ölçülmedi" : value + " ms"; }
}
