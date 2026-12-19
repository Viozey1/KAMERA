from pathlib import Path

p = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
s = p.read_text(encoding="utf-8")

if "private lateinit var emptyHomeView: View" not in s:
    anchor = "    override fun onCreate(savedInstanceState: Bundle?) {"
    if anchor not in s:
        raise SystemExit("onCreate anchor missing")
    s = s.replace(anchor, "    private lateinit var emptyHomeView: View\n\n" + anchor, 1)

old = """        val screen = FrameLayout(this)
        screen.addView(ScrollView(this).apply { addView(root) }, FrameLayout.LayoutParams(-1,-1))
        val fab = TextView(this).apply {
            text = "+"
            gravity = android.view.Gravity.CENTER
            setOnClickListener { showBulutAddMenu(this) }
        }
        BulutTheme.styleButton(fab)
        val size=(72*resources.displayMetrics.density).toInt()
        screen.addView(fab,FrameLayout.LayoutParams(size,size,android.view.Gravity.BOTTOM or android.view.Gravity.END).apply {
            val m=(18*resources.displayMetrics.density).toInt(); setMargins(m,m,m,m)
        })
        // Manual add fields are now available only from the floating + menu.
        listOf<View>(modeGroup, serialInput, relayCheck, cameraNameInput, brandSpinner,
            hostInput, portInput, rtspPathInput, channelSpinner, channelInput,
            userInput, passInput, subCheck).forEach { it.visibility = View.GONE }
        setContentView(screen)"""
new = """        val density = resources.displayMetrics.density
        window.statusBarColor = Color.rgb(11, 62, 145)
        window.navigationBarColor = Color.rgb(67, 165, 238)
        val screen = FrameLayout(this).apply {
            background = GradientDrawable(GradientDrawable.Orientation.TL_BR,
                intArrayOf(Color.rgb(11,62,145), Color.rgb(18,101,197), Color.rgb(67,165,238)))
        }
        root.setPadding((22*density).toInt(), (18*density).toInt(), (22*density).toInt(), (110*density).toInt())
        root.setBackgroundColor(Color.TRANSPARENT)
        val header = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = android.view.Gravity.CENTER_VERTICAL
            val icon = android.widget.ImageView(this@MainActivity).apply {
                setImageResource(R.drawable.ic_launcher)
                scaleType = android.widget.ImageView.ScaleType.FIT_CENTER
            }
            addView(icon, LinearLayout.LayoutParams((46*density).toInt(), (46*density).toInt()))
            val labels = LinearLayout(this@MainActivity).apply { orientation = LinearLayout.VERTICAL; setPadding((12*density).toInt(),0,0,0) }
            labels.addView(TextView(this@MainActivity).apply { text="Bulut Kamera"; textSize=22f; setTextColor(Color.WHITE); setTypeface(null, android.graphics.Typeface.BOLD) })
            labels.addView(TextView(this@MainActivity).apply { text="Güvenli kamera bağlantısı"; textSize=13f; setTextColor(Color.rgb(216,235,255)) })
            addView(labels)
        }
        root.addView(header, 0)
        screen.addView(ScrollView(this).apply { setBackgroundColor(Color.TRANSPARENT); addView(root) }, FrameLayout.LayoutParams(-1,-1))
        emptyHomeView = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = android.view.Gravity.CENTER
            isClickable = false
            val icon = android.widget.ImageView(this@MainActivity).apply {
                setImageResource(R.drawable.ic_launcher)
                scaleType = android.widget.ImageView.ScaleType.FIT_CENTER
                alpha = 0.92f
            }
            addView(icon, LinearLayout.LayoutParams((84*density).toInt(), (84*density).toInt()).apply { bottomMargin=(16*density).toInt() })
            addView(TextView(this@MainActivity).apply { text="Henüz kamera eklenmedi"; textSize=18f; setTextColor(Color.WHITE); gravity=android.view.Gravity.CENTER; setTypeface(null, android.graphics.Typeface.BOLD) })
            addView(TextView(this@MainActivity).apply { text="Kameralarını eklemek için sağ alttaki + düğmesine dokun."; textSize=14f; setTextColor(Color.rgb(210,233,255)); gravity=android.view.Gravity.CENTER; setPadding((18*density).toInt(),(8*density).toInt(),(18*density).toInt(),0) })
        }
        screen.addView(emptyHomeView, FrameLayout.LayoutParams(-1,-2,android.view.Gravity.CENTER))
        val fab = Button(this).apply {
            text = "+"
            textSize = 32f
            isAllCaps = false
            gravity = android.view.Gravity.CENTER
            setOnClickListener { showBulutAddMenu(this) }
        }
        BulutTheme.styleButton(fab)
        val size=(72*density).toInt()
        screen.addView(fab,FrameLayout.LayoutParams(size,size,android.view.Gravity.BOTTOM or android.view.Gravity.END).apply {
            val m=(22*density).toInt(); setMargins(m,m,(22*density).toInt(),(26*density).toInt())
        })
        listOf<View>(modeGroup, serialInput, relayCheck, cameraNameInput, brandSpinner,
            hostInput, portInput, rtspPathInput, channelSpinner, channelInput,
            userInput, passInput, subCheck).forEach { it.visibility = View.GONE }
        setContentView(screen)"""
old_p2p = """        val screen = FrameLayout(this)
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
        setContentView(screen)"""
if old in s:
    s = s.replace(old, new, 1)
elif old_p2p in s:
    s = s.replace(old_p2p, new, 1)
elif "emptyHomeView = LinearLayout(this)" not in s:
    raise SystemExit("Home screen insertion point missing: neither the original nor P2P-generated screen block was found.")

old_render = """        savedCamerasView.removeAllViews()
        val heading = TextView(this).apply {"""
new_render = """        savedCamerasView.removeAllViews()
        if (::emptyHomeView.isInitialized) emptyHomeView.visibility = if (cameraRepository.all().isEmpty()) View.VISIBLE else View.GONE
        val heading = TextView(this).apply {"""
if old_render in s:
    s = s.replace(old_render, new_render, 1)
elif "emptyHomeView.visibility = if (cameraRepository.all().isEmpty())" not in s and "emptyHomeView.visibility = if (profiles.isEmpty())" not in s:
    raise SystemExit("Saved camera rendering anchor missing")

p.write_text(s, encoding="utf-8")
print("Restored the home empty-state information panel.")
