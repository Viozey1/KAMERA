from pathlib import Path

root = Path("source/bulutkamera-work")
if not root.exists():
    root = Path("bulutkamera-work")

cargo = root / "rust/Cargo.toml"
s = cargo.read_text()
needle = 'base64 = "0.21.5"\n'
deps = ('aes = "0.8"\n' 'cipher = "0.4"\n' 'ofb = "0.6"\n'
        'pbkdf2 = "0.12"\n' 'sha2 = "0.10"\n' 'hmac = "0.12"\n'
        'md-5 = "0.10"\n' 'serde_json = "1"\n')
if 'pbkdf2 = "0.12"' not in s:
    s = s.replace(needle, needle + deps)
cargo.write_text(s)

dh = root / "rust/src/dh.rs"
s = dh.read_text()
s = s.replace("use base64::Engine;\nuse sha1::Digest;\n", """use aes::Aes256;
use base64::{engine::general_purpose::STANDARD as B64, Engine};
use hmac::{Hmac, Mac};
use md5::Md5;
use ofb::cipher::{KeyIvInit, StreamCipher};
use pbkdf2::pbkdf2_hmac;
use sha1::Digest;
use sha2::Sha256;
""")
s = s.replace('static USERNAME: &str = "cba1b29e32cb17aa46b8ff9e73c7f40b";\nstatic USERKEY: &str = "996103384cdf19179e19243e959bbf8b";\n', """// Public SmartPSS/Easy4ip client credentials authenticate to the cloud only.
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
""")
s = s.replace("    relay_mode: bool,\n) -> (UdpSocket, PTCPSession) {", "    relay_mode: bool,\n    device_username: String,\n    device_password: String,\n) -> (UdpSocket, PTCPSession) {")
old = """    /*
    TODO add support for device info request
    socket2
        .dh_request(
            format!("/info/device/{}", serial).as_ref(),
            None,
            &mut cseq,
        )
        .await;
    socket2.dh_read().await;
    */

    let cid: [u8; 8] = rand::random();

    socket
        .dh_request(
            format!("/device/{}/p2p-channel", serial).as_ref(),
            Some(format!(
                "<body><Identify>{}</Identify><IpEncrpt>true</IpEncrpt><LocalAddr>127.0.0.1:{}</LocalAddr><version>5.0.0</version></body>",
                cid.iter().map(|b| format!("{:x}", b)).collect::<Vec<_>>().join(" "),
                socket.local_addr().unwrap().port(),
            ).as_ref()),
            &mut cseq,
        )
        .await;
"""
new = """    // Read and decrypt the device-specific password salt before opening its channel.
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
"""
if old not in s:
    raise SystemExit("Legacy P2P block not found; refusing partial patch")
s = s.replace(old, new)
s = s.replace("""    let data = res.body.unwrap();
    let device_laddr = &data["body/LocalAddr"];
    let device = &data["body/PubAddr"];
""", """    let data = res.body.unwrap();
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
""")
s = s.replace('Some(format!("<body><agentAddr>{}</agentAddr></body>", agent).as_ref()),',
              'Some(format!("<body>{}<agentAddr>{}</agentAddr></body>", relay_auth, agent).as_ref()),')
s = s.replace('socket.connect(device_laddr).await.unwrap();', 'socket.connect(device_laddr.as_str()).await.unwrap();')
s = s.replace('format!("{}{}DHP2P:{}:{}", nonce, currdate, USERNAME, USERKEY)',
              'format!("{}{}DHP2P:{}:{}", nonce, currdate, CLOUD_USERNAME, CLOUD_USERKEY)')
s = s.replace('method, path, seq, USERNAME, digest, nonce, currdate, body,',
              'method, path, seq, CLOUD_USERNAME, digest, nonce, currdate, body,')
# Bound every Dahua UDP response wait and report the exact handshake stage.
s = s.replace(
    'pub async fn p2p_handshake(\n',
    '''async fn read_with_stage(socket: &UdpSocket, stage: &str) -> DHResponse {
    match tokio::time::timeout(std::time::Duration::from_secs(8), socket.dh_read_raw()).await {
        Ok(response) => response,
        Err(_) => panic!("Dahua P2P cevap zaman asimi: {}", stage),
    }
}

pub async fn p2p_handshake(\n''',
    1,
)
# Keep the initial discovery and relay exchanges distinguishable in Android error text.
# The same socket is reused for device discovery and relay setup; label each read separately.
s = s.replace('socket2.dh_read().await;', 'read_with_stage(&socket2, "cihaz P2P sunucusu yaniti").await;', 1)
s = s.replace('socket2.dh_read().await;', 'read_with_stage(&socket2, "relay agent oturumu").await;', 1)

for old, new in [
    ('socket.dh_read().await;', 'read_with_stage(&socket, "bulut sunucu kesfi").await;'),
    ('let p2psrv = &socket.dh_read().await.body.unwrap()["body/US"];', 'let p2psrv_response = read_with_stage(&socket, "cihaz P2P sunucusu sorgusu").await;\n    assert!(p2psrv_response.code < 300, "P2P sunucusu sorgusu HTTP {}", p2psrv_response.code);\n    let p2psrv = &p2psrv_response.body.unwrap()["body/US"];'),
    ('let relay = &socket.dh_read().await.body.unwrap()["body/Address"];', 'let relay_response = read_with_stage(&socket, "relay sunucusu sorgusu").await;\n    assert!(relay_response.code < 300, "Relay sunucusu sorgusu HTTP {}", relay_response.code);\n    let relay = &relay_response.body.unwrap()["body/Address"];'),
    ('socket2.dh_read().await;', 'read_with_stage(&socket2, "cihaz P2P sunucusu yaniti").await;'),
    ('let data = socket2.dh_read().await.body.unwrap();', 'let data = read_with_stage(&socket2, "relay agent bilgisi").await.body.unwrap();'),
    ('socket2.dh_read().await;\n\n    let mut session', 'read_with_stage(&socket2, "relay kanal acilisi").await;\n\n    let mut session'),
    ('let mut res = socket.dh_read_raw().await;', 'let mut res = read_with_stage(&socket, "P2P kanal onayi").await;'),
    ('res = socket.dh_read_raw().await;', 'res = read_with_stage(&socket, "P2P kanal ara yaniti").await;'),
]:
    s = s.replace(old, new)
dh.write_text(s)

dh.write_text(s)

lib = root / "rust/src/lib.rs"
s = lib.read_text()
s = s.replace("    serial: String,\n    bind_port: u16,\n", "    serial: String,\n    device_username: String,\n    device_password: String,\n    bind_port: u16,\n", 1)
s = s.replace("p2p_handshake(socket, serial, relay).await",
              "p2p_handshake(socket, serial, relay, device_username, device_password).await")
s = s.replace("fn start_tunnel(serial: String, bind_port: u16, remote_port: u16, relay: bool) {",
              "fn start_tunnel(serial: String, device_username: String, device_password: String, bind_port: u16, remote_port: u16, relay: bool) {")
s = s.replace("r = run(serial, bind_port, remote_port, relay) => Some(r),",
              "r = run(serial, device_username, device_password, bind_port, remote_port, relay) => Some(r),")
s = s.replace("    serial: JString,\n    local_port: jint,\n",
              "    serial: JString,\n    device_username: JString,\n    device_password: JString,\n    local_port: jint,\n")
s = s.replace("""    if serial.trim().is_empty() || !(1..=65535).contains(&local_port) || !(1..=65535).contains(&remote_port) {
        return -1;
    }
    start_tunnel(
        serial.trim().to_string(),
        local_port as u16,
""", """    let device_username: String = match env.get_string(&device_username) {
        Ok(s) => s.into(),
        Err(_) => return -1,
    };
    let device_password: String = match env.get_string(&device_password) {
        Ok(s) => s.into(),
        Err(_) => return -1,
    };
    if serial.trim().is_empty() || device_username.trim().is_empty() || device_password.is_empty()
        || !(1..=65535).contains(&local_port) || !(1..=65535).contains(&remote_port) {
        return -1;
    }
    start_tunnel(
        serial.trim().to_string(),
        device_username.trim().to_string(),
        device_password,
        local_port as u16,
""")
lib.write_text(s)

p2p = root / "app/src/main/java/com/bulut/kamera/P2pTunnel.kt"
s = p2p.read_text()
s = s.replace("nativeStart(serial: String, localPort: Int, remotePort: Int, relay: Boolean): Int",
              "nativeStart(serial: String, username: String, password: String, localPort: Int, remotePort: Int, relay: Boolean): Int")
s = s.replace("fun start(serial: String, relay: Boolean): Boolean =\n        available && nativeStart(serial, LOCAL_PORT, REMOTE_RTSP_PORT, relay) == 0",
              "fun start(serial: String, username: String, password: String, relay: Boolean): Boolean =\n        available && nativeStart(serial, username, password, LOCAL_PORT, REMOTE_RTSP_PORT, relay) == 0")
p2p.write_text(s)

activity = root / "app/src/main/java/com/bulut/kamera/MainActivity.kt"
s = activity.read_text()
s = s.replace("startTunnel(serial, relay) { playRtsp(", "startTunnel(serial, user, pass, relay) { playRtsp(")
s = s.replace("private fun startTunnel(serial: String, relay: Boolean, onReady: () -> Unit)",
              "private fun startTunnel(serial: String, username: String, password: String, relay: Boolean, onReady: () -> Unit)")
s = s.replace("if (!P2pTunnel.start(serial, relay))", "if (!P2pTunnel.start(serial, username, password, relay))")
s = s.replace("startTunnel(serial, true, onReady)", "startTunnel(serial, username, password, true, onReady)")
activity.write_text(s)

print("Dahua device-authentication patch applied")
