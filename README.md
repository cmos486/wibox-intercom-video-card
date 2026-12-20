<p align="center"><img src="docs/brand/out/card/icon-256.png" width="128" height="128" alt="WiBox Intercom Video Card icon"></p>

# 📹 WiBox Intercom Video Card

[![hacs][hacs-badge]][hacs-url]
[![release][release-badge]][release-url]
[![license][license-badge]][license-url]

Custom Lovelace card with **two-way audio + video** for a Fermax WiBox intercom served through [go2rtc](https://github.com/AlexxIT/go2rtc) — and, unlike the existing cards, 📱 **the microphone works in the Home Assistant mobile app**.

```yaml
type: custom:wibox-intercom-video-card
stream: wibox
open_door_entity: button.wifi_intercom_entrada_open_door
```

> [!IMPORTANT]
> This card is the frontend half of a pair. The talkback path also needs the WiBox firmware from [**cmos486/wibox-media**](https://github.com/cmos486/wibox-media) — a fork of [segator/wibox-media](https://github.com/segator/wibox-media) that fixes the ONVIF backchannel so it **accepts WebRTC audio**: it parses the RTP header extension browsers add, and reframes the incoming stream into the 160-sample blocks the audio output expects. Without that firmware the card connects, the video plays, and your voice quietly goes nowhere.

---

## 📱 Answer the door from your phone

When someone rings the street door, **[WiBox Intercom Call](https://github.com/cmos486/wibox-intercom-call)** turns your
Android phone into a real call screen: it wakes the screen, shows over the lock
screen and rings like a phone call. Slide to answer and you get:

- 📹 live video from the door
- 🗣️ push-to-talk, so the visitor hears you
- 🚪 an "Open door" button
- 🔊 ready-made messages spoken through the intercom's loudspeaker ("Coming down", "Leave it in the mailbox"...)
- 🌍 the same at home and away, **without a VPN**

It is a Home Assistant integration plus an Android app.
👉 **[Download the APK from the latest release](https://github.com/cmos486/wibox-intercom-call/releases/latest)** and follow the
[install steps](https://github.com/cmos486/wibox-intercom-call#install).

**Requirements:** a WiBox running the [wibox-media](https://github.com/cmos486/wibox-media)
firmware with the RTSP **audio backchannel** enabled (otherwise the visitor will
not hear you), the Home Assistant Companion app on the phone, and
[AlexxIT WebRTC Camera](https://github.com/AlexxIT/WebRTC) **v3.7 or newer**.

### Card or app?

| Use the **card** | Use the **[app](https://github.com/cmos486/wibox-intercom-call)** |
|---|---|
| Dashboards and wall tablets: the door is always one tap away on a screen you look at | Your phone: the bell **rings like a call**, even with the screen off or locked |
| Watching the door, talking and opening from any browser or the HA app | Answering rings when you are not looking at Home Assistant, at home or away |

They work side by side on the same go2rtc stream: many people put the card on the hallway tablet and the app on their phones.

---

## ✨ Features

- 📹 Live video + audio over WebRTC, straight from your named `go2rtc.yaml` stream
- 🎤 Two-way audio with push-to-talk, into the WiBox ONVIF backchannel
- 📱 Microphone acquired inside the button's user gesture, so mobile browsers allow it
- 🔒 Signalling proxied through Home Assistant — the go2rtc API (1984) is never exposed
- 🌍 Works remotely over your existing HTTPS reverse proxy, no extra ports
- 🔓 Open door button (`button.press`, `lock.unlock` or any custom service)
- 🔊 Full duplex: you keep hearing the door while you talk, with optional half-duplex if you get feedback
- 🛠 Visual editor
- 🗣 Multi-language UI (Spanish, English, Catalan) with auto-detection

## 🤔 Why this card exists

`custom:webrtc-camera` does two-way audio on a desktop but not on a phone. The reason is in [`video-rtc.js`](https://github.com/AlexxIT/WebRTC/blob/master/custom_components/webrtc/www/video-rtc.js):

```js
async createOffer(pc) {
    if (this.media.includes('microphone')) {
        const media = await navigator.mediaDevices.getUserMedia({audio: true});
```

`createOffer()` runs from the WebSocket `message` handler — several `await`s and a network round-trip after whatever the user tapped. Mobile browsers only grant the microphone to code running inside a **user gesture**, so by then the request is denied. (There is no push-to-talk button either; that is an open feature request.)

This card fixes exactly that: 👉 **`getUserMedia` is the first thing the "Pick up" click handler does**, with no `await` before it.

The Advanced Camera Card is not an option here either — it wants to reach the go2rtc API directly, and go2rtc listens on `127.0.0.1:1984`.

## 🔧 How it works

```
  📱 phone (HA app, HTTPS)
      │  1. auth/sign_path  ─────────────►  HA WebSocket API
      │  2. wss://ha/api/webrtc/ws?authSig=…&url=wibox
      │         └─► AlexxIT/WebRTC proxies it ─► go2rtc /api/ws?src=wibox
      │  3. webrtc/offer  ⇄  webrtc/answer  ⇄  webrtc/candidate
      │
      └─ 4. media, direct ─────────────►  go2rtc :8555 (public candidate via STUN)
                                              │
                                     RTSP ────┴──── rtsp://wibox:8554/live
                                     backchannel trackID=2 (sendonly PCMA) ─► 🔊 WiBox speaker
```

**🔐 Signalling goes through Home Assistant**, using the WebSocket proxy that the [AlexxIT/WebRTC](https://github.com/AlexxIT/WebRTC) integration registers at `/api/webrtc/ws`. That endpoint is authorised with HA's `auth/sign_path` and forwards the socket verbatim to go2rtc. Consequences:

- The go2rtc API on port 1984 stays on localhost. Nothing new is exposed.
- Everything rides your existing HTTPS reverse proxy on 443, so it works remotely.
- `stream: wibox` is passed to go2rtc as `src=wibox`, so **your own named stream from `go2rtc.yaml` is used as-is** — which is what keeps the RTSP producer and its ONVIF backchannel alive.

**📡 Media does not go through HA.** The browser connects straight to go2rtc's WebRTC port (8555), using the public candidate go2rtc discovers via STUN. That port must be forwarded.

### ❌ Why not HA's native `camera/webrtc/offer`?

Home Assistant 2024.11+ has built-in WebRTC signalling over the HA WebSocket, which would be the tidier channel. It does not work for talkback here. In [`homeassistant/components/go2rtc/__init__.py`](https://github.com/home-assistant/core/blob/dev/homeassistant/components/go2rtc/__init__.py), the provider ignores your `wibox` stream and registers its own from `camera.stream_source()`; for a `generic` camera it prefixes it with `ffmpeg:`, and an ffmpeg producer has no ONVIF backchannel. The audio would reach go2rtc and stop there.

### ⏱ Why push-to-talk does not call `getUserMedia`

go2rtc cannot renegotiate a session over its WebSocket, so the microphone track has to be present in the **initial offer**. Acquiring it on the first PTT press would mean tearing down and rebuilding the whole session. So "Pick up" is the gesture that unlocks the mic, and push-to-talk only gates the track with `track.enabled` — the same design as [ring-intercom-video-card](https://github.com/cmos486/ring-intercom-video-card).

### 🧩 The SDP shape

```js
pc.addTransceiver(micTrack, {direction: 'sendonly'});   // → WiBox backchannel trackID=2
pc.addTransceiver('video',  {direction: 'recvonly'});   // ← WiBox camera
pc.addTransceiver('audio',  {direction: 'recvonly'});   // ← WiBox microphone
```

Three m-lines, matching what `custom:webrtc-camera` produces with `media: video,audio,microphone` — the shape already proven against go2rtc and this firmware. go2rtc transcodes the browser's Opus to the PCMA 8 kHz the backchannel expects.

## 📋 Requirements

| | |
|---|---|
| 🔌 **[cmos486/wibox-media](https://github.com/cmos486/wibox-media)** | The WiBox firmware fork with the backchannel fix. Required for talkback — stock firmware will not accept the WebRTC audio. |
| 🧱 **[AlexxIT/WebRTC](https://github.com/AlexxIT/WebRTC)** | Installed and configured. This card signals through its `/api/webrtc/ws` proxy. |
| 🎬 **go2rtc** | With a named stream for the WiBox, and `8555` UDP+TCP reachable from outside. |
| 🔒 **HTTPS** | Mandatory. `getUserMedia` requires a secure context — see [Troubleshooting](#-the-microphone-is-blocked-on-the-phone). |
| 🏠 **Home Assistant** | 2024.4.0 or newer. |

### ⚙️ go2rtc configuration

```yaml
# /config/go2rtc.yaml
streams:
  wibox: rtsp://video:<password>@<wibox-ip>:8554/live

webrtc:
  listen: ":8555"
  candidates:
    - stun:8555          # discovers the public IP for remote clients

api:
  listen: 127.0.0.1:1984 # stays on localhost; HA proxies the signalling
```

Forward **8555 UDP and TCP** on your router to the Home Assistant host. This is the only port that needs forwarding; do not expose 1984.

## 📥 Installation

### HACS (custom repository)

1. HACS → Frontend → ⋮ → Custom repositories
2. Add `https://github.com/cmos486/wibox-intercom-video-card`, category **Lovelace**
3. Install, then reload the browser.

### Manual

1. Copy `wibox-intercom-video-card.js` into `/config/www/`
2. Settings → Dashboards → ⋮ → Resources → Add resource
   - URL: `/local/wibox-intercom-video-card.js`
   - Type: JavaScript Module

## 🎛 Configuration

| Option | Type | Default | Description |
|---|---|---|---|
| `stream` | string | — | go2rtc stream name from `go2rtc.yaml`. **Recommended** — this is the path that keeps the ONVIF backchannel. |
| `url` | string | — | Any source go2rtc can open, e.g. `rtsp://user:pass@host:8554/live`. go2rtc creates the stream on the fly, backchannel included. Use this if `stream` reports `stream not found`. |
| `entity` | string | — | Camera entity. go2rtc receives the entity's RTSP URL. |
| `server` | string | — | Override the go2rtc URL used by the proxy. Rarely needed. |
| `open_door_entity` | string | — | Shows the "Open door" button. The service is derived from the domain: `button`/`input_button` → `press`, `lock` → `unlock`, `switch`/`script`/`scene` → `turn_on`. |
| `open_door_action` | object | — | Full control instead of `open_door_entity`: `service`, `entity_id`, `data`. |
| `mute_while_talking` | bool | `false` | Half-duplex. Mutes the WiBox audio while you hold the talk button. Off by default — see [Duplex](#-duplex). |
| `ice_servers` | list | `['stun:stun.cloudflare.com:3478']` | STUN servers for the browser side. No TURN needed. Set to `[]` to disable. |
| `video_max_height` | string | — | Caps the video height, e.g. `300px`. Useful on small screens. |
| `language` | string | auto | `es`, `en` or `ca`. Defaults to the Home Assistant language. |

One of `stream`, `url` or `entity` is required. `stream` and `url` are the same go2rtc parameter — go2rtc resolves it as a stream name if it matches one, and otherwise tries to open it as a source.

### 📝 Examples

Minimal:

```yaml
type: custom:wibox-intercom-video-card
stream: wibox
```

Full:

```yaml
type: custom:wibox-intercom-video-card
stream: wibox
open_door_entity: button.wifi_intercom_entrada_open_door
mute_while_talking: false
video_max_height: 300px
language: es
```

Custom open-door action:

```yaml
type: custom:wibox-intercom-video-card
stream: wibox
open_door_action:
  service: script.turn_on
  entity_id: script.open_the_gate
  data:
    variables:
      duration: 5
```

## 🔊 Duplex

Push-to-talk gates your **microphone**: it is open only while the button is held. That is not configurable — it is what makes mobile browsers hand over the microphone in the first place, and it stops the card from broadcasting your living room to the street.

What the incoming audio does meanwhile is configurable, and the card is **full duplex by default**: you keep hearing whoever is at the door even while you are talking.

```yaml
mute_while_talking: true   # half-duplex, only if you need it
```

Half-duplex exists for one failure mode: on speakerphone at high volume, the WiBox audio comes out of the phone speaker, back in through the phone microphone, out of the WiBox speaker, into the WiBox microphone, and howls. The card already requests the microphone with `echoCancellation: true`, which handles the phone-speaker-to-phone-microphone leg that closes that loop, so in practice it rarely triggers. With headphones or the phone at your ear it cannot happen at all.

The cost of turning it on is real, though: an intercom is not a walkie-talkie, and the person at the door has no idea you are in half-duplex. If they speak while you hold the button, you miss it. So it is off unless you actually hear feedback.

Muting is playback-only either way. The WiBox stream keeps arriving throughout — nothing is renegotiated and nothing has to resync when you release the button.

## 🕹 Usage

1. **📞 Pick up** — asks for the microphone (first time only), then connects. Video and WiBox audio start.
2. **🎤 PUSH TO TALK** — hold to transmit, release to stop. Enabled once the connection is up.
3. **🔓 Open door** — fires the configured service.
4. **📵 Hang up** — closes the session and releases the microphone.

The status line over the video shows each step, and stays red with the error if something fails — the only diagnostic you get on a phone with no console.

## ✅ Verifying that audio reaches the WiBox

On the WiBox:

```bash
grep "backchannel audio pkt" /var/log/wibox-media-daemon.log
```

You should see packets with a non-zero `audio_len` while the talk button is held, and **no** `send AO frame failed` errors.

Test in this order: 💻 desktop on WiFi → 📱 tablet on WiFi → 📶 phone on mobile data.

## 🩺 Troubleshooting

### 🎤 The microphone is blocked on the phone

`getUserMedia` only works in a **secure context**. `https://` is one; `http://192.168.x.x:8123` is not (only `localhost` is exempt). So if the companion app reaches Home Assistant through an `internal_url` of `http://<ip>:8123` on WiFi, the microphone is denied no matter how the card is written.

The card detects this and shows it in red instead of failing silently, then continues in listen-only mode so you still get video.

**Fix:** in the companion app settings, make the internal URL your HTTPS proxy URL (or clear it so the external one is always used). To confirm the diagnosis quickly, turn WiFi off and try on mobile data — that already goes through 443. If it works on mobile data and not on WiFi, this is it.

Also check that the companion app itself holds the microphone permission — if [Assist](https://www.home-assistant.io/voice_control/) can use the mic, it does.

### 🔍 "webrtc/offer: stream not found"

Signalling is working — this is go2rtc replying that the name you asked for is not one of its streams. Either the name does not match `go2rtc.yaml`, or the go2rtc instance answering is not the one holding that config. That second case is easy to hit: the go2rtc add-on and a go2rtc that the AlexxIT integration downloaded and started itself are two different processes with two different configs, and `api: listen: 127.0.0.1:1984` only accepts connections from inside its own container.

You do not have to work out which. Drop the stream name and point the card at the camera entity instead:

```yaml
type: custom:wibox-intercom-video-card
entity: camera.wifi_intercom_camara_entrada
```

The integration resolves the RTSP URL from the entity and hands that to go2rtc as the source, so no named stream is involved. The ONVIF backchannel comes with it, because go2rtc negotiates it from the RTSP producer — talkback works exactly the same. `url: rtsp://user:pass@host:8554/live` does the same thing if you would rather name the source yourself.

> [!WARNING]
> `stream`, `url` and `entity` are the same go2rtc parameter, and a named source wins over `entity`. Setting both leaves `entity` silently ignored, which looks like the entity being broken. The card logs a warning to the browser console when it spots this.

### 🔇 Video works but nothing reaches the WiBox

- Make sure the WiBox runs the [cmos486/wibox-media](https://github.com/cmos486/wibox-media) firmware. Stock firmware drops the WebRTC audio.
- Confirm the stream name in the card matches `go2rtc.yaml`, and that go2rtc's own web UI shows the backchannel track on that stream.
- If you set `entity` instead of `stream`, switch to `stream`. The entity path hands go2rtc a bare RTSP URL and the backchannel may not survive.
- Check the WiBox log as above.

### ⏳ It stays on "Negotiating ICE…" and then times out

The media path is failing, not the signalling. Check that **8555 UDP+TCP** is forwarded to the HA host and that go2rtc's `candidates: [stun:8555]` is resolving your public IP (go2rtc logs it at startup).

### 🔌 "Channel closed by HA/go2rtc"

The signalling proxy rejected the socket. Check that the AlexxIT/WebRTC integration is installed and loaded, and look at the Home Assistant log for `custom_components.webrtc`.

With WebRTC v3.7 or later, a 403 / `NS_ERROR_WEBSOCKET_CONNECTION_REFUSED` on `/api/webrtc/ws` means the query params were not signed. Since v3.7 the integration requires `entity`/`url`/`server` to be part of the signed path; this card does that from v1.0.2, so update it.

Also since WebRTC v3.7, a `url:` containing `:` (e.g. `rtsp://...`) is only accepted for admin users or with `allow_unsafe_urls` enabled in the integration options. `entity:` and `stream:` are not affected.

### 📞 The call drops after about a minute

Closing the signalling WebSocket tears the session down on the go2rtc side, so the card holds it open for the whole call and pings it every 30 s. If calls still die on a fixed interval, raise the idle read timeout on your reverse proxy (`proxy_read_timeout` on nginx).

### 🔊 Feedback howl on speakerphone

Set `mute_while_talking: true`. See [Duplex](#-duplex) for what that trades away — it is off by default for a reason.

## 🧪 Development

```bash
node tests/run.js
```

No dependencies. Beyond the config helpers, the suite statically asserts the three properties the card would otherwise fail silently on: that `getUserMedia` is reachable with no `await` in front of it, that the offer keeps its sendonly/recvonly/recvonly shape, and that nothing ever addresses the go2rtc API directly.

## 🗺 Not implemented yet

### Auto-preview on card load

Today the card sits black until you press Pick up. For a doorbell the real sequence is ring → notification → open the dashboard → **want to see who it is now**, so that extra tap lands at the worst moment.

The shape would be: open a receive-only connection when the card loads, then swap to the microphone-carrying one on Pick up. It has to be two connections, because go2rtc does not renegotiate over its WebSocket — the mic track must be in the initial offer, so adding it later means rebuilding the session. That costs about a second of frozen video at the swap.

Two things to weigh before building it:

- **The preview cannot carry audio.** Browsers only allow muted autoplay; unmuted playback needs a user gesture. So the preview would show the visitor, not let you hear them — the audio would still start on Pick up. That is a narrower win than it first sounds.
- **The stream runs for as long as the dashboard is open**, which on a phone means mobile data and battery, and on the WiBox means a permanently open RTSP session. Worth bounding with an `IntersectionObserver` so the preview only runs while the card is actually on screen, plus an `auto_preview` option to switch it off.

A cheaper alternative that covers most of "who rang?": a still poster from `/api/camera_proxy` while idle instead of a black rectangle. No stream, no battery cost, and you pick up if the picture warrants it.

## 🧩 WiBox family

Three projects, one origin, same icon family:

- [wibox-media](https://github.com/cmos486/wibox-media): firmware for the Fermax WiBox module: SIP, RTSP video with audio backchannel, MQTT entities for Home Assistant.
- **wibox-intercom-video-card** (this project): Home Assistant dashboard card: live WebRTC video, two-way audio and the door button.
- [wibox-intercom-call](https://github.com/cmos486/wibox-intercom-call): Home Assistant integration and Android app: the door rings on your phone like a call.

## 🙏 Credits

- [cmos486/wibox-media](https://github.com/cmos486/wibox-media) — the WiBox firmware fork this card talks to, forked from [segator/wibox-media](https://github.com/segator/wibox-media).
- [AlexxIT/WebRTC](https://github.com/AlexxIT/WebRTC) and [go2rtc](https://github.com/AlexxIT/go2rtc) — the signalling proxy and streaming engine this card is built on.
- [ring-intercom-video-card](https://github.com/cmos486/ring-intercom-video-card) — the card this one is modelled on.

## 📄 License

Apache-2.0

[hacs-badge]: https://img.shields.io/badge/HACS-Custom-41BDF5.svg
[hacs-url]: https://github.com/hacs/integration
[release-badge]: https://img.shields.io/github/v/release/cmos486/wibox-intercom-video-card
[release-url]: https://github.com/cmos486/wibox-intercom-video-card/releases
[license-badge]: https://img.shields.io/badge/license-Apache--2.0-blue.svg
[license-url]: ./LICENSE
