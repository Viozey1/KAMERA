from pathlib import Path

p = Path("vendor/dh-fwd/core/tunnel.go")
s = p.read_text()
old = """func probeDeviceInfo(u *UDP, serial string) []byte {
	u.Request(fmt.Sprintf("/probe/device/%s", serial), "", true, true)
	u.Request(fmt.Sprintf("/info/device/%s", serial), "", true, false)
	data, err := u.Recv(65536, RELAY_READ_TIMEOUT)
	if err != nil {
		return nil
	}
	return data
}"""
new = """func probeDeviceInfo(u *UDP, serial string) []byte {
	// Read each DH transaction through Request/Read. Sending /info with
	// shouldRead=false and then calling Recv bypassed DH response parsing
	// and could hand the AutoSalt decoder a stale/non-Info datagram.
	if _, err := u.Request(fmt.Sprintf("/probe/device/%s", serial), "", true, true); err != nil {
		u.logf("device probe failed: %v", err)
		return nil
	}
	res, err := u.Request(fmt.Sprintf("/info/device/%s", serial), "", true, true)
	if err != nil {
		u.logf("device info request failed: %v", err)
		return nil
	}
	if res == nil || len(res.Body) == 0 {
		u.logf("device info response has no parsed body")
		return nil
	}
	// infoFields accepts a flat JSON object. Normalize the XML parser's
	// body/Info keys into that shape while retaining the encrypted Info blob.
	fields := make(map[string]string, len(res.Body))
	for key, value := range res.Body {
		fields[strings.TrimPrefix(key, "body/")] = value
	}
	data, err := json.Marshal(fields)
	if err != nil {
		u.logf("device info response encode failed: %v", err)
		return nil
	}
	return data
}"""
if old not in s:
    raise RuntimeError("probeDeviceInfo source block did not match pinned dh-fwd v0.2.1")
p.write_text(s.replace(old, new, 1))
print("Patched DMSS device-info request to read and parse the actual /info/device response.")
