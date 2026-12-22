package com.bulut.kamera

import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.content.res.ColorStateList
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.view.Window
import android.widget.FrameLayout
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.RadioButton
import android.widget.TextView

/**
 * TEK GORSEL KAPI. Arayuzdeki her buton/kart/yazi/dialog buradan uretilir.
 * Degerler BulutVisualSystem (patch_approved_light_ui, acik mavi) ile BIREBIR ayni alindi; yeni tasarim yok.
 * Gorunum degisecekse SADECE BulutTokens degisir. Tema kapisi (scripts/check_theme_gate.py) bu dosya disinda
 * gorsel uretimi yasaklar.
 */
object BulutTokens {
    // The existing light palette remains the default; dark values are opt-in.
    var dark = false
    // Renkler (acik mavi tema)
    val bg get() = if (dark) Color.rgb(12, 22, 37) else Color.rgb(239, 246, 253)
    val surface get() = if (dark) Color.rgb(20, 33, 50) else Color.WHITE
    val surfaceAlt get() = if (dark) Color.rgb(25, 43, 63) else Color.rgb(242, 248, 255)
    val text get() = if (dark) Color.rgb(231, 241, 251) else Color.rgb(18, 54, 92)
    val textSoft get() = if (dark) Color.rgb(206, 225, 243) else Color.rgb(25, 61, 98)
    val hint get() = if (dark) Color.rgb(151, 174, 198) else Color.rgb(111, 137, 164)
    val onPrimary = Color.WHITE
    val primaryTop = Color.rgb(36, 139, 225)
    val primaryBottom = Color.rgb(18, 105, 194)
    val primaryStroke = Color.rgb(91, 169, 231)
    val secondaryTop get() = if (dark) Color.rgb(34, 56, 79) else Color.rgb(231, 243, 255)
    val secondaryBottom get() = if (dark) Color.rgb(28, 47, 68) else Color.rgb(220, 237, 253)
    val stroke get() = if (dark) Color.rgb(63, 91, 118) else Color.rgb(190, 215, 240)
    val cardStroke get() = if (dark) Color.rgb(57, 82, 108) else Color.rgb(195, 218, 241)
    val fabTop = Color.rgb(45, 151, 235)
    val fabBottom = Color.rgb(17, 105, 195)
    val navActive = Color.rgb(34, 132, 218)
    val online = Color.rgb(65, 230, 145)
    val offline = Color.rgb(255, 75, 75)
    val accentText get() = if (dark) Color.rgb(143, 197, 246) else Color.rgb(126, 181, 231) // bolum basligi vurgusu
    val accentSoft get() = if (dark) Color.rgb(167, 201, 232) else Color.rgb(133, 177, 216) // alt baslik vurgusu
    val systemBar = Color.rgb(5, 15, 29)      // durum/gezinme cubugu
    val textDim get() = if (dark) Color.rgb(176, 198, 221) else Color.rgb(91, 116, 145)
    val textMuted get() = if (dark) Color.rgb(161, 184, 208) else Color.rgb(64, 91, 121) // 0xff405b79: ikincil yazi (eski ekranlarda sabit)
    val danger = Color.rgb(255, 75, 75) // TODO: kullanici onayli "tehlike" rengi; simdilik cevrimdisi kirmizisi
    val accentBlue get() = if (dark) Color.rgb(99, 177, 255) else Color.rgb(22, 119, 223)   // kucuk vurgu (rozet, simge)
    val statusOnlineText get() = if (dark) Color.rgb(102, 222, 165) else Color.rgb(20, 137, 92)
    val statusOfflineText get() = if (dark) Color.rgb(168, 190, 213) else Color.rgb(103, 125, 150)
    val liveOn = Color.rgb(105, 255, 160)
    val liveOff = Color.rgb(255, 105, 105)

    // Olculer (dp)
    const val rInput = 12f
    const val rButton = 13f
    const val rChip = 12f
    const val rCard = 16f
    const val strokeW = 1f
}

enum class BulutKind { PRIMARY, SECONDARY, DANGER }
enum class BulutSize { SMALL, NORMAL, LARGE }
enum class BulutTextStyle { TITLE, SUBTITLE, BODY, CAPTION }

object BulutUi {
    fun dp(ctx: Context, v: Float): Float = v * ctx.resources.displayMetrics.density
    fun dpi(ctx: Context, v: Float): Int = dp(ctx, v).toInt()
    private fun stroke(ctx: Context) = dpi(ctx, BulutTokens.strokeW).coerceAtLeast(1)

    fun button(ctx: Context, label: String, kind: BulutKind = BulutKind.PRIMARY,
               size: BulutSize = BulutSize.NORMAL, autoTopMargin: Boolean = true,
               onClick: (() -> Unit)? = null): Button =
        Button(ctx).apply {
            text = label
            isAllCaps = false
            stateListAnimator = null
            minHeight = dpi(ctx, 48f)
            setPadding(dpi(ctx, 18f), paddingTop, dpi(ctx, 18f), paddingBottom)
            if (autoTopMargin) {
                // Eski applyBulutButtonStyle davranisi: ust bosluk verilmemisse 8dp ver.
                addOnAttachStateChangeListener(object : View.OnAttachStateChangeListener {
                    override fun onViewAttachedToWindow(v: View) {
                        val lp = v.layoutParams
                        if (lp is android.view.ViewGroup.MarginLayoutParams && lp.topMargin == 0) {
                            lp.topMargin = dpi(ctx, 8f)
                            v.layoutParams = lp
                        }
                    }
                    override fun onViewDetachedFromWindow(v: View) {}
                })
            }
            textSize = when (size) { BulutSize.SMALL -> 12f; BulutSize.NORMAL -> 14f; BulutSize.LARGE -> 17f }
            setTextColor(if (kind == BulutKind.SECONDARY) BulutTokens.text else BulutTokens.onPrimary)
            val (top, bottom, line) = when (kind) {
                BulutKind.PRIMARY -> Triple(BulutTokens.primaryTop, BulutTokens.primaryBottom, BulutTokens.primaryStroke)
                BulutKind.SECONDARY -> Triple(BulutTokens.secondaryTop, BulutTokens.secondaryBottom, BulutTokens.stroke)
                BulutKind.DANGER -> Triple(BulutTokens.danger, BulutTokens.danger, BulutTokens.danger)
            }
            background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM, intArrayOf(top, bottom)).apply {
                cornerRadius = dp(ctx, BulutTokens.rButton)
                setStroke(stroke(ctx), line)
            }
            if (onClick != null) setOnClickListener { onClick() }
        }

    /** Uygulama ici logonun tek giris noktasi. Kaynak PNG, logo uretim betigi tarafindan olusturulur. */
    fun logo(ctx: Context, description: String = "Bulut Kamera"): ImageView =
        ImageView(ctx).apply {
            setImageResource(R.drawable.logo_inapp)
            scaleType = ImageView.ScaleType.FIT_CENTER
            adjustViewBounds = true
            contentDescription = description
        }

    fun text(ctx: Context, value: String, style: BulutTextStyle = BulutTextStyle.BODY): TextView =
        TextView(ctx).apply {
            text = value
            when (style) {
                BulutTextStyle.TITLE -> { textSize = 25f; setTypeface(null, Typeface.BOLD); setTextColor(BulutTokens.text) }
                BulutTextStyle.SUBTITLE -> { textSize = 16f; setTypeface(null, Typeface.BOLD); setTextColor(BulutTokens.text) }
                BulutTextStyle.BODY -> { textSize = 14f; setTextColor(BulutTokens.text) }
                BulutTextStyle.CAPTION -> { textSize = 11f; setTextColor(BulutTokens.hint) }
            }
        }

    /** Serbest boyutlu yazi: yan ekranlardaki ozel punto/renk icin. Renk varsayilani koyu mavi. */
    fun label(ctx: Context, value: String, size: Float = 14f, color: Int = BulutTokens.text, bold: Boolean = false,
              padL: Float = 0f, padT: Float = 0f, padR: Float = 0f, padB: Float = 0f,
              gravity: Int = Gravity.NO_GRAVITY, letterSpacing: Float = 0f): TextView =
        TextView(ctx).apply {
            text = value; textSize = size; setTextColor(color)
            if (gravity != Gravity.NO_GRAVITY) this.gravity = gravity
            if (letterSpacing != 0f) this.letterSpacing = letterSpacing
            if (bold) setTypeface(null, Typeface.BOLD)
            if (padL != 0f || padT != 0f || padR != 0f || padB != 0f)
                setPadding(dpi(ctx, padL), dpi(ctx, padT), dpi(ctx, padR), dpi(ctx, padB))
        }

    /** Arka plansiz dikey kolon (ekran icerigi); zemini pencere/tema verir. */
    fun column(ctx: Context, pad: Float = 18f): LinearLayout =
        LinearLayout(ctx).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dpi(ctx, pad), dpi(ctx, pad), dpi(ctx, pad), dpi(ctx, pad))
        }

    /** Ekran koku: dikey, beyaz->acik mavi gecis, 1dp kenar (eski yan ekranlarda apply sonrasi gorunum). */
    fun screen(ctx: Context, padH: Float = 18f, padV: Float = 20f, padB: Float = padV, solid: Boolean = false): LinearLayout =
        LinearLayout(ctx).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dpi(ctx, padH), dpi(ctx, padV), dpi(ctx, padH), dpi(ctx, padB))
            if (solid) { setBackgroundColor(BulutTokens.bg); return@apply }
            background = GradientDrawable(GradientDrawable.Orientation.TL_BR,
                intArrayOf(BulutTokens.surface, BulutTokens.surfaceAlt)).apply {
                if (!BulutTokens.dark) setStroke(stroke(ctx), BulutTokens.cardStroke)
            }
        }

    fun card(ctx: Context, clickable: Boolean = false, padH: Float = 14f, padV: Float = 14f,
             padB: Float = padV, radius: Float = BulutTokens.rCard): LinearLayout =
        LinearLayout(ctx).apply {
            orientation = LinearLayout.VERTICAL
            val colors = if (clickable) intArrayOf(BulutTokens.secondaryTop, BulutTokens.secondaryBottom)
                         else intArrayOf(BulutTokens.surface, BulutTokens.surfaceAlt)
            background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM, colors).apply {
                cornerRadius = dp(ctx, radius)
                setStroke(stroke(ctx), BulutTokens.cardStroke)
            }
            isClickable = clickable
            setPadding(dpi(ctx, padH), dpi(ctx, padV), dpi(ctx, padH), dpi(ctx, padB))
        }

    /** Ana ekrandaki kamera karti. Sahte kare veya yeni bir ag yayini uretmez. */
    fun cameraCard(ctx: Context, name: String, connectionType: String, channelInfo: String?,
                   isLive: Boolean, isFavorite: Boolean, onOpen: () -> Unit,
                   onMore: (View) -> Unit, previewBitmap: android.graphics.Bitmap? = null): LinearLayout {
        val card = card(ctx, padH = 7f, padV = 7f, padB = 7f).apply {
            elevation = 0f
            translationZ = 0f
            stateListAnimator = null
            isFocusable = true
            setOnClickListener { onOpen() }
        }
        val preview = object : FrameLayout(ctx) {
            override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
                val width = View.MeasureSpec.getSize(widthMeasureSpec)
                if (width > 0) {
                    super.onMeasure(widthMeasureSpec,
                        View.MeasureSpec.makeMeasureSpec((width * 9f / 16f).toInt(), View.MeasureSpec.EXACTLY))
                } else {
                    super.onMeasure(widthMeasureSpec, heightMeasureSpec)
                }
            }
        }.apply {
            background = GradientDrawable().apply {
                setColor(BulutTokens.systemBar)
                cornerRadius = dp(ctx, BulutTokens.rChip)
            }
            clipToOutline = true
            setOnClickListener { onOpen() }
            contentDescription = "Kamera önizlemesi; canlı izlemek için dokunun"
        }
        if (previewBitmap != null) {
            preview.addView(ImageView(ctx).apply {
                scaleType = ImageView.ScaleType.CENTER_CROP
                setImageBitmap(previewBitmap)
                importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
            }, FrameLayout.LayoutParams(-1, -1))
        }
        val play = object : View(ctx) {
            private val paint = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply {
                color = android.graphics.Color.WHITE
                alpha = 220
                pathEffect = android.graphics.CornerPathEffect(dp(ctx, 1.5f))
            }
            override fun onDraw(canvas: android.graphics.Canvas) {
                super.onDraw(canvas)
                val w = width.toFloat()
                val h = height.toFloat()
                val triangle = android.graphics.Path().apply {
                    moveTo(w * .32f, h * .22f)
                    lineTo(w * .78f, h * .50f)
                    lineTo(w * .32f, h * .78f)
                    close()
                }
                canvas.drawPath(triangle, paint)
            }
        }.apply {
            contentDescription = "Canlı izle"
            setOnClickListener { onOpen() }
        }
        preview.addView(play, FrameLayout.LayoutParams(dpi(ctx, 36f), dpi(ctx, 36f), Gravity.CENTER))
        card.addView(preview, LinearLayout.LayoutParams(-1, -2))

        val titleRow = LinearLayout(ctx).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            pad(this, 0f, 5f, 0f, 4f)
        }
        val cameraIcon = object : View(ctx) {
            private val paint = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply {
                color = BulutTokens.accentBlue
                style = android.graphics.Paint.Style.STROKE
                strokeWidth = dp(ctx, 1.5f)
                strokeJoin = android.graphics.Paint.Join.ROUND
            }
            override fun onDraw(canvas: android.graphics.Canvas) {
                super.onDraw(canvas)
                val w = width.toFloat()
                val h = height.toFloat()
                canvas.drawRoundRect(w*.10f,h*.27f,w*.65f,h*.73f,w*.08f,w*.08f,paint)
                val path = android.graphics.Path().apply {
                    moveTo(w*.65f,h*.43f); lineTo(w*.90f,h*.28f)
                    lineTo(w*.90f,h*.72f); lineTo(w*.65f,h*.57f)
                }
                canvas.drawPath(path,paint)
            }
        }.apply { contentDescription = "Kamera" }
        titleRow.addView(cameraIcon, LinearLayout.LayoutParams(dpi(ctx, 24f), dpi(ctx, 24f)).apply {
            marginEnd = dpi(ctx, 4f)
        })
        val details = LinearLayout(ctx).apply {
            orientation = LinearLayout.VERTICAL
            addView(label(ctx, name, size = 12f, bold = true).apply {
                maxLines = 1
                ellipsize = android.text.TextUtils.TruncateAt.END
            })
            val meta = LinearLayout(ctx).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
                addView(label(ctx, connectionType, size = 10f, color = BulutTokens.accentBlue))
                channelInfo?.let {
                    addView(label(ctx, it, size = 10f, color = BulutTokens.textDim, padL = 4f))
                }
            }
            addView(meta, LinearLayout.LayoutParams(-1, -2))
        }
        titleRow.addView(details, LinearLayout.LayoutParams(0, -2, 1f))
        if (isFavorite) titleRow.addView(label(ctx, "★", size = 11f, color = BulutTokens.accentBlue))
        titleRow.addView(label(ctx, "⋮", size = 20f, color = BulutTokens.textDim,
            gravity = Gravity.CENTER).apply {
            contentDescription = "$name seçenekleri"
            setOnClickListener { onMore(it) }
        }, LinearLayout.LayoutParams(dpi(ctx, 22f), dpi(ctx, 40f)))
        card.addView(titleRow, LinearLayout.LayoutParams(-1, -2))
        return card
    }

    fun cameraOptions(anchor: View, favorite: Boolean, onFavorite: () -> Unit, onDelete: () -> Unit) {
        val ctx = anchor.context
        val panel = card(ctx, padH = 8f, padV = 8f, radius = 14f)
        val popup = android.widget.PopupWindow(panel, dpi(ctx, 196f), -2, true).apply {
            setBackgroundDrawable(android.graphics.drawable.ColorDrawable(Color.TRANSPARENT))
            isOutsideTouchable = true
            elevation = dp(ctx, 8f)
        }
        fun option(title: String, glyph: String, destructive: Boolean, action: () -> Unit): View {
            return LinearLayout(ctx).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
                pad(this, 10f, 10f, 10f, 10f)
                background = GradientDrawable().apply {
                    cornerRadius = dp(ctx, 9f)
                    setColor(if (destructive) (if (BulutTokens.dark) Color.rgb(70, 34, 47) else Color.rgb(255, 242, 242)) else BulutTokens.surfaceAlt)
                    setStroke(stroke(ctx), if (destructive) (if (BulutTokens.dark) Color.rgb(118, 57, 74) else Color.rgb(250, 215, 215)) else BulutTokens.cardStroke)
                }
                val tint = if (destructive) BulutTokens.danger else BulutTokens.accentBlue
                addView(label(ctx, glyph, size = 18f, color = tint, gravity = Gravity.CENTER),
                    LinearLayout.LayoutParams(dpi(ctx, 25f), -2))
                addView(label(ctx, title, size = 12f, color = if (destructive) tint else BulutTokens.text,
                    bold = true, padL = 5f), LinearLayout.LayoutParams(0, -2, 1f))
                setOnClickListener { popup.dismiss(); action() }
            }
        }
        panel.addView(option(if (favorite) "Favorilerden çıkar" else "Favorilere ekle", "★", false, onFavorite),
            LinearLayout.LayoutParams(-1, -2))
        panel.addView(option("Kamerayı sil", "×", true, onDelete),
            LinearLayout.LayoutParams(-1, -2).apply { topMargin = dpi(ctx, 6f) })
        popup.showAsDropDown(anchor, 0, dpi(ctx, 4f), Gravity.END)
    }

    private fun settingIcon(title: String): String = when {
        title.startsWith("Varsayılan görüntü") -> "▣"
        title.startsWith("Varsayılan kamera düzeni") -> "⊞"
        title.startsWith("Otomatik") -> "↻"
        title.startsWith("Önizleme") -> "▧"
        title.startsWith("Varsayılan kamera sesi") -> "♫"
        title.startsWith("PIN") -> "▦"
        title.startsWith("Biyometrik") -> "◎"
        title.startsWith("Son uygulamalarda") -> "◈"
        title.startsWith("Kamera yedeği") -> "⇄"
        title.startsWith("Depolama") -> "▤"
        title.startsWith("Tema") -> "◐"
        title.startsWith("Canlı") -> "▯"
        title.startsWith("Bildirim") -> "♧"
        title.startsWith("Güncelleme") -> "↓"
        title.startsWith("Bağlantı") -> "⌁"
        else -> "ⓘ"
    }

    private fun settingGlyph(ctx: Context, glyph: String, tint: Int): android.graphics.drawable.Drawable =
        object : android.graphics.drawable.Drawable() {
            private val ink = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply {
                color = tint
                textAlign = android.graphics.Paint.Align.CENTER
                textSize = dp(ctx, 22f)
            }
            override fun draw(canvas: android.graphics.Canvas) {
                canvas.drawText(glyph, bounds.exactCenterX(), bounds.exactCenterY() - (ink.ascent() + ink.descent()) / 2f, ink)
            }
            override fun setAlpha(alpha: Int) { ink.alpha = alpha }
            override fun setColorFilter(filter: android.graphics.ColorFilter?) { ink.colorFilter = filter }
            override fun getOpacity(): Int = android.graphics.PixelFormat.TRANSLUCENT
            override fun getIntrinsicWidth(): Int = dpi(ctx, 24f)
            override fun getIntrinsicHeight(): Int = dpi(ctx, 24f)
        }

    fun settingDivider(ctx: Context): View = View(ctx).apply {
        minimumHeight = 1
        setBackgroundColor(BulutTokens.cardStroke)
    }

    class SettingsRow(ctx: Context, title: String, value: String, callback: () -> Unit) : LinearLayout(ctx) {
        private val valueView = TextView(ctx).apply {
            textSize = 12f
            setTextColor(BulutTokens.textDim)
            gravity = Gravity.END or Gravity.CENTER_VERTICAL
            maxWidth = dpi(ctx, 112f)
        }
        fun setValue(value: String) { valueView.text = value; valueView.visibility = if (value.isEmpty()) View.GONE else View.VISIBLE }
        init {
            orientation = HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = dpi(ctx, 52f)
            setPadding(dpi(ctx, 4f), dpi(ctx, 9f), dpi(ctx, 4f), dpi(ctx, 9f))
            val name = TextView(ctx).apply {
                text = title
                textSize = 14f
                setTextColor(BulutTokens.text)
                gravity = Gravity.CENTER_VERTICAL
                compoundDrawablePadding = dpi(ctx, 10f)
                setCompoundDrawablesWithIntrinsicBounds(settingGlyph(ctx, settingIcon(title), BulutTokens.accentBlue), null, null, null)
            }
            addView(name, LayoutParams(0, -2, 1f))
            addView(valueView, LayoutParams(-2, -2).apply { marginStart = dpi(ctx, 8f) })
            addView(TextView(ctx).apply {
                text = "›"
                textSize = 22f
                setTextColor(BulutTokens.textDim)
                gravity = Gravity.CENTER
            }, LayoutParams(dpi(ctx, 20f), -2))
            setValue(value)
            val selectable = android.util.TypedValue()
            if (ctx.theme.resolveAttribute(android.R.attr.selectableItemBackground, selectable, true)) setBackgroundResource(selectable.resourceId)
            setOnClickListener { callback() }
        }
    }

    fun settingRow(ctx: Context, title: String, value: String = "", callback: () -> Unit): SettingsRow =
        SettingsRow(ctx, title, value, callback)

    fun settingToggle(ctx: Context, title: String): androidx.appcompat.widget.SwitchCompat =
        androidx.appcompat.widget.SwitchCompat(ctx).apply {
            text = title
            textSize = 14f
            setTextColor(BulutTokens.text)
            minHeight = dpi(ctx, 52f)
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dpi(ctx, 4f), dpi(ctx, 8f), dpi(ctx, 4f), dpi(ctx, 8f))
            compoundDrawablePadding = dpi(ctx, 10f)
            setCompoundDrawablesWithIntrinsicBounds(settingGlyph(ctx, settingIcon(title), BulutTokens.accentBlue), null, null, null)
            val states = arrayOf(intArrayOf(android.R.attr.state_checked), intArrayOf())
            thumbTintList = ColorStateList(states, intArrayOf(BulutTokens.accentBlue, BulutTokens.textDim))
            trackTintList = ColorStateList(states, intArrayOf(BulutTokens.primaryStroke, BulutTokens.cardStroke))
            showText = false
        }

    fun chip(ctx: Context, label: String, onClick: (() -> Unit)? = null,
             size: Float = 13f, padH: Float = 12f, padV: Float = 8f, center: Boolean = true): TextView =
        TextView(ctx).apply {
            text = label; textSize = size; setTextColor(BulutTokens.text); if (center) gravity = Gravity.CENTER
            setPadding(dpi(ctx, padH), dpi(ctx, padV), dpi(ctx, padH), dpi(ctx, padV))
            background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                intArrayOf(BulutTokens.secondaryTop, BulutTokens.secondaryBottom)).apply {
                cornerRadius = dp(ctx, BulutTokens.rChip); setStroke(stroke(ctx), BulutTokens.stroke)
            }
            if (onClick != null) { isClickable = true; setOnClickListener { onClick() } }
        }

    fun fab(ctx: Context, glyph: String = "+", onClick: (() -> Unit)? = null, size: Float = 28f): TextView =
        TextView(ctx).apply {
            text = glyph; textSize = size; setTextColor(BulutTokens.onPrimary); gravity = Gravity.CENTER
            background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                intArrayOf(BulutTokens.fabTop, BulutTokens.fabBottom)).apply {
                shape = GradientDrawable.OVAL; setStroke(stroke(ctx), BulutTokens.stroke)
            }
            isClickable = true
            if (onClick != null) setOnClickListener { onClick() }
        }

    /** Yalnizca ic bosluk gereken yerler icin (dp). */
    fun pad(v: View, l: Float, t: Float, r: Float, b: Float) {
        v.setPadding(dpi(v.context, l), dpi(v.context, t), dpi(v.context, r), dpi(v.context, b))
    }

    /** Durum ve gezinme cubugu rengi. */
    fun systemBars(window: Window) {
        window.statusBarColor = BulutTokens.systemBar
        window.navigationBarColor = BulutTokens.systemBar
    }

    /** Ana ekran govdesi (apply'in "bulut-main-screen" icin urettigi gorunum). */
    fun mainScreen(ctx: Context): FrameLayout =
        FrameLayout(ctx).apply {
            tag = "bulut-main-screen"
            background = GradientDrawable(GradientDrawable.Orientation.TL_BR,
                intArrayOf(BulutTokens.surface, BulutTokens.surfaceAlt)).apply {
                if (!BulutTokens.dark) setStroke(stroke(ctx), BulutTokens.cardStroke)
            }
        }

    /** Kare/yuvarlak kose yuzey (logo karosu gibi). */
    fun tile(ctx: Context, radius: Float): FrameLayout =
        FrameLayout(ctx).apply {
            background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                intArrayOf(BulutTokens.surface, BulutTokens.surfaceAlt)).apply {
                cornerRadius = dp(ctx, radius); setStroke(stroke(ctx), BulutTokens.cardStroke)
            }
        }

    fun scrollThumb(ctx: Context): View =
        View(ctx).apply {
            background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                intArrayOf(BulutTokens.surface, BulutTokens.surfaceAlt)).apply {
                cornerRadius = 999f; setStroke(stroke(ctx), BulutTokens.cardStroke)
            }
        }

    /** Alttaki yuzen gezinme cubugu. */
    fun navBar(ctx: Context): LinearLayout =
        LinearLayout(ctx).apply {
            orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER
            background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                intArrayOf(BulutTokens.surface, BulutTokens.surfaceAlt)).apply {
                cornerRadius = dp(ctx, 25f); setStroke(stroke(ctx), BulutTokens.cardStroke)
            }
            elevation = dp(ctx, 18f)
            setPadding(dpi(ctx, 7f), dpi(ctx, 6f), dpi(ctx, 7f), dpi(ctx, 6f))
        }

    fun navItem(ctx: Context, icon: String, label: String, selected: Boolean, onClick: () -> Unit): LinearLayout =
        LinearLayout(ctx).apply {
            orientation = LinearLayout.VERTICAL; gravity = Gravity.CENTER
            setPadding(dpi(ctx, 25f), dpi(ctx, 6f), dpi(ctx, 25f), dpi(ctx, 5f))
            addView(TextView(ctx).apply { text = icon; textSize = 21f; gravity = Gravity.CENTER })
            addView(TextView(ctx).apply { text = label; textSize = 11f; gravity = Gravity.CENTER })
            isClickable = true; isFocusable = true
            setOnClickListener { onClick() }
            setNavSelected(this, selected)
        }

    /** Sekme secimi: etiket, zemin ve yazi renkleri tek yerden. */
    fun setNavSelected(item: LinearLayout, selected: Boolean) {
        val ctx = item.context
        item.tag = if (selected) "bulut-nav-active" else "bulut-nav"
        item.background = GradientDrawable().apply {
            cornerRadius = dp(ctx, 20f)
            if (selected) { setColor(BulutTokens.navActive); setStroke(stroke(ctx), BulutTokens.primaryStroke) }
            else setColor(Color.TRANSPARENT)
        }
        for (i in 0 until item.childCount) (item.getChildAt(i) as? TextView)?.let {
            it.setTextColor(if (selected) BulutTokens.onPrimary else BulutTokens.textDim)
            if (i == 1) it.setTypeface(null, if (selected) Typeface.BOLD else Typeface.NORMAL)
        }
    }

    /** Durum noktasi. Mevcut gorunum (apply sonrasi): notr beyaz nokta. tinted=true -> cevrimici/cevrimdisi rengi. */
    fun statusDot(ctx: Context, isOnline: Boolean, tinted: Boolean = false): View =
        View(ctx).apply {
            background = GradientDrawable().apply {
                shape = GradientDrawable.OVAL
                if (tinted) setColor(if (isOnline) BulutTokens.online else BulutTokens.offline)
                else { colors = intArrayOf(BulutTokens.surface, BulutTokens.surfaceAlt); setStroke(stroke(ctx), BulutTokens.cardStroke) }
            }
        }

    /** Kucuk etiket rozeti (P2P / IP). */
    fun badge(ctx: Context, value: String): TextView =
        TextView(ctx).apply {
            text = value; textSize = 9f; setTextColor(BulutTokens.accentBlue)
            setPadding(dpi(ctx, 6f), dpi(ctx, 3f), dpi(ctx, 6f), dpi(ctx, 3f))
            background = GradientDrawable().apply {
                setColor(BulutTokens.secondaryTop); cornerRadius = dp(ctx, 7f)
            }
        }

    fun check(ctx: Context, label: String): CheckBox =
        CheckBox(ctx).apply {
            text = label; setTextColor(BulutTokens.textSoft)
            buttonTintList = ColorStateList.valueOf(BulutTokens.primaryTop)
        }

    fun radio(ctx: Context, label: String): RadioButton =
        RadioButton(ctx).apply {
            text = label; setTextColor(BulutTokens.textSoft)
            buttonTintList = ColorStateList.valueOf(BulutTokens.primaryTop)
        }

    fun setLiveColor(tv: TextView, active: Boolean) {
        tv.setTextColor(if (active) BulutTokens.liveOn else BulutTokens.liveOff)
    }

    /** Zemini seffaf yapar (ust kapsayici zemin verecekse). */
    fun clearBackground(v: View) { v.setBackgroundColor(Color.TRANSPARENT) }

    /** Piksel cinsinden ic bosluk (eski sabit degerler icin). */
    fun padPx(v: View, l: Int, t: Int, r: Int, b: Int) { v.setPadding(l, t, r, b) }

    // From Uiverse.io by dovatgabriel - https://uiverse.io/dovatgabriel/mean-stingray-9
    // MIT License, Copyright (c) dovatgabriel (Gabriel)
    fun input(ctx: Context, hintText: String): EditText = FloatingInput(ctx, hintText)

    fun cameraSearch(ctx: Context, onQuery: (String) -> Unit): LinearLayout =
        LinearLayout(ctx).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            pad(this, 12f, 0f, 10f, 0f)
            val searchIcon = object : View(ctx) {
                private val ink = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply {
                    color = BulutTokens.accentBlue
                    style = android.graphics.Paint.Style.STROKE
                    strokeWidth = dp(ctx, 1.8f)
                    strokeCap = android.graphics.Paint.Cap.ROUND
                }
                override fun onDraw(canvas: android.graphics.Canvas) {
                    super.onDraw(canvas)
                    canvas.drawCircle(width * .42f, height * .42f, width * .25f, ink)
                    canvas.drawLine(width * .60f, height * .60f, width * .84f, height * .84f, ink)
                }
            }
            addView(searchIcon, LinearLayout.LayoutParams(dpi(ctx, 22f), dpi(ctx, 22f)))
            val clear = label(ctx, "×", size = 22f, color = BulutTokens.accentBlue, gravity = Gravity.CENTER).apply {
                visibility = View.GONE
                contentDescription = "Aramayı temizle"
            }
            val field = FloatingInput(ctx, "Kamera ara...", showUnderline = false).apply {
                translationY = -1f
                isSingleLine = true
                imeOptions = android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH
                addTextChangedListener(object : android.text.TextWatcher {
                    override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}
                    override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {
                        clear.visibility = if (s.isNullOrEmpty()) View.GONE else View.VISIBLE
                        onQuery(s?.toString().orEmpty())
                    }
                    override fun afterTextChanged(s: android.text.Editable?) {}
                })
            }
            addView(field, LinearLayout.LayoutParams(0, dpi(ctx, 52f), 1f).apply {
                marginStart = dpi(ctx, 8f)
            })
            clear.setOnClickListener { field.text.clear() }
            addView(clear, LinearLayout.LayoutParams(dpi(ctx, 40f), dpi(ctx, 48f)))
            isFocusableInTouchMode = true
        }

    private class FloatingInput(ctx: Context, private val fieldLabel: String, private val showUnderline: Boolean = true) : EditText(ctx) {
        private val ink = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG)
        private val accent = BulutTokens.accentBlue
        private val font = Typeface.create("sans-serif", Typeface.NORMAL)
        private var floating = 0f
        private var underline = 0f
        private var flash = 0f
        private var motion: android.animation.ValueAnimator? = null
        private var flashMotion: android.animation.ValueAnimator? = null
        private var ready = false

        init {
            hint = fieldLabel
            setHintTextColor(Color.TRANSPARENT)
            setTextColor(BulutTokens.text)
            textSize = 16f
            typeface = font
            background = null
            backgroundTintList = null
            gravity = Gravity.CENTER_VERTICAL or Gravity.START
            setPadding(dpi(ctx, 5f), dpi(ctx, 18f), dpi(ctx, 10f), dpi(ctx, 5f))
            minHeight = dpi(ctx, 52f)
            ready = true
            addTextChangedListener(object : android.text.TextWatcher {
                override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}
                override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {
                    updateMotion(false)
                }
                override fun afterTextChanged(s: android.text.Editable?) {}
            })
        }

        override fun onAttachedToWindow() {
            super.onAttachedToWindow()
            val container = parent as? LinearLayout ?: return
            if (container.orientation != LinearLayout.VERTICAL) return
            val index = container.indexOfChild(this)
            if (index > 0 && container.getChildAt(index - 1) is FloatingInput) {
                val params = layoutParams as? LinearLayout.LayoutParams ?: return
                val spacing = dpi(context, 8f)
                if (params.topMargin < spacing) {
                    params.topMargin = spacing
                    layoutParams = params
                }
            }
        }

        override fun setInputType(type: Int) {
            super.setInputType(type)
            if (ready) typeface = font
        }

        override fun onFocusChanged(focused: Boolean, direction: Int, previouslyFocusedRect: android.graphics.Rect?) {
            super.onFocusChanged(focused, direction, previouslyFocusedRect)
            if (!ready) return
            updateMotion(true)
            flashMotion?.cancel()
            flash = 0f
            if (focused) {
                flashMotion = android.animation.ValueAnimator.ofFloat(1f, 0f).apply {
                    duration = 450L
                    addUpdateListener { flash = it.animatedValue as Float; invalidate() }
                    start()
                }
            }
        }

        private fun updateMotion(animate: Boolean) {
            val target = if (hasFocus() || !text.isNullOrEmpty()) 1f else 0f
            val lineTarget = if (hasFocus()) 1f else 0f
            motion?.cancel()
            if (!animate) {
                floating = target
                underline = lineTarget
                invalidate()
                return
            }
            val startLabel = floating
            val startLine = underline
            motion = android.animation.ValueAnimator.ofFloat(0f, 1f).apply {
                duration = 350L
                interpolator = android.view.animation.AccelerateDecelerateInterpolator()
                addUpdateListener {
                    val t = it.animatedValue as Float
                    floating = startLabel + (target - startLabel) * t
                    underline = startLine + (lineTarget - startLine) * t
                    invalidate()
                }
                start()
            }
        }

        override fun onDraw(canvas: android.graphics.Canvas) {
            if (!ready) { super.onDraw(canvas); return }
            canvas.save()
            canvas.translate(scrollX.toFloat(), scrollY.toFloat())
            val left = dp(context, 5f)
            val right = width.toFloat()
            val bottom = height - dp(context, 1f)
            if (flash > 0f) {
                ink.color = accent
                ink.alpha = (127 * flash).toInt()
                canvas.drawRect(left, height * .35f, left + dp(context, 100f) * flash, height * .9f, ink)
                ink.alpha = 255
            }
            canvas.restore()
            super.onDraw(canvas)
            canvas.save()
            canvas.translate(scrollX.toFloat(), scrollY.toFloat())
            if (showUnderline) {
                ink.color = Color.rgb(81, 81, 81)
                ink.strokeWidth = dp(context, 1f)
                canvas.drawLine(0f, bottom, right, bottom, ink)
                ink.color = accent
                ink.strokeWidth = dp(context, 2f)
                canvas.drawLine(right * (1f - underline) / 2f, bottom, right * (1f + underline) / 2f, bottom, ink)
            }
            ink.typeface = font
            ink.textSize = (18f - 4f * floating) * resources.displayMetrics.scaledDensity
            ink.color = android.animation.ArgbEvaluator().evaluate(floating, Color.rgb(153, 153, 153), accent) as Int
            val resting = height / 2f + dp(context, 5f) - (ink.ascent() + ink.descent()) / 2f
            val raised = dp(context, 1f) - ink.ascent()
            val label = android.text.TextUtils.ellipsize(fieldLabel, android.text.TextPaint(ink),
                (right - left - dp(context, 10f)).coerceAtLeast(0f), android.text.TextUtils.TruncateAt.END)
            canvas.drawText(label.toString(), left, resting + (raised - resting) * floating, ink)
            canvas.restore()
        }

        override fun onDetachedFromWindow() {
            motion?.cancel()
            flashMotion?.cancel()
            super.onDetachedFromWindow()
        }
    }

    /** Dialog gorunumu bulut_dialog.xml (R.style.BulutDialog) uzerinden gelir. */
    fun dialog(ctx: Context): AlertDialog.Builder = object : AlertDialog.Builder(ctx,
        if (BulutTokens.dark) R.style.BulutDialogDark else R.style.BulutDialog) {
        override fun create(): AlertDialog = super.create().apply {
            window?.setBackgroundDrawable(GradientDrawable().apply {
                setColor(BulutTokens.surface)
                cornerRadius = dp(ctx, 20f)
                setStroke(stroke(ctx), BulutTokens.cardStroke)
            })
        }
        override fun show(): AlertDialog = create().apply { show() }
    }

    fun applyContentTheme(activity: Activity) {
        if (BulutTokens.dark) activity.findViewById<View>(android.R.id.content)?.setBackgroundColor(BulutTokens.bg)
    }

    fun spinnerContext(ctx: Context): Context = if (BulutTokens.dark)
        android.view.ContextThemeWrapper(ctx, android.R.style.Theme_Material) else ctx
}