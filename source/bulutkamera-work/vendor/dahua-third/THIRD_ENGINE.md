# Unified Dahua P2P engine

The third engine is the single active Dahua transport used by the Android app. The second engine's Go source is already represented in this module: all 30 second-engine source files have counterparts here; 27 are byte-identical, while the third-engine versions add ordered receive handling, bounded retransmission, and the live video pipeline. The second engine is therefore not built into the APK.

The original `dh-fwd` engine remains in the repository as legacy/reference source, but the Android connection manager no longer selects it. Its relevant Dahua behaviors are carried by the unified engine as follows:

- SmartPSS and DMSS cloud profiles remain supported.
- Explicit Type-0 legacy channel negotiation and authenticated Type-1/RandSalt negotiation are selectable by the Android connection flow.
- Direct PTCP, UDP relay, and policy-authorized TCP relay paths remain in the third engine.
- Ordered PTCP receive, bounded outbound retransmission, tunnel health reporting, and optional process-level reconnect are handled by the unified path.
- UID/QR decoding remains in the Android parser and supplies the device identifier and profile hints to the unified connection flow.
- The third engine's RTSP-to-MPEG-TS video pipeline is used for Dahua playback; existing non-Dahua camera engines remain separate.

The legacy first engine also contains OEM cloud-family profiles for Amcrest and CP Plus. Those are not Dahua profiles and have not been ported into this Dahua-only engine. The first engine's exact in-place STUN re-punch implementation is also not copied byte-for-byte; the unified engine uses ordered retransmission plus a fresh handshake on reconnect instead.

## Validation status

Source changes and unit tests describe intended behavior; they do not prove compatibility with physical recorders. Hardware gates remain: authenticated Type-0/Type-1 connections, direct/UDP/TCP path selection, first-frame delivery for main/sub streams and multiple channels, H.264/H.265 decoding on target Android devices, and reconnect under controlled packet loss. No APK build or physical-camera test is claimed by this change.


## Android stream bridge capacity

The Android bridge exposes up to nine RTSP listener ports plus a separate HTTP control listener. This restores the former bridge's nine-stream port capacity; it does not guarantee that every recorder firmware grants ten simultaneous realms. The recorder's actual concurrent-session limit remains device-dependent and must be verified on hardware.


## Direct-path recovery

On a successful SmartPSS direct punch, the engine retains the exact inverted-STUN probe and the responding peer/local endpoints. If PTCP traffic goes silent, it re-sends that probe every four seconds after the 15-second silence threshold. A continuously silent direct path is rebuilt after 45 seconds; an active RTSP realm that uploads but receives no data is switched to the UDP-relay preference on the Android reconnect path. DMSS remains on its own direct/TCP-relay policy.
