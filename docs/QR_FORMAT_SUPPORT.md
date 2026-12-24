# Camera QR format coverage

The QR scanner keeps payload decoding separate from vendor connection engines.

## Implemented locally

- Plain identifiers: DID, UID, SN, serial, device ID, P2P UID, CID, camera ID, cloud ID, MAC and common OEM aliases. A 15-character generic `uid`/`deviceId` is not automatically treated as Dahua; the Dahua shortcut is limited to explicit serial-number fields or a raw standalone 15-character serial.
- JSON and JSON-array traversal for identifier, stream and share-code fields.
- URL query values for serial numbers, Hik-Connect verification codes and share tokens.
- RTSP URLs and Wi-Fi setup QR strings.
- Bounded URL decoding, Base64 (standard and URL-safe), GZIP and ZLIB expansion. Input is capped at 64 KiB, expanded output at 256 KiB, and nested decoding at four layers.
- Hikvision/HiLook local-device export QR headers: `QRC03010003`, `QRC01010001`, and `DVR/NVR010001`. Device names, LAN IP addresses and ports are extracted. Encrypted credential fields remain encrypted and are never decrypted or displayed.

## Explicit limitations

- Parsing a Hik-Connect serial/verification code does not implement Hik-Connect cloud login or P2P transport.
- iCSee share QR codes are classified when they expose a recognized share-code field or URL query parameter. The app does not claim that an arbitrary share token is a camera UID, and it does not implement the iCSee cloud-sharing protocol.
- HiLook shares the Hik-Connect serial/verification-code workflow for supported models, but firmware-specific QR payloads still need real samples.
- FunSDK native decoding remains isolated in its existing provider process. The generic QR decoder does not load or call FunSDK.
- Unknown vendor formats must be added from sanitized real QR samples. Do not include passwords, verification codes, account tokens or private share links in public test fixtures.

## Regression vectors

The unit tests use public synthetic Hikvision export examples for all three export headers and verify GZIP/ZLIB/Base64 expansion. These tests do not prove connection compatibility with a physical recorder.


## QR crash hardening

- Unknown or unsupported QR payloads never fall through to the FunSDK native decoder.
- FunSDK QR decoding is invoked only for the recognized XMEye share route.
- QR parsing and result presentation are guarded and run away from the main UI thread.


## Additional parser routing

- Hikvision / HiLook serial QR values are recognized when the payload carries an explicit vendor hint; supported verification-code fields are retained for display.
- Generic iCSee / XMEye share-code fields and URL query parameters are identified separately. The app displays/copies these codes but does not claim to implement the providers' encrypted share protocol.
- Additional device-ID aliases include serialno, device_sn, cloud_id, dev_id, device_no, device sequence, and MAC identifiers.
- Dahua / DMSS / SmartPSS / Easy4IP share payloads remain routed through the dedicated Dahua QR decoder and are not consumed by the generic share-code parser.
