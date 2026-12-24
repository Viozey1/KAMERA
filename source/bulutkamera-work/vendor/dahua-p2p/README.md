# Dahua P2P

Reverse-engineered implementation of the P2P transport Dahua/KBVision devices
use to reach the easy4ip cloud, carrying an ordinary RTSP session over a
NAT-punched UDP socket.

```
dh/      cloud protocol: UDP client, DH-HTTP, WSSE auth, device crypto, handshake
ptcp/    PTCP packet framing and session counters
tunnel/  TCP-over-PTCP realms, exposed as net.Conn
```

This module owns no logger. Callers may wire `Config.Trace` and `Config.Error`
to their logger; while nil, nothing is formatted.

## Install

```sh
go get github.com/blackjid/dahua-p2p
```

The root package performs the handshake, shares tunnels, and exposes each
device realm as a standard `net.Conn`. The `dh`, `ptcp`, and `tunnel`
subpackages expose the lower protocol layers for diagnostics and research.

## RTSP bridge

The included `cmd/dahua-p2p` executable exposes a device's RTSP port locally
for any standard RTSP client. It carries RTSP and interleaved RTP over the P2P
tunnel. The consuming client must use TCP transport; UDP media cannot cross
this TCP bridge.

```sh
docker network create cameras
docker run --rm --name dahua-p2p --network cameras -p 8554:8554 \
  -e DAHUA_SERIAL=YOUR_SERIAL \
  -e DAHUA_USERNAME=admin \
  -e DAHUA_PASSWORD=secret \
  ghcr.io/blackjid/dahua-p2p:latest
```

For example, an unmodified upstream go2rtc can consume the bridge as an
ordinary RTSP source:

```yaml
streams:
  camera:
    - rtsp://admin:secret@dahua-p2p:8554/cam/realmonitor?channel=1&subtype=0#transport=tcp
```

Run one bridge per Dahua device or NVR. Different channels and subtypes can
share that bridge and its P2P tunnel. The bridge establishes and owns one P2P
tunnel before it opens the RTSP listener, so the first RTSP client does not pay
the cloud handshake cost. If the initial handshake fails, the process exits so
the container runtime can restart it. If that tunnel later dies or retires, the
bridge also exits instead of starting a competing tunnel for the same device.

| Environment | Flag | Default | Purpose |
|---|---|---:|---|
| `DAHUA_SERIAL` | `-serial` | required | Device serial registered with easy4ip |
| `DAHUA_USERNAME` | `-username` | empty | Device username |
| `DAHUA_PASSWORD` | — | empty | Device password |
| `DAHUA_PASSWORD_FILE` | — | empty | File containing the device password |
| `LISTEN_ADDR` | `-listen` | `:8554` | RTSP TCP listen address |
| `DAHUA_P2P_PORT` | `-p2p-port` | `0` | Fixed local UDP port; `0` chooses one |
| `DAHUA_MAX_REALMS` | `-max-realms` | `8` | Connections per shared P2P tunnel |
| `DAHUA_MAX_CONNECTIONS` | `-max-connections` | `32` | Total concurrent RTSP clients |

Use `-debug` to print protocol traces.
The bridge owns one tunnel, so its effective connection limit is the lower of
`DAHUA_MAX_CONNECTIONS` and `DAHUA_MAX_REALMS`.

## Handshake

Four parties: this client, Dahua's main server, a relay agent, and the device.

| Step | Request | To | Purpose |
|---|---|---|---|
| 1 | `DHGET /probe/p2psrv` | `easy4ipcloud.com:8800` | discover infrastructure |
| 2 | `DHGET /online/p2psrv/{serial}` | main server | P2P server for this device |
| 3 | `DHGET /probe/device/{serial}` | P2P server | confirm device online |
| 4 | `DHGET /info/device/{serial}` | P2P server | encrypted info (randsalt, RTSP port) |
| 5 | `DHPOST /device/{serial}/p2p-channel` | main server | request channel, AES-encrypted local address |
| 6 | `DHGET /relay/agent` | relay server | agent address and token |
| 7 | `DHGET /relay/start/{token}` | agent | start agent session |
| 8 | read step 5 response | main server | device public and local addresses |
| 9 | `DHPOST /device/{serial}/relay-channel` | main server | authorize the agent |
| 10 | PTCP SYNC | agent | establish agent session |
| 11 | command `0x17` | agent | obtain the **sign** |
| 12 | STUN-like exchange, SYNC, `0x19`/`0x1A`/`0x1B` | device | hole punch and authenticate |

The handshake keeps one local UDP socket/source port while switching its
remote peer between the main server, P2P server, relay server, agent, and
device. The p2p-channel response is consumed while the socket is still pointed
at the main server, before it is switched to the relay host.

After /relay-channel authorizes the device, the client obtains the direct-path
sign from the agent and tries the direct STUN-like exchange first. Direct
punching probes the bounded public-port candidate window and the advertised
LAN address; on success, PTCP SYNC plus 0x19/0x1A/0x1B authenticates the direct
device path.

If direct punching fails, the client reconnects to the already allocated
agent and establishes a fresh PTCP SYNC session through it. This relay media
path does not require the direct-path sign or the 0x19 device-token exchange.
The relay-channel request uses a fresh device-auth nonce rather than reusing
the p2p-channel response nonce. If neither path establishes PTCP SYNC, the
handshake fails instead of reporting a false connection.

Devices with a per-device `randsalt` (all recent firmware) require
`key = MD5("user:Login to {randsalt}:pass")` uppercase, addresses encrypted
AES-OFB under `PBKDF2-SHA256(key, nonce, 20000)`, and each request signed with
`HMAC-SHA256(key, nonce ‖ date ‖ payload)`. Without valid credentials the
device answers the p2p-channel request with 403.

## PTCP

PTCP ("phony TCP") multiplexes connections over one UDP socket as *realms*.

```
┌──────────────────── Header (24 bytes) ─────────────────────┐
│ "PTCP" │ Sent(4) │ Recv(4) │ PID(4) │ LMID(4) │ RMID(4)    │
├──────────────────── Body (variable) ───────────────────────┤
│ Type(1) │ Length(3) │ Realm(4) │ Padding(4) │ Data(N)      │
└────────────────────────────────────────────────────────────┘
```

`0x00` SYNC, `0x10` payload, `0x11` BIND, `0x12` status (`CONN`/`DISC`),
`0x13` heartbeat, `0x17`-`0x1B` handshake commands.

Two framing rules are load-bearing:

- **Every non-SYNC packet needs a unique PID.** The device dedupes on PID and
  silently discards repeats; when ACKs and heartbeats shared one, the device's
  view of our receive window froze and video stalled after 2-3s. PID is
  `0x0000FFFF - (count & 0xFFFF)`; the mask keeps the high half zero, which is
  how the device always sees it.
- **Send order must match LMID order.** `sendPacket` holds `sendMu` across both
  the counter update and the UDP write, because a packet arriving out of LMID
  order is dropped.

Payloads fragment at 1280 bytes, matching the official app and keeping the
datagram (24 + 12 + 1280) inside common MTUs.

## Measuring loss

Inbound headers carry the device's view of the conversation, so loss is
observable without a capture. `Tunnel.Stats` exposes it and the tunnel traces
it every 30s while realms are active:

```
ptcp counters sent=23314 peer_recv=23302 out_unacked=12 out_msgs=179
              recv=124174150 peer_sent=124172858 in_skew=-1292 realms=7
```

`out_unacked` returns to 0 in a healthy tunnel; sustained growth means the
device has stopped consuming what we send. That is the failure that precedes
a tunnel refusing every BIND, and it is invisible to inbound liveness checks
because the device keeps sending packets of its own throughout. The heartbeat
loop watches the same signal and rebuilds the tunnel after
`outboundStallTimeout`. `in_skew` is normally slightly *negative* — the device's snapshot
predates packets we already consumed — and sustained growth is inbound loss.
`out_msgs` settles at a steady non-zero lag because the device advances `RMID`
more slowly than we emit coalesced ACKs.

Measured over 124 MB across 7 realms the device acknowledged every byte sent,
which is why no retransmission layer is implemented. Revisit if `out_unacked`
is seen climbing on some other network.

### Experimental authenticated TCP relay fallback

The independent engine now attempts a dedicated TCP relay only if the
authenticated P2P channel succeeded, the cloud policy explicitly includes
`tcprelay`, and the direct/UDP media paths failed without an authorization
rejection. The existing DHPOST/WSSE profile is retained. The TCP-specific
agent grant is matched to its request CSeq; no UDP relay token is reused.
A successful HTTP bind and matching TOU SYN/ACK are required before opening
client realms. TCP DATA and keepalive are separate from UDP PTCP framing.
401/403 are terminal, including already queued control-server denials.
No closed-source DMSS binaries or additional application credentials are used.

Evidence: the existing first engine's `core/tunnel.go`, `core/tcp_relay.go`
and `core/tou.go` describe the allocation path and wire format. The DMSS
3.0.5 analysis report identifies the TCP relay classes and bind endpoint
but does not prove wire compatibility. The dedicated allocation request,
strict CSeq/ACK matching and DHPOST dialect are tested locally with
simulated peers, not verified against a physical camera or production TCP
relay. Early failure of UDP setup before a successful P2P channel grant
does not trigger TCP fallback. A separate DMSS NameSolution discovery
protocol, NFPOST compatibility and per-realm TOU disconnect remain
unverified. The TCP connection is closed on framing errors and at tunnel
shutdown, and a maximum of 32 realm opens limits unconfirmed remote realm
cleanup, with no invented disconnect packet.
