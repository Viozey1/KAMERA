from pathlib import Path

base = Path("source/bulutkamera-work/app/src/main")
# Keep the QR scanner resource compatibility correction; remove splash artwork
# manipulation so the final branding cleanup can leave the app with no logo.
scanner = base / "java/com/bulut/kamera/BulutQrCaptureActivity.kt"
q = scanner.read_text(encoding="utf-8")
q = q.replace("com.journeyapps.barcodescanner.R.id.zxing_barcode_scanner", "com.google.zxing.client.android.R.id.zxing_barcode_scanner")
scanner.write_text(q, encoding="utf-8")
print("Applied QR scanner resource compatibility correction.")
