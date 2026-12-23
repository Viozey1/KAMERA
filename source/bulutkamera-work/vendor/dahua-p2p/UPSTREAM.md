# Upstream and Android adapter

Source: https://github.com/blackjid/dahua-p2p

Pinned revision: `345f724f2b95f549f4725195c7d516e7b508c6aa` (MIT).

Go library, upstream executable, tests, README and license were copied from the pinned revision. Container/CI files were omitted. The Bulut Kamera changes are isolated in this module and the application manager.

- Android ARM64 PIE executable, `libdahuasecond.so`, same extracted native-library mechanism as dh-fwd.
- Direct Easy4IP, authenticated RandSalt negotiation only; missing authentication data or explicit 401/403 is terminal. No owner changes or authorization downgrade.
- One tunnel, loopback listeners 1554–1560 and 18080 (remote advertised RTSP port and HTTP 80 respectively). Cap seven RTSP listeners to reserve a realm for CGI, within upstream's default eight-realm capacity.
- Credentials arrive over stdin; structured status and numeric health counters only. Stdin EOF and process termination close the tunnel.
- The primary dh-fwd motor is still tried first. The second is attempted once after a known transport/protocol failure or outer timeout, never after authorization rejection. Successful second-engine selection is not persisted as a dh-fwd profile.
- Source review of ludufre/dahua-p2p at 31d9160b8c01bcb16cd7e34265e13ff4c9f30dec: package metadata declares MIT; relay handshake and ordered PTCP retransmission are present. Its relay handshake does not have the required authenticated RandSalt path; no relay code has been copied. Direct media only in this integration. Upstream detects loss/stalls and reports counters; reliable retransmission and ordered buffering require authenticated protocol testing and are not implemented in this adapter.
- Physical recorder tests for AB028/BG003, 16 KB Android device runtime and APK packaging/alignment remain required. Use the dedicated native/Kotlin validation workflow before an APK is assembled.
