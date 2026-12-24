# V380 engine

Pinned upstream: https://github.com/yonle/v380-go/tree/4587eb6590ce3aeb6ca9cb6f7c2e8c818057ab43 (BSD-3-Clause).

The Android build fetches exactly this commit and packages its native arm64 executable, with upstream and dependency licenses. No vendor APK/SDK or credentials are bundled. V380 uses only its own camera UID/account credentials. `V380Stream` reads MKV over a private process pipe using Media3; no listener is exposed. Cloud and LAN selection is explicit. Go upstream tests and the Android executable build run in the feature validation workflow, not APK assembly.

Hikvision local exports expose address/name/SDK port, not a P2P UID. No encrypted export password/account fields are accessed. RTSP port is entered separately and device credentials are required.

The build applies one deterministic, non-protocol patch to the pinned source: `fmt.Fprintln` → `fmt.Fprint` on the CLI help text, to satisfy Go vet without disabling checks.
