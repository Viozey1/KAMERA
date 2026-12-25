package main

import (
	"errors"
	"fmt"
	"github.com/blackjid/dahua-p2p/dh"
	"net"
	"strings"
	"testing"
)

func TestAndroidConfigRequiresCredentialsAndBoundsStreams(t *testing.T) {
	for _, raw := range []string{
		`{"Serial":"SN","Username":"admin","Password":"","Streams":1}`,
		`{"Serial":"SN","Username":"admin","Password":"dummy","Streams":10}`,
		`{"Serial":"SN","Username":"admin","Password":"dummy","Streams":0}`,
		`not-json`,
	} {
		if _, err := readAndroidConfig(strings.NewReader(raw)); err == nil {
			t.Fatal("invalid config accepted")
		}
	}
	cfg, err := readAndroidConfig(strings.NewReader(`{"Serial":"SN","Username":"admin","Password":"dummy","Streams":9}`))
	if err != nil || cfg.Streams != 9 {
		t.Fatal("valid config rejected")
	}
}

func TestAndroidRememberedTransport(t *testing.T) {
	for _, hint := range []string{"", "direct", "udp", "tcp", "invalid", "127.0.0.1:554"} {
		raw := `{"Serial":"SN","Username":"admin","Password":"dummy","Streams":1,"PreferredTransport":"` + hint + `"}`
		cfg, err := readAndroidConfig(strings.NewReader(raw))
		valid := hint == "" || hint == "direct" || hint == "udp" || hint == "tcp"
		if valid && (err != nil || cfg.PreferredTransport != hint) {
			t.Fatalf("valid hint %q rejected", hint)
		}
		if !valid && err == nil {
			t.Fatalf("invalid hint %q accepted", hint)
		}
	}
}

func TestAndroidHandshakeDiagnosticsAreSanitized(t *testing.T) {
	for _, tc := range []struct {
		err  error
		code string
	}{
		{fmt.Errorf("private detail: %w", dh.ErrAuthenticationFailed), "AUTHORIZATION_DENIED"},
		{fmt.Errorf("profile detail: %w", dh.ErrProfileAuthorizationRejected), "PROFILE_AUTHORIZATION_DENIED"},
		{dh.ErrDeviceInfoUnavailable, "DEVICE_INFO_UNAVAILABLE"},
		{dh.ErrTimeout, "HANDSHAKE_TIMEOUT"},
		{dh.ErrInvalidResponse, "INVALID_RESPONSE"},
		{dh.ErrDeviceNotFound, "DEVICE_NOT_FOUND"},
		{&net.DNSError{Name: "private.example"}, "DNS_FAILED"},
		{errors.New("secret"), "HANDSHAKE_FAILED"},
	} {
		if got := androidHandshakeError(tc.err); got != tc.code {
			t.Fatalf("got %q want %q", got, tc.code)
		}
	}
	if !androidHandshakeStage("RELAY_CHANNEL") || !androidHandshakeStage("DEVICE_INFO_INCOMPLETE") ||
        !androidHandshakeStage("DEVICE_INFO_INVALID") || androidHandshakeStage("secret.example") {
		t.Fatal("stage allowlist failed")
	}
}
