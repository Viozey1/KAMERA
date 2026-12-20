# Safe additive camera improvements

This document records third-party ideas reviewed for Bulut Kamera and a safe integration order.
The QR scanner/decoder, Dahua P2P tunnel, and XMEye FunSDK/DVRIP implementation are protected:
do not rewrite, replace, refactor, or alter their behavior as part of these additions.

## Current implementation already present

The build workflow already contains:
- QR gallery selection, automatic registration, universal QR recognition, and FunSDK QR integration.
- Dahua/DMSS P2P bridge, channel discovery, startup speed/port detection, diagnostics, TextureView target, and RTSP re-entry recovery.
- XMEye FunSDK QR/connection patch.
- Generic RTSP profiles, up to nine RTSP streams, fullscreen channel playback, and player sizing fixes.
- A separate V380 TCP/H.264 engine.

Do not duplicate these features. The canonical Android source tree is `bulutkamera-work/`; the workflow copies it to `source/bulutkamera-work/` before applying patches.

## Additive opportunities (not yet integrated)

### 1. Generic RTSP health and latency diagnostics
Apply only to the generic IP/RTSP path after confirming it is not the P2P or XMEye playback path:
- Measure time-to-first-frame, buffering duration, reconnect count, and last successful frame time.
- Distinguish socket-connect, RTSP negotiation, decoder initialization, and first-frame failures.
- Offer transport selection/fallback (UDP then TCP, or TCP first for restrictive networks) per camera profile.
- Keep diagnostic exports free of passwords, UIDs, tokens, and session identifiers.

### 2. Adaptive stream profiles
For ordinary RTSP/ONVIF cameras, add a per-camera preferred profile:
- Low/baseline stream for multi-camera grid and previews.
- Main/high stream for fullscreen.
- User override and persisted preference.
- Never infer a manufacturer's URL or stream index without a discovered profile or explicit user input.

### 3. ONVIF capability and discovery improvements
For ONVIF-compatible cameras:
- Use WS-Discovery with bounded timeouts and deduplicate devices by stable endpoint identity.
- Read device/media capabilities before offering PTZ, profiles, or recording actions.
- Support ONVIF profile selection and RTSP URI retrieval rather than guessing paths.
- Keep discovery on the local network and make it user-triggered or clearly cancellable.

### 4. Generic RTSP player resilience
For non-protected RTSP sessions only:
- Use bounded exponential retry with jitter, cancellation when the viewer closes, and a visible retry state.
- Release a failed decoder/player before replacing its media source.
- Keep live-view buffers small but configurable; test on weak Wi-Fi before choosing defaults.
- Prefer hardware decoding, with a controlled software fallback only for known codec failures.

### 5. Optional camera controls
Add capability-gated controls for cameras that actually expose them:
- ONVIF PTZ, presets, and zoom.
- Two-way audio only when the camera and transport support it.
- Recording playback/export only when the device exposes a compatible API.
Do not show controls that a device has not advertised.

### 6. Optional local Xiongmai/DVRIP research track
The Icsee-android and dvrip-cam projects demonstrate useful DVRIP concepts (local discovery, session/keepalive handling, stream parsing, and camera sleep behavior). This is a separate future engine, not a patch to the existing XMEye implementation. It requires a dedicated opt-in device profile and real-device compatibility tests before shipping.

## Reference projects and license notes

| Project | Useful ideas | License / integration caution |
|---|---|---|
| [Icsee-android](https://github.com/voidnullvalue/Icsee-android) | Xiongmai DVRIP local control, session lifecycle, RTSP, diagnostics | MIT. Study protocol behavior; do not merge into the existing XMEye path. |
| [dvrip-cam](https://github.com/kwebmn/dvrip-cam) | DVRIP stream parsing, local controls, recordings, sleep/wake behavior | MIT. Targets particular battery-camera behavior; not universal XMEye support. |
| [EyeDock](https://github.com/csalcantaraBR/EyeDock) | ONVIF discovery and camera organization | MIT. Useful for generic ONVIF design. |
| [Onvif-App-Views](https://github.com/ilblogdicristiangallo/Onvif-App-Views) | ONVIF discovery, RTSP playback, multi-view | MIT. Compare architecture; avoid duplicating existing UI. |
| [icsee-p2p-camera-client](https://github.com/ddev-io/icsee-p2p-camera-client) | Cloud-ID flow, connection progress, quality switching, recording workflow | MIT. Python/desktop client; not Android-ready and not proof of all-model compatibility. |
| [icsee-ptz](https://github.com/dbuezas/icsee-ptz) | Capability-specific PTZ and camera controls | MIT. Home Assistant integration; protocol findings need device validation. |
| [RTSP Client Android](https://github.com/alexeyvasilyev/rtsp-client-android) | Alternative low-latency RTSP playback implementation | Apache-2.0. Compare against current Media3 player; low buffering can hurt weak networks. |
| [OpenIPC Decoder](https://github.com/OpenIPC/decoder) | Codec/transport handling and multi-camera ideas | Prosperity Public License 3.0. Do not copy code into this app without a separate license review. |
| [go2rtc](https://github.com/AlexxIT/go2rtc) | Optional protocol bridge for special local streams | Review its license and Android packaging before adoption; adds another runtime/service. |

## Integration rules

1. Keep the QR, P2P, and XMEye implementation files unchanged.
2. Add generic features in new isolated files/scripts and wire them only to the generic ONVIF/RTSP path.
3. No new paid service, cloud dependency, or account requirement.
4. Do not bundle third-party source until its license and notices are checked.
5. Build and run unit tests after each isolated change.
6. APK build success is not physical-camera compatibility proof. Test at least one camera per protocol/brand family before enabling a feature by default.

## Suggested order

1. Add generic RTSP first-frame and latency diagnostics.
2. Add generic RTSP transport and adaptive stream profiles.
3. Improve ONVIF discovery/capability handling.
4. Add capability-gated PTZ/audio/recording controls.
5. Keep local DVRIP as a separate experimental engine until real-device tests pass.

This file is a research and integration plan. It does not claim that these features have already been added to the APK.
