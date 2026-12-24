package core

import (
	"errors"
	"strings"
	"testing"
)

func TestInfoFieldsRawJSON(t *testing.T) {
	fields, err := infoFields(`{"Info":"YWJj","devp2pver":"3.0"}`)
	if err != nil { t.Fatal(err) }
	if got := infoField(fields, "Info"); got != "YWJj" { t.Fatalf("Info = %q", got) }
	if got := infoField(fields, "devp2pver"); got != "3.0" { t.Fatalf("devp2pver = %q", got) }
}

func TestInfoFieldsJSONInsideHTTPEnvelopeAndNested(t *testing.T) {
	payload := "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n" +
		`{"result":{"Device":{"iNfO":"YWJj"}},"code":0}`
	fields, err := infoFields(payload)
	if err != nil { t.Fatal(err) }
	if got := infoField(fields, "Info"); got != "YWJj" { t.Fatalf("nested Info = %q", got) }
}

func TestInfoFieldsNestedXML(t *testing.T) {
	payload := "HTTP/1.1 200 OK\r\nContent-Type: text/xml\r\n\r\n" +
		`<?xml version="1.0"?><body><result><Device><INFO>YWJj</INFO></Device></result></body>`
	fields, err := infoFields(payload)
	if err != nil { t.Fatal(err) }
	if got := infoField(fields, "Info"); got != "YWJj" { t.Fatalf("XML Info = %q (fields=%v)", got, fields) }
}

func TestDecodeInfoJSONNestedScalars(t *testing.T) {
	fields, err := decodeInfoJSON([]byte(`{"device":{"randsalt":"salt-value","httpport":80,"enabled":true}}`))
	if err != nil { t.Fatal(err) }
	if fields["randsalt"] != "salt-value" || fields["httpport"] != "80" || fields["enabled"] != "true" {
		t.Fatalf("unexpected flattened fields: %#v", fields)
	}
}

func TestMissingInfoDiagnosticIsSanitized(t *testing.T) {
	payload := []byte("HTTP/1.1 200 OK\r\n\r\n{\"serial\":\"PRIVATE-SERIAL\",\"message\":\"PRIVATE-TOKEN\"}")
	fields, err := infoFields(string(payload))
	if err != nil { t.Fatal(err) }
	summary := infoPayloadSummary(payload, fields)
	if strings.Contains(summary, "PRIVATE") { t.Fatalf("diagnostic leaked payload values: %s", summary) }
	if !strings.Contains(summary, "bytes=") || !strings.Contains(summary, "fields=") || !strings.Contains(summary, "wirehex=") { t.Fatalf("incomplete summary: %s", summary) }
}

func TestRequestVerbAllowsDeviceInfoOverrideWithoutChangingDMSSDefault(t *testing.T) {
	if got := requestVerb(dmssProfile, "", ""); got != "NFGET" {
		t.Fatalf("DMSS default GET verb = %q, want NFGET", got)
	}
	if got := requestVerb(dmssProfile, "", "DHGET"); got != "DHGET" {
		t.Fatalf("device-info override GET verb = %q, want DHGET", got)
	}
	if got := requestVerb(dmssProfile, "<body/>", ""); got != "NFPOST" {
		t.Fatalf("DMSS default POST verb = %q, want NFPOST", got)
	}
	if got := requestVerb(dmssProfile, "<body/>", "DHPOST"); got != "DHPOST" {
		t.Fatalf("explicit POST verb = %q, want DHPOST", got)
	}
}

func TestDMSSDeviceInfoRequestLineUsesDHGET(t *testing.T) {
	request := buildDHRequest(requestVerb(dmssProfile, "", "DHGET"),
		"/info/device/TEST-SERIAL", "", true, 123, dmssProfile, "0123456789abcdef", false)
	if !strings.HasPrefix(string(request), "DHGET /info/device/TEST-SERIAL HTTP/1.1\r\n") {
		t.Fatalf("unexpected device-info request line: %q", strings.SplitN(string(request), "\r\n", 2)[0])
	}
	if !strings.Contains(string(request), "X-ToUType: Client/Dmss_Android\r\n") {
		t.Fatal("DMSS app headers were not retained on the DHGET override")
	}
}


func TestAuthorizationDenialPreventsReconnect(t *testing.T) {
	for _, connected := range []bool{false, true} {
		for _, reconnect := range []bool{false, true} {
			if !stopRetry(errAuthFailed, connected, reconnect) {
				t.Fatalf("denial retried: connected=%v reconnect=%v", connected, reconnect)
			}
			if stopRetry(errors.New("direct PTCP sync timeout"), connected, reconnect) {
				t.Fatal("transport error incorrectly classified as terminal")
			}
		}
	}
}

func TestUnusedRecoveryDoesNotConsumeBudget(t *testing.T) {
	tunnel := &Tunnel{}
	tunnel.tryRePunch()
	if tunnel.rePunchAttempts != 0 {
		t.Fatal("missing recovery path consumed its retry budget")
	}
}
