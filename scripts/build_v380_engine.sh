#!/usr/bin/env bash
# Build the pinned independent V380 stream engine, not an APK.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${1:-$ROOT/source/bulutkamera-work/app/src/main/jniLibs/arm64-v8a/libv380.so}"
NOTICES="${2:-$ROOT/source/bulutkamera-work/app/src/main/assets/v380-notices.txt}"
NDK="${ANDROID_NDK_HOME:?Set ANDROID_NDK_HOME}"
PIN=4587eb6590ce3aeb6ca9cb6f7c2e8c818057ab43
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
git -C "$TMP" init -q
git -C "$TMP" remote add origin https://github.com/yonle/v380-go.git
git -C "$TMP" fetch --depth=1 origin "$PIN"
git -C "$TMP" checkout --detach -q FETCH_HEAD
test "$(git -C "$TMP" rev-parse HEAD)" = "$PIN"

# Upstream Go vet detects an extra newline in help text; keep all checks enabled.
python3 - "$TMP/cmd/v380/controls.go" <<'PY'
from pathlib import Path
import sys
p = Path(sys.argv[1])
s = p.read_text()
old = "fmt.Fprintln(crlfWriter{w: os.Stderr}, `\nV380 KEYBOARD CONTROL"
new = "fmt.Fprint(crlfWriter{w: os.Stderr}, `\nV380 KEYBOARD CONTROL"
if s.count(old) != 1:
    raise SystemExit("Unexpected V380 upstream help text")
p.write_text(s.replace(old, new))
PY
go -C "$TMP" mod download
go -C "$TMP" mod verify
if [[ "${V380_TEST:-0}" == 1 ]]; then
  go -C "$TMP" test -race ./...
fi
mkdir -p "$(dirname "$OUT")" "$(dirname "$NOTICES")"
TOOLCHAIN="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin"
CGO_ENABLED=1 GOOS=android GOARCH=arm64 \
    CC="$TOOLCHAIN/aarch64-linux-android24-clang" \
    CGO_LDFLAGS="-Wl,-z,max-page-size=16384" \
    go -C "$TMP" build -trimpath -buildmode=pie \
    -ldflags='-s -w -linkmode=external -extldflags=-Wl,-z,max-page-size=16384' \
    -o "$OUT" ./cmd/v380
chmod 755 "$OUT"
"$TOOLCHAIN/llvm-readelf" -h "$OUT" | grep -E 'AArch64'
"$TOOLCHAIN/llvm-readelf" -lW "$OUT" | grep -F '/system/bin/linker64'
python3 - "$TOOLCHAIN/llvm-readelf" "$OUT" <<'PY'
import subprocess,sys
rows = [line.split() for line in subprocess.check_output([sys.argv[1], "-lW", sys.argv[2]], text=True).splitlines() if line.strip().startswith("LOAD ")]
assert rows and all(int(r[-1],16) >= 16384 and (int(r[2],16)-int(r[1],16)) % 16384 == 0 for r in rows), "V380 ELF alignment"
PY
{
  printf 'V380 native engine source: https://github.com/yonle/v380-go/tree/%s\n\n' "$PIN"
  cat "$TMP/LICENSE"
  printf '\n\nGo standard library license:\n'
  cat "$(go -C "$TMP" env GOROOT)/LICENSE"
  for mod in golang.org/x/term golang.org/x/sys; do
    dir="$(go -C "$TMP" list -m -f '{{.Dir}}' "$mod")"
    printf '\n\n%s:\n' "$mod"
    cat "$dir/LICENSE"
  done
} > "$NOTICES"
