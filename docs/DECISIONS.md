# Decisions

## Compatibility CI (December 2026)

- **Why**: AlexxIT/WebRTC v3.7 (commit 10ebf45) began to require signed query parameters on `/api/webrtc/ws`, and the
  card was broken until v1.0.2. The CI now notices such breaks and proposes a fix PR; it never merges or releases.
- **Shared toolkit**: the Docker environment (Home Assistant, AlexxIT/WebRTC, go2rtc with a synthetic source), its API
  setup, the upstream watch and the issue helpers come from `ci/` in cmos486/wibox-intercom-call, checked out at a
  pinned commit (`TOOLKIT_REF`). Alternative: a copy here (two copies drift). Cost: a change there is taken here only
  when the commit is bumped on purpose.
- **One reusable workflow for a canary run** (`canary-run.yml`), used by the canary and by the detector job, so both run
  exactly the same steps.
- **Detector job**: every canary run also tests card v1.0.1 against AlexxIT/WebRTC v3.7.1 and requires an HTTP 403.
  It proves the canary still catches the real break; it is green when the break is detected.
- **Browser checks**: Playwright (Python, headless Chromium with fake microphone) and the DevTools protocol for the
  WebSocket handshake status, because Playwright's own WebSocket events do not give the HTTP status of a refused
  handshake. A dedicated dashboard is created through the WebSocket API: the default "Overview" of Home Assistant
  2026 is a generated dashboard.
- **Watch state in a pinned issue**, not a committed file, so the watch never pushes to `main`.
- **Proposed fixes**: Claude only edits and tests; the workflow commits as `github-actions[bot]` and opens the PR. One
  attempt per upstream version (label `claude-fix-attempted`); skipped with a warning without `ANTHROPIC_API_KEY`.
- **Actions pinned by commit**, permissions per job, default none.
