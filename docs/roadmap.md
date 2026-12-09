# Roadmap

## Verified on target machine
- hide-client 0.9.14-1 service mode returns clean on protected socket.
- Python 3.14 and PySide6 launch the GUI on CachyOS.
- v0.0.2: 16 tests passed, mock connections work.
- v0.0.3: 34 tests passed in 0.011s; missing helper reports Service unavailable.
- v0.0.4: 45 tests passed in 0.014s, package built and installed, eight ownership/mode checks passed, pacman found zero altered files, PolicyKit registered with intended defaults, direct unprivileged helper invocation exited 2, authorized status returned clean and a denied request returned Service access denied (user-reported). Inactive-session enforcement and a full security audit remain outstanding.

## Implemented in 0.0.5.dev0 (awaiting testing)
- Separate PolicyKit token check/refresh helper with safe file checks, fixed official CLI renewal, staged replacement and coarse responses.
- No credential login, token fabrication or automatic anonymous issuance. Existing token required by v0.9.14. Live connection/cleanup deferred pending review and token testing.

## Upcoming
- Validate token helper on CachyOS and identify an officially supported initial token provisioning method. No username/password sign-in or registration.
- 0.0.6: separately authorized real connect/disconnect and cleanup after security review.
- 0.0.7: live statistics and connection management.
- 0.0.8: GUI redesign.
- 0.0.9: tray and settings.
- 0.1.0: security and leak tests, DNS restoration, failure handling and first alpha when verified.

## Blockers
Live authentication previously returned HTTP 401 or timed out. Account-free token provisioning and acceptance by the installed upstream version remain unverified; a token being present does not prove it works. No live VPN connection has been verified. The GUI stays in mock mode; status helper reads status only; token helper can explicitly renew an existing token. No telemetry or automatic crash uploads.

See [installation](installation.md), [security](security.md) and [privacy](privacy.md).
