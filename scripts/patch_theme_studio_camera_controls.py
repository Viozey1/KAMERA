#!/usr/bin/env python3
"""Theme the real camera-detail action strip without changing any action handlers."""
from pathlib import Path

ROOT = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera")
main = ROOT / "MainActivity.kt"
visual = ROOT / "BulutVisualSystem.kt"
if not main.exists() or not visual.exists():
    raise SystemExit("Camera control theme patch: required Kotlin source missing")
s = main.read_text(encoding="utf-8")
marker = "BULUT_THEME_CAMERA_CONTROLS_V1"
if marker not in s:
    old = '''        detailControls=LinearLayout(this).apply { orientation=LinearLayout.HORIZONTAL; gravity=android.view.Gravity.CENTER; setPadding(0,dp(BulutDesignTokens.DP_8),0,dp(BulutDesignTokens.DP_8)) }
        fun control(glyph:String,label:String,action:()->Unit) {
            val item=LinearLayout(this).apply {
                orientation=LinearLayout.VERTICAL; gravity=android.view.Gravity.CENTER
                background=GradientDrawable().apply { setColor(BulutDesignTokens.COLOR_PRIMARY); cornerRadius=BulutDesignTokens.DP_20*density; setStroke(dp(BulutDesignTokens.DP_1),BulutDesignTokens.COLOR_ON_SURFACE_VARIANT) }
                isClickable=true; isFocusable=true; setOnClickListener { action() }
            }
            item.addView(TextView(this).apply { text=glyph; textSize = BulutDesignTokens.TEXT_SIZE_21_SP; setTextColor(BulutDesignTokens.COLOR_ON_SURFACE); gravity=android.view.Gravity.CENTER })
            item.addView(TextView(this).apply { text=label; textSize = BulutDesignTokens.TEXT_SIZE_10_SP; setTextColor(BulutDesignTokens.COLOR_ON_SURFACE); gravity=android.view.Gravity.CENTER; setPadding(0,dp(BulutDesignTokens.DP_3),0,0) })
            detailControls.addView(item,LinearLayout.LayoutParams(0,dp(BulutDesignTokens.DP_60),1f).apply { leftMargin=dp(BulutDesignTokens.DP_4); rightMargin=dp(BulutDesignTokens.DP_4) })
        }
'''
    new = '''        val cameraTheme = BulutThemeStore.active(this)
        detailControls=LinearLayout(this).apply {
            orientation=LinearLayout.HORIZONTAL
            gravity=android.view.Gravity.CENTER
            setPadding(0,dp(BulutDesignTokens.DP_8),0,dp(BulutDesignTokens.DP_8))
            tag = "bulut-camera-controls-row"
        }
        fun control(glyph:String,label:String,action:()->Unit) {
            val item=LinearLayout(this).apply {
                orientation=LinearLayout.VERTICAL
                gravity=android.view.Gravity.CENTER
                tag = "bulut-camera-control"
                contentDescription = "$label kontrolü"
                isClickable=true
                isFocusable=true
                setOnClickListener { action() }
            }
            item.addView(TextView(this).apply {
                text=glyph; textSize=20f*cameraTheme.textScale
                setTextColor(BulutThemeColors.int(cameraTheme.accent))
                gravity=android.view.Gravity.CENTER
                importantForAccessibility=View.IMPORTANT_FOR_ACCESSIBILITY_NO
            })
            item.addView(TextView(this).apply {
                text=label; textSize=9f*cameraTheme.textScale
                setTextColor(BulutThemeColors.int(cameraTheme.text))
                gravity=android.view.Gravity.CENTER
                setPadding(0,dp(BulutDesignTokens.DP_3),0,0)
                maxLines=1; includeFontPadding=false
            })
            detailControls.addView(item,LinearLayout.LayoutParams(0,dp(cameraTheme.buttonHeightDp.coerceIn(52,76)),1f).apply {
                leftMargin=dp(BulutDesignTokens.DP_3); rightMargin=dp(BulutDesignTokens.DP_3)
            })
        }
'''
    if s.count(old) != 1:
        raise SystemExit("Camera control theme patch: expected unique real camera toolbar block")
    s=s.replace(old,new,1)
    resume_old='''        super.onResume()
        BulutVisualSystem.refresh(this)
'''
    if s.count(resume_old)!=1:
        raise SystemExit("Camera control theme patch: onResume refresh anchor missing or ambiguous")
    s=s.replace(resume_old,resume_old+"        applyCameraDetailControlTheme()\n",1)
    helper = '''
    /** Re-skins only the real camera action strip; click listeners and camera actions remain intact. */
    private fun applyCameraDetailControlTheme() {
        if (!::detailControls.isInitialized) return
        val profile=BulutThemeStore.active(this)
        val density=resources.displayMetrics.density
        fun px(value:Int)=(value*density).toInt().coerceAtLeast(1)
        fun alphaColor(value:String, alpha:Float):Int {
            val color=BulutThemeColors.int(value)
            return android.graphics.Color.argb((alpha.coerceIn(0f,1f)*255f).toInt(),
                android.graphics.Color.red(color),android.graphics.Color.green(color),android.graphics.Color.blue(color))
        }
        for (index in 0 until detailControls.childCount) {
            val item=detailControls.getChildAt(index) as? LinearLayout ?: continue
            if (item.tag != "bulut-camera-control") continue
            val shape=GradientDrawable().apply {
                cornerRadius=px(when(profile.buttonShape) {
                    "pill" -> profile.buttonHeightDp/2
                    "square" -> 0
                    else -> profile.buttonRadiusDp
                }).toFloat()
                when(profile.buttonStyle) {
                    "outline" -> { setColor(BulutThemeColors.int(profile.background)); setStroke(px(1),BulutThemeColors.int(profile.primary)) }
                    "glass" -> { setColor(alphaColor(profile.surface,profile.surfaceAlpha)); setStroke(px(1),BulutThemeColors.int(profile.outline)) }
                    "gradient" -> setColors(intArrayOf(BulutThemeColors.int(profile.primary),BulutThemeColors.int(profile.accent)))
                    "soft" -> setColor(BulutThemeColors.int(profile.surfaceAlt))
                    else -> setColor(BulutThemeColors.int(profile.primary))
                }
            }
            val accent=BulutThemeColors.int(profile.accent)
            val ripple=android.graphics.Color.argb(58,android.graphics.Color.red(accent),android.graphics.Color.green(accent),android.graphics.Color.blue(accent))
            item.background=android.graphics.drawable.RippleDrawable(android.content.res.ColorStateList.valueOf(ripple),shape,null)
            item.minimumHeight=px(profile.buttonHeightDp.coerceIn(52,76))
            (item.getChildAt(0) as? TextView)?.apply {
                setTextColor(BulutThemeColors.int(profile.accent)); textSize=20f*profile.textScale
                typeface=android.graphics.Typeface.create(profile.fontFamily,if(profile.fontWeight=="bold") android.graphics.Typeface.BOLD else android.graphics.Typeface.NORMAL)
            }
            (item.getChildAt(1) as? TextView)?.apply {
                setTextColor(BulutThemeColors.int(profile.text)); textSize=9f*profile.textScale
                typeface=android.graphics.Typeface.create(profile.fontFamily,if(profile.fontWeight=="bold") android.graphics.Typeface.BOLD else android.graphics.Typeface.NORMAL)
            }
        }
        if (::detailExpandButton.isInitialized) {
            detailExpandButton.setTextColor(BulutThemeColors.int(profile.text))
            detailExpandButton.textSize=22f*profile.textScale
            detailExpandButton.background=BulutThemeComponents.icon(this,detailExpandButton.text.toString(),profile).background
        }
    }

'''
    anchor="    private val SNAPSHOT_CREATE_REQUEST = 7531"
    if s.count(anchor)!=1: raise SystemExit("Camera control theme patch: snapshot insertion point missing")
    s=s.replace(anchor,helper+anchor,1)
    s += "\n// "+marker+"\n"
    main.write_text(s,encoding="utf-8")
v=visual.read_text(encoding="utf-8")
vmarker="BULUT_THEME_CUSTOM_CAMERA_CONTROLS_V1"
if vmarker not in v:
    old_guard='if (view.tag == "bulut-video-overlay" || (view !is TextView'
    new_guard='if (view.tag == "bulut-video-overlay" || view.tag == "bulut-camera-control" || (view !is TextView'
    if v.count(old_guard)!=1: raise SystemExit("Camera control theme patch: visual-system custom-view guard missing")
    v=v.replace(old_guard,new_guard,1)
    v += "\n// "+vmarker+"\n"
    visual.write_text(v,encoding="utf-8")
print("Theme-aware real camera action strip installed; handlers and stream engines untouched.")
