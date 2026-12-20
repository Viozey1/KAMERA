from pathlib import Path
ROOT=Path("source/bulutkamera-work/app/src/main")
main=ROOT/"java/com/bulut/kamera/MainActivity.kt"
s=main.read_text(encoding="utf-8")
anchor='        menuButton("RTSP bağlantı testi", "IP kameranın RTSP yanıtını ve codec bilgisini ölç") { startActivity(android.content.Intent(this, RtspDiagnosticsActivity::class.java)) }'
if "OnvifPtzActivity::class.java" not in s:
    if anchor not in s: raise SystemExit("ONVIF menu anchor missing")
    s=s.replace(anchor,anchor+'\n        menuButton("ONVIF PTZ kontrolü", "Destekleyen kameraları yön ve zoom ile yönet") { startActivity(android.content.Intent(this, OnvifPtzActivity::class.java)) }',1)
main.write_text(s,encoding="utf-8")
activity=ROOT/"java/com/bulut/kamera/OnvifPtzActivity.kt"
code=r'''package com.bulut.kamera

import android.app.Activity
import android.os.Bundle
import android.view.Gravity
import android.widget.*
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors

/** Isolated experimental ONVIF PTZ controller. Uses WS-Security PasswordDigest. */
class OnvifPtzActivity : Activity() {
    private val worker=Executors.newSingleThreadExecutor()
    private lateinit var host:EditText
    private lateinit var port:EditText
    private lateinit var user:EditText
    private lateinit var pass:EditText
    private lateinit var status:TextView
    private var ptzUrl=""
    private var profileToken=""

    override fun onCreate(savedInstanceState:Bundle?) {
        super.onCreate(savedInstanceState)
        val d=resources.displayMetrics.density
        fun dp(v:Int)=(v*d).toInt()
        val root=LinearLayout(this).apply {
            orientation=LinearLayout.VERTICAL
            setPadding(dp(18),dp(18),dp(18),dp(18))
            setBackgroundColor(android.graphics.Color.rgb(11,62,145))
        }
        fun field(label:String,secret:Boolean=false,default:String=""):EditText {
            val e=EditText(this).apply {
                hint=label;setText(default);setSingleLine(true)
                setTextColor(-1);setHintTextColor(0xffdddddd.toInt())
                if(secret) inputType=android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD
            }
            root.addView(e,LinearLayout.LayoutParams(-1,dp(52)));return e
        }
        root.addView(TextView(this).apply { text="ONVIF PTZ KONTROLÜ";textSize=20f;setTextColor(-1) })
        root.addView(TextView(this).apply { text="Deneysel ekran. Kamera ONVIF PTZ ve kullanıcı yetkisi gerektirir.";setTextColor(0xffdceeff.toInt()) })
        host=field("Kamera IP / alan adı")
        port=field("HTTP portu",default="80")
        user=field("Kullanıcı adı",default="admin")
        pass=field("Şifre",true)
        status=TextView(this).apply { text="Önce kameraya bağlan.";setTextColor(-1);setPadding(0,dp(12),0,dp(12)) }
        root.addView(status)
        root.addView(Button(this).apply { text="ONVIF PTZ'ye bağlan";setOnClickListener { connectCamera() } })
        fun ctl(label:String,stop:Boolean=false,x:Float=0f,y:Float=0f,z:Float=0f)=Button(this).apply {
            text=label;setOnClickListener { move(stop,x,y,z) }
        }
        root.addView(ctl("▲",y=0.5f),LinearLayout.LayoutParams(dp(90),dp(52)).apply { gravity=Gravity.CENTER })
        val row=LinearLayout(this).apply { gravity=Gravity.CENTER }
        row.addView(ctl("◀",x=-0.5f),LinearLayout.LayoutParams(dp(90),dp(52)))
        row.addView(ctl("DUR",stop=true),LinearLayout.LayoutParams(dp(90),dp(52)))
        row.addView(ctl("▶",x=0.5f),LinearLayout.LayoutParams(dp(90),dp(52)))
        root.addView(row)
        root.addView(ctl("▼",y=-0.5f),LinearLayout.LayoutParams(dp(90),dp(52)).apply { gravity=Gravity.CENTER })
        val zoom=LinearLayout(this).apply { gravity=Gravity.CENTER }
        zoom.addView(ctl("ZOOM +",z=0.5f),LinearLayout.LayoutParams(dp(130),dp(50)))
        zoom.addView(ctl("ZOOM −",z=-0.5f),LinearLayout.LayoutParams(dp(130),dp(50)))
        root.addView(zoom)
        root.addView(Button(this).apply { text="Kapat";setOnClickListener { finish() } })
        setContentView(ScrollView(this).apply { addView(root) })
    }

    private fun connectCamera() {
        val h=host.text.toString().trim()
        val p=port.text.toString().toIntOrNull()?:80
        if(h.isBlank()||p !in 1..65535){status.text="IP adresi veya port geçersiz.";return}
        status.text="ONVIF servisleri aranıyor..."
        worker.execute {
            try {
                val base="http://"+h+":"+p
                val caps=soap(base+"/onvif/device_service","http://www.onvif.org/ver10/device/wsdl/GetCapabilities",
                    "<tds:GetCapabilities><tds:Category>All</tds:Category></tds:GetCapabilities>")
                val media=findAddress(caps,"Media")?:throw IllegalStateException("ONVIF Media servisi bulunamadı.")
                val ptz=findAddress(caps,"PTZ")?:throw IllegalStateException("Kamera PTZ servisi bildirmiyor.")
                val profiles=soap(media,"http://www.onvif.org/ver10/media/wsdl/GetProfiles","<trt:GetProfiles/>")
                val token=Regex("""<[^>]*Profile\b[^>]*token=["']([^"']+)["']""").find(profiles)?.groupValues?.get(1)
                    ?:throw IllegalStateException("Medya profili bulunamadı.")
                ptzUrl=ptz;profileToken=token
                runOnUiThread { status.text="Bağlandı. PTZ profili hazır: "+token }
            } catch(e:Exception) { runOnUiThread { status.text="ONVIF bağlantı hatası: "+(e.message?:e.javaClass.simpleName) } }
        }
    }

    private fun move(stop:Boolean,x:Float=0f,y:Float=0f,z:Float=0f) {
        if(ptzUrl.isBlank()||profileToken.isBlank()){status.text="Önce ONVIF PTZ bağlantısını kur.";return}
        worker.execute {
            try {
                val body=if(stop) "<tptz:Stop><tptz:ProfileToken>"+xml(profileToken)+"</tptz:ProfileToken><tptz:PanTilt>true</tptz:PanTilt><tptz:Zoom>true</tptz:Zoom></tptz:Stop>"
                else "<tptz:ContinuousMove><tptz:ProfileToken>"+xml(profileToken)+"</tptz:ProfileToken><tptz:Velocity><tt:PanTilt x=\""+x+"\" y=\""+y+"\"/><tt:Zoom x=\""+z+"\"/></tptz:Velocity><tptz:Timeout>PT1S</tptz:Timeout></tptz:ContinuousMove>"
                val action="http://www.onvif.org/ver20/ptz/wsdl/"+if(stop)"Stop" else "ContinuousMove"
                soap(ptzUrl,action,body)
                runOnUiThread { status.text=if(stop)"PTZ durduruldu." else "PTZ komutu gönderildi." }
            } catch(e:Exception) { runOnUiThread { status.text="PTZ komutu başarısız: "+(e.message?:e.javaClass.simpleName) } }
        }
    }

    private fun soap(endpoint:String,action:String,body:String):String {
        val nonce=ByteArray(16).also { java.security.SecureRandom().nextBytes(it) }
        val created=java.text.SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss'Z'",java.util.Locale.US).apply {
            timeZone=java.util.TimeZone.getTimeZone("UTC")
        }.format(java.util.Date())
        val secret=pass.text.toString().toByteArray(Charsets.UTF_8)
        val digestInput=nonce+created.toByteArray(Charsets.UTF_8)+secret
        val digest=android.util.Base64.encodeToString(
            java.security.MessageDigest.getInstance("SHA-1").digest(digestInput),
            android.util.Base64.NO_WRAP
        )
        val nonce64=android.util.Base64.encodeToString(nonce,android.util.Base64.NO_WRAP)
        val envelope="""<?xml version="1.0" encoding="UTF-8"?>
<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope" xmlns:tds="http://www.onvif.org/ver10/device/wsdl" xmlns:trt="http://www.onvif.org/ver10/media/wsdl" xmlns:tptz="http://www.onvif.org/ver20/ptz/wsdl" xmlns:tt="http://www.onvif.org/ver10/schema" xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd" xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">
<s:Header><wsse:Security><wsse:UsernameToken><wsse:Username>"""+xml(user.text.toString().trim())+"""</wsse:Username><wsse:Password Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordDigest">"""+digest+"""</wsse:Password><wsse:Nonce EncodingType="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-soap-message-security-1.0#Base64Binary">"""+nonce64+"""</wsse:Nonce><wsu:Created>"""+created+"""</wsu:Created></wsse:UsernameToken></wsse:Security></s:Header><s:Body>"""+body+"""</s:Body></s:Envelope>"""
        val c=URL(endpoint).openConnection() as HttpURLConnection
        try {
            c.requestMethod="POST";c.connectTimeout=5000;c.readTimeout=6000;c.doOutput=true
            c.setRequestProperty("Content-Type","application/soap+xml; charset=utf-8; action=\""+action+"\"")
            c.setRequestProperty("SOAPAction","\""+action+"\"")
            c.outputStream.use { it.write(envelope.toByteArray(Charsets.UTF_8)) }
            val responseCode=c.responseCode
            val stream=if(responseCode in 200..299)c.inputStream else c.errorStream
            val response=stream?.bufferedReader(Charsets.UTF_8)?.use { it.readText() }.orEmpty()
            if(responseCode !in 200..299) throw IllegalStateException("HTTP "+responseCode+"; kimlik doğrulama/ONVIF işlemi reddedildi.")
            return response
        } finally { c.disconnect() }
    }

    private fun findAddress(data:String,service:String):String? =
        Regex("""(?is)<[^>]*"""+service+"""[^>]*>.*?<[^>]*XAddr[^>]*>(.*?)</[^>]*XAddr>""")
            .find(data)?.groupValues?.get(1)?.trim()?.takeIf { it.startsWith("http://")||it.startsWith("https://") }

    private fun xml(v:String)=v.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace("\"","&quot;").replace("'","&apos;")
    override fun onDestroy(){worker.shutdownNow();super.onDestroy()}
}
'''
if activity.exists() and activity.read_text(encoding="utf-8")!=code: raise SystemExit("PTZ activity already exists with different content")
code=code.replace('host=field("Kamera IP / alan adı")','host=field("Kamera IP / alan adı",default=intent.getStringExtra("host") ?: "")')
code=code.replace('port=field("HTTP portu",default="80")','port=field("HTTP portu",default=intent.getStringExtra("port") ?: "80")')
code=code.replace('user=field("Kullanıcı adı",default="admin")','user=field("Kullanıcı adı",default=intent.getStringExtra("username") ?: "admin")')
code=code.replace('pass=field("Şifre",true)','pass=field("Şifre",true,intent.getStringExtra("password") ?: "")')
activity.write_text(code,encoding="utf-8")
manifest=ROOT/"AndroidManifest.xml"
m=manifest.read_text(encoding="utf-8")
entry='        <activity android:name=".RtspDiagnosticsActivity" android:exported="false" />'
if ".OnvifPtzActivity" not in m:
    if entry not in m: raise SystemExit("Manifest activity anchor missing")
    m=m.replace(entry,entry+'\n        <activity android:name=".OnvifPtzActivity" android:exported="false" />',1)
manifest.write_text(m,encoding="utf-8")
print("Added isolated experimental ONVIF PTZ controller.")
