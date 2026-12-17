#!/usr/bin/env python3
from pathlib import Path

ROOT = Path("source/bulutkamera-work")
MAIN = ROOT / "app/src/main/java/com/bulut/kamera/MainActivity.kt"
s = MAIN.read_text(encoding="utf-8")

MARKER = "P2P_FINISH_AND_BOTTOM_NAV_V1"
if MARKER in s:
    raise SystemExit("Final P2P/UI correction already applied")

def rep(old, new, count=1):
    global s
    if old not in s:
        raise SystemExit("Final correction anchor missing: " + old[:180])
    s = s.replace(old, new, count)

rep("""        val streams = channels.ifEmpty { listOf(DahuaChannelDiscovery.Channel(1, "Kanal 1")) }
            .take(remoteUiSettings.maxChannels)""",
"""        val maxGridStreams = if (p2p) {
            P2pTunnel.activeRtspPortCount().coerceAtLeast(1)
        } else remoteUiSettings.maxChannels
        val streams = channels.ifEmpty { listOf(DahuaChannelDiscovery.Channel(1, "Kanal 1")) }
            .take(minOf(remoteUiSettings.maxChannels, maxGridStreams))""")
rep('''        statusView.text = "\${streams.size} kanal bulundu. \${capacity} bölmeli görünüm hazır."''',
'''        statusView.text = "\${streams.size} kanal bulundu. \${capacity} bölmeli görünüm hazır." +
            if (p2p) "\\n\${P2pTunnel.portStatus()}" else ""''')

rep("""                            val winner = P2pTunnel.detectedAppProfile()
                            if (winner.isNotBlank()) cameraRepository.upsert(profile.copy(p2pApp = winner))""",
"""                            val winner = P2pTunnel.detectedAppProfile()
                            cameraRepository.upsert(profile.copy(
                                p2pType = deviceType,
                                p2pMode = if (tcpRelay) 2 else if (relay) 1 else 0,
                                p2pApp = winner.ifBlank { profile.p2pApp }
                            ))""")

rep('''        val port=EditText(this).apply { hint="RTSP portu"; setText("554"); inputType=InputType.TYPE_CLASS_NUMBER }
        val path=EditText(this).apply { hint="RTSP yolu"; setText("/cam/realmonitor?channel=1&subtype=0") }''',
'''        val port=EditText(this).apply { hint="RTSP portu"; setText("554"); inputType=InputType.TYPE_CLASS_NUMBER }
        val httpPortField=EditText(this).apply { hint="HTTP portu (ONVIF / kanal keşfi)"; setText("80"); inputType=InputType.TYPE_CLASS_NUMBER }
        val path=EditText(this).apply { hint="RTSP yolu"; setText("/cam/realmonitor?channel=1&subtype=0") }''')
rep('''        listOf(name,host,port,path,channel,user,pass,sub).forEach { box.addView(it) }''',
'''        listOf(name,host,port,httpPortField,path,channel,user,pass,sub).forEach { box.addView(it) }''')
rep('''            val p=port.text.toString().toIntOrNull()
            val ch=channel.text.toString().toIntOrNull()''',
'''            val p=port.text.toString().toIntOrNull()
            val httpPort=httpPortField.text.toString().toIntOrNull()
            val ch=channel.text.toString().toIntOrNull()''')
rep('''            if(address.isBlank() || p == null || p !in 1..65535 || ch == null || ch !in 1..256 || u.isBlank() || pw.isBlank() || rtsp.isBlank()) {
                info.text="IP, geçerli port/kanal, RTSP yolu, kullanıcı adı ve şifreyi kontrol et."; return@setOnClickListener
            }''',
'''            if(address.isBlank() || p == null || p !in 1..65535 || httpPort == null || httpPort !in 1..65535 || ch == null || ch !in 1..256 || u.isBlank() || pw.isBlank() || rtsp.isBlank()) {
                info.text="IP, geçerli RTSP/HTTP portu ve kanal, RTSP yolu, kullanıcı adı ve şifreyi kontrol et."; return@setOnClickListener
            }''')
rep('''                    host=address, rtspPort=p!!, rtspPath=rtsp, channel=ch!!,
                    username=u, useSubStream=sub.isChecked, isP2p=false''',
'''                    host=address, rtspPort=p!!, rtspPath=rtsp, channel=ch!!,
                    username=u, useSubStream=sub.isChecked, isP2p=false, httpPort=httpPort!!''')

rep('''        screen.addView(mainNavBar,FrameLayout.LayoutParams((236*density).toInt(),(70*density).toInt(),android.view.Gravity.TOP or android.view.Gravity.CENTER_HORIZONTAL).apply {
            topMargin=(80*density).toInt()
        })''',
'''        screen.addView(mainNavBar,FrameLayout.LayoutParams((236*density).toInt(),(70*density).toInt(),android.view.Gravity.BOTTOM or android.view.Gravity.CENTER_HORIZONTAL).apply {
            bottomMargin=(14*density).toInt()
        })''')
rep('''        screen.addView(homeScroll, FrameLayout.LayoutParams(-1,-1).apply {
            topMargin=(160*density).toInt(); bottomMargin=(24*density).toInt(); rightMargin=(10*density).toInt()
        })''',
'''        screen.addView(homeScroll, FrameLayout.LayoutParams(-1,-1).apply {
            topMargin=(78*density).toInt(); bottomMargin=(102*density).toInt(); rightMargin=(10*density).toInt()
        })''')
rep('''lp.topMargin = (160*density).toInt() + y''',
'''lp.topMargin = (78*density).toInt() + y''')
rep('''rightMargin=(7*density).toInt(); topMargin=(164*density).toInt()''',
'''rightMargin=(7*density).toInt(); topMargin=(82*density).toInt()''')
rep('''screen.addView(emptyHomeView, FrameLayout.LayoutParams((270*density).toInt(),-2,android.view.Gravity.CENTER).apply { topMargin=(160*density).toInt(); bottomMargin=(24*density).toInt() })''',
'''screen.addView(emptyHomeView, FrameLayout.LayoutParams((270*density).toInt(),-2,android.view.Gravity.CENTER).apply { topMargin=(78*density).toInt(); bottomMargin=(102*density).toInt() })''')
rep('''            topMargin=(160*density).toInt(); bottomMargin=(24*density).toInt()
        })
        mainNavBar = LinearLayout(this).apply {''',
'''            topMargin=(78*density).toInt(); bottomMargin=(102*density).toInt()
        })
        mainNavBar = LinearLayout(this).apply {''')
rep('''        fabParams.bottomMargin=(22*density).toInt(); fab.layoutParams=fabParams''',
'''        fabParams.bottomMargin=(100*density).toInt(); fab.layoutParams=fabParams''')

s += "\n// " + MARKER + "\n"
MAIN.write_text(s, encoding="utf-8")
print("Applied final P2P port/channel, winning-profile persistence, configurable HTTP port, and bottom navigation corrections.")
