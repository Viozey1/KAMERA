# Independent third Dahua engine — experimental
Baseline: Viozey1/KAMERA commit a5959b57ab50b3db722567404f7e8119baa1742f, existing MIT Blackjid-derived Go module (LICENSE and UPSTREAM.md retained). The existing two application routes remain unchanged.

This is an isolated native candidate, not a replacement claim. It retains the baseline authorized direct PTCP, UDP relay, TCP relay / TOU and Android loopback bridge. The new bounded ordered receiver accepts contiguous PTCP byte ranges, suppresses duplicates, holds future packets and repeats the last contiguous ACK for gaps. No authentication paths are changed. TCP relay framing is unchanged.

Validation: run go test -race ./... in this directory, including existing authorization and bridge tests and new ordered-receiver tests. CI also builds an Android ARM64 executable without assembling an APK.

Remaining gates before Android activation or removal of other motors: native CI success; verified authenticated direct/UDP/TCP connections; actual RTSP frame delivery (main/sub streams, multi-channel, H.264/H.265); supported hardware/firmware and physical recorder comparison; Android process lifecycle and route cache integration; busy-session recovery and outbound loss behavior. No claim that 403 is resolved. No device identifiers/passwords in logs or fixtures.
