# CI: compatibility canary, upstream watch and proposed fixes

In December 2026 AlexxIT/WebRTC v3.7 (commit 10ebf45) started to require the query parameters of `/api/webrtc/ws` to
be part of the signed path, and this card stopped working until v1.0.2. This CI notices that kind of break by itself
and proposes a fix as a pull request. It never merges and never releases.

The Docker environment and the scripts come from `ci/` in
[cmos486/wibox-intercom-call](https://github.com/cmos486/wibox-intercom-call/tree/main/ci), at a pinned commit
(`TOOLKIT_REF` in `canary-run.yml`, and the `ref:` lines in `canary.yml`, `upstream.yml` and `claude-fix.yml`). Bump
it on purpose after a change there. Its docs/CI.md describes the shared parts in more detail.

## Layer 1: upstream watch (`.github/workflows/upstream.yml`)

- **When**: every day at 04:29 UTC, and by hand (Actions > Upstream watch > Run workflow).
- **What**: it looks for new stable releases of AlexxIT/WebRTC, home-assistant/core and AlexxIT/go2rtc.
- **State**: the last versions seen are kept in the pinned issue **"Upstream versions (state)"** (label
  `upstream-state`), as JSON in its body. No commits. The first run only records the current versions.
- **New version**: it opens **"Upstream: <repo> <version>"** (label `upstream`), never twice for the same title. The
  issue holds the diff between the previous and the new version of:
  - AlexxIT/WebRTC: `custom_components/webrtc/__init__.py`, `custom_components/webrtc/utils.py`,
    `custom_components/webrtc/www/webrtc-camera.js`;
  - home-assistant/core: `homeassistant/components/http/auth.py`.

  It then starts the canary with that version.
- **To make it report again from an older version**: edit the version in the state issue, then run it by hand.

## Layer 2: canary (`.github/workflows/canary.yml`, one run in `canary-run.yml`)

- **When**:
  - every push to `main` and every pull request;
  - every Monday at 05:47 UTC;
  - when layer 1 finds a new version;
  - by hand (inputs `card_ref`, `ha_version`, `webrtc_version`, `go2rtc_version`).
- **Environment**, on the runner, nothing real:
  - Home Assistant, the `stable` image;
  - AlexxIT/WebRTC, the latest release, copied from its release source (no HACS);
  - go2rtc, whose stream `test` is an H.264 test pattern plus a PCMA tone over RTSP;
  - a Generic Camera on that RTSP stream (`camera.go2rtc`).

  Everything is set up through the API: onboarding, token, config flows.
- **Check** (`tests/canary/card_canary.py`):
  1. The card file goes to `/local/`, is added as a module resource, and gets a dashboard of its own:
     `custom:wibox-intercom-video-card`, `entity: camera.go2rtc`, `language: es`.
  2. Playwright opens the dashboard in headless Chromium, already logged in, with a fake microphone, and presses
     **Descolgar**.
  3. It checks, in this order:
     1. the WebSocket to `/api/webrtc/ws` opens (HTTP 101);
     2. a `webrtc/answer` arrives;
     3. ICE connects;
     4. video frames are decoded.
- **Detector job**: on every run except those started by layer 1. It tests card **v1.0.1** (before the fix) against
  **AlexxIT/WebRTC v3.7.1** and passes only if the canary fails with HTTP 403: proof that the canary still catches the
  real break.
- **If it fails**:
  - The artifacts are uploaded: screenshot, browser console, signalling log, Home Assistant and go2rtc logs,
    `versions.json`, `reason.txt`.
  - An issue **"Canary failed: <reason>"** (label `canary`) is opened, or commented if one is already open. This does
    not happen for pull requests.
  - After a run started by layer 1, layer 3 follows.
- `tests.yml` runs `node tests/run.js` as before.

## Layer 3: proposed fix (`.github/workflows/claude-fix.yml`)

- **When**: only when a canary run started by layer 1 fails. It can also be run by hand with the upstream issue, the
  upstream release and the failed run id.
- **What**:
  1. anthropics/claude-code-action gets the canary artifacts and the upstream diff.
  2. It is asked to fix `wibox-intercom-video-card.js` and to run `node tests/run.js` and the canary. It must not
     commit, and must not change the version.
  3. The workflow pushes `fix/compat-<upstream>-<version>` and opens a PR titled
     **"fix: compat with <upstream> <version>"**.
  4. It starts the canary on that branch.
- **Limits**:
  - It never merges and never releases.
  - **One attempt per upstream version**: label `claude-fix-attempted` on the upstream issue. To try again, remove the
    label and run it by hand.
- **Secret**: `ANTHROPIC_API_KEY`. Without it the job is skipped with the warning *"Claude fix skipped: The
  ANTHROPIC_API_KEY secret is not set"*.

### Adding the secret (done by the owner)

1. Get an API key at https://console.anthropic.com (Settings > API keys).
2. Add it as a repository secret, in either of two ways:
   - in the browser: GitHub > this repository > Settings > Secrets and variables > Actions > New repository secret,
     name `ANTHROPIC_API_KEY`;
   - or with the CLI: `gh secret set ANTHROPIC_API_KEY -R cmos486/wibox-intercom-video-card`.
3. The same for `cmos486/wibox-intercom-call` if the integration should get fixes too.

## What the canary does not cover

- **The WiBox**: its ONVIF audio backchannel (the microphone going to the door), the VDS bus line, SIP. They cannot be
  emulated, and the real intercom is never used from CI: opening its RTSP stream takes the bus. The canary checks that
  the card's microphone track is offered and the call connects, not that the door hears it.
- **Mobile browsers** (Safari on iOS, Chrome on Android) and the user gesture rules there. `tests/run.js` checks
  statically that `getUserMedia` is reached without an `await`.
- HTTPS, reverse proxies, TURN. The test runs over plain HTTP on localhost, a secure context.
- **The open-door button** (it needs a WiBox entity).
- Older Home Assistant versions: only `stable` by default. Another one can be run by hand with `ha_version`.

## Running it by hand

- Actions > Canary > Run workflow. For example, `card_ref=v1.0.1` and `webrtc_version=v3.7.1` must fail with HTTP 403.
- Actions > Upstream watch > Run workflow.
- Locally, with Docker and Python 3.13 (`pip install -r tests/canary/requirements.txt && python -m playwright install
  chromium`) and wibox-intercom-call cloned next to this repository:

```sh
mkdir -p .card && cp wibox-intercom-video-card.js .card/
WORK=$PWD/.canary EXTRA_WWW=.card/wibox-intercom-video-card.js WEBRTC_VERSION=v3.7.1 bash ../wibox-intercom-call/ci/env/up.sh
python tests/canary/card_canary.py $PWD/.canary
WORK=$PWD/.canary bash ../wibox-intercom-call/ci/env/down.sh
```

## Validation (19 December 2026)

| Card | AlexxIT/WebRTC | Result | Where |
|---|---|---|---|
| v1.0.1 (before the fix) | v3.7.1 | **fails**: "signalling WebSocket rejected (HTTP 403)" | local; Actions run 50547302594 (detector job, green because detected); forced run 50547685611 (red, on purpose) |
| 1.0.2 (current) | v3.7.1 | **passes**: WebSocket 101, `webrtc/answer`, ICE connected, 17 video frames decoded | local; Actions run 50547302594 (canary job) |

Home Assistant stable (2026.12.3), go2rtc v1.11.0.

The whole chain on GitHub:
1. The upstream watch, with its state set back to WebRTC v3.7.0 on purpose (run 50547611701), opened #3
   "Upstream: AlexxIT/WebRTC v3.7.1" with the diff of the three files, and started the canary against v3.7.1. That run
   (50547645144) passed.
2. The canary with card v1.0.1, linked to #3 (run 50547685611), failed. It uploaded `canary-logs`, opened #4
   "Canary failed: signalling WebSocket rejected (HTTP 403)", and the Claude step was skipped with the warning, since
   the secret is not set.
3. #3 and #4 were closed as validation.

**Not validated**: layer 3 with a real key. Nothing needed the real WiBox.
