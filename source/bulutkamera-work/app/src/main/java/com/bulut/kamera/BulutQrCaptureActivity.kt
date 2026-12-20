package com.bulut.kamera

import android.graphics.Color
import android.app.Activity
import android.content.Intent
import android.graphics.BitmapFactory
import android.net.Uri
import android.widget.Toast
import com.google.zxing.BinaryBitmap
import com.google.zxing.MultiFormatReader
import com.google.zxing.RGBLuminanceSource
import com.google.zxing.common.HybridBinarizer
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.view.Gravity
import android.widget.FrameLayout
import android.widget.TextView
import com.journeyapps.barcodescanner.CaptureActivity
import com.journeyapps.barcodescanner.DecoratedBarcodeView

class BulutQrCaptureActivity : CaptureActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val scanner = findViewById<DecoratedBarcodeView>(com.google.zxing.client.android.R.id.zxing_barcode_scanner)
        val root = findViewById<FrameLayout>(android.R.id.content)
        val overlay = FrameLayout(this)
        root.addView(overlay, FrameLayout.LayoutParams(-1, -1))
        val density = resources.displayMetrics.density
        fun dp(value: Int) = (value * density).toInt()
        fun control(label: String) = TextView(this).apply {
            text = label
            textSize = 14f
            gravity = Gravity.CENTER
            setTextColor(Color.WHITE)
            setPadding(dp(14), dp(10), dp(14), dp(10))
            background = GradientDrawable().apply {
                setColor(Color.argb(220, 12, 48, 91))
                cornerRadius = 18f * density
                setStroke(dp(1), Color.argb(150, 190, 225, 255))
            }
            elevation = 8f * density
            isClickable = true
            isFocusable = true
        }
        val back = control("‹  Geri").apply { setOnClickListener { finish() } }
        overlay.addView(back, FrameLayout.LayoutParams(-2, dp(48), Gravity.TOP or Gravity.START).apply {
            leftMargin = dp(16); topMargin = dp(18)
        })
        val gallery = control("▧  Galeriden Seç").apply {
            setOnClickListener {
                val pick = Intent(Intent.ACTION_GET_CONTENT).apply { type = "image/*" }
                startActivityForResult(Intent.createChooser(pick, "QR kodunu galeriden seç"), REQUEST_GALLERY_QR)
            }
        }
        overlay.addView(gallery, FrameLayout.LayoutParams(-2, dp(50), Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL).apply {
            bottomMargin = dp(28)
        })

        var torchOn = false
        val torch = control("⚡ Flaş: Kapalı")
        torch.setOnClickListener {
            torchOn = !torchOn
            if (torchOn) scanner.setTorchOn() else scanner.setTorchOff()
            torch.text = if (torchOn) "⚡ Flaş: Açık" else "⚡ Flaş: Kapalı"
        }
        overlay.addView(torch, FrameLayout.LayoutParams(-2, dp(48), Gravity.TOP or Gravity.END).apply {
            rightMargin = dp(16); topMargin = dp(18)
        })
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != REQUEST_GALLERY_QR || resultCode != Activity.RESULT_OK) return
        val uri = data?.data ?: return
        val decoded = decodeQrFromImage(uri)
        if (decoded != null) {
            setResult(Activity.RESULT_OK, Intent().putExtra(com.google.zxing.client.android.Intents.Scan.RESULT, decoded))
            finish()
        } else {
            Toast.makeText(this, "Seçilen görselde geçerli bir QR kod bulunamadı.", Toast.LENGTH_LONG).show()
        }
    }

    companion object {
        private const val REQUEST_GALLERY_QR = 7312
    }

    private fun decodeQrFromImage(uri: Uri): String? {
        return try {
            val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
            contentResolver.openInputStream(uri)?.use { BitmapFactory.decodeStream(it, null, bounds) }
            var sample = 1
            while (bounds.outWidth / sample > 2048 || bounds.outHeight / sample > 2048) sample *= 2
            val bitmap = BitmapFactory.Options().run {
                inSampleSize = sample
                contentResolver.openInputStream(uri)?.use { BitmapFactory.decodeStream(it, null, this) }
            } ?: return null
            val pixels = IntArray(bitmap.width * bitmap.height)
            bitmap.getPixels(pixels, 0, bitmap.width, 0, 0, bitmap.width, bitmap.height)
            val source = RGBLuminanceSource(bitmap.width, bitmap.height, pixels)
            val reader = MultiFormatReader()
            try {
                reader.decodeWithState(BinaryBitmap(HybridBinarizer(source))).text
            } catch (_: Exception) {
                reader.reset()
                reader.decodeWithState(BinaryBitmap(com.google.zxing.common.GlobalHistogramBinarizer(source))).text
            } finally {
                reader.reset()
                bitmap.recycle()
            }
        } catch (_: Exception) {
            null
        }
    }

    override fun onContentChanged() {
        super.onContentChanged()
        BulutVisualSystem.apply(this)
    }
}

// QR_GALLERY_PICKER_V1
