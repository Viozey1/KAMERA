from pathlib import Path

p = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/MainActivity.kt")
s = p.read_text(encoding="utf-8")

old = '        control("▣","Fotoğraf") { android.widget.Toast.makeText(this,"Ekran görüntüsü bu sürümde henüz desteklenmiyor.",android.widget.Toast.LENGTH_SHORT).show() }'
new = '        control("▣","Fotoğraf") { captureCameraSnapshot() }'
if old in s:
    s = s.replace(old, new, 1)
elif new not in s:
    raise SystemExit("Snapshot control anchor missing")

anchor = "    private fun setDetailFullscreen(enabled:Boolean, showControls:Boolean=false) {"
methods = r'''
    private val SNAPSHOT_CREATE_REQUEST = 7531

    private fun captureCameraSnapshot() {
        if (android.os.Build.VERSION.SDK_INT < 26) {
            android.widget.Toast.makeText(this, "Ekran görüntüsü için Android 8 veya üzeri gerekli.", android.widget.Toast.LENGTH_LONG).show()
            return
        }
        if (!::detailViewer.isInitialized || detailViewer.width <= 0 || detailViewer.height <= 0) {
            android.widget.Toast.makeText(this, "Görüntü alanı hazır değil.", android.widget.Toast.LENGTH_SHORT).show()
            return
        }
        val intent = Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = "image/jpeg"
            putExtra(Intent.EXTRA_TITLE, "Bulut-Kamera-" + System.currentTimeMillis() + ".jpg")
        }
        startActivityForResult(intent, SNAPSHOT_CREATE_REQUEST)
    }

    @Deprecated("Compatibility with current app setup")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != SNAPSHOT_CREATE_REQUEST || resultCode != RESULT_OK) return
        val uri = data?.data ?: return
        val view = if (::detailViewer.isInitialized) detailViewer else return
        val location = IntArray(2)
        view.getLocationInWindow(location)
        val rect = android.graphics.Rect(location[0], location[1], location[0] + view.width, location[1] + view.height)
        val bitmap = android.graphics.Bitmap.createBitmap(view.width, view.height, android.graphics.Bitmap.Config.ARGB_8888)
        android.view.PixelCopy.request(window, rect, bitmap, { result ->
            if (result == android.view.PixelCopy.SUCCESS) {
                try {
                    contentResolver.openOutputStream(uri)?.use { stream ->
                        if (!bitmap.compress(android.graphics.Bitmap.CompressFormat.JPEG, 92, stream)) {
                            throw IllegalStateException("JPEG kodlanamadı")
                        }
                    } ?: throw IllegalStateException("Dosya açılamadı")
                    android.widget.Toast.makeText(this, "Kamera görüntüsü kaydedildi.", android.widget.Toast.LENGTH_LONG).show()
                } catch (e: Exception) {
                    android.widget.Toast.makeText(this, "Görüntü kaydedilemedi: " + (e.message ?: "hata"), android.widget.Toast.LENGTH_LONG).show()
                } finally { bitmap.recycle() }
            } else {
                bitmap.recycle()
                android.widget.Toast.makeText(this, "Görüntü alınamadı (PixelCopy: " + result + ").", android.widget.Toast.LENGTH_LONG).show()
            }
        }, Handler(Looper.getMainLooper()))
    }

'''
if "private fun captureCameraSnapshot()" not in s:
    if s.count(anchor) != 1:
        raise SystemExit("Snapshot method insertion anchor mismatch")
    s = s.replace(anchor, methods + anchor, 1)

p.write_text(s, encoding="utf-8")
print("Camera snapshot capture patch applied.")
