from pathlib import Path
p=Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/OnvifPtzActivity.kt")
s=p.read_text(encoding="utf-8")
s=s.replace('    private var profileToken=""','    private var profileToken=""\n    private lateinit var presetSpinner:Spinner\n    private val presets=mutableListOf<Pair<String,String>>()',1)
old="""        root.addView(zoom)
        root.addView(Button(this).apply { text="Kapat";setOnClickListener { finish() } })"""
new="""        root.addView(zoom)
        root.addView(TextView(this).apply { text="KAMERA PRESETLERİ";setTextColor(-1);setPadding(0,dp(14),0,dp(4)) })
        presetSpinner=Spinner(this)
        root.addView(presetSpinner,LinearLayout.LayoutParams(-1,dp(48)))
        val presetRow=LinearLayout(this).apply { gravity=Gravity.CENTER }
        presetRow.addView(Button(this).apply { text="Presetleri yenile";setOnClickListener { refreshPresets() } },LinearLayout.LayoutParams(0,dp(48),1f))
        presetRow.addView(Button(this).apply { text="Seçili konuma git";setOnClickListener { gotoPreset() } },LinearLayout.LayoutParams(0,dp(48),1f))
        root.addView(presetRow)
        root.addView(Button(this).apply { text="Bu konumu preset olarak kaydet";setOnClickListener { savePreset() } })
        root.addView(Button(this).apply { text="Kapat";setOnClickListener { finish() } })"""
if old not in s: raise SystemExit("Preset UI anchor missing")
s=s.replace(old,new,1)
s=s.replace('runOnUiThread { status.text="Bağlandı. PTZ profili hazır: "+token }','runOnUiThread { status.text="Bağlandı. PTZ profili hazır: "+token; refreshPresets() }',1)
anchor='    private fun soap(endpoint:String,action:String,body:String):String {'
methods="""    private fun refreshPresets() {
        if(ptzUrl.isBlank()||profileToken.isBlank()){status.text="Önce ONVIF PTZ bağlantısını kur.";return}
        worker.execute {
            try {
                val body="<tptz:GetPresets><tptz:ProfileToken>"+xml(profileToken)+"</tptz:ProfileToken></tptz:GetPresets>"
                val response=soap(ptzUrl,"http://www.onvif.org/ver20/ptz/wsdl/GetPresets",body)
                val found=mutableListOf<Pair<String,String>>()
                val regex=Regex("""(?is)<(?:[\\\\w.-]+:)?Preset\\\\b([^>]*)>(.*?)</(?:[\\\\w.-]+:)?Preset>""")
                for(match in regex.findAll(response)) {
                    val token=Regex("""token=["']([^"']+)["']""").find(match.groupValues[1])?.groupValues?.get(1) ?: continue
                    val name=Regex("""(?is)<(?:[\\\\w.-]+:)?Name[^>]*>(.*?)</(?:[\\\\w.-]+:)?Name>""").find(match.groupValues[2])?.groupValues?.get(1)?.trim() ?: token
                    found.add(token to name)
                }
                runOnUiThread {
                    presets.clear();presets.addAll(found)
                    presetSpinner.adapter=ArrayAdapter(this,android.R.layout.simple_spinner_dropdown_item,presets.map { it.second })
                    status.text=if(found.isEmpty()) "Kamera preset bildirmedi." else "\${found.size} preset bulundu."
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
        android.app.AlertDialog.Builder(this).setTitle("Mevcut konumu kaydet").setView(input)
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

"""
if anchor not in s: raise SystemExit("SOAP method anchor missing")
s=s.replace(anchor,methods+anchor,1)
p.write_text(s,encoding="utf-8")
print("Added ONVIF PTZ preset save/list/recall.")
