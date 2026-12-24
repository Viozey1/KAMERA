# Independent third Dahua engine — experimental
Baseline: Viozey1/KAMERA commit a5959b57ab50b3db722567404f7e8119baa1742f, existing MIT Blackjid-derived Go module (LICENSE and UPSTREAM.md retained). Original engine sources remain unchanged.

The candidate retains the authorized direct PTCP, UDP relay, TCP relay / TOU and Android loopback bridge. Bounded ordered reception suppresses duplicates, buffers future packets and ACKs only contiguous bytes. The outbound queue retains original byte offsets and packet IDs, retries with fresh message IDs and current ACKs, and closes on an exhausted retry budget. TCP relay framing and handshake credentials are unchanged. Android selects the third motor only for eligible connectivity failures (including no rendered frame), never after explicit authorization rejection. The successful path is cached only after a real rendered frame, not after local TCP listen readiness.

Validation: go test -race ./..., existing authorization/bridge tests, ordered receiver and outbound queue tests, Kotlin route/policy tests and Android ARM64 native executable alignment. No APK assembly on automatic CI.

Remaining hardware gates: authenticated direct/UDP/TCP connections on real devices; main/sub stream and multi-channel first-frame delivery; H.264/H.265 playback on target hardware; controlled loss and reconnect measurements; busy-session recovery and legacy device support. The candidate is not verified as a comprehensive replacement until these gates pass. No claim that HTTP 403 is solved. No device secrets in logs or fixtures.
