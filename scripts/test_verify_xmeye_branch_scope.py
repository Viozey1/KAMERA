import unittest
from verify_xmeye_branch_scope import MAIN, TEST, MANIFEST, VIEWER_ENTRY, MULTI_ENTRY, changed_methods, manifest_matches, unexpected


class ScopeTest(unittest.TestCase):
    def test_allows_xmeye_and_reviewed_integration(self):
        self.assertEqual([], unexpected([
            MAIN + "XmeyeFunSdkConnection.kt", TEST + "XmeyeDeviceCapabilitiesTest.kt",
            MAIN + "MainActivity.kt", MAIN + "QrCameraParser.kt", MANIFEST,
            "docs/XMEYE_VALIDATION_CHECKLIST.md", ".github/workflows/build-apk.yml",
        ]))

    def test_manifest_only_allows_the_private_viewer_entry(self):
        base = "<application>\n</application>"
        head = base.replace("</application>", VIEWER_ENTRY + MULTI_ENTRY + "</application>")
        self.assertTrue(manifest_matches(base, head))
        self.assertFalse(manifest_matches(base, head.replace('exported="false"', 'exported="true"')))
        self.assertFalse(manifest_matches(base, head + VIEWER_ENTRY))
        self.assertFalse(manifest_matches(base, head.replace("<application>", "<application changed>")))

    def test_protected_methods_missing_or_changed_are_rejected(self):
        base = "    private fun original() = 1\n    private fun xmeye() = 2\n"
        self.assertEqual([], changed_methods(base, base.replace("xmeye() = 2", "xmeye() = 3"), ["original"]))
        self.assertEqual(["original"], changed_methods(base, base.replace("original() = 1", "original() = 3"), ["original"]))
        self.assertEqual(["missing"], changed_methods(base, base, ["missing"]))
        self.assertEqual(["original"], changed_methods(base, base.replace("original()", "renamed()"), ["original"]))

    def test_rejects_other_engines_logo_theme_and_resources(self):
        protected = [
            MAIN + "BulutUi.kt", MAIN + "P2pTunnel.kt", MAIN + "DvripClient.kt",
            MAIN + "XmeyeFake/Other.kt", "logo/logo.jpg", "scripts/generate_logo_assets.py",
            "scripts/check_theme_gate.py", "theme_gate_baseline.json",
            "source/bulutkamera-work/app/build.gradle",
        ]
        self.assertEqual(sorted(protected), unexpected(protected))


if __name__ == "__main__":
    unittest.main()
