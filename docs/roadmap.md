# Roadmap

## Verified on target machine
- hide-client 0.9.14-1 service mode returns clean on protected socket.
- Python 3.14 and PySide6 launch the GUI on CachyOS.
- v0.0.2: 16 tests passed, mock connections work.
- v0.0.3: 34 tests passed in 0.011s; missing helper reports Service unavailable.

## Implemented in 0.0.4.dev0
- Local Arch PKGBUILD with explicit package manifest and offline check().
- Root-only helper with isolated private modules and ownership checks.
- Installed launchers, desktop entry and unprivileged installation inspection.
- Documented live read-only authorization, cancellation and uninstallation tests.

## Next
1. Validate package build, install, ownership checks, PolicyKit denial/cancellation and authorized status on CachyOS.
2. Design secure authentication and separate authorized state-changing operations.
3. Implement real connection management only after security review.
4. Test DNS restoration, kill switch, IPv4/IPv6 leaks and failure handling.
5. Integrate real GUI mode and prepare release packaging.

## Blockers
Live authentication previously returned HTTP 401 or timed out. No live VPN connection has been verified. Package and real PolicyKit authorization remain untested. The GUI stays in mock mode; the helper reads status only. No telemetry or automatic crash uploads.

See [installation](installation.md), [security](security.md) and [privacy](privacy.md).
