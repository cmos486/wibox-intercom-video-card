"""Canary for wibox-intercom-video-card against a real Home Assistant + AlexxIT/WebRTC + go2rtc (see docs/CI.md).

Puts the card on a dashboard of the test Home Assistant (env.json written by the shared setup), opens it in headless
Chromium with a fake microphone, presses "Descolgar" and checks, in order:
  1. the signalling WebSocket to /api/webrtc/ws opens (HTTP 101),
  2. a webrtc/answer arrives on it,
  3. ICE connects,
  4. video frames are decoded.
Writes WORK/artifacts (screenshot, browser console, websocket frames) and, on failure, WORK/reason.txt (one line).
Usage: python card_canary.py WORK
"""

from __future__ import annotations

import asyncio
import json
import re
import sys
import time
from pathlib import Path

import websockets
from playwright.async_api import async_playwright

CARD_URL = "/local/wibox-intercom-video-card.js"
TIMEOUT = 45


async def setup_dashboard(env: dict) -> None:
    """The card as a module resource and a dashboard holding only it (storage mode, through the WS API)."""
    async with websockets.connect(env["ha"].replace("http", "ws", 1) + "/api/websocket") as ws:
        await ws.recv()
        await ws.send(json.dumps({"type": "auth", "access_token": env["access_token"]}))
        assert json.loads(await ws.recv())["type"] == "auth_ok"
        msgs = [
            {"type": "lovelace/resources/create", "res_type": "module", "url": CARD_URL},
            {"type": "lovelace/dashboards/create", "url_path": "wibox-canary", "title": "Canary", "mode": "storage", "require_admin": False, "show_in_sidebar": True},
            {"type": "lovelace/config/save", "url_path": "wibox-canary", "config": {"title": "Canary", "views": [{"title": "Canary", "path": "canary", "cards": [
                {"type": "custom:wibox-intercom-video-card", "entity": env["camera"], "language": "es"}]}]}},
        ]
        for i, msg in enumerate(msgs, 1):
            await ws.send(json.dumps({"id": i, **msg}))
            answer = json.loads(await ws.recv())
            if not answer.get("success"):
                raise SystemExit(f"{msg['type']} failed: {answer}")


INIT = """
(() => {
  localStorage.setItem('hassTokens', JSON.stringify(%TOKENS%));
  const Native = window.RTCPeerConnection;
  window.__pcs = [];
  window.RTCPeerConnection = function (...args) { const pc = new Native(...args); window.__pcs.push(pc); return pc; };
  window.RTCPeerConnection.prototype = Native.prototype;
})();
"""

STATE = """
async () => {
  const out = [];
  for (const pc of window.__pcs || []) {
    let frames = 0;
    (await pc.getStats()).forEach(r => { if (r.type === 'inbound-rtp' && r.kind === 'video') frames += r.framesDecoded || 0; });
    out.push({ice: pc.iceConnectionState, conn: pc.connectionState, frames});
  }
  return out;
}
"""


async def run(work: Path) -> str | None:
    env = json.loads((work / "env.json").read_text())
    art = work / "artifacts"
    art.mkdir(parents=True, exist_ok=True)
    await setup_dashboard(env)
    tokens = {"access_token": env["access_token"], "token_type": "Bearer", "expires_in": env["expires_in"], "hassUrl": env["ha"],
              "clientId": env["client_id"], "expires": int(time.time() * 1000) + env["expires_in"] * 1000, "refresh_token": env["refresh_token"]}
    events: list[str] = []
    console: list[str] = []
    seen = {"status": None, "answer": False}

    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
        context = await browser.new_context(permissions=["microphone"], viewport={"width": 900, "height": 900})
        await context.add_init_script(INIT.replace("%TOKENS%", json.dumps(tokens)))
        page = await context.new_page()
        page.on("console", lambda m: console.append(f"{m.type}: {m.text}"))
        cdp = await context.new_cdp_session(page)
        await cdp.send("Network.enable")

        ws_ids: set[str] = set()

        def created(e):
            if "/api/webrtc/ws" in e.get("url", ""):
                ws_ids.add(e["requestId"])
                events.append("websocket created " + e["url"].split("?")[0])

        def response(e):
            if e["requestId"] in ws_ids:
                seen["status"] = e["response"]["status"]
                events.append(f"websocket handshake {seen['status']}")

        def frame(e):
            if e["requestId"] in ws_ids:
                data = e["response"]["payloadData"]
                events.append("<- " + data[:120])
                if '"webrtc/answer"' in data:
                    seen["answer"] = True

        def closed(e):
            if e["requestId"] in ws_ids:
                events.append("websocket closed")

        def failed(e):
            if e.get("requestId") in ws_ids:
                events.append("websocket failed: " + json.dumps(e)[:200])
                code = re.search(r"response code: (\d+)", e.get("errorMessage", ""))
                if code and seen["status"] is None:
                    seen["status"] = int(code.group(1))

        cdp.on("Network.webSocketCreated", created)
        cdp.on("Network.webSocketHandshakeResponseReceived", response)
        cdp.on("Network.webSocketFrameReceived", frame)
        cdp.on("Network.webSocketClosed", closed)
        cdp.on("Network.webSocketFrameError", failed)
        cdp.on("Network.loadingFailed", failed)

        reason = None
        try:
            await page.goto(env["ha"] + "/wibox-canary/canary", wait_until="domcontentloaded")
            button = page.get_by_role("button", name="Descolgar")
            try:
                await button.wait_for(timeout=60_000)
            except Exception:  # noqa: BLE001
                return "the card did not render (no Descolgar button)"
            await button.click()
            end = time.time() + TIMEOUT
            state: list[dict] = []
            while time.time() < end:
                state = await page.evaluate(STATE)
                if state and any(s["ice"] in ("connected", "completed") and s["frames"] > 0 for s in state):
                    break
                if seen["status"] not in (None, 101):
                    break
                await asyncio.sleep(1)
            events.append(f"peer connections: {state}")
            if seen["status"] is None:
                reason = "signalling WebSocket to /api/webrtc/ws never opened"
            elif seen["status"] != 101:
                reason = f"signalling WebSocket rejected (HTTP {seen['status']})"
            elif not seen["answer"]:
                reason = "no webrtc/answer on the signalling WebSocket"
            elif not any(s["ice"] in ("connected", "completed") for s in state):
                reason = f"ICE did not connect ({', '.join(s['ice'] for s in state) or 'no peer connection'})"
            elif not any(s["frames"] > 0 for s in state):
                reason = "ICE connected but no video frames decoded"
            return reason
        finally:
            await page.screenshot(path=str(art / "card.png"), full_page=True)
            (art / "browser-console.log").write_text("\n".join(console))
            (art / "signalling.log").write_text("\n".join(events))
            await browser.close()


def main() -> None:
    work = Path(sys.argv[1])
    reason = asyncio.run(run(work))
    if reason:
        (work / "reason.txt").write_text(reason + "\n")
        print(f"CANARY FAILED: {reason}")
        sys.exit(1)
    print("CANARY OK: WebSocket 101, webrtc/answer, ICE connected, video frames decoded")


if __name__ == "__main__":
    main()
