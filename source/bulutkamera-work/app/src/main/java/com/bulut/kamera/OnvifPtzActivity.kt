package com.bulut.kamera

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
    private lateinit var presetSpinner:Spinner
    private val presets=mutableListOf<Pair<String,String>>()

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
        root.addView(TextView(this).apply { text="KAMERA PRESETLERİ";setTextColor(-1);setPadding(0,dp(14),0,dp(4)) })
        presetSpinner=Spinner(this)
        root.addView(presetSpinner,LinearLayout.LayoutParams(-1,dp(48)))
        val presetRow=LinearLayout(this).apply { gravity=Gravity.CENTER }
        presetRow.addView(Button(this).apply { text="Presetleri yenile";setOnClickListener { refreshPresets() } },LinearLayout.LayoutParams(0,dp(48),1f))
        presetRow.addView(Button(this).apply { text="Seçili konuma git";setOnClickListener { gotoPreset() } },LinearLayout.LayoutParams(0,dp(48),1f))
        root.addView(presetRow)
        root.addView(Button(this).apply { text="Bu konumu preset olarak kaydet";setOnClickListener { savePreset() } })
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
                runOnUiThread { status.text="Bağlandı. PTZ profili hazır: "+token; refreshPresets() }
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

    private fun refreshPresets() {
        if(ptzUrl.isBlank()||profileToken.isBlank()){status.text="Önce ONVIF PTZ bağlantısını kur.";return}
        worker.execute {
            try {
                val body="<tptz:GetPresets><tptz:ProfileToken>"+xml(profileToken)+"</tptz:ProfileToken></tptz:GetPresets>"
                val response=soap(ptzUrl,"http://www.onvif.org/ver20/ptz/wsdl/GetPresets",body)
                val found=mutableListOf<Pair<String,String>>()
                val regex=Regex("""(?is)<(?:[\w.-]+:)?Preset\b([^>]*)>(.*?)</(?:[\w.-]+:)?Preset>""")
                for(match in regex.findAll(response)) {
                    val token=Regex("""token=["']([^"']+)["']""").find(match.groupValues[1])?.groupValues?.get(1) ?: continue
                    val name=Regex("""(?is)<(?:[\w.-]+:)?Name[^>]*>(.*?)</(?:[\w.-]+:)?Name>""").find(match.groupValues[2])?.groupValues?.get(1)?.trim() ?: token
                    found.add(token to name)
                }
                runOnUiThread {
                    presets.clear();presets.addAll(found)
                    presetSpinner.adapter=ArrayAdapter(this,android.R.layout.simple_spinner_dropdown_item,presets.map { it.second })
                    status.text=if(found.isEmpty()) "Kamera preset bildirmedi." else found.size.toString()+" preset bulundu."
                }
            } catch(e:Exception) { runOnUiThread { status.text="Presetler alınamadı: "+(e.message?:e.javaClass.simpleName) } }
        }
    }

    private fun gotoPreset() {
        val selected=presets.getOrNull(presetSpinner.selectedItemPosition) ?: run { status.text="Önce presetleri yükle.";return }
        worker.execute {
            try {
                val body="<tptz:GotoPreset><tptz:ProfileToken>"+xml(profileToken)+"</tptz:ProfileToken><tptz:PresetToken>"+xml(selected.first)+"</tptz:PresetToken></tptz:GotoPreset>"
                soap(ptzUrl,"http://www.onvif.org/ver20/ptz/wsdl/GotoPreset",body)
                runOnUiThread { status.text="'"+selected.second+"' preset konumuna gidildi." }
            } catch(e:Exception) { runOnUiThread { status.text="Preset hareketi başarısız: "+(e.message?:e.javaClass.simpleName) } }
        }
    }

    private fun savePreset() {
        if(ptzUrl.isBlank()||profileToken.isBlank()){status.text="Önce ONVIF PTZ bağlantısını kur.";return}
        val input=EditText(this).apply { hint="Preset adı";setSingleLine(true) }
        android.app.AlertDialog.Builder(this, R.style.BulutDialog).setTitle("Mevcut konumu kaydet").setView(input)
            .setPositiveButton("Kaydet") { _,_ ->
                val name=input.text.toString().trim().ifBlank { "Bulut Preset" }
                worker.execute {
                    try {
                        val body="<tptz:SetPreset><tptz:ProfileToken>"+xml(profileToken)+"</tptz:ProfileToken><tptz:PresetName>"+xml(name)+"</tptz:PresetName></tptz:SetPreset>"
                        soap(ptzUrl,"http://www.onvif.org/ver20/ptz/wsdl/SetPreset",body)
                        runOnUiThread { status.text="'"+name+"' preset kaydedildi.";refreshPresets() }
                    } catch(e:Exception) { runOnUiThread { status.text="Preset kaydedilemedi: "+(e.message?:e.javaClass.simpleName) } }
                }
            }.setNegativeButton("Vazgeç",null).show()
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

    override fun onContentChanged() {
        super.onContentChanged()
        BulutVisualSystem.apply(this)
    }
}
