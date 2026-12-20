use async_trait::async_trait;
use aes::Aes256;
use base64::{engine::general_purpose::STANDARD as B64, Engine};
use hmac::{Hmac, Mac};
use md5::Md5;
use ofb::cipher::{KeyIvInit, StreamCipher};
use pbkdf2::pbkdf2_hmac;
use sha1::Digest;
use sha2::Sha256;
use std::{collections::HashMap, net::SocketAddrV4};
use tokio::{net::UdpSocket, time};
use xml::reader::{EventReader, XmlEvent};

use crate::ptcp::{PTCPBody, PTCPSession, PTCP};

static MAIN_SERVER: &str = "www.easy4ipcloud.com:8800";

// Public SmartPSS/Easy4ip client credentials authenticate to the cloud only.
static CLOUD_USERNAME: &str = "cba1b29e32cb17aa46b8ff9e73c7f40b";
static CLOUD_USERKEY: &str = "996103384cdf19179e19243e959bbf8b";
const INFO_KEY: &[u8; 32] = b"kRjmsUB&ezmdGLL67H#$ojw@XflcaIaf";
const INFO_IV: &[u8; 16] = b"MydvJw*Iw1w&i^kk";
const LOCAL_IV: &[u8; 16] = b"2z52*lk9o6HRyJrf";
type Aes256Ofb = ofb::Ofb<Aes256>;
type HmacSha256 = Hmac<Sha256>;

fn decrypt_device_info(encoded: &str) -> Option<String> {
    if encoded.is_empty() { return None; }
    let mut bytes = B64.decode(encoded).ok()?;
    let mut cipher = Aes256Ofb::new_from_slices(INFO_KEY, INFO_IV).ok()?;
    cipher.apply_keystream(&mut bytes);
    String::from_utf8(bytes).ok()
}

fn device_key(username: &str, password: &str, randsalt: &str) -> Vec<u8> {
    let input = format!("{}:Login to {}:{}", username, randsalt, password);
    format!("{:X}", Md5::digest(input.as_bytes())).into_bytes()
}

fn crypt_local_addr(key: &[u8], nonce: u32, data: &mut Vec<u8>) {
    let mut derived = [0u8; 32];
    pbkdf2_hmac::<Sha256>(key, nonce.to_string().as_bytes(), 20_000, &mut derived);
    let mut cipher = Aes256Ofb::new_from_slices(&derived, LOCAL_IV)
        .expect("Dahua local-address AES key/IV invalid");
    cipher.apply_keystream(data);
}

fn encrypt_local_addr(key: &[u8], nonce: u32, address: &str) -> String {
    let mut bytes = address.as_bytes().to_vec();
    crypt_local_addr(key, nonce, &mut bytes);
    B64.encode(bytes)
}

fn decrypt_local_addr(key: &[u8], nonce: u32, encoded: &str) -> String {
    let mut bytes = B64.decode(encoded).expect("Dahua encrypted LocalAddr is invalid base64");
    crypt_local_addr(key, nonce, &mut bytes);
    String::from_utf8(bytes).expect("Dahua decrypted LocalAddr is not UTF-8")
}

fn device_auth(username: &str, key: &[u8], nonce: u32, randsalt: &str, payload: &str) -> String {
    let created = chrono::Utc::now().timestamp();
    let message = format!("{}{}{}", nonce, created, payload);
    let mut mac = HmacSha256::new_from_slice(key).expect("HMAC key invalid");
    mac.update(message.as_bytes());
    let digest = B64.encode(mac.finalize().into_bytes());
    let salt_xml = if randsalt.is_empty() { String::new() }
        else { format!("<RandSalt>{}</RandSalt>", randsalt) };
    format!("<CreateDate>{}</CreateDate><DevAuth>{}</DevAuth><Nonce>{}</Nonce>{}<UserName>{}</UserName>",
        created, digest, nonce, salt_xml, username)
}

fn ip_to_bytes(ip: &str) -> Vec<u8> {
    let addr: SocketAddrV4 = ip.parse().unwrap();
    let ip = addr.ip().octets();
    let port = addr.port();

    let mut bytes = Vec::new();
    bytes.extend_from_slice(&port.to_be_bytes());
    bytes.extend_from_slice(&ip);

    bytes.iter().map(|b| !b).collect()
}

async fn read_with_stage(socket: &UdpSocket, stage: &str) -> DHResponse {
    match tokio::time::timeout(std::time::Duration::from_secs(8), socket.dh_read_raw()).await {
        Ok(response) => response,
        Err(_) => panic!("Dahua P2P cevap zaman asimi: {}", stage),
    }
}

pub async fn p2p_handshake(
    socket: UdpSocket,
    serial: String,
    relay_mode: bool,
    device_username: String,
    device_password: String,
) -> (UdpSocket, PTCPSession) {
    let mut cseq = 0;

    socket.connect(MAIN_SERVER).await.unwrap();

    socket.dh_request("/probe/p2psrv", None, &mut cseq).await;
    read_with_stage(&socket, "bulut sunucu kesfi").await;

    socket
        .dh_request(
            format!("/online/p2psrv/{}", serial).as_ref(),
            None,
            &mut cseq,
        )
        .await;
    let p2psrv_response = read_with_stage(&socket, "cihaz P2P sunucusu sorgusu").await;
    assert!(p2psrv_response.code < 300, "P2P sunucusu sorgusu HTTP {}", p2psrv_response.code);
    let p2psrv = &p2psrv_response.body.unwrap()["body/US"];

    socket.dh_request("/online/relay", None, &mut cseq).await;
    let relay_response = read_with_stage(&socket, "relay sunucusu sorgusu").await;
    assert!(relay_response.code < 300, "Relay sunucusu sorgusu HTTP {}", relay_response.code);
    let relay = &relay_response.body.unwrap()["body/Address"];

    let socket2 = UdpSocket::bind("0.0.0.0:0").await.unwrap();
    socket2.connect(p2psrv).await.unwrap();

    socket2
        .dh_request(
            format!("/probe/device/{}", serial).as_ref(),
            None,
            &mut cseq,
        )
        .await;
    read_with_stage(&socket2, "cihaz P2P sunucusu yaniti").await;

    // Read and decrypt the device-specific password salt before opening its channel.
    socket2.dh_request(format!("/info/device/{}", serial).as_ref(), None, &mut cseq).await;
    // Some firmware/cloud nodes return an empty Info or no Info response at all.
    // Treat this as "legacy/no-salt" rather than aborting the entire handshake.
    let info_response = tokio::time::timeout(
        std::time::Duration::from_secs(4),
        socket2.dh_read_raw(),
    ).await.ok();
    let info_encoded = info_response.as_ref()
        .filter(|response| response.code < 300)
        .and_then(|response| response.body.as_ref())
        .and_then(|body| body.get("body/Info"))
        .map(String::as_str)
        .unwrap_or("");
    let randsalt = decrypt_device_info(info_encoded)
        .and_then(|json| serde_json::from_str::<serde_json::Value>(&json).ok())
        .and_then(|value| value.get("randsalt").and_then(|v| v.as_str()).map(str::to_owned))
        .unwrap_or_default();

    let key = device_key(&device_username, &device_password, &randsalt);
    let nonce: u32 = rand::random::<u32>() & 0x7fff_ffff;
    let local_addr = format!("127.0.0.1:{}", socket.local_addr().unwrap().port());
    let cid: [u8; 8] = rand::random();
    let (address_xml, auth) = if randsalt.is_empty() {
        (
            format!("<IpEncrpt>true</IpEncrpt><LocalAddr>{}</LocalAddr>", local_addr),
            String::new(),
        )
    } else {
        let encrypted_addr = encrypt_local_addr(&key, nonce, &local_addr);
        let auth = device_auth(&device_username, &key, nonce, &randsalt, &encrypted_addr);
        (
            format!("<IpEncrptV2>true</IpEncrptV2><LocalAddr>{}</LocalAddr>", encrypted_addr),
            auth,
        )
    };

    socket.dh_request(
        format!("/device/{}/p2p-channel", serial).as_ref(),
        Some(format!(
            "<body>{}<Identify>{}</Identify>{}<version>5.0.0</version></body>",
            auth,
            cid.iter().map(|b| format!("{:x}", b)).collect::<Vec<_>>().join(" "),
            address_xml,
        ).as_ref()),
        &mut cseq,
    ).await;

    socket2.connect(relay).await.unwrap();

    socket2.dh_request("/relay/agent", None, &mut cseq).await;
    let data = read_with_stage(&socket2, "relay agent bilgisi").await.body.unwrap();
    let token = &data["body/Token"];
    let agent = &data["body/Agent"];

    socket2.connect(agent).await.unwrap();

    socket2
        .dh_request(
            format!("/relay/start/{}", token).as_ref(),
            Some("<body><Client>:0</Client></body>"),
            &mut cseq,
        )
        .await;
    read_with_stage(&socket2, "relay agent oturumu").await;

    let mut res = read_with_stage(&socket, "P2P kanal onayi").await;

    if res.code == 100 {
        res = read_with_stage(&socket, "P2P kanal ara yaniti").await;
    }

    if res.code >= 400 {
        if res.code == 403 {
            panic!("Dahua Easy4ip HTTP 403: P2P kanal istegi cihaz/hesap tarafinda yetkilendirilmedi. Bu istemci surumu kanal yetkilendirme akisini desteklemiyor; relay moduna gecmek bu hatayi gidermez. Kameranin Easy4ip hesap baglantisini ve model/firmware uyumlulugunu kontrol edin.");
        }

        panic!("Dahua Easy4ip yaniti: {}", res.status);
    }

    let data = res.body.unwrap();
    let device_laddr = if randsalt.is_empty() {
        data["body/LocalAddr"].clone()
    } else {
        let server_nonce: u32 = data["body/Nonce"].parse()
            .expect("Dahua P2P response did not contain a valid Nonce");
        decrypt_local_addr(&key, server_nonce, &data["body/LocalAddr"])
    };
    let device = &data["body/PubAddr"];
    let relay_auth = if randsalt.is_empty() {
        String::new()
    } else {
        let server_nonce: u32 = data["body/Nonce"].parse()
            .expect("Dahua P2P response did not contain a valid Nonce");
        device_auth(&device_username, &key, server_nonce, &randsalt, "")
    };

    // not necessary when relay_mode is true, but UDP is connectionless
    socket.connect(device).await.unwrap();

    socket2.connect(MAIN_SERVER).await.unwrap();

    socket2
        .dh_request(
            format!("/device/{}/relay-channel", serial).as_ref(),
            Some(format!("<body>{}<agentAddr>{}</agentAddr></body>", relay_auth, agent).as_ref()),
            &mut cseq,
        )
        .await;

    socket2.connect(agent).await.unwrap();
    // TODO check timeout
    read_with_stage(&socket2, "cihaz P2P sunucusu yaniti").await;

    let mut session = PTCPSession::new();

    socket2.ptcp_request(session.send(PTCPBody::Sync)).await;
    session.recv(socket2.ptcp_read().await);

    if relay_mode {
        return (socket2, session);
    }

    socket2
        .ptcp_request(session.send(PTCPBody::Command(
            b"\x17\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00".to_vec(),
        )))
        .await;
    let mut res = session.recv(socket2.ptcp_read().await);

    while let PTCPBody::Empty = res.body {
        res = session.recv(socket2.ptcp_read().await);
    }

    let sign = match res.body {
        PTCPBody::Command(ref c) => &c[12..],
        _ => panic!("Invalid response"),
    };

    println!(
        "Sign: {}",
        sign.iter()
            .map(|b| format!("{:02x}", b))
            .collect::<Vec<_>>()
            .join("")
    );

    let cookie: [u8; 4] = rand::random();
    let trans_id: [u8; 12] = rand::random();
    let cid: Vec<u8> = cid.iter().map(|b| !b).collect();

    println!(">>> {}", socket.peer_addr().unwrap());
    let data = [
        b"\xff\xfe\xff\xe7".to_vec(),
        cookie.to_vec(),
        trans_id.to_vec(),
        b"\x7f\xd5\xff\xf7".to_vec(),
        cid.clone(),
        b"\xff\xfb\xff\xf7\xff\xfe".to_vec(),
        ip_to_bytes(&device),
    ]
    .concat();
    println!(
        "Raw [{}]",
        data.iter()
            .map(|b| format!("{:02x}", b))
            .collect::<Vec<_>>()
            .join(" ")
    );
    socket.send(&data).await.unwrap();
    println!("---");

    println!("<<< {}", socket.peer_addr().unwrap());
    let mut buf = [0u8; 4096];

    let result = time::timeout(time::Duration::from_secs(5), socket.recv(&mut buf)).await;

    if result.is_err() {
        println!("Timeout occurred while waiting for a response from the device.");
        println!(
            "If the issue persists, you may need to use relay mode (--relay) with this device."
        );
        panic!("Timeout");
    }

    let n = result.unwrap().unwrap();
    println!(
        "Raw [{}]",
        buf[0..n]
            .iter()
            .map(|b| format!("{:02x}", b))
            .collect::<Vec<_>>()
            .join(" ")
    );
    println!("---");

    let rtrans_id = &buf[8..20];

    println!(">>> {}", socket.peer_addr().unwrap());
    let data = [
        b"\xfe\xfe\xff\xe7".to_vec(),
        cookie.to_vec(),
        rtrans_id.to_vec(),
        b"\x7f\xd6\xff\xf7".to_vec(),
        cid.clone(),
        b"\xff\xfb\xff\xf7\xff\xfe".to_vec(),
        ip_to_bytes(&device_laddr),
    ]
    .concat();
    println!(
        "Raw [{}]",
        data.iter()
            .map(|b| format!("{:02x}", b))
            .collect::<Vec<_>>()
            .join(" ")
    );
    socket.send(&data).await.unwrap();
    println!("---");

    // read 5 times
    for _ in 0..5 {
        println!("<<< {}", socket.peer_addr().unwrap());
        let n = socket.recv(&mut buf).await.unwrap();
        println!(
            "Raw [{}]",
            buf[0..n]
                .iter()
                .map(|b| format!("{:02x}", b))
                .collect::<Vec<_>>()
                .join(" ")
        );
        println!("---");
    }

    let mut session = PTCPSession::new();

    socket.ptcp_request(session.send(PTCPBody::Sync)).await;
    let mut res = session.recv(socket.ptcp_read().await);
    assert!(matches!(res.body, PTCPBody::Sync), "Invalid response");

    socket
        .ptcp_request(
            session.send(PTCPBody::Command(
                [
                    b"\x19\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00".to_vec(),
                    sign.to_vec(),
                ]
                .concat(),
            )),
        )
        .await;

    res = session.recv(socket.ptcp_read().await);
    while let PTCPBody::Empty = res.body {
        res = session.recv(socket.ptcp_read().await);
    }
    match res.body {
        PTCPBody::Command(ref c) => {
            assert_eq!(c[0], 0x1A, "Invalid response");
        }
        _ => panic!("Invalid response"),
    }

    socket
        .ptcp_request(session.send(PTCPBody::Command(
            b"\x1b\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00".to_vec(),
        )))
        .await;
    res = session.recv(socket.ptcp_read().await);

    assert!(matches!(res.body, PTCPBody::Empty), "Invalid response");

    (socket, session)
}

#[derive(Debug)]
#[allow(dead_code)]
struct DHResponse {
    version: String,
    code: u16,
    status: String,
    headers: HashMap<String, String>,
    body: Option<HashMap<String, String>>,
}

impl DHResponse {
    fn parse_body(body: &str) -> HashMap<String, String> {
        // XmlBody::Value("")
        let mut parser = EventReader::from_str(body);
        let mut stack = Vec::new();
        let mut tree = HashMap::new();

        loop {
            match parser.next() {
                Ok(XmlEvent::StartElement { name, .. }) => {
                    stack.push(name.local_name);
                }
                Ok(XmlEvent::EndElement { .. }) => {
                    stack.pop().unwrap();
                }
                Ok(XmlEvent::Characters(s)) => {
                    let key = stack.as_slice().join("/");
                    tree.insert(key, s);
                }
                Ok(XmlEvent::EndDocument) => {
                    break;
                }
                Err(e) => panic!("Error: {}", e),
                _ => {}
            }
        }

        tree
    }

    fn parse_response(res: &str) -> DHResponse {
        // split head and body by "\r\n\r\n"
        let mut parts = res.split("\r\n\r\n");
        let head = parts.next().unwrap();
        let body = parts.next().unwrap();

        let mut head_parts = head.split("\r\n");
        let mut status_line = head_parts.next().unwrap().split(" ");
        let version = status_line.next().unwrap().to_string();
        let code = status_line.next().unwrap().parse::<u16>().unwrap();
        let status = status_line.next().unwrap().to_string();

        let mut headers = HashMap::new();
        for line in head_parts {
            let mut parts = line.split(": ");
            let key = parts.next().unwrap().to_string();
            let value = parts.next().unwrap().to_string();
            headers.insert(key, value);
        }

        let body = match body.trim().len() {
            0 => None,
            _ => Some(DHResponse::parse_body(body)),
        };

        DHResponse {
            version,
            code,
            status,
            headers,
            body,
        }
    }
}

#[async_trait]
trait DHP2P {
    async fn dh_request(&self, path: &str, body: Option<&str>, seq: &mut u32);
    async fn dh_read_raw(&self) -> DHResponse;

    async fn dh_read(&self) -> DHResponse {
        let res = self.dh_read_raw().await;

        assert!(res.code < 300, "Error response: {}", res.status);

        res
    }
}

#[async_trait]
impl DHP2P for UdpSocket {
    async fn dh_request(&self, path: &str, body: Option<&str>, seq: &mut u32) {
        let method = match body {
            Some(_) => "DHPOST",
            None => "DHGET",
        };

        let body = match body {
            Some(s) => s,
            None => "",
        };

        // random a 32-bit number
        let nonce = rand::random::<u32>();
        // iso8601 time string
        let currdate = chrono::Utc::now().to_rfc3339_opts(chrono::SecondsFormat::Secs, true);
        let pwd = format!("{}{}DHP2P:{}:{}", nonce, currdate, CLOUD_USERNAME, CLOUD_USERKEY);

        // sha1 then base64
        let mut hasher = sha1::Sha1::new();
        hasher.update(pwd);
        let hash_digest = hasher.finalize();
        let digest = base64::engine::general_purpose::STANDARD.encode(&hash_digest);

        *seq += 1;

        let req = format!("\
            {} {} HTTP/1.1\r\n\
            CSeq: {}\r\n\
            Authorization: WSSE profile=\"UsernameToken\"\r\n\
            X-WSSE: UsernameToken Username=\"{}\", PasswordDigest=\"{}\", Nonce=\"{}\", Created=\"{}\"\r\n\r\n{}",
            method, path, seq, CLOUD_USERNAME, digest, nonce, currdate, body,
        );

        println!(">>> {}", self.peer_addr().unwrap());
        println!("{}", req);
        println!("---");

        self.send(req.as_bytes()).await.unwrap();
    }

    async fn dh_read_raw(&self) -> DHResponse {
        println!("### {}", self.peer_addr().unwrap());

        let mut buf = [0u8; 4096];
        let n = self.recv(&mut buf).await.unwrap();
        let res = String::from_utf8_lossy(&buf[0..n]);

        println!("<<< {}", self.peer_addr().unwrap());
        println!("{}", res);
        println!("---");

        let res = DHResponse::parse_response(&res);
        println!("{:?}", res);

        res
    }
}
