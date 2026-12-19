from pathlib import Path

p = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
s = p.read_text(encoding="utf-8")

if "private lateinit var detailOverlay: FrameLayout" not in s:
    anchor = "    private lateinit var emptyHomeView: View"
    if anchor not in s:
        raise SystemExit("Empty home state field missing")
    s = s.replace(anchor, anchor + """
    private lateinit var detailOverlay: FrameLayout
    private lateinit var detailViewer: FrameLayout
    private lateinit var detailHeader: LinearLayout
    private lateinit var detailControls: LinearLayout
    private lateinit var detailInfo: LinearLayout
    private lateinit var detailTitle: TextView
    private lateinit var detailSubtitle: TextView
    private lateinit var detailTypeValue: TextView
    private lateinit var detailExpandButton: TextView
    private lateinit var detailLiveIndicator: TextView
    private var detailCameraId: String = ""
    private val detailLiveHandler = android.os.Handler(android.os.Looper.getMainLooper())
    private val detailLivePoll = object : Runnable {
        override fun run() {
            if (!::detailLiveIndicator.isInitialized || !::detailOverlay.isInitialized || detailOverlay.visibility != View.VISIBLE) return
            val active = (player?.isPlaying == true) || multiPlayers.any { it.second.isPlaying }
            detailLiveIndicator.text = if (active) "● CANLI" else "● ÇEVRİMDIŞI"
            detailLiveIndicator.setTextColor(if (active) Color.rgb(105,255,160) else Color.rgb(255,105,105))
            detailLiveHandler.postDelayed(this, 600)
        }
    }
    private var detailFullscreen = false
    private var detailFullscreenControlsVisible = false
""", 1)

old_header = """        root.addView(header, 0)
        screen.addView(ScrollView(this).apply { setBackgroundColor(Color.TRANSPARENT); addView(root) }, FrameLayout.LayoutParams(-1,-1))"""
new_header = """        root.setPadding(0, 0, 0, 0)
        screen.addView(header, FrameLayout.LayoutParams(-1, (54*density).toInt(), android.view.Gravity.TOP).apply {
            leftMargin=(22*density).toInt(); rightMargin=(22*density).toInt(); topMargin=(18*density).toInt()
        })
        val homeScroll = ScrollView(this).apply {
            setBackgroundColor(Color.TRANSPARENT)
            isVerticalScrollBarEnabled = false
            overScrollMode = View.OVER_SCROLL_NEVER
            addView(root)
        }
        screen.addView(homeScroll, FrameLayout.LayoutParams(-1,-1).apply {
            topMargin=(78*density).toInt(); bottomMargin=(102*density).toInt(); rightMargin=(10*density).toInt()
        })
        val scrollThumb = View(this).apply {
            background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                intArrayOf(Color.rgb(217,242,255), Color.rgb(88,185,245), Color.rgb(23,104,189))
            ).apply { cornerRadius=999f; setStroke((1*density).toInt().coerceAtLeast(1), Color.argb(100,255,255,255)) }
            elevation=5f*density
        }
        screen.addView(scrollThumb, FrameLayout.LayoutParams((6*density).toInt(), (54*density).toInt(), android.view.Gravity.TOP or android.view.Gravity.END).apply {
            rightMargin=(7*density).toInt(); topMargin=(82*density).toInt()
        })
        homeScroll.viewTreeObserver.addOnScrollChangedListener {
            val childHeight = homeScroll.getChildAt(0)?.height ?: 0
            val viewport = homeScroll.height
            val maxScroll = (childHeight - viewport).coerceAtLeast(0)
            if (maxScroll > 0 && viewport > 0) {
                val thumbHeight = (viewport.toFloat() / childHeight * viewport).toInt().coerceAtLeast((34*density).toInt())
                val track = (viewport - thumbHeight).coerceAtLeast(0)
                val y = (homeScroll.scrollY.toFloat() / maxScroll * track).toInt()
                val lp = scrollThumb.layoutParams as FrameLayout.LayoutParams
                lp.height = thumbHeight
                lp.topMargin = (78*density).toInt() + y
                scrollThumb.layoutParams = lp
                scrollThumb.visibility = View.VISIBLE
            } else scrollThumb.visibility = View.INVISIBLE
        }"""
if old_header in s:
    s = s.replace(old_header, new_header, 1)
elif "val homeScroll = ScrollView(this)" not in s:
    raise SystemExit("Home scroll insertion point missing")

if 'updateBtn.text = "⋮"' not in s:
    anchor = "        root.setPadding(0, 0, 0, 0)"
    update_header = """        (updateBtn.parent as? ViewGroup)?.removeView(updateBtn)
        updateBtn.text = "⋮"
        updateBtn.textSize = 22f
        updateBtn.minWidth = (42*density).toInt()
        updateBtn.setOnClickListener {
            PopupMenu(this@MainActivity, updateBtn).apply {
                menu.add("Güncellemeleri kontrol et")
                setOnMenuItemClickListener { checkForAppUpdate(); refreshRemoteUiSettings(); true }
                show()
            }
        }
        header.addView(View(this), LinearLayout.LayoutParams(0, 1, 1f))
        header.addView(updateBtn, LinearLayout.LayoutParams((42*density).toInt(), (42*density).toInt()))
"""
    if anchor not in s:
        raise SystemExit("Header OTA insertion point missing")
    s = s.replace(anchor, update_header + anchor, 1)

s = s.replace(
    "screen.addView(emptyHomeView, FrameLayout.LayoutParams(-1,-2,android.view.Gravity.CENTER))",
    "screen.addView(emptyHomeView, FrameLayout.LayoutParams(-1,-2,android.view.Gravity.CENTER).apply { topMargin=(78*density).toInt(); bottomMargin=(102*density).toInt(); leftMargin=(22*density).toInt(); rightMargin=(22*density).toInt() })",
    1
)

old_hidden = """        listOf<View>(modeGroup, serialInput, relayCheck, cameraNameInput, brandSpinner,
            hostInput, portInput, rtspPathInput, channelSpinner, channelInput,
            userInput, passInput, subCheck).forEach { it.visibility = View.GONE }"""
new_hidden = """        listOf<View>(modeGroup, serialInput, relayCheck, cameraNameInput, brandSpinner,
            hostInput, portInput, rtspPathInput, channelSpinner, channelInput,
            userInput, passInput, subCheck, discoverBtn, saveCameraBtn, multiViewBtn,
            dvripTestBtn).forEach { it.visibility = View.GONE }"""
if old_hidden in s:
    s = s.replace(old_hidden, new_hidden, 1)
elif "dvripTestBtn).forEach { it.visibility = View.GONE }" not in s:
    raise SystemExit("Hidden home controls block missing")

anchor = """        screen.addView(fab,FrameLayout.LayoutParams(size,size,android.view.Gravity.BOTTOM or android.view.Gravity.END).apply {
            val m=(22*density).toInt(); setMargins(m,m,(22*density).toInt(),(26*density).toInt())
        })"""
if "buildCameraDetailOverlay(screen, root)" not in s:
    if anchor not in s:
        raise SystemExit("Floating add button anchor missing")
    s = s.replace(anchor, anchor + "\n        buildCameraDetailOverlay(screen, root)", 1)

start = s.index("    private fun renderSavedCameras() {")
end = s.index("    /** Starts up to four independent RTSP sessions", start)
render = r'''    private fun renderSavedCameras() {
        if (!::savedCamerasView.isInitialized) return
        savedCamerasView.removeAllViews()
        val profiles = cameraRepository.all()
        if (::emptyHomeView.isInitialized) emptyHomeView.visibility = if (profiles.isEmpty()) View.VISIBLE else View.GONE
        val density = resources.displayMetrics.density
        savedCamerasView.setPadding(0, (8*density).toInt(), (8*density).toInt(), (14*density).toInt())
        profiles.chunked(2).forEach { pair ->
            val row = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = android.view.Gravity.TOP
            }
            row.addView(buildCameraCard(pair[0]), LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
            if (pair.size == 2) {
                row.addView(View(this), LinearLayout.LayoutParams((13*density).toInt(), 1))
                row.addView(buildCameraCard(pair[1]), LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
            } else {
                row.addView(View(this), LinearLayout.LayoutParams((13*density).toInt(), 1))
                row.addView(View(this), LinearLayout.LayoutParams(0, 1, 1f))
            }
            val lp = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
            lp.bottomMargin = (13*density).toInt()
            savedCamerasView.addView(row, lp)
        }
    }

    private fun buildCameraCard(profile: CameraProfile): View {
        val density = resources.displayMetrics.density
        fun dp(v: Int) = (v * density).toInt()
        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = GradientDrawable(GradientDrawable.Orientation.TL_BR,
                intArrayOf(Color.rgb(10,59,134), Color.rgb(18,101,189), Color.rgb(37,137,213))
            ).apply { cornerRadius=26f*density; setStroke(dp(1), Color.argb(130,255,255,255)) }
            elevation=7f*density
            clipToOutline=true
            isClickable=true
            isFocusable=true
            setOnClickListener { openSavedCamera(profile) }
        }
        val shot = FrameLayout(this).apply {
            background = GradientDrawable(GradientDrawable.Orientation.TL_BR,
                intArrayOf(Color.rgb(11,52,120), Color.rgb(22,117,201), Color.rgb(74,176,240))
            )
        }
        shot.addView(TextView(this).apply {
            text = "◉"; textSize = 58f; gravity = android.view.Gravity.CENTER
            setTextColor(Color.rgb(173,224,255)); alpha=0.9f
        }, FrameLayout.LayoutParams(-1,-1))
        val shotLabel = TextView(this).apply {
            text="CANLI GÖRÜNTÜ ÖNİZLEMESİ"; textSize=9f; setTextColor(Color.WHITE)
            setPadding(dp(8),dp(5),dp(8),dp(5))
            background=GradientDrawable().apply { setColor(Color.argb(75,255,255,255)); cornerRadius=13f*density; setStroke(dp(1),Color.argb(95,255,255,255)) }
        }
        shot.addView(shotLabel, FrameLayout.LayoutParams(-2,-2,android.view.Gravity.TOP or android.view.Gravity.START).apply { leftMargin=dp(9); topMargin=dp(9) })
        card.addView(shot, LinearLayout.LayoutParams(-1,dp(122)))
        val meta=LinearLayout(this).apply {
            orientation=LinearLayout.VERTICAL; setPadding(dp(12),dp(11),dp(12),dp(10))
            background=GradientDrawable(GradientDrawable.Orientation.TL_BR,intArrayOf(Color.argb(30,255,255,255),Color.argb(10,255,255,255)))
        }
        meta.addView(TextView(this).apply {
            text=profile.name; textSize=14f; setTextColor(Color.WHITE)
            setTypeface(null,android.graphics.Typeface.BOLD); maxLines=1
            ellipsize=android.text.TextUtils.TruncateAt.END
        })
        val status=LinearLayout(this).apply { orientation=LinearLayout.HORIZONTAL; gravity=android.view.Gravity.CENTER_VERTICAL; setPadding(0,dp(7),0,0) }
        status.addView(View(this).apply {
            background=GradientDrawable().apply { shape=GradientDrawable.OVAL; setColor(Color.rgb(101,240,176)) }
        }, LinearLayout.LayoutParams(dp(7),dp(7)))
        status.addView(TextView(this).apply {
            text="Bağlantı profili kayıtlı"; textSize=9f; setTextColor(Color.rgb(224,242,255))
            setPadding(dp(5),0,0,0); maxLines=1
        }, LinearLayout.LayoutParams(0,-2,1f))
        status.addView(TextView(this).apply {
            text=if(profile.isP2p) "P2P" else "IP"; textSize=9f; setTextColor(Color.rgb(228,244,255))
            setPadding(dp(7),dp(3),dp(7),dp(3))
            background=GradientDrawable().apply { setColor(Color.argb(32,255,255,255)); cornerRadius=10f*density; setStroke(dp(1),Color.argb(75,255,255,255)) }
        })
        meta.addView(status)
        val actions=LinearLayout(this).apply { orientation=LinearLayout.HORIZONTAL; gravity=android.view.Gravity.END; setPadding(0,dp(7),0,0) }
        actions.addView(TextView(this).apply {
            text=if(profile.isFavorite) "★" else "☆"; textSize=17f; setTextColor(Color.WHITE)
            setPadding(dp(7),0,dp(7),0)
            setOnClickListener { cameraRepository.setFavorite(profile.id,!profile.isFavorite); renderSavedCameras() }
        })
        actions.addView(TextView(this).apply {
            text="Sil"; textSize=11f; setTextColor(Color.rgb(224,242,255))
            setPadding(dp(7),dp(4),dp(7),dp(4))
            setOnClickListener {
                android.app.AlertDialog.Builder(this@MainActivity)
                    .setMessage("${profile.name} silinsin mi?")
                    .setNegativeButton("Vazgeç",null)
                    .setPositiveButton("Sil") { _,_ -> cameraRepository.delete(profile.id); renderSavedCameras() }
                    .show()
            }
        })
        meta.addView(actions)
        card.addView(meta)
        return card
    }

    private fun openSavedCamera(profile: CameraProfile) {
        cameraNameInput.setText(profile.name)
        userInput.setText(profile.username)
        passInput.setText(cameraRepository.readPassword(profile.id))
        subCheck.isChecked=profile.useSubStream
        if(profile.isP2p) {
            modeGroup.check(modeP2p.id); serialInput.setText(profile.serialNumber); relayCheck.isChecked=profile.relay
        } else {
            modeGroup.check(modeDirect.id)
            brandSpinner.setSelection(CAMERA_BRANDS.indexOf(profile.brand).coerceAtLeast(0))
            hostInput.setText(profile.host); portInput.setText(profile.rtspPort.toString())
            rtspPathInput.setText(profile.rtspPath); channelInput.setText(profile.channel.toString())
        }
        detailCameraId = profile.id
        detailTitle.text=profile.name
        detailSubtitle.text=if(profile.isP2p) "P2P kamera" else "IP kamera"
        detailTypeValue.text=if(profile.isP2p) "P2P" else "IP"
        playerView.resizeMode = androidx.media3.ui.AspectRatioFrameLayout.RESIZE_MODE_FIT
        detailOverlay.visibility=View.VISIBLE
        detailLiveHandler.removeCallbacks(detailLivePoll)
        detailLiveHandler.post(detailLivePoll)
        setDetailFullscreen(false)
        startPlayback()
    }

    private fun buildCameraDetailOverlay(screen: FrameLayout, root: LinearLayout) {
        val density=resources.displayMetrics.density
        fun dp(v:Int)=(v*density).toInt()
        listOf<View>(playerView,multiCameraGrid,statusView,connectBtn).forEach { view ->
            (view.parent as? ViewGroup)?.removeView(view)
        }
        playerView.layoutParams=FrameLayout.LayoutParams(-1,-1)
        multiCameraGrid.layoutParams=FrameLayout.LayoutParams(-1,-1)
        detailOverlay=FrameLayout(this).apply {
            visibility=View.GONE
            background=GradientDrawable(GradientDrawable.Orientation.TL_BR,
                intArrayOf(Color.rgb(11,62,145),Color.rgb(18,101,197),Color.rgb(67,165,238)))
        }
        val body=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL; setPadding(dp(18),dp(12),dp(18),dp(12)) }
        detailHeader=LinearLayout(this).apply { orientation=LinearLayout.HORIZONTAL; gravity=android.view.Gravity.CENTER_VERTICAL; setPadding(0,dp(3),0,dp(12)) }
        val back=TextView(this).apply {
            text="‹"; textSize=31f; gravity=android.view.Gravity.CENTER; setTextColor(Color.WHITE)
            background=GradientDrawable().apply { setColor(Color.argb(42,255,255,255)); cornerRadius=16f*density; setStroke(dp(1),Color.argb(100,255,255,255)) }
            setOnClickListener { if(detailFullscreen) setDetailFullscreen(false) else closeCameraDetail() }
        }
        detailHeader.addView(back,LinearLayout.LayoutParams(dp(44),dp(44)))
        val titles=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL; setPadding(dp(12),0,0,0) }
        detailTitle=TextView(this).apply { text="Kamera"; textSize=19f; setTextColor(Color.WHITE); setTypeface(null,android.graphics.Typeface.BOLD); maxLines=1 }
        detailSubtitle=TextView(this).apply { text="Kamera görüntüsü"; textSize=12f; setTextColor(Color.rgb(215,237,255)); setPadding(0,dp(3),0,0) }
        titles.addView(detailTitle); titles.addView(detailSubtitle)
        detailHeader.addView(titles,LinearLayout.LayoutParams(0,-2,1f))
        detailLiveIndicator=TextView(this).apply {
            text="● ÇEVRİMDIŞI"; textSize=9f; setTextColor(Color.rgb(255,105,105))
            setPadding(dp(8),dp(7),dp(8),dp(7))
            background=GradientDrawable().apply { setColor(Color.argb(35,255,255,255)); cornerRadius=14f*density; setStroke(dp(1),Color.argb(90,255,255,255)) }
        }
        detailHeader.addView(detailLiveIndicator,LinearLayout.LayoutParams(-2,dp(38)).apply { rightMargin=dp(7) })
        val deleteCameraButton=android.widget.ImageView(this).apply {
            setImageResource(R.drawable.ic_bulut_trash)
            imageTintList=android.content.res.ColorStateList.valueOf(Color.WHITE)
            scaleType=android.widget.ImageView.ScaleType.CENTER
            contentDescription="Kamerayı sil"
            background=GradientDrawable().apply { setColor(Color.argb(48,220,55,65)); cornerRadius=14f*density; setStroke(dp(1),Color.argb(115,255,170,170)) }
            setOnClickListener {
                android.app.AlertDialog.Builder(this@MainActivity)
                    .setTitle("Kamerayı sil")
                    .setMessage("${detailTitle.text} kayıtlı kameralardan silinsin mi?")
                    .setNegativeButton("Vazgeç",null)
                    .setPositiveButton("Sil") { _,_ ->
                        detailLiveHandler.removeCallbacks(detailLivePoll)
                        stopPlayback()
                        cameraRepository.delete(detailCameraId)
                        detailOverlay.visibility=View.GONE
                        renderSavedCameras()
                    }
                    .show()
            }
        }
        detailHeader.addView(deleteCameraButton,LinearLayout.LayoutParams(dp(42),dp(42)))
        detailViewer=FrameLayout(this).apply {
            background=GradientDrawable(GradientDrawable.Orientation.TL_BR,intArrayOf(Color.rgb(42,139,208),Color.rgb(18,84,158),Color.rgb(4,27,67)))
            clipToOutline=true
        }
        detailViewer.addView(playerView,FrameLayout.LayoutParams(-1,-1))
        detailViewer.addView(multiCameraGrid,FrameLayout.LayoutParams(-1,-1))
        detailExpandButton=TextView(this).apply {
            text="⛶"; textSize=23f; gravity=android.view.Gravity.CENTER; setTextColor(Color.WHITE)
            background=GradientDrawable().apply { setColor(Color.argb(55,255,255,255)); cornerRadius=14f*density; setStroke(dp(1),Color.argb(110,255,255,255)) }
            setOnClickListener { setDetailFullscreen(!detailFullscreen) }
        }
        detailViewer.addView(detailExpandButton,FrameLayout.LayoutParams(dp(44),dp(44),android.view.Gravity.TOP or android.view.Gravity.END).apply { topMargin=dp(10); rightMargin=dp(10) })
        detailViewer.setOnClickListener {
            if(!detailFullscreen) setDetailFullscreen(true)
            else setDetailFullscreen(true,!detailFullscreenControlsVisible)
        }
        playerView.setOnClickListener {
            if(!detailFullscreen) setDetailFullscreen(true)
            else setDetailFullscreen(true,!detailFullscreenControlsVisible)
        }
        multiCameraGrid.setOnClickListener {
            if(!detailFullscreen) setDetailFullscreen(true)
            else setDetailFullscreen(true,!detailFullscreenControlsVisible)
        }

        statusView.setTextColor(Color.rgb(226,243,255)); statusView.textSize=12f
        statusView.gravity=android.view.Gravity.CENTER; statusView.setPadding(dp(4),dp(5),dp(4),dp(5))
        detailControls=LinearLayout(this).apply { orientation=LinearLayout.HORIZONTAL; gravity=android.view.Gravity.CENTER; setPadding(0,dp(8),0,dp(8)) }
        fun control(glyph:String,label:String,action:()->Unit) {
            val item=LinearLayout(this).apply {
                orientation=LinearLayout.VERTICAL; gravity=android.view.Gravity.CENTER
                background=GradientDrawable().apply { setColor(Color.argb(38,255,255,255)); cornerRadius=20f*density; setStroke(dp(1),Color.argb(90,255,255,255)) }
                isClickable=true; isFocusable=true; setOnClickListener { action() }
            }
            item.addView(TextView(this).apply { text=glyph; textSize=21f; setTextColor(Color.WHITE); gravity=android.view.Gravity.CENTER })
            item.addView(TextView(this).apply { text=label; textSize=10f; setTextColor(Color.WHITE); gravity=android.view.Gravity.CENTER; setPadding(0,dp(3),0,0) })
            detailControls.addView(item,LinearLayout.LayoutParams(0,dp(60),1f).apply { leftMargin=dp(4); rightMargin=dp(4) })
        }
        var muted=false
        control("◖))","Ses") {
            muted=!muted; player?.volume=if(muted) 0f else 1f
            multiPlayers.forEach { it.second.volume=if(muted) 0f else 1f }
            android.widget.Toast.makeText(this,if(muted) "Ses kapatıldı" else "Ses açıldı",android.widget.Toast.LENGTH_SHORT).show()
        }
        control("▣","Fotoğraf") { android.widget.Toast.makeText(this,"Ekran görüntüsü bu sürümde henüz desteklenmiyor.",android.widget.Toast.LENGTH_SHORT).show() }
        control("●","Kayıt") { android.widget.Toast.makeText(this,"Kayıt altyapısı bu sürümde henüz etkin değil.",android.widget.Toast.LENGTH_SHORT).show() }
        control("HD","Kalite") {
            subCheck.isChecked=!subCheck.isChecked
            if(player!=null || multiPlayers.isNotEmpty() || p2pActive) { stopPlayback(); startPlayback() }
            android.widget.Toast.makeText(this,if(subCheck.isChecked) "Akıcı alt akış" else "Yüksek kaliteli ana akış",android.widget.Toast.LENGTH_SHORT).show()
        }

        detailInfo=LinearLayout(this).apply {
            orientation=LinearLayout.VERTICAL; setPadding(dp(15),dp(11),dp(15),dp(11))
        }
        // Camera information panel uses the shared BulutTheme gradient panel renderer.
        BulutTheme.stylePanel(this, detailInfo)
        detailInfo.addView(TextView(this).apply { text="Bağlantı bilgileri"; textSize=14f; setTextColor(Color.WHITE); setTypeface(null,android.graphics.Typeface.BOLD); setPadding(0,0,0,dp(6)) })
        fun infoRow(label:String,value:String):TextView {
            val row=LinearLayout(this).apply { orientation=LinearLayout.HORIZONTAL; gravity=android.view.Gravity.CENTER_VERTICAL }
            row.addView(TextView(this).apply { text=label; textSize=11f; setTextColor(Color.rgb(217,237,255)) },LinearLayout.LayoutParams(0,-2,1f))
            val valueView=TextView(this).apply { text=value; textSize=11f; setTextColor(Color.WHITE); gravity=android.view.Gravity.END }
            row.addView(valueView); detailInfo.addView(row); return valueView
        }
        infoRow("Durum","Bağlantı bekleniyor")
        detailTypeValue=infoRow("Bağlantı türü","IP")
        infoRow("Görüntü","Canlı yayın alanı")

        body.addView(detailHeader)
        body.addView(detailViewer,LinearLayout.LayoutParams(-1,0,1f).apply { bottomMargin=dp(10) })
        body.addView(statusView,LinearLayout.LayoutParams(-1,-2))
        body.addView(detailControls)
        body.addView(detailInfo,LinearLayout.LayoutParams(-1,-2).apply { topMargin=dp(6); bottomMargin=dp(8) })
        body.addView(connectBtn,LinearLayout.LayoutParams(-1,dp(48)))
        detailOverlay.addView(body,FrameLayout.LayoutParams(-1,-1))
        screen.addView(detailOverlay,FrameLayout.LayoutParams(-1,-1))
    }

    private fun setDetailFullscreen(enabled:Boolean, showControls:Boolean=false) {
        detailFullscreen=enabled
        detailFullscreenControlsVisible=enabled && showControls
        if(!::detailHeader.isInitialized) return
        if(!enabled) {
            detailHeader.visibility=View.VISIBLE; detailControls.visibility=View.VISIBLE
            detailInfo.visibility=View.VISIBLE; statusView.visibility=View.VISIBLE; connectBtn.visibility=View.VISIBLE
            detailOverlay.setBackground(GradientDrawable(GradientDrawable.Orientation.TL_BR,intArrayOf(Color.rgb(11,62,145),Color.rgb(18,101,197),Color.rgb(67,165,238))))
            detailExpandButton.text="⛶"
        } else {
            val visible=if(showControls) View.VISIBLE else View.GONE
            detailHeader.visibility=visible; detailControls.visibility=visible
            detailInfo.visibility=View.GONE; statusView.visibility=visible; connectBtn.visibility=View.GONE
            detailOverlay.setBackgroundColor(Color.rgb(3,26,61)); detailExpandButton.text="×"
        }
    }

    private fun closeCameraDetail() {
        detailLiveHandler.removeCallbacks(detailLivePoll)
        if(detailFullscreen) setDetailFullscreen(false)
        stopPlayback()
        detailOverlay.visibility=View.GONE
    }

    override fun onBackPressed() {
        if(::detailOverlay.isInitialized && detailOverlay.visibility==View.VISIBLE) {
            if(detailFullscreen) setDetailFullscreen(false) else closeCameraDetail()
        } else super.onBackPressed()
    }

'''
s = s[:start] + render + s[end:]


# Put local Wi-Fi camera discovery in the same blue + menu as IP and P2P.
old_fab = """            setOnClickListener { PopupMenu(this@MainActivity,this).apply {
                menu.add("Kamera ekle"); setOnMenuItemClickListener { showAddCameraScreen(); true }; show()
            } }"""
new_fab = """            setOnClickListener { showBulutAddMenu(this) }"""
if old_fab in s:
    s = s.replace(old_fab, new_fab, 1)
elif 'setOnClickListener { showBulutAddMenu(this) }' not in s:
    raise SystemExit("Floating plus action was not found")

old_menu = """        menuButton("IP ile ekle", "Yerel ağ veya RTSP bağlantısı") { showAddCameraIpScreen() }
        menuButton("P2P ile ekle", "Seri numarasıyla uzaktan bağlantı") { showAddCameraP2pScreen() }"""
new_menu = """        menuButton("Wi-Fi ağında kamera ara", "Aynı yerel ağa bağlı ONVIF kameraları bul") { discoverBtn.performClick() }
        menuButton("IP ile ekle", "Yerel ağ veya RTSP bağlantısı") { showAddCameraIpScreen() }
        menuButton("P2P ile ekle", "Seri numarasıyla uzaktan bağlantı") { showAddCameraP2pScreen() }"""
if old_menu in s:
    s = s.replace(old_menu, new_menu, 1)
elif ('menuButton("Wi-Fi ağında kamera ara"' not in s
      and 'BulutTheme.addItem(this, sheet, "IP ile ekle"' not in s):
    raise SystemExit("Add menu options were not found in either supported source form")

# The earlier camera-preview patch used to restore a local Button-based menu.
# Replace the complete method so all menu rows are composed by BulutTheme only.
menu_start = s.find("    private fun showBulutAddMenu(")
menu_end = s.find("    private fun showAddCameraScreen(", menu_start)
if menu_start < 0 or menu_end <= menu_start:
    raise SystemExit("Canonical add-menu replacement anchors are missing")
canonical_menu = """    private fun showBulutAddMenu(anchor: View) {
        val sheet = BulutTheme.newSheet(this, "Kamera ekle")
        BulutTheme.addItem(this, sheet, "Wi-Fi ağında kamera ara", "Aynı yerel ağa bağlı ONVIF kameraları bul") {
            discoverBtn.performClick()
        }
        BulutTheme.addItem(this, sheet, "IP ile ekle", "Yerel ağ veya RTSP bağlantısı") {
            showAddCameraIpScreen()
        }
        BulutTheme.addItem(this, sheet, "P2P ile ekle", "Seri numarasıyla uzaktan bağlantı") {
            showAddCameraP2pScreen()
        }
        BulutTheme.addCancel(this, sheet, "Vazgeç")
        BulutTheme.show(this, sheet)
    }

"""
s = s[:menu_start] + canonical_menu + s[menu_end:]

old_ip_sig = "    private fun showAddCameraIpScreen() {"
new_ip_sig = "    private fun showAddCameraIpScreen(initialHost: String = \"\") {"
if old_ip_sig in s:
    s = s.replace(old_ip_sig, new_ip_sig, 1)
elif 'private fun showAddCameraIpScreen(initialHost: String' not in s:
    raise SystemExit("IP add screen function signature missing")

old_host = '        val host=EditText(this).apply { hint="IP adresi veya alan adı"; inputType=InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS }'
new_host = '        val host=EditText(this).apply { hint="IP adresi veya alan adı"; setText(initialHost); inputType=InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS }'
if old_host in s:
    s = s.replace(old_host, new_host, 1)
elif 'setText(initialHost); inputType=InputType.TYPE_CLASS_TEXT' not in s:
    raise SystemExit("IP host input missing")

old_discovery = """                when {
                    devices.isNotEmpty() -> {
                        hostInput.setText(devices.first())
                        modeGroup.check(modeDirect.id)
                        statusView.text = "ONVIF cihazı bulundu: ${devices.joinToString(", ")} (ilk cihaz IP alanına aktarıldı)"
                    }
                    error != null -> statusView.text = "ONVIF tarama hatası: $error"
                    else -> statusView.text = "ONVIF cihazı bulunamadı. Kamera aynı Wi-Fi ağında ve ONVIF açık olmalı. IP adresini elle de ekleyebilirsiniz."
                }"""
new_discovery = """                when {
                    devices.isNotEmpty() -> {
                        android.app.AlertDialog.Builder(this@MainActivity)
                            .setTitle("${devices.size} kamera bulundu")
                            .setItems(devices.toTypedArray()) { _, index ->
                                showAddCameraIpScreen(devices[index])
                            }
                            .setNegativeButton("Kapat", null)
                            .show()
                    }
                    error != null -> android.app.AlertDialog.Builder(this@MainActivity)
                        .setTitle("Wi-Fi taraması başarısız")
                        .setMessage(error)
                        .setPositiveButton("Tamam", null)
                        .show()
                    else -> android.app.AlertDialog.Builder(this@MainActivity)
                        .setTitle("Kamera bulunamadı")
                        .setMessage("Aynı Wi-Fi ağına bağlı, ONVIF özelliği açık bir kamera bulunamadı. IP adresini elle ekleyebilirsin.")
                        .setPositiveButton("Tamam", null)
                        .show()
                }"""
if old_discovery in s:
    s = s.replace(old_discovery, new_discovery, 1)
elif 'setTitle("${devices.size} kamera bulundu")' not in s:
    raise SystemExit("ONVIF discovery result handler missing")


old_progress = """            discoverBtn.isEnabled = false
            OnvifDiscovery.discover(this) { devices, error ->
                discoverBtn.isEnabled = true"""
new_progress = """            discoverBtn.isEnabled = false
            val scanProgress = android.app.ProgressDialog.show(
                this@MainActivity, "Wi-Fi ağı taranıyor",
                "Aynı ağdaki ONVIF kameralar aranıyor...", true, false
            )
            OnvifDiscovery.discover(this) { devices, error ->
                scanProgress.dismiss()
                discoverBtn.isEnabled = true"""
if old_progress in s:
    s = s.replace(old_progress, new_progress, 1)
elif 'val scanProgress = android.app.ProgressDialog.show(' not in s:
    raise SystemExit("Wi-Fi scan progress insertion point missing")

old_overlay = "        buildCameraDetailOverlay(screen, root)"
new_overlay = """        buildCameraDetailOverlay(screen, root)
        listOf<View>(modeGroup, serialInput, relayCheck, cameraNameInput, brandSpinner,
            hostInput, portInput, rtspPathInput, channelSpinner, channelInput,
            userInput, passInput, subCheck, discoverBtn, saveCameraBtn,
            multiViewBtn, multiCameraGrid, dvripTestBtn).forEach { view ->
            (view.parent as? ViewGroup)?.removeView(view)
        }"""
if old_overlay in s:
    s = s.replace(old_overlay, new_overlay, 1)
elif "multiViewBtn, multiCameraGrid, dvripTestBtn).forEach { view ->" not in s:
    raise SystemExit("Home legacy controls cleanup anchor missing")


(p.parents[4] / "res/drawable").mkdir(parents=True, exist_ok=True)
(p.parents[4] / "res/drawable/ic_bulut_trash.xml").write_text("""<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp" android:height="24dp"
    android:viewportWidth="24" android:viewportHeight="24">
    <path android:fillColor="#FFFFFFFF" android:pathData="M7,21Q6.18,21 5.59,20.41Q5,19.82 5,19V6H4V4H9V3H15V4H20V6H19V19Q19,19.82 18.41,20.41Q17.82,21 17,21H7ZM7,19H17V6H7V19ZM9,17H11V8H9V17ZM13,17H15V8H13V17Z"/>
</vector>
""", encoding="utf-8")

p.write_text(s, encoding="utf-8")
print("Applied preview-matched camera cards, fixed header/scroll thumb, and camera detail/full-screen viewer.")
