#!/usr/bin/env python3
"""Add TCP-to-UDP recovery only to the generic direct-IP RTSP path."""
from pathlib import Path

main = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
s = main.read_text(encoding="utf-8")
marker = "GENERIC_RTSP_UDP_FALLBACK_V1"
if marker in s:
    print("Generic RTSP UDP fallback already applied.")
    raise SystemExit(0)

old_var = "            var alternateStreamTried = false\n            var firstStreamError = \"\""
new_var = "            var alternateStreamTried = false\n            var directUdpTried = false // Generic IP/RTSP only; P2P remains TCP.\n            var firstStreamError = \"\""
if old_var not in s:
    raise SystemExit("Generic RTSP fallback variable anchor missing")
s = s.replace(old_var, new_var, 1)

old_listener = """                override fun onPlayerError(error: PlaybackException) {
                    if (channelRetryCount < 3 && (!p2p || alternateStreamTried)) {"""
new_listener = """                override fun onPlayerError(error: PlaybackException) {
                    // Some ordinary IP cameras reject interleaved RTP-over-TCP.
                    // Try UDP once for direct RTSP only; never change P2P transport.
                    if (!p2p && !directUdpTried) {
                        directUdpTried = true
                        loading.visibility = View.VISIBLE
                        errorOverlay.visibility = View.GONE
                        statusView.text = "Kanal ${channel.number}: TCP başarısız; UDP aktarımı deneniyor..."
                        val directUrl = buildRtspUrl(host, port, user, pass, channel.number, sub, pathOverride,
                            brandSpinner.selectedItem?.toString() ?: "Genel RTSP")
                        exo.setMediaSource(RtspMediaSource.Factory().setForceUseRtpTcp(false)
                            .createMediaSource(MediaItem.fromUri(directUrl)))
                        exo.prepare()
                        return
                    }
                    if (channelRetryCount < 3 && (!p2p || alternateStreamTried)) {"""
if old_listener not in s:
    raise SystemExit("RTSP player error callback anchor missing")
s = s.replace(old_listener, new_listener, 1)

old_retry = "                                exo.setMediaSource(RtspMediaSource.Factory().setForceUseRtpTcp(true)"
new_retry = "                                exo.setMediaSource(RtspMediaSource.Factory().setForceUseRtpTcp(!directUdpTried)"
if old_retry not in s:
    raise SystemExit("RTSP retry transport anchor missing")
s = s.replace(old_retry, new_retry, 1)

s += "\n// " + marker + "\n"
main.write_text(s, encoding="utf-8")
print("Added one-time TCP-to-UDP fallback for direct IP/RTSP only. P2P and XMEye paths are unchanged.")
