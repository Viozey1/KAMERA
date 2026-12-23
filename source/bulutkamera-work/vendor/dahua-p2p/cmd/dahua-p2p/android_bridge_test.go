package main

import (
	"strings"
	"testing"
)

func TestAndroidConfigRequiresCredentialsAndBoundsStreams(t *testing.T) {
	for _, raw := range []string{
		`{"Serial":"SN","Username":"admin","Password":"","Streams":1}`,
		`{"Serial":"SN","Username":"admin","Password":"dummy","Streams":8}`,
		`{"Serial":"SN","Username":"admin","Password":"dummy","Streams":0}`,
		`not-json`,
	} {
		if _, err := readAndroidConfig(strings.NewReader(raw)); err == nil { t.Fatal("invalid config accepted") }
	}
	cfg, err := readAndroidConfig(strings.NewReader(`{"Serial":"SN","Username":"admin","Password":"dummy","Streams":7}`))
	if err != nil || cfg.Streams != 7 { t.Fatal("valid config rejected") }
}
