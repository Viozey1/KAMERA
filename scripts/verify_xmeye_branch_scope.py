#!/usr/bin/env python3
"""An explicit scope audit for the experimental XMEye branch, not a replacement for the theme gate."""
import argparse
import subprocess
import re
import sys

BASE = "976f014c149001cf2a98ec0c9f5d5f68a25c38a0"
ROOT = "source/bulutkamera-work/app/src/"
MANIFEST = ROOT + "main/AndroidManifest.xml"
VIEWER_ENTRY = '        <activity android:name=".XmeyePlaybackActivity" android:exported="false"\n            android:process=":funsdk_live" android:configChanges="orientation|screenSize|keyboardHidden" />\n\n'
MULTI_ENTRY = '        <activity android:name=".XmeyeMultiPlaybackActivity" android:exported="false"\n            android:process=":funsdk_multi" android:configChanges="orientation|screenSize|keyboardHidden" />\n\n'
MAIN = ROOT + "main/java/com/bulut/kamera/"
TEST = ROOT + "test/java/com/bulut/kamera/"
ALLOWED = {
    MANIFEST,
    ".github/workflows/build-apk.yml",
    "docs/XMEYE_VALIDATION_CHECKLIST.md",
    "scripts/check_xmeye_native_apk.py",
    "scripts/test_check_xmeye_native_apk.py",
    "scripts/verify_xmeye_branch_scope.py",
    "scripts/test_verify_xmeye_branch_scope.py",
    MAIN + "MainActivity.kt",
    MAIN + "QrCameraParser.kt",
}


def permitted(path):
    if path in ALLOWED:
        return True
    for prefix in (MAIN, TEST):
        if path.startswith(prefix):
            filename = path[len(prefix):]
            return filename.startswith("Xmeye") and filename.endswith(".kt") and "/" not in filename
    return False


def unexpected(paths):
    return sorted({path for path in paths if not permitted(path)})


# Shared MainActivity may change XMEye integration, but these non-XMEye routines
# must remain exactly as in the pinned reference (including their following comments).
PROTECTED_METHODS = (
    "addRtspCameraFromQr", "showAddCameraP2pScreen", "startDahuaChannelGrid",
    "buildRtspUrl", "isP2p", "discoverDahuaChannels", "failP2p", "playRtsp", "startMultiCameraPlayback",
)
DECLARATION = re.compile(r"^    (?:private |override |internal |public )?(?:fun|val|var|companion object|class|object)\b.*$", re.M)


def method_sections(source):
    declarations = list(DECLARATION.finditer(source))
    sections = {}
    for index, declaration in enumerate(declarations):
        name = re.search(r"\bfun\s+(\w+)\(", declaration.group())
        if name:
            end = declarations[index + 1].start() if index + 1 < len(declarations) else len(source)
            sections.setdefault(name.group(1), []).append(source[declaration.start():end].strip())
    return sections


def changed_methods(base_source, head_source, names):
    base, head = method_sections(base_source), method_sections(head_source)
    return [name for name in names if len(base.get(name, [])) != 1 or base.get(name) != head.get(name)]


def qr_shared_part(source):
    # The XMEye dispatch is intentionally different; the existing non-XMEye parsing
    # decision tree before the default fallback and helpers after it must stay intact.
    first = "        if (raw.isEmpty()) return QrCamera.Unknown(rawInput)"
    last = "            genericIdPattern.matches(value) || longUidPattern.matches(value) -> QrCamera.Did(value)"
    helpers = "    private fun parseWifi("
    if any(source.count(marker) != 1 for marker in (first, last, helpers)):
        raise ValueError("missing or ambiguous QR comparison markers")
    start, end, tail = source.index(first), source.index(last), source.index(helpers)
    if not start < end < tail:
        raise ValueError("invalid QR comparison markers")
    return source[start:end + len(last)], source[tail:]


def manifest_matches(base, head):
    return (head.count(VIEWER_ENTRY) == 1 and head.count(MULTI_ENTRY) == 1
            and head.replace(VIEWER_ENTRY, "", 1).replace(MULTI_ENTRY, "", 1) == base)


def git_source(commit, path):
    return subprocess.check_output(["git", "show", f"{commit}:{path}"]).decode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default=BASE)
    parser.add_argument("--head", default="HEAD")
    args = parser.parse_args()
    paths = subprocess.check_output(
        ["git", "diff", "--name-only", "--no-renames", "-z", args.base, args.head]
    ).decode("utf-8").split("\0")
    unapproved = unexpected(path for path in paths if path)
    if unapproved:
        for path in unapproved:
            print(f"Out of XMEye branch scope: {path}", file=sys.stderr)
        return 1
    if not manifest_matches(git_source(args.base, MANIFEST), git_source(args.head, MANIFEST)):
        print("Manifest differs beyond the private XMEye viewer entry", file=sys.stderr)
        return 1
    main_path = MAIN + "MainActivity.kt"
    modified = changed_methods(git_source(args.base, main_path), git_source(args.head, main_path), PROTECTED_METHODS)
    if modified:
        print("Protected functions modified or missing: " + ", ".join(modified), file=sys.stderr)
        return 1
    qr_path = MAIN + "QrCameraParser.kt"
    try:
        qr_ok = qr_shared_part(git_source(args.base, qr_path)) == qr_shared_part(git_source(args.head, qr_path))
    except ValueError:
        qr_ok = False
    if not qr_ok:
        print("Existing non-XMEye QR parse logic modified", file=sys.stderr)
        return 1
    print(f"Protected MainActivity routines unchanged: {len(PROTECTED_METHODS)}")
    print("Existing Wi-Fi/RTSP/Dahua/UID QR parse logic unchanged")
    print(f"XMEye branch scope OK: {sum(bool(p) for p in paths)} changed paths")
    print("Other shared integration changes still require review and real-camera regression testing.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
