from pathlib import Path

p = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/BulutQrCaptureActivity.kt")
s = p.read_text(encoding="utf-8")
marker = "QR_GALLERY_PICKER_V1"
if marker in s:
    print("QR gallery picker already applied.")
    raise SystemExit(0)

imports = """import android.app.Activity
import android.content.Intent
import android.graphics.BitmapFactory
import android.net.Uri
import android.widget.Toast
import com.google.zxing.BinaryBitmap
import com.google.zxing.MultiFormatReader
import com.google.zxing.RGBLuminanceSource
import com.google.zxing.common.HybridBinarizer
"""
anchor = "import android.graphics.Color\n"
if anchor not in s:
    raise SystemExit("QR activity import anchor missing")
s = s.replace(anchor, anchor + imports, 1)

anchor = """        val density = resources.displayMetrics.density
"""
insert = """        val density = resources.displayMetrics.density
"""
if anchor not in s:
    raise SystemExit("QR activity layout anchor missing")
s = s.replace(anchor, insert, 1)

anchor = """        var torchOn = false
"""
insert = """        val gallery = control("▧  Galeriden Seç").apply {
            setOnClickListener {
                val pick = Intent(Intent.ACTION_GET_CONTENT).apply { type = "image/*" }
                startActivityForResult(Intent.createChooser(pick, "QR kodunu galeriden seç"), REQUEST_GALLERY_QR)
            }
        }
        overlay.addView(gallery, FrameLayout.LayoutParams(-2, dp(50), Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL).apply {
            bottomMargin = dp(28)
        })

        var torchOn = false
"""
if anchor not in s:
    raise SystemExit("QR activity flash control anchor missing")
s = s.replace(anchor, insert, 1)

anchor = """    }
}
"""
method = """    }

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
}
"""
if s.count(anchor) != 1:
    raise SystemExit("QR activity class ending anchor ambiguous")
s = s.replace(anchor, method, 1)
s += "\n// " + marker + "\n"
p.write_text(s, encoding="utf-8")
print("Added gallery image selection and QR decoding to the existing camera scanner.")
