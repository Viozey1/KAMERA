#!/usr/bin/env python3
from pathlib import Path

main = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
s = main.read_text(encoding="utf-8")
marker = "P2P_RTSP_REENTRY_RECOVERY_V1"
if marker in s:
    print("P2P RTSP re-entry recovery already applied.")
    raise SystemExit(0)

# A closed camera detail screen releases all ExoPlayer RTSP sessions but keeps
# the P2P process warm for a few minutes. Reusing that old forwarding process
# can leave a stale RTSP session/forwarder behind. Start a clean forwarder
# whenever a saved P2P camera is opened again.
old = '''        if (P2pTunnel.isReadyFor(serial)) {
            p2pActive = true
            if (cachedChannels.isNotEmpty()) startDahuaChannelGrid("127.0.0.1", P2pTunnel.LOCAL_PORT, user, pass, cachedChannels, sub, p2p = true)
            else discoverDahuaChannels("127.0.0.1", 18080, user, pass) { startDahuaChannelGrid("127.0.0.1", P2pTunnel.LOCAL_PORT, user, pass, discoveredDahuaChannels, sub, p2p = true) }
            return
        }
'''
if old not in s:
    raise SystemExit("P2P warm-tunnel reuse block not found; no change made.")

new = '''        // Re-entering a saved camera must not reuse RTSP forwarders from the
        // previous detail session. startTunnel -> P2pTunnel.start() stops the
        // previous process and opens a fresh set of local RTSP listeners.
'''
s = s.replace(old, new, 1)

# SOURCE_ERROR alone hides the useful nested IOException/RTSP response.
# Display the full exception cause chain in the existing per-channel overlay.
old_detail = '                    val detail = (error.message ?: error.cause?.message ?: error.errorCodeName).take(220)'
new_detail = '''                    val detail = generateSequence(error as Throwable?) { it.cause }
                        .take(5)
                        .map { cause ->
                            cause.javaClass.simpleName + (cause.message?.takeIf { it.isNotBlank() }?.let { ": $it" } ?: "")
                        }
                        .distinct()
                        .joinToString(" <- ")
                        .ifBlank { error.errorCodeName }
                        .take(500)'''
if old_detail not in s:
    raise SystemExit("RTSP error-detail anchor not found")
s = s.replace(old_detail, new_detail, 1)

# The single-player path also reports its nested RTSP cause instead of only
# SOURCE_ERROR, so a later log/screenshot contains actionable information.
old_single = '                statusView.text = "Hata: ${error.errorCodeName}. Seri no/IP, sifre ve ag erisimini kontrol edin."'
new_single = '''                val causeText = generateSequence(error as Throwable?) { it.cause }
                    .take(5)
                    .map { it.javaClass.simpleName + (it.message?.takeIf { message -> message.isNotBlank() }?.let { message -> ": $message" } ?: "") }
                    .distinct()
                    .joinToString(" <- ")
                statusView.text = "RTSP hata: ${error.errorCodeName}\\n${causeText.ifBlank { error.errorCodeName }}"'''
if old_single in s:
    s = s.replace(old_single, new_single, 1)

s += "\n// " + marker + "\n"
main.write_text(s, encoding="utf-8")
print("P2P camera re-entry now starts a clean RTSP forwarder; nested RTSP source errors are exposed.")
