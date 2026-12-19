from pathlib import Path
root=Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera")
p=root/"CameraProfile.kt"; s=p.read_text()
if "val isP2p: Boolean" not in s:
 s=s.replace('    val isFavorite: Boolean = false\n','    val isFavorite: Boolean = false,\n    val isP2p: Boolean = false,\n    val serialNumber: String = "",\n    val relay: Boolean = false\n',1); p.write_text(s)
p=root/"CameraRepository.kt"; s=p.read_text()
if '.put("isP2p", profile.isP2p)' not in s:
 s=s.replace('.put("isFavorite", profile.isFavorite))','.put("isFavorite", profile.isFavorite)\n                .put("isP2p", profile.isP2p)\n                .put("serialNumber", profile.serialNumber)\n                .put("relay", profile.relay))',1)
 s=s.replace('        isFavorite = optBoolean("isFavorite", false)\n','        isFavorite = optBoolean("isFavorite", false),\n        isP2p = optBoolean("isP2p", false),\n        serialNumber = optString("serialNumber", ""),\n        relay = optBoolean("relay", false)\n',1)
 p.write_text(s)
p=root/"MainActivity.kt"; s=p.read_text()
for imp,anchor in [
 ('import android.app.Dialog\n','import android.app.PendingIntent\n'),
 ('import android.widget.FrameLayout\n','import android.widget.GridLayout\n'),
 ('import android.widget.PopupMenu\n','import android.widget.LinearLayout\n'),
 ('import android.graphics.Color\nimport android.graphics.drawable.GradientDrawable\n','import android.view.View\n')]:
 if imp.splitlines()[0] not in s: s=s.replace(anchor,anchor+imp,1)
old='        setContentView(ScrollView(this).apply { addView(root) })'
new='''        val screen = FrameLayout(this)
        screen.addView(ScrollView(this).apply { addView(root) }, FrameLayout.LayoutParams(-1,-1))
        val fab = TextView(this).apply {
            text = "+"; textSize = 42f; gravity = android.view.Gravity.CENTER
            setTextColor(Color.WHITE)
            background = GradientDrawable().apply { shape=GradientDrawable.OVAL; setColor(Color.rgb(35,112,220)) }
            elevation = 10f * resources.displayMetrics.density
            setOnClickListener { showBulutAddMenu(this) }
        }
        val size=(72*resources.displayMetrics.density).toInt()
        screen.addView(fab,FrameLayout.LayoutParams(size,size,android.view.Gravity.BOTTOM or android.view.Gravity.END).apply {
            val m=(18*resources.displayMetrics.density).toInt(); setMargins(m,m,m,m)
        })
        // Manual add fields are now available only from the floating + menu.
        listOf<View>(modeGroup, serialInput, relayCheck, cameraNameInput, brandSpinner,
            hostInput, portInput, rtspPathInput, channelSpinner, channelInput,
            userInput, passInput, subCheck).forEach { it.visibility = View.GONE }
        setContentView(screen)'''
if old in s: s=s.replace(old,new,1)
elif 'showAddCameraScreen()' not in s: raise SystemExit("setContentView anchor missing")
old='''                setOnClickListener {
                    modeGroup.check(modeDirect.id)
                    cameraNameInput.setText(profile.name)
                    brandSpinner.setSelection(CAMERA_BRANDS.indexOf(profile.brand).coerceAtLeast(0))
                    hostInput.setText(profile.host)
                    portInput.setText(profile.rtspPort.toString())
                    rtspPathInput.setText(profile.rtspPath)
                    channelInput.setText(profile.channel.toString())
                    userInput.setText(profile.username)
                    passInput.setText(cameraRepository.readPassword(profile.id))
                    subCheck.isChecked = profile.useSubStream
                    statusView.text = "Kamera profili yüklendi: ${profile.name}"
                }'''
new='''                setOnClickListener {
                    cameraNameInput.setText(profile.name); userInput.setText(profile.username)
                    passInput.setText(cameraRepository.readPassword(profile.id)); subCheck.isChecked=profile.useSubStream
                    if(profile.isP2p) {
                        modeGroup.check(modeP2p.id); serialInput.setText(profile.serialNumber); relayCheck.isChecked=profile.relay
                    } else {
                        modeGroup.check(modeDirect.id); brandSpinner.setSelection(CAMERA_BRANDS.indexOf(profile.brand).coerceAtLeast(0))
                        hostInput.setText(profile.host); portInput.setText(profile.rtspPort.toString())
                        rtspPathInput.setText(profile.rtspPath); channelInput.setText(profile.channel.toString())
                    }
                    statusView.text="Kamera profili yüklendi: ${profile.name}. Bağlan düğmesine dokun."
                }'''
if old in s: s=s.replace(old,new,1)
elif 'if(profile.isP2p)' not in s: raise SystemExit("saved profile click anchor missing")
anchor='    private fun saveCameraProfile() {'
methods=r'''    private fun showBulutAddMenu(anchor: View) {
        val d = Dialog(this)
        val pad = (20 * resources.displayMetrics.density).toInt()
        val panel = LinearLayout(this).apply {
            orientation = 1
            setPadding(pad, pad, pad, pad)
            background = GradientDrawable(GradientDrawable.Orientation.TL_BR,
                intArrayOf(Color.rgb(11,62,145), Color.rgb(18,101,197), Color.rgb(67,165,238))
            ).apply { cornerRadius = 28f * resources.displayMetrics.density }
        }
        panel.addView(TextView(this).apply {
            text = "Kamera ekle"; textSize = 20f; setTextColor(Color.WHITE)
            setPadding(4, 0, 4, pad / 2)
        })
        fun menuButton(label: String, detail: String, action: () -> Unit) {
            // Menu option is a standard BulutTheme button; this function only supplies content and behavior.
            val item = Button(this).apply {
                val content = android.text.SpannableString("$label\n$detail")
                val detailStart = label.length + 1
                content.setSpan(
                    android.text.style.RelativeSizeSpan(0.72f),
                    detailStart, content.length,
                    android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE
                )
                content.setSpan(
                    android.text.style.ForegroundColorSpan(
                        androidx.core.content.ContextCompat.getColor(this@MainActivity, R.color.bulut_ref_detail)
                    ),
                    detailStart, content.length,
                    android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE
                )
                text = content
                isAllCaps = false
                gravity = android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL
                textAlignment = View.TEXT_ALIGNMENT_VIEW_START
                isClickable = true
                isFocusable = true
                setOnClickListener {
                    d.dismiss()
                    action()
                }
                BulutTheme.styleButton(this)
            }
            val lp = LinearLayout.LayoutParams(-1, -2)
            lp.bottomMargin = pad / 2
            panel.addView(item, lp)
        }
        menuButton("IP ile ekle", "Yerel ağ veya RTSP bağlantısı") { showAddCameraIpScreen() }
        menuButton("P2P ile ekle", "Seri numarasıyla uzaktan bağlantı") { showAddCameraP2pScreen() }
        panel.addView(TextView(this).apply {
            text="Vazgeç"; textSize=14f; gravity=android.view.Gravity.CENTER
            setTextColor(Color.WHITE); setPadding(0,pad/3,0,0); setOnClickListener { d.dismiss() }
        })
        d.setContentView(panel)
        d.window?.setBackgroundDrawableResource(android.R.color.transparent)
        d.show()
        d.window?.setBackgroundDrawableResource(android.R.color.transparent)
        d.window?.setLayout((resources.displayMetrics.widthPixels * 0.86f).toInt(), -2)
        d.window?.setGravity(android.view.Gravity.BOTTOM or android.view.Gravity.CENTER_HORIZONTAL)
        d.window?.attributes = d.window?.attributes?.apply { y=(18*resources.displayMetrics.density).toInt() }
    }

    private fun showAddCameraScreen() {
        android.app.AlertDialog.Builder(this)
            .setTitle("Kamera türünü seç")
            .setItems(arrayOf("IP ile ekle", "P2P ile ekle")) { _, which ->
                if (which == 0) showAddCameraIpScreen() else showAddCameraP2pScreen()
            }
            .setNegativeButton("İptal", null)
            .show()
    }

    private fun showAddCameraIpScreen() {
        val d=Dialog(this); val pad=(22*resources.displayMetrics.density).toInt()
        val box=LinearLayout(this).apply { orientation=1; setPadding(pad,pad,pad,pad); setBackgroundColor(Color.WHITE) }
        box.addView(TextView(this).apply { text="IP kamera ekle"; textSize=24f; setTextColor(Color.BLACK) })
        val name=EditText(this).apply { hint="Cihaz adı" }
        val host=EditText(this).apply { hint="IP adresi veya alan adı"; inputType=InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS }
        val port=EditText(this).apply { hint="RTSP portu"; setText("554"); inputType=InputType.TYPE_CLASS_NUMBER }
        val path=EditText(this).apply { hint="RTSP yolu"; setText("/cam/realmonitor?channel=1&subtype=0") }
        val channel=EditText(this).apply { hint="Kanal"; setText("1"); inputType=InputType.TYPE_CLASS_NUMBER }
        val user=EditText(this).apply { hint="Kullanıcı adı"; setText("admin") }
        val pass=EditText(this).apply { hint="Şifre"; inputType=InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD }
        val sub=CheckBox(this).apply { text="Alt akışı kullan" }
        listOf(name,host,port,path,channel,user,pass,sub).forEach { box.addView(it) }
        val info=TextView(this).apply { text="Kamera aynı ağdaysa yerel IP adresini girebilirsin."; setPadding(0,pad,0,pad) }
        box.addView(info)
        val save=Button(this).apply { text="Kaydet" }; box.addView(save)
        box.addView(Button(this).apply { text="Vazgeç"; setOnClickListener { d.dismiss() } })
        d.setContentView(ScrollView(this).apply { addView(box) }); d.show(); d.window?.setLayout(-1,-1)
        save.setOnClickListener {
            val address=host.text.toString().trim()
            val p=port.text.toString().toIntOrNull()
            val ch=channel.text.toString().toIntOrNull()
            val u=user.text.toString().trim(); val pw=pass.text.toString()
            val rtsp=path.text.toString().trim()
            if(address.isBlank() || p == null || p !in 1..65535 || ch == null || ch !in 1..256 || u.isBlank() || pw.isBlank() || rtsp.isBlank()) {
                info.text="IP, geçerli port/kanal, RTSP yolu, kullanıcı adı ve şifreyi kontrol et."; return@setOnClickListener
            }
            fun saveProfile(deviceName:String) {
                save.isEnabled=false; save.text="Kaydediliyor..."
                val profile=CameraProfile(
                    id=java.util.UUID.randomUUID().toString(), name=deviceName, brand="Dahua / Imou",
                    host=address, rtspPort=p!!, rtspPath=rtsp, channel=ch!!,
                    username=u, useSubStream=sub.isChecked, isP2p=false
                )
                runCatching { cameraRepository.upsert(profile,pw) }.onSuccess {
                    d.dismiss(); renderSavedCameras()
                    statusView.text="$deviceName IP profili kaydedildi. Bağlan düğmesiyle bağlantıyı test edebilirsin."
                }.onFailure {
                    save.isEnabled=true; save.text="Tekrar dene"; info.text="Kayıt hatası: ${it.message}"
                }
            }
            val entered=name.text.toString().trim()
            if(entered.isNotBlank()) saveProfile(entered) else {
                val nameInput=EditText(this).apply { hint="Kamera adı" }
                android.app.AlertDialog.Builder(this).setTitle("Cihaz adı zorunlu")
                    .setView(nameInput).setNegativeButton("İptal",null)
                    .setPositiveButton("Devam") { _,_ ->
                        val n=nameInput.text.toString().trim()
                        if(n.isBlank()) info.text="Kamera adı boş bırakılamaz." else { name.setText(n); saveProfile(n) }
                    }.show()
            }
        }
    }

    private fun showAddCameraP2pScreen() {
        val d=Dialog(this); val pad=(22*resources.displayMetrics.density).toInt()
        val box=LinearLayout(this).apply { orientation=1; setPadding(pad,pad,pad,pad); setBackgroundColor(Color.WHITE) }
        box.addView(TextView(this).apply { text="Yeni kamera ekle"; textSize=24f; setTextColor(Color.BLACK) })
        val name=EditText(this).apply { hint="Cihaz adı" }
        val sn=EditText(this).apply { hint="Seri numarası (SN)"; inputType=InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_CHARACTERS }
        val user=EditText(this).apply { hint="Kullanıcı adı"; setText("admin") }
        val pass=EditText(this).apply { hint="Şifre"; inputType=InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD }
        val relay=CheckBox(this).apply { text="P2P relay kullan" }
        listOf(name,sn,user,pass,relay).forEach { box.addView(it) }
        val info=TextView(this).apply { text="Bağlantı ve giriş doğrulanmadan cihaz kaydedilmez."; setPadding(0,pad,0,pad) }
        box.addView(info)
        val add=Button(this).apply { text="Bağlan ve ekle" }; box.addView(add)
        box.addView(Button(this).apply { text="Vazgeç"; setOnClickListener { d.dismiss() } })
        d.setContentView(ScrollView(this).apply { addView(box) }); d.show()
        d.window?.setLayout(-1,-1)
        add.setOnClickListener {
            val serial=sn.text.toString().trim().uppercase(); val u=user.text.toString().trim(); val pw=pass.text.toString()
            if(serial.isBlank()||u.isBlank()||pw.isBlank()){ info.text="SN, kullanıcı adı ve şifre zorunlu."; return@setOnClickListener }
            fun connect(deviceName:String) {
                add.isEnabled=false; add.text="Bağlanılıyor..."; info.text="P2P bağlantısı ve cihaz girişi doğrulanıyor..."
                if(!P2pTunnel.available(this)){ add.isEnabled=true; add.text="Tekrar dene"; info.text="P2P motoru bu uygulamada bulunamadı."; return }
                var legacyTypeRetried=false
                var activeType=1
                var type1Error=""
                if(!P2pTunnel.start(this,serial,u,pw,relay.isChecked,false,1)){
                    val firstError=P2pTunnel.lastError()
                    type1Error=firstError
                    P2pTunnel.stop()
                    legacyTypeRetried=true
                    activeType=0
                    info.text="Type 1 başarısız: $firstError\nEski tip (Type 0) deneniyor..."
                    if(!P2pTunnel.start(this,serial,u,pw,relay.isChecked,false,0)){
                        add.isEnabled=true; add.text="Tekrar dene"; info.text="Type 1 ve Type 0 başarısız: ${P2pTunnel.lastError()}\nType 1 ayrıntısı: $type1Error"; return
                    }
                }
                var begin=System.currentTimeMillis()
                val poll=object:Runnable { override fun run() {
                    when(P2pTunnel.status()) {
                        P2pTunnel.STATUS_READY -> Thread {
                            val result=runCatching {
                                val channels=DahuaChannelDiscovery.fetch("127.0.0.1",18080,u,pw)
                                if(channels.isEmpty()) error("Kanal listesi alınamadı; giriş doğrulanamadı.")
                                channels.size
                            }
                            runOnUiThread {
                                P2pTunnel.stop()
                                if(result.isFailure){ add.isEnabled=true; add.text="Tekrar dene"; info.text="Doğrulama başarısız: ${result.exceptionOrNull()?.message}"; return@runOnUiThread }
                                val profile=CameraProfile(
                                    id=java.util.UUID.randomUUID().toString(),name=deviceName,brand="Dahua / Imou",
                                    host="P2P",username=u,isP2p=true,serialNumber=serial,relay=relay.isChecked
                                )
                                runCatching { cameraRepository.upsert(profile,pw) }.onSuccess {
                                    d.dismiss(); renderSavedCameras()
                                    statusView.text="${deviceName}: bağlantı doğrulandı, ${result.getOrNull()} kanal bulundu ve güvenli kaydedildi."
                                }.onFailure { add.isEnabled=true; add.text="Tekrar dene"; info.text="Kayıt hatası: ${it.message}" }
                            }
                        }.start()
                        P2pTunnel.STATUS_ERROR -> {
                            val firstError=P2pTunnel.lastError()
                            if(activeType==1) type1Error=firstError
                            if(activeType==1 && !legacyTypeRetried){
                                legacyTypeRetried=true
                                P2pTunnel.stop()
                                activeType=0
                                info.text="Type 1 başarısız: $firstError\nEski tip (Type 0) deneniyor..."
                                if(P2pTunnel.start(this@MainActivity,serial,u,pw,relay.isChecked,false,0)){
                                    begin=System.currentTimeMillis()
                                    handler.postDelayed(this,300)
                                } else {
                                    add.isEnabled=true; add.text="Tekrar dene"
                                    info.text="Type 1 ve Type 0 başarısız: ${P2pTunnel.lastError()}\nType 1 ayrıntısı: $type1Error"
                                }
                            } else {
                                add.isEnabled=true; add.text="Tekrar dene"
                                val type1Detail=if(activeType==0 && type1Error.isNotBlank()) "\nType 1 ayrıntısı: $type1Error" else ""
                                info.text="P2P hatası (Type $activeType): $firstError$type1Detail"
                            }
                        }
                        else -> if(System.currentTimeMillis()-begin>30000L) {
                            P2pTunnel.stop(); add.isEnabled=true; add.text="Tekrar dene"; info.text="Bağlantı zaman aşımına uğradı."
                        } else handler.postDelayed(this,300)
                    }
                } }
                handler.postDelayed(poll,300)
            }
            val entered=name.text.toString().trim()
            if(entered.isNotBlank()) connect(entered) else {
                val nameInput=EditText(this).apply { hint="Kamera adı" }
                android.app.AlertDialog.Builder(this).setTitle("Cihaz adı zorunlu")
                    .setView(nameInput)
                    .setNegativeButton("İptal",null).setPositiveButton("Devam") { _,_ ->
                        val n=nameInput.text.toString().trim()
                        if(n.isBlank()) info.text="Kamera adı boş bırakılamaz." else { name.setText(n); connect(n) }
                    }.show()
            }
        }
    }

'''
if 'private fun showAddCameraScreen()' not in s:
 if anchor not in s: raise SystemExit("save function anchor missing")
 s=s.replace(anchor,methods+anchor,1)
old='''        if (isP2p()) {
            statusView.text = "Dahua P2P profilleri için ayrı cihaz profili desteği henüz eklenmedi."
            return
        }'''
new='''        if (isP2p()) {
            val sn=serialInput.text.toString().trim().uppercase(); val u=userInput.text.toString().trim(); val pw=passInput.text.toString()
            if(sn.isBlank()||u.isBlank()||pw.isBlank()){ statusView.text="P2P kaydı için SN, kullanıcı adı ve şifre gerekli."; return }
            val n=cameraNameInput.text.toString().trim().ifBlank { sn }
            val profile=CameraProfile(id=java.util.UUID.randomUUID().toString(),name=n,brand="Dahua / Imou",
                host="P2P",username=u,useSubStream=subCheck.isChecked,isP2p=true,serialNumber=sn,relay=relayCheck.isChecked)
            runCatching { cameraRepository.upsert(profile,pw) }.onSuccess {
                statusView.text="P2P kamera profili güvenli parola kaydıyla eklendi."; renderSavedCameras()
            }.onFailure { statusView.text="Kayıt başarısız: ${it.message}" }
            return
        }'''
if old in s: s=s.replace(old,new,1)
elif 'P2P kaydı için SN' not in s: raise SystemExit("P2P save stub missing")
# Apply the same blue gradient and rounded bubble treatment to add forms.
s=s.replace('setBackgroundColor(Color.WHITE)', '''background = GradientDrawable(GradientDrawable.Orientation.TL_BR,
            intArrayOf(Color.rgb(9,55,126), Color.rgb(22,105,196), Color.rgb(55,151,220))
        ).apply { cornerRadius = 26f * resources.displayMetrics.density }''')
s=s.replace('text="IP kamera ekle"; textSize=24f; setTextColor(Color.BLACK)',
            'text="IP kamera ekle"; textSize=24f; setTextColor(Color.WHITE)')
s=s.replace('text="Yeni kamera ekle"; textSize=24f; setTextColor(Color.BLACK)',
            'text="Yeni kamera ekle"; textSize=24f; setTextColor(Color.WHITE)')
s=s.replace('d.setContentView(ScrollView(this).apply { addView(box) }); d.show(); d.window?.setLayout(-1,-1)',
            'd.setContentView(ScrollView(this).apply { addView(box) }); d.window?.setBackgroundDrawableResource(android.R.color.transparent); d.show(); d.window?.setBackgroundDrawableResource(android.R.color.transparent); d.window?.setLayout(-1,-1)')
s=s.replace('d.setContentView(ScrollView(this).apply { addView(box) }); d.show()',
            'd.setContentView(ScrollView(this).apply { addView(box) }); d.window?.setBackgroundDrawableResource(android.R.color.transparent); d.show(); d.window?.setBackgroundDrawableResource(android.R.color.transparent)')
p.write_text(s)
print("P2P camera profiles and quick-add UI patched.")
