#!/usr/bin/env python3
"""Fail a push build if protected QR/P2P/XMEye engine files or patch scripts changed."""
import os
import subprocess
import sys

base = os.environ.get("GITHUB_EVENT_BEFORE", "").strip()
head = os.environ.get("GITHUB_SHA", "HEAD").strip() or "HEAD"

# workflow_dispatch has no meaningful before-SHA; there is no push diff to audit.
if not base or set(base) == {"0"}:
    print("Protected camera-engine guard: manual run; no push diff to compare.")
    raise SystemExit(0)

# Checkout uses fetch-depth=1 to keep builds fast. Fetch the event base commit
# explicitly when it is not present in the shallow clone.
has_base = subprocess.run(
    ["git", "cat-file", "-e", f"{base}^{{commit}}"],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
).returncode == 0
if not has_base:
    subprocess.check_call(["git", "fetch", "--no-tags", "--depth=1", "origin", base])

changed = subprocess.check_output(
    ["git", "diff", "--name-only", base, head], text=True
).splitlines()

# ZIP-derived camera-engine files that must remain unchanged.
protected_exact = {
    "source/bulutkamera-work/rust/src/dh.rs",
    "source/bulutkamera-work/rust/src/lib.rs",
    "source/bulutkamera-work/rust/src/process.rs",
    "source/bulutkamera-work/rust/src/ptcp.rs",
    "source/bulutkamera-work/app/src/main/java/com/bulut/kamera/DvripClient.kt",
    "scripts/patch_xmeye_funsdk_qr.py",
    "scripts/patch_dahua_auth.py",
    "scripts/patch_dmss_bridge.py",
    "scripts/patch_dmss_info.py",
    "scripts/patch_auto_channels.py",
    "scripts/patch_camera_brand_support.py",
    "scripts/patch_requested_features.py",
}

# P2pTunnel.kt is the Android process wrapper: transport flags may be extended without
# changing the protected Rust P2P protocol engine. Keep Rust protocol files protected.
# Keep prefix protection so future QR/P2P patch scripts are protected automatically.
protected_prefixes = (
    "scripts/patch_qr_",
    "scripts/patch_p2p_",
)
blocked = [
    path for path in changed
    if path in protected_exact or path.startswith(protected_prefixes)
]
if blocked:
    print("Refusing build: protected QR/P2P/XMEye implementation changed:")
    for path in blocked:
        print(f" - {path}")
    sys.exit(1)

print("Protected camera-engine guard: QR, P2P and XMEye implementation files unchanged.")
