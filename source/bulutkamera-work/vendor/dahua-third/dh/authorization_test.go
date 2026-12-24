package dh

import (
	"errors"
	"testing"
)

func TestCloudAuthorizationFailureIsTerminal(t *testing.T) {
	for _, response := range []string{"HTTP/1.1 401 Unauthorized\r\n\r\n", "HTTP/1.1 403 Forbidden\r\n\r\n", "HTTP/1.1 403 Forbidden", "DHP2P/1.0 401 Unauthorized", "DHP2P/1.0 403 Forbidden\r\n\r\n"} {
		if _, err := checkedResponse([]byte(response)); !errors.Is(err, ErrAuthenticationFailed) {
			t.Fatalf("expected authorization failure, got %v", err)
		}
	}
	for _, response := range []string{"HTTP/1.1 100 Continue\r\n\r\n", "HTTP/1.1 200 OK\r\n\r\n"} {
		if _, err := checkedResponse([]byte(response)); err != nil {
			t.Fatalf("expected accepted response: %v", err)
		}
	}
	if _, err := checkedResponse([]byte("HTTP/1.1 404 Not Found\r\n\r\n")); err == nil {
		t.Fatal("expected protocol failure")
	}
}
