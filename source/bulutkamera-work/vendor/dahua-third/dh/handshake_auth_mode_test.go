package dh

import "testing"

func TestUsesDeviceAuth(t *testing.T) {
    base := HandshakeOptions{DeviceUsername: "admin", DevicePassword: "secret"}
    tests := []struct {
        name string
        opts HandshakeOptions
        salt string
        want bool
    }{
        {name: "explicit Type-0 ignores available credentials and salt", opts: HandshakeOptions{DeviceUsername: "admin", DevicePassword: "secret", ForceLegacyAuth: true}, salt: "salt", want: false},
        {name: "Type-1 uses device auth when RandSalt is available", opts: base, salt: "salt", want: true},
        {name: "automatic mode keeps legacy auto-auth behavior", opts: base, salt: "salt", want: true},
        {name: "missing RandSalt does not attempt Type-1", opts: base, salt: "", want: false},
        {name: "missing credentials does not attempt Type-1", opts: HandshakeOptions{DevicePassword: "secret"}, salt: "salt", want: false},
    }
    for _, tt := range tests {
        t.Run(tt.name, func(t *testing.T) {
            if got := usesDeviceAuth(tt.opts, tt.salt); got != tt.want {
                t.Fatalf("usesDeviceAuth() = %v, want %v", got, tt.want)
            }
        })
    }
}
