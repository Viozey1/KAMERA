package dh

import (
    "errors"
    "fmt"
    "time"
)

// A missing final device-join acknowledgement is consistent with a retained
// or occupied relay session. It does not prove that the device is busy.
var ErrRelayJoinUnconfirmed = errors.New("relay device join unconfirmed")

const relayBusyRetryWindow = 35 * time.Second
const relayBusyRetryDelay = 4 * time.Second

func isAuthorizationFailure(err error) bool {
    return errors.Is(err,ErrAuthenticationFailed) || errors.Is(err,ErrProfileAuthorizationRejected)
}

func relayJoinUnconfirmed(err error) error {
    if isAuthorizationFailure(err) || !transportTimeout(err) { return err }
    // Separate from preflight ErrTimeout: this is an already authorized
    // device session, not a reason to change cloud identity.
    return fmt.Errorf("%w: %v",ErrRelayJoinUnconfirmed,err)
}

type handshakeAttempt func(HandshakeOptions)(*HandshakeResult,error)

func retryRelayJoin(opts HandshakeOptions, open handshakeAttempt, now func() time.Time, sleep func(time.Duration)) (*HandshakeResult,error) {
    var deadline time.Time
    for {
        result,err := open(opts)
        if err == nil { return result,nil }
        if isAuthorizationFailure(err) || !errors.Is(err,ErrRelayJoinUnconfirmed) { return nil,err }
        if deadline.IsZero() { deadline = now().Add(relayBusyRetryWindow) }
        if !now().Add(relayBusyRetryDelay).Before(deadline) { return nil,err }
        opts.trace("relay device join unconfirmed; waiting for retained session to expire")
        sleep(relayBusyRetryDelay)
        if !now().Before(deadline) { return nil,err }
        // open establishes a fresh socket, signed channel, and agent grant.
        // Its previous failed attempt owns and releases its allocated token.
    }
}

func retryRelayHandshake(opts HandshakeOptions, open handshakeAttempt) (*HandshakeResult,error) {
    return retryRelayJoin(opts,open,time.Now,time.Sleep)
}
