package com.bulut.kamera

import android.content.Context
import android.net.wifi.WifiManager
import android.os.Handler
import android.os.Looper
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.net.URI
import java.util.concurrent.Executors

/** WS-Discovery Probe ile aynı Wi-Fi ağındaki ONVIF cihazlarını arar. */
object OnvifDiscovery {
    private const val MULTICAST_ADDRESS = "239.255.255.250"
    private const val PORT = 3702
    private val executor = Executors.newSingleThreadExecutor()
    private val main = Handler(Looper.getMainLooper())

    fun discover(context: Context, onResult: (List<String>, String?) -> Unit) {
        executor.execute {
            val found = linkedSetOf<String>()
            val wifi = context.applicationContext.getSystemService(Context.WIFI_SERVICE) as WifiManager
            val lock = wifi.createMulticastLock("bulut-kamera-onvif").apply { setReferenceCounted(false) }
            var error: String? = null
            try {
                lock.acquire()
                DatagramSocket().use { socket ->
                    socket.broadcast = true
                    socket.soTimeout = 650
                    val probe = """<?xml version="1.0" encoding="UTF-8"?>
<e:Envelope xmlns:e="http://www.w3.org/2003/05/soap-envelope" xmlns:w="http://schemas.xmlsoap.org/ws/2004/08/addressing" xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery" xmlns:dn="http://www.onvif.org/ver10/network/wsdl">
<e:Header><w:MessageID>urn:uuid:${java.util.UUID.randomUUID()}</w:MessageID><w:To>urn:schemas-xmlsoap-org:ws:2005:04:discovery</w:To><w:Action>http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</w:Action></e:Header>
<e:Body><d:Probe><d:Types>dn:NetworkVideoTransmitter</d:Types></d:Probe></e:Body></e:Envelope>""".trimIndent().toByteArray(Charsets.UTF_8)
                    val target = InetAddress.getByName(MULTICAST_ADDRESS)
                    socket.send(DatagramPacket(probe, probe.size, target, PORT))
                    val deadline = System.currentTimeMillis() + 4500
                    val buffer = ByteArray(16 * 1024)
                    while (System.currentTimeMillis() < deadline) {
                        try {
                            val packet = DatagramPacket(buffer, buffer.size)
                            socket.receive(packet)
                            val xml = String(packet.data, packet.offset, packet.length, Charsets.UTF_8)
                            val xaddrs = Regex("""(?i)<(?:[^:>]+:)?XAddrs[^>]*>(.*?)</(?:[^:>]+:)?XAddrs>""")
                                .find(xml)?.groupValues?.get(1)?.trim().orEmpty()
                            xaddrs.split(Regex("\\s+")).filter { it.isNotBlank() }.forEach { address ->
                                try {
                                    val uri = URI(address)
                                    val host = uri.host ?: packet.address.hostAddress
                                    if (host != null) found.add(host)
                                } catch (_: Exception) {
                                    found.add(packet.address.hostAddress ?: "")
                                }
                            }
                        } catch (_: java.net.SocketTimeoutException) {
                            // Cihaz yanıtı bekleniyor; toplam tarama süresi dolana kadar devam et.
                        }
                    }
                }
            } catch (e: Exception) {
                error = e.message ?: e.javaClass.simpleName
            } finally {
                if (lock.isHeld) lock.release()
            }
            main.post { onResult(found.filter { it.isNotBlank() }.toList(), error) }
        }
    }
}
