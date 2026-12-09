# Roadmap

## Verified on target machine
- hide-client 0.9.14-1 supports service mode and returns clean over the protected development socket.
- Python 3.14 and PySide6 launch the unprivileged GUI on CachyOS.
- All 16 v0.0.2 unit tests passed in 0.006s; mock connection works (user-reported).

## Implemented in 0.0.3.dev0
- Experimental one-shot, read-only privileged helper and PolicyKit policy.
- Fixed upstream socket, no caller-controlled parameters, root-only socket directory checks.
- Strict sanitized response contract and unprivileged diagnostic client.
- Additional offline authorization and protocol tests. No privileged installation or live PolicyKit verification yet.

## Next
1. Run the expanded offline tests on CachyOS.
2. Review and package helper and policy into root-owned system paths; verify real PolicyKit prompts, denial, cancellation and socket access on the target.
3. Verify installed API contract; design separate authorized state-changing actions and secure credential flow.
4. Implement authentication and real connection management only after security review.
5. Test DNS restoration, kill switch, IPv4/IPv6 leaks and failure handling.
6. Integrate real mode and package for distribution.

## Blockers
Live authentication previously returned HTTP 401 or timed out. No live VPN connection has been verified. Do not loosen the root-only development socket permissions. The GUI stays in mock mode; the helper only reads status.

## Local mock UI and tests
Install `pyside6` via pacman; run `PYTHONPATH=src python -m hideme_gui` as a normal user.
Run `PYTHONPATH=src python -m unittest discover -s tests -v` from the checkout. No root, Qt, internet or real VPN required.

Upstream API reference: https://github.com/eventure/hide.client.linux/blob/master/serviceScripts/api.md (current upstream, not a guarantee of behavior in 0.9.14).
