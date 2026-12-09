# Roadmap

## Verified on target machine
- hide-client 0.9.14-1 supports service mode and returns clean over the protected development socket.
- Python 3.14 and PySide6 launch the unprivileged initial GUI on CachyOS.

## Implemented in 0.0.2.dev0
- Read-only Unix HTTP transport, bounded response size, sanitized state and numeric counters, fixed error categories.
- Offline mock connection state machine with cancellation and stale callback rejection.
- Local-only minimal crash reports; no telemetry or upload.
- Standard-library unit tests for transport, state transitions and crash reports.

## Next
1. Run tests on target machine and verify mock interactions.
2. Verify installed API contract and design a restricted privileged intermediary with authorization.
3. Implement authentication and real connection management only after security review.
4. Test DNS restoration, kill switch, IPv4/IPv6 leaks, and failure handling.
5. Package for Arch Linux.

## Blockers
Live authentication previously returned HTTP 401 or timed out. No live VPN connection has been verified. The development socket remains root-only. Do not loosen its permissions to run the GUI. The GUI does not invoke the live transport yet.

## Local mock UI
Install `pyside6` via pacman and run `PYTHONPATH=src python -m hideme_gui` as a normal user.

## Tests
Run `PYTHONPATH=src python -m unittest discover -s tests -v` from the checkout. No root, Qt, internet or real VPN required.

Upstream API reference: https://github.com/eventure/hide.client.linux/blob/master/serviceScripts/api.md (current upstream, not a guarantee of behavior in 0.9.14).
