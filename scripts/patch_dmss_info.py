from pathlib import Path

p = Path("vendor/dh-fwd/core/tunnel.go")
s = p.read_text()
start = s.index("func probeDeviceInfo(u *UDP, serial string) []byte {")
end = s.index("\n}\n", start) + 3
new = """func probeDeviceInfo(u *UDP, serial string) []byte {
	// Match dh-fwd's verified request order: complete the device probe
	// response first, then request the Info blob and read its response.
	u.Request(fmt.Sprintf("/probe/device/%s", serial), "", true, true)
	u.Request(fmt.Sprintf("/info/device/%s", serial), "", true, false)
	data, err := u.Recv(65536, RELAY_READ_TIMEOUT)
	if err != nil {
		u.logf("device info read failed: %v", err)
		return nil
	}
	return data
}
"""
p.write_text(s[:start] + new + s[end:])
print("Restored DMSS fire-and-forget probe + raw Info response read; no longer waits for a /probe reply.")

# Mobile networks and cellular DNS can exceed dh-fwd's desktop-oriented
# four-second cloud lookup budget. Keep the same lookup protocol but allow
# a longer bounded window for the DMSS SN resolution.
discovery = Path("vendor/dh-fwd/core/discovery.go")
d = discovery.read_text()
old_timeout = "const discoveryTimeout = 4 * time.Second"
new_timeout = "const discoveryTimeout = 12 * time.Second"
if old_timeout in d:
    d = d.replace(old_timeout, new_timeout, 1)
elif new_timeout not in d:
    raise SystemExit("dh-fwd discovery timeout anchor missing")
discovery.write_text(d)
print("Extended the bounded DMSS serial-number lookup window to 12 seconds.")
