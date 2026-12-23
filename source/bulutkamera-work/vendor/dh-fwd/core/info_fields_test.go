package core

import (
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
