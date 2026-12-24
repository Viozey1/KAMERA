use async_trait::async_trait;
use std::cmp;
use tokio::net::UdpSocket;

pub enum PTCPEvent {
    Heartbeat,
    Connect(u32),
    Disconnect(u32),
    Data(u32, Vec<u8>),
}

pub struct PTCPPayload {
    pub realm: u32,
    pub data: Vec<u8>,
}

pub enum PTCPBody {
    Sync,
    Command(Vec<u8>),
    Payload(PTCPPayload),
    Bind(u32, u32),
    Status(u32, String),
    Heartbeat,
    Empty,
}

pub struct PTCPPacket {
    sent: u32,
    recv: u32,
    pid: u32,
    lmid: u32,
    rmid: u32,
    pub body: PTCPBody,
}

impl PTCPPayload {
    fn parse(data: &[u8]) -> Option<PTCPPayload> {
        if data.len() < 12 || data[0] != 0x10 {
            return None;
        }
        let header = u32::from_be_bytes(data[0..4].try_into().ok()?);
        let length = (header & 0xFFFF) as usize;
        let realm = u32::from_be_bytes(data[4..8].try_into().ok()?);
        let padding = u32::from_be_bytes(data[8..12].try_into().ok()?);
        if padding != 0 || length != data.len().saturating_sub(12) {
            return None;
        }
        Some(PTCPPayload { realm, data: data[12..].to_vec() })
    }

    fn serialize(&self) -> Vec<u8> {
        let length = self.data.len() as u32;
        let header = 0x10000000 | length;
        let header = header.to_be_bytes();
        let realm = self.realm.to_be_bytes();
        let padding = 0u32.to_be_bytes();

        [
            header.to_vec(),
            realm.to_vec(),
            padding.to_vec(),
            self.data.clone(),
        ]
        .concat()
    }
}

impl std::fmt::Debug for PTCPPayload {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(
            f,
            "length: {}, realm: 0x{:08x}, data: [{}{}]",
            self.data.len(),
            self.realm,
            self.data[0..cmp::min(self.data.len(), 16)]
                .iter()
                .map(|b| format!("{:02x}", b))
                .collect::<Vec<_>>()
                .join(" "),
            if self.data.len() > 16 { " ..." } else { "" },
        )
    }
}

impl std::fmt::Debug for PTCPBody {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            PTCPBody::Sync => write!(f, "Sync"),
            PTCPBody::Command(data) => write!(
                f,
                "Command([{}])",
                data.iter()
                    .map(|b| format!("{:02x}", b))
                    .collect::<Vec<_>>()
                    .join(" ")
            ),
            PTCPBody::Payload(payload) => write!(f, "{:?}", payload),
            PTCPBody::Bind(realm, port) => {
                write!(f, "Bind {{ realm: 0x{:08x}, port: {} }}", realm, port)
            }
            PTCPBody::Status(realm, status) => {
                write!(f, "Status {{ realm: 0x{:08x}, status: {} }}", realm, status)
            }
            PTCPBody::Heartbeat => write!(f, "Heartbeat"),
            PTCPBody::Empty => write!(f, "Empty"),
        }
    }
}

impl std::fmt::Debug for PTCPPacket {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(
            f,
            "PTCPPacket {{ sent: {}, recv: {}, pid: 0x{:08x}, lmid: 0x{:08x}, rmid: 0x{:08x}, body: {:?} }}",
            self.sent, self.recv, self.pid, self.lmid, self.rmid, self.body
        )
    }
}

impl PTCPBody {
    fn parse(data: &[u8]) -> Option<PTCPBody> {
        if data.is_empty() {
            return Some(PTCPBody::Empty);
        }
        if data.len() < 4 {
            return None;
        }
        match data[0] {
            0x00 => Some(PTCPBody::Sync),
            0x10 => PTCPPayload::parse(data).map(PTCPBody::Payload),
            0x11 => {
                if data.len() < 16 { return None; }
                let realm = u32::from_be_bytes(data[4..8].try_into().ok()?);
                let port = u32::from_be_bytes(data[12..16].try_into().ok()?);
                Some(PTCPBody::Bind(realm, port))
            }
            0x12 => {
                if data.len() < 12 { return None; }
                let realm = u32::from_be_bytes(data[4..8].try_into().ok()?);
                let status = String::from_utf8_lossy(&data[12..]).to_string();
                Some(PTCPBody::Status(realm, status))
            }
            0x13 => Some(PTCPBody::Heartbeat),
            _ => Some(PTCPBody::Command(data.to_vec())),
        }
    }

    fn serialize(&self) -> Vec<u8> {
        match self {
            PTCPBody::Sync => b"\x00\x03\x01\x00".to_vec(),
            PTCPBody::Command(data) => data.to_vec(),
            PTCPBody::Payload(payload) => payload.serialize(),
            PTCPBody::Bind(realm, port) => [
                b"\x11\x00\x00\x00".to_vec(),
                realm.to_be_bytes().to_vec(),
                b"\x00\x00\x00\x00".to_vec(),
                port.to_be_bytes().to_vec(),
                b"\x7f\x00\x00\x01".to_vec(),
            ]
            .concat(),
            PTCPBody::Status(realm, status) => [
                b"\x12\x00\x00\x00".to_vec(),
                realm.to_be_bytes().to_vec(),
                b"\x00\x00\x00\x00".to_vec(),
                status.as_bytes().to_vec(),
            ]
            .concat(),
            PTCPBody::Heartbeat => b"\x13\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00".to_vec(),
            PTCPBody::Empty => Vec::new(),
        }
    }

    fn len(&self) -> usize {
        match self {
            PTCPBody::Sync => 4,
            PTCPBody::Command(data) => data.len(),
            PTCPBody::Payload(payload) => payload.data.len() + 12,
            PTCPBody::Bind(_, _) => 20,
            PTCPBody::Status(_, status) => status.len() + 12,
            PTCPBody::Heartbeat => 12,
            PTCPBody::Empty => 0,
        }
    }
}

impl PTCPPacket {
    fn parse(data: &[u8]) -> Option<PTCPPacket> {
        if data.len() < 24 || &data[0..4] != b"PTCP" {
            return None;
        }
        let sent = u32::from_be_bytes(data[4..8].try_into().ok()?);
        let recv = u32::from_be_bytes(data[8..12].try_into().ok()?);
        let pid = u32::from_be_bytes(data[12..16].try_into().ok()?);
        let lmid = u32::from_be_bytes(data[16..20].try_into().ok()?);
        let rmid = u32::from_be_bytes(data[20..24].try_into().ok()?);
        let body = PTCPBody::parse(&data[24..])?;
        Some(PTCPPacket { sent, recv, pid, lmid, rmid, body })
    }

    fn serialize(&self) -> Vec<u8> {
        [
            b"PTCP".to_vec(),
            self.sent.to_be_bytes().to_vec(),
            self.recv.to_be_bytes().to_vec(),
            self.pid.to_be_bytes().to_vec(),
            self.lmid.to_be_bytes().to_vec(),
            self.rmid.to_be_bytes().to_vec(),
            self.body.serialize(),
        ]
        .concat()
    }

    fn try_print_data(&self) {
        if let PTCPBody::Payload(p) = &self.body {
            if p.data.len() > 4 && p.data.iter().all(|b| *b < 0x80) {
                println!("{}", String::from_utf8_lossy(&p.data));
            }
        }
    }
}

pub struct PTCPSession {
    sent: u32,
    recv: u32,
    count: u32,
    id: u32,
    rmid: u32,
}

impl PTCPSession {
    pub fn new() -> PTCPSession {
        PTCPSession {
            sent: 0,
            recv: 0,
            count: 0,
            id: 0,
            rmid: 0,
        }
    }

    pub fn send(&mut self, body: PTCPBody) -> PTCPPacket {
        let sent = self.sent;
        let recv = self.recv;
        let pid = match body {
            PTCPBody::Sync => 0x0002FFFF,
            _ => 0x0000FFFF - self.count,
        };
        let lmid = self.id;
        let rmid = self.rmid;

        /*
         * Update counters
         */
        self.sent += body.len() as u32;

        self.id += 1;
        self.count += match body {
            PTCPBody::Sync => 0,
            PTCPBody::Empty => 0,
            _ => 1,
        };

        PTCPPacket {
            sent,
            recv,
            pid,
            lmid,
            rmid,
            body,
        }
    }

    pub fn recv(&mut self, packet: PTCPPacket) -> PTCPPacket {
        self.recv += packet.body.len() as u32;
        self.rmid = packet.lmid;

        packet
    }
}

#[async_trait]
pub trait PTCP {
    async fn ptcp_request(&self, packet: PTCPPacket);
    async fn ptcp_read(&self) -> PTCPPacket;
}

#[async_trait]
impl PTCP for UdpSocket {
    async fn ptcp_request(&self, packet: PTCPPacket) {
        println!(">>> {}", self.peer_addr().unwrap());
        println!("{:?}", packet);
        packet.try_print_data();
        println!("---");

        let packet = packet.serialize();
        self.send(&packet).await.unwrap();
    }

    async fn ptcp_read(&self) -> PTCPPacket {
        // PTCP runs over UDP: malformed or unrelated datagrams must not panic
        // the session. Receive a full UDP datagram before parsing it.
        let mut buf = vec![0u8; 65_536];
        loop {
            let n = match self.recv(&mut buf).await {
                Ok(n) => n,
                Err(e) => {
                    eprintln!("PTCP UDP receive error: {}", e);
                    tokio::time::sleep(std::time::Duration::from_millis(100)).await;
                    continue;
                }
            };
            if let Some(packet) = PTCPPacket::parse(&buf[..n]) {
                println!("<<< {}", self.peer_addr().map(|a| a.to_string()).unwrap_or_default());
                println!("{:?}", packet);
                packet.try_print_data();
                println!("---");
                return packet;
            }
            println!("PTCP: malformed datagram ignored ({} bytes)", n);
        }
    }

    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rejects_short_or_non_ptcp_datagrams() {
        assert!(PTCPPacket::parse(&[]).is_none());
        assert!(PTCPPacket::parse(b"not a ptcp packet").is_none());
        assert!(PTCPPacket::parse(b"PTCP").is_none());
    }

    #[test]
    fn rejects_truncated_bind_and_status_bodies() {
        let mut bind = b"PTCP".to_vec();
        bind.extend_from_slice(&[0; 20]);
        bind.extend_from_slice(&[0x11, 0, 0, 0]);
        assert!(PTCPPacket::parse(&bind).is_none());

        let mut status = b"PTCP".to_vec();
        status.extend_from_slice(&[0; 20]);
        status.extend_from_slice(&[0x12, 0, 0, 0]);
        assert!(PTCPPacket::parse(&status).is_none());
    }

    #[test]
    fn rejects_payload_length_mismatch() {
        let mut payload = b"PTCP".to_vec();
        payload.extend_from_slice(&[0; 20]);
        payload.extend_from_slice(&[0x10, 0, 0, 5]);
        payload.extend_from_slice(&[0; 8]);
        payload.extend_from_slice(b"abc");
        assert!(PTCPPacket::parse(&payload).is_none());
    }

    #[test]
    fn rejects_nonzero_payload_padding() {
        let mut payload = b"PTCP".to_vec();
        payload.extend_from_slice(&[0; 20]);
        payload.extend_from_slice(&[0x10, 0, 0, 3]);
        payload.extend_from_slice(&[0; 4]);
        payload.extend_from_slice(&[0, 0, 0, 1]);
        payload.extend_from_slice(b"abc");
        assert!(PTCPPacket::parse(&payload).is_none());
    }

    #[test]
    fn accepts_valid_payload_datagram() {
        let mut payload = b"PTCP".to_vec();
        payload.extend_from_slice(&[0; 20]);
        payload.extend_from_slice(&[0x10, 0, 0, 3]);
        payload.extend_from_slice(&[0; 8]);
        payload.extend_from_slice(b"abc");
        let packet = PTCPPacket::parse(&payload).expect("valid PTCP payload");
        match packet.body {
            PTCPBody::Payload(p) => assert_eq!(p.data, b"abc"),
            _ => panic!("expected payload body"),
        }
    }
}
