import struct
import tempfile
import unittest
import zipfile
from pathlib import Path

from check_xmeye_native_apk import inspect_elf, verify, verify_manifest_tree, read_binary_manifest, ANDROID_NS


def elf(abi, align=16384):
    data = bytearray(128)
    is64 = abi == "arm64-v8a"
    data[:6] = b"\x7fELF" + bytes([2 if is64 else 1, 1])
    struct.pack_into("<HH", data, 16, 3, 183 if is64 else 40)
    if is64:
        struct.pack_into("<Q", data, 32, 64)
        struct.pack_into("<HH", data, 54, 56, 1)
        struct.pack_into("<II6Q", data, 64, 1, 5, 0, 0, 0, 128, 128, align)
    else:
        struct.pack_into("<I", data, 28, 52)
        struct.pack_into("<HH", data, 42, 32, 1)
        struct.pack_into("<8I", data, 52, 1, 0, 0, 0, 128, 128, 5, align)
    return bytes(data)


class NativeTest(unittest.TestCase):
    def test_elf(self):
        self.assertTrue(inspect_elf(elf("arm64-v8a"), "arm64-v8a"))
        self.assertFalse(inspect_elf(elf("arm64-v8a", 4096), "arm64-v8a"))
        self.assertTrue(inspect_elf(elf("armeabi-v7a"), "armeabi-v7a"))
        with self.assertRaises(ValueError):
            inspect_elf(elf("armeabi-v7a"), "arm64-v8a")
        with self.assertRaises(ValueError):
            inspect_elf(b"invalid", "arm64-v8a")
        with self.assertRaises(ValueError):
            inspect_elf(elf("arm64-v8a")[:80], "arm64-v8a")

    def manifest_tree(self):
        def node(tag, attrs=None, children=None):
            return {"tag": tag, "attrs": {(ANDROID_NS, k): v for k, v in (attrs or {}).items()}, "children": children or []}
        app = node("application", children=[
            node("activity", {"name": "com.bulut.kamera.MainActivity", "exported": True}),
            node("activity", {"name": "com.bulut.kamera.XmeyePlaybackActivity", "process": ":funsdk_live", "exported": False}),
            node("activity", {"name": "com.bulut.kamera.XmeyeMultiPlaybackActivity", "process": "example.app:funsdk_multi", "exported": False}),
            node("provider", {"name": "com.bulut.kamera.XmeyeFunSdkQrProvider", "process": ":funsdk_qr", "exported": False, "authorities": "example.app.funsdkqr"}),
        ])
        return {"tag": "manifest", "attrs": {(None, "package"): "example.app"}, "children": [app]}

    def test_private_processes_require_exact_isolation(self):
        manifest = self.manifest_tree()
        self.assertEqual([], verify_manifest_tree(manifest))
        live = manifest["children"][0]["children"][1]
        live["attrs"][(ANDROID_NS, "exported")] = True
        self.assertTrue(any("non-exported" in e for e in verify_manifest_tree(manifest)))
        live["attrs"][(ANDROID_NS, "exported")] = False
        live["attrs"][(ANDROID_NS, "process")] = ":funsdk_qr"
        self.assertTrue(any("wrong component type or process" in e for e in verify_manifest_tree(manifest)))

    def test_manifest_rejects_missing_and_unexpected_components(self):
        manifest = self.manifest_tree()
        children = manifest["children"][0]["children"]
        children.pop(0)
        self.assertTrue(any("MainActivity missing" in e for e in verify_manifest_tree(manifest)))
        children.append({"tag": "service", "attrs": {(ANDROID_NS, "name"): "Other", (ANDROID_NS, "process"): ":funsdk_live"}, "children": []})
        self.assertTrue(any("unexpected component" in e for e in verify_manifest_tree(manifest)))
        with self.assertRaises(ValueError):
            read_binary_manifest(b"not binary xml")

    def test_package_missing_native_dependency(self):
        with tempfile.TemporaryDirectory() as tmp:
            aar, apk = (Path(tmp) / x for x in ("sdk.aar", "app.apk"))
            with zipfile.ZipFile(aar, "w") as z:
                for abi in ("arm64-v8a", "armeabi-v7a"):
                    for lib in ("libFunSDK.so", "libDecoder.so"):
                        z.writestr(f"jni/{abi}/{lib}", elf(abi))
            with zipfile.ZipFile(apk, "w") as z:
                z.writestr("lib/arm64-v8a/libFunSDK.so", elf("arm64-v8a", 4096))
                z.writestr("lib/armeabi-v7a/libFunSDK.so", elf("armeabi-v7a"))
                z.writestr("lib/armeabi-v7a/libDecoder.so", elf("armeabi-v7a"))
            errors, warnings, details = verify(apk, aar)
            self.assertEqual(len(errors), 1)
            self.assertIn("lib/arm64-v8a/libDecoder.so", errors[0])
            self.assertEqual(len(warnings), 1)
            self.assertEqual(len(details), 3)


if __name__ == "__main__":
    unittest.main()
