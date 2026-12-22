#!/usr/bin/env python3
"""An explicit scope audit for the experimental XMEye branch, not a replacement for the theme gate."""
import argparse
import subprocess
import sys

BASE = "976f014c149001cf2a98ec0c9f5d5f68a25c38a0"
ROOT = "source/bulutkamera-work/app/src/"
MAIN = ROOT + "main/java/com/bulut/kamera/"
TEST = ROOT + "test/java/com/bulut/kamera/"
ALLOWED = {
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
    print(f"XMEye branch scope OK: {sum(bool(p) for p in paths)} changed paths")
    print("Shared MainActivity/QR changes still require review and real-camera regression testing.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
