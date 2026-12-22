import unittest
from verify_xmeye_branch_scope import MAIN, TEST, unexpected


class ScopeTest(unittest.TestCase):
    def test_allows_xmeye_and_reviewed_integration(self):
        self.assertEqual([], unexpected([
            MAIN + "XmeyeFunSdkConnection.kt", TEST + "XmeyeDeviceCapabilitiesTest.kt",
            MAIN + "MainActivity.kt", MAIN + "QrCameraParser.kt",
            "docs/XMEYE_VALIDATION_CHECKLIST.md", ".github/workflows/build-apk.yml",
        ]))

    def test_rejects_other_engines_logo_theme_and_resources(self):
        protected = [
            MAIN + "BulutUi.kt", MAIN + "P2pTunnel.kt", MAIN + "DvripClient.kt",
            MAIN + "XmeyeFake/Other.kt", "logo/logo.jpg", "scripts/generate_logo_assets.py",
            "scripts/check_theme_gate.py", "theme_gate_baseline.json",
            "source/bulutkamera-work/app/src/main/AndroidManifest.xml",
            "source/bulutkamera-work/app/build.gradle",
        ]
        self.assertEqual(sorted(protected), unexpected(protected))


if __name__ == "__main__":
    unittest.main()
