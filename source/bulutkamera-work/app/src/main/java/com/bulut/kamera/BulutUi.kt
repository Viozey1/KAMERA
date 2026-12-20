package com.bulut.kamera

import android.app.AlertDialog
import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView

/**
 * TEK GORSEL KAPI. Arayuzdeki her buton/kart/yazi/dialog buradan uretilir.
 * Degerler BulutVisualSystem (patch_approved_light_ui, acik mavi) ile BIREBIR ayni alindi; yeni tasarim yok.
 * Gorunum degisecekse SADECE BulutTokens degisir. Tema kapisi (scripts/check_theme_gate.py) bu dosya disinda
 * gorsel uretimi yasaklar.
 */
object BulutTokens {
    // Renkler (acik mavi tema)
    val bg = Color.rgb(239, 246, 253)
    val surface = Color.WHITE
    val surfaceAlt = Color.rgb(242, 248, 255)
    val text = Color.rgb(18, 54, 92)
    val textSoft = Color.rgb(25, 61, 98)
    val hint = Color.rgb(111, 137, 164)
    val onPrimary = Color.WHITE
    val primaryTop = Color.rgb(36, 139, 225)
    val primaryBottom = Color.rgb(18, 105, 194)
    val primaryStroke = Color.rgb(91, 169, 231)
    val secondaryTop = Color.rgb(231, 243, 255)
    val secondaryBottom = Color.rgb(220, 237, 253)
    val stroke = Color.rgb(190, 215, 240)
    val cardStroke = Color.rgb(195, 218, 241)
    val fabTop = Color.rgb(45, 151, 235)
    val fabBottom = Color.rgb(17, 105, 195)
    val navActive = Color.rgb(34, 132, 218)
    val online = Color.rgb(65, 230, 145)
    val offline = Color.rgb(255, 75, 75)
    val danger = Color.rgb(255, 75, 75) // TODO: kullanici onayli "tehlike" rengi; simdilik cevrimdisi kirmizisi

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

    fun card(ctx: Context, clickable: Boolean = false): LinearLayout =
        LinearLayout(ctx).apply {
            orientation = LinearLayout.VERTICAL
            val colors = if (clickable) intArrayOf(BulutTokens.secondaryTop, BulutTokens.secondaryBottom)
                         else intArrayOf(BulutTokens.surface, BulutTokens.surfaceAlt)
            background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM, colors).apply {
                cornerRadius = dp(ctx, BulutTokens.rCard)
                setStroke(stroke(ctx), BulutTokens.cardStroke)
            }
            isClickable = clickable
            val p = dpi(ctx, 14f); setPadding(p, p, p, p)
        }

    fun chip(ctx: Context, label: String, onClick: (() -> Unit)? = null): TextView =
        TextView(ctx).apply {
            text = label; textSize = 13f; setTextColor(BulutTokens.text); gravity = Gravity.CENTER
            setPadding(dpi(ctx, 12f), dpi(ctx, 8f), dpi(ctx, 12f), dpi(ctx, 8f))
            background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                intArrayOf(BulutTokens.secondaryTop, BulutTokens.secondaryBottom)).apply {
                cornerRadius = dp(ctx, BulutTokens.rChip); setStroke(stroke(ctx), BulutTokens.stroke)
            }
            if (onClick != null) { isClickable = true; setOnClickListener { onClick() } }
        }

    fun fab(ctx: Context, glyph: String = "+", onClick: (() -> Unit)? = null): TextView =
        TextView(ctx).apply {
            text = glyph; textSize = 28f; setTextColor(BulutTokens.onPrimary); gravity = Gravity.CENTER
            background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                intArrayOf(BulutTokens.fabTop, BulutTokens.fabBottom)).apply {
                shape = GradientDrawable.OVAL; setStroke(stroke(ctx), BulutTokens.stroke)
            }
            isClickable = true
            if (onClick != null) setOnClickListener { onClick() }
        }

    fun statusDot(ctx: Context, isOnline: Boolean): View =
        View(ctx).apply {
            background = GradientDrawable().apply {
                shape = GradientDrawable.OVAL
                setColor(if (isOnline) BulutTokens.online else BulutTokens.offline)
            }
        }

    fun input(ctx: Context, hintText: String): EditText =
        EditText(ctx).apply {
            hint = hintText
            setTextColor(BulutTokens.text); setHintTextColor(BulutTokens.hint)
            background = GradientDrawable().apply {
                setColor(BulutTokens.surface); cornerRadius = dp(ctx, BulutTokens.rInput)
                setStroke(stroke(ctx), BulutTokens.stroke)
            }
            backgroundTintList = null
        }

    /** Dialog gorunumu bulut_dialog.xml (R.style.BulutDialog) uzerinden gelir. */
    fun dialog(ctx: Context): AlertDialog.Builder = AlertDialog.Builder(ctx, R.style.BulutDialog)
}