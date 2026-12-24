#!/usr/bin/env bash
# Build the third process only. Does not assemble or publish an APK.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MODULE="$ROOT/source/bulutkamera-work/vendor/dahua-third"
OUT="${1:-$ROOT/source/bulutkamera-work/app/src/main/jniLibs/arm64-v8a/libdahuathird.so}"
NDK="${ANDROID_NDK_HOME:?Set ANDROID_NDK_HOME to the Android NDK}"
TOOLCHAIN="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin"
mkdir -p "$(dirname "$OUT")"
CGO_ENABLED=1 GOOS=android GOARCH=arm64 \
    CC="$TOOLCHAIN/aarch64-linux-android24-clang" \
    CGO_LDFLAGS="-Wl,-z,max-page-size=16384" \
    go -C "$MODULE" build -trimpath -buildmode=pie \
    -ldflags='-s -w -linkmode=external -extldflags=-Wl,-z,max-page-size=16384' \
    -o "$OUT" ./cmd/dahua-p2p
chmod 755 "$OUT"
python3 - "$TOOLCHAIN/llvm-readelf" "$OUT" <<'PY'
import subprocess, sys
tool, binary = sys.argv[1:]
header = subprocess.check_output([tool, '-h', binary], text=True)
if 'AArch64' not in header or 'DYN' not in header:
    raise SystemExit('Expected AArch64 position-independent Android executable')
program = subprocess.check_output([tool, '-lW', binary], text=True)
if '/system/bin/linker64' not in program:
    raise SystemExit('Expected Android arm64 runtime interpreter')
loads = [line.split() for line in program.splitlines() if line.strip().startswith('LOAD ')]
if not loads:
    raise SystemExit('No ELF load segments')
for fields in loads:
    offset, virtual = int(fields[1], 16), int(fields[2], 16)
    align = int(fields[-1], 16)
    if align < 16384 or (virtual - offset) % 16384:
        raise SystemExit('Native segment is not 16 KiB page aligned: ' + ' '.join(fields))
print('ARM64 Android PIE: all ELF LOAD segments support 16 KiB alignment')
PY
