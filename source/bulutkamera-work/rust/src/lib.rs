//! dh-p2p'nin Android icin JNI sarmalayicisi.
//!
//! Kamera seri numarasi ile Dahua P2P bulutuna baglanir ve
//! 127.0.0.1:<yerel_port> uzerinde kameranin RTSP portuna (554) giden
//! bir TCP tuneli acar. Android tarafi (ExoPlayer) sadece
//! rtsp://kullanici:sifre@127.0.0.1:<yerel_port>/... adresini acar.

// Ham protokol loglari sadece `verbose` ozelligi ile acilir.
#[cfg(not(feature = "verbose"))]
macro_rules! println {
    ($($arg:tt)*) => {
        if false {
            std::println!($($arg)*);
        }
    };
}

mod dh;
mod process;
mod ptcp;

use std::{
    collections::HashMap,
    panic::AssertUnwindSafe,
    sync::{
        atomic::{AtomicI32, Ordering},
        Arc, Mutex, Once,
    },
    thread::JoinHandle,
};

use jni::{
    objects::{JClass, JString},
    sys::{jboolean, jint, jstring, JNI_TRUE},
    JNIEnv,
};
use tokio::{
    net::{TcpListener, UdpSocket},
    sync::{mpsc, oneshot},
};

use crate::{
    dh::p2p_handshake,
    process::{dh_reader, dh_writer, process_reader, process_writer},
    ptcp::PTCPEvent,
};

const ST_IDLE: i32 = 0;
const ST_CONNECTING: i32 = 1;
const ST_READY: i32 = 2;
const ST_ERROR: i32 = 3;

static STATUS: AtomicI32 = AtomicI32::new(ST_IDLE);
static LAST_ERROR: Mutex<String> = Mutex::new(String::new());
static TUNNEL: Mutex<Option<Tunnel>> = Mutex::new(None);
static HOOK: Once = Once::new();

struct Tunnel {
    stop: oneshot::Sender<()>,
    thread: JoinHandle<()>,
}

fn set_error(msg: String) {
    if let Ok(mut e) = LAST_ERROR.lock() {
        *e = msg;
    }
    STATUS.store(ST_ERROR, Ordering::SeqCst);
}

fn install_panic_hook() {
    HOOK.call_once(|| {
        std::panic::set_hook(Box::new(|info| {
            let payload = info.payload();
            let msg = if let Some(s) = payload.downcast_ref::<&str>() {
                s.to_string()
            } else if let Some(s) = payload.downcast_ref::<String>() {
                s.clone()
            } else {
                "bilinmeyen hata".to_string()
            };
            let loc = info
                .location()
                .map(|l| format!(" ({}:{})", l.file(), l.line()))
                .unwrap_or_default();
            // Baglanirken veya tunel calisirken olusan her panic tuneli oldurur.
            let st = STATUS.load(Ordering::SeqCst);
            if st == ST_CONNECTING || st == ST_READY {
                set_error(format!("{}{}", msg, loc));
            }
        }));
    });
}

/// Tuneli kurar ve sonsuza kadar baglantilari kabul eder.
/// Sadece hata durumunda (ornegin port dolu) geri doner.
async fn run(
    serial: String,
    device_username: String,
    device_password: String,
    bind_port: u16,
    remote_port: u16,
    relay: bool,
) -> Result<(), String> {
    let listener = TcpListener::bind(format!("127.0.0.1:{}", bind_port))
        .await
        .map_err(|e| format!("Yerel port {} acilamadi: {}", bind_port, e))?;

    let socket = UdpSocket::bind("0.0.0.0:0")
        .await
        .map_err(|e| format!("UDP soket acilamadi: {}", e))?;

    let (socket, session) = p2p_handshake(socket, serial, relay, device_username, device_password).await;

    let (dh_tx, dh_rx) = mpsc::channel::<PTCPEvent>(128);
    let session = Arc::new(Mutex::new(session));
    let channels = Arc::new(Mutex::new(HashMap::<u32, mpsc::Sender<Vec<u8>>>::new()));
    let conn_channels = Arc::new(Mutex::new(HashMap::<u32, oneshot::Sender<bool>>::new()));

    let reader = Arc::new(socket);
    let writer = reader.clone();

    let hb_tx = dh_tx.clone();
    tokio::spawn(async move {
        loop {
            tokio::time::sleep(tokio::time::Duration::from_secs(5)).await;
            if hb_tx.send(PTCPEvent::Heartbeat).await.is_err() {
                break;
            }
        }
    });

    let s1 = session.clone();
    tokio::spawn(async move {
        dh_writer(s1, writer, dh_rx, remote_port.into()).await;
    });

    let ch = channels.clone();
    let cc = conn_channels.clone();
    tokio::spawn(async move {
        dh_reader(session, reader, ch, cc).await;
    });

    // The P2P handshake alone does not prove that an RTSP realm can carry data.
    // Keep CONNECTING until the device acknowledges the first local RTSP client.
    loop {
        let (client, _addr) = listener
            .accept()
            .await
            .map_err(|e| format!("accept hatasi: {}", e))?;

        let (tx, rx) = mpsc::channel::<Vec<u8>>(128);
        let (conn_tx, conn_rx) = oneshot::channel::<bool>();
        let dh_tx = dh_tx.clone();
        let realm_id = rand::random::<u32>();

        channels.lock().unwrap().insert(realm_id, tx);
        conn_channels.lock().unwrap().insert(realm_id, conn_tx);

        if dh_tx.send(PTCPEvent::Connect(realm_id)).await.is_err() {
            return Err("tunel kapandi".to_string());
        }
        match tokio::time::timeout(tokio::time::Duration::from_secs(15), conn_rx).await {
            Ok(Ok(true)) => {
                STATUS.store(ST_READY, Ordering::SeqCst);
            }
            Ok(Ok(false)) => {
                channels.lock().unwrap().remove(&realm_id);
                conn_channels.lock().unwrap().remove(&realm_id);
                return Err("kamera TCP baglantisini reddetti".to_string());
            }
            Ok(Err(_)) => {
                channels.lock().unwrap().remove(&realm_id);
                conn_channels.lock().unwrap().remove(&realm_id);
                return Err("kamera baglanti onay kanalini kapatti".to_string());
            }
            Err(_) => {
                channels.lock().unwrap().remove(&realm_id);
                conn_channels.lock().unwrap().remove(&realm_id);
                return Err("kamera TCP kanalini 15 saniyede onaylamadi".to_string());
            }
        }

        let (reader, writer) = client.into_split();
        tokio::spawn(async move {
            process_reader(reader, realm_id, dh_tx).await;
        });
        tokio::spawn(async move {
            process_writer(writer, rx).await;
        });
    }
}

fn start_tunnel(serial: String, device_username: String, device_password: String, bind_port: u16, remote_port: u16, relay: bool) {
    stop_tunnel();
    install_panic_hook();

    if let Ok(mut e) = LAST_ERROR.lock() {
        e.clear();
    }
    STATUS.store(ST_CONNECTING, Ordering::SeqCst);

    let (stop_tx, stop_rx) = oneshot::channel::<()>();

    let thread = std::thread::Builder::new()
        .name("dhp2p".into())
        .spawn(move || {
            let rt = match tokio::runtime::Builder::new_multi_thread()
                .worker_threads(2)
                .enable_all()
                .build()
            {
                Ok(rt) => rt,
                Err(e) => {
                    set_error(format!("runtime olusturulamadi: {}", e));
                    return;
                }
            };

            let result = std::panic::catch_unwind(AssertUnwindSafe(|| {
                rt.block_on(async {
                    tokio::select! {
                        r = run(serial, device_username, device_password, bind_port, remote_port, relay) => Some(r),
                        _ = stop_rx => None,
                    }
                })
            }));

            match result {
                Ok(Some(Err(msg))) => set_error(msg),
                Ok(_) => {}
                Err(_) => {
                    // Mesaj panic hook'ta zaten kaydedildi.
                    if STATUS.load(Ordering::SeqCst) != ST_ERROR {
                        set_error("beklenmeyen hata".to_string());
                    }
                }
            }
            rt.shutdown_background();
        })
        .expect("thread baslatilamadi");

    *TUNNEL.lock().unwrap() = Some(Tunnel {
        stop: stop_tx,
        thread,
    });
}

fn stop_tunnel() {
    let t = TUNNEL.lock().unwrap().take();
    if let Some(t) = t {
        let _ = t.stop.send(());
        let _ = t.thread.join();
    }
    STATUS.store(ST_IDLE, Ordering::SeqCst);
}

// ---------------------------------------------------------------- JNI

#[no_mangle]
pub extern "system" fn Java_com_bulut_kamera_P2pTunnel_nativeStart(
    mut env: JNIEnv,
    _class: JClass,
    serial: JString,
    device_username: JString,
    device_password: JString,
    local_port: jint,
    remote_port: jint,
    relay: jboolean,
) -> jint {
    let serial: String = match env.get_string(&serial) {
        Ok(s) => s.into(),
        Err(_) => return -1,
    };
    let device_username: String = match env.get_string(&device_username) {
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
        remote_port as u16,
        relay == JNI_TRUE,
    );
    0
}

#[no_mangle]
pub extern "system" fn Java_com_bulut_kamera_P2pTunnel_nativeStop(_env: JNIEnv, _class: JClass) {
    stop_tunnel();
}

/// 0 = bosta, 1 = baglaniyor, 2 = hazir, 3 = hata
#[no_mangle]
pub extern "system" fn Java_com_bulut_kamera_P2pTunnel_nativeStatus(
    _env: JNIEnv,
    _class: JClass,
) -> jint {
    STATUS.load(Ordering::SeqCst)
}

#[no_mangle]
pub extern "system" fn Java_com_bulut_kamera_P2pTunnel_nativeError(
    env: JNIEnv,
    _class: JClass,
) -> jstring {
    let msg = LAST_ERROR.lock().map(|e| e.clone()).unwrap_or_default();
    env.new_string(msg)
        .map(|s| s.into_raw())
        .unwrap_or(std::ptr::null_mut())
}
