# Roadmap

## Verified on target machine
- hide-client package 0.9.14-1 supports service mode.
- Protected socket /run/hideme-dev/control.sock responds to GET /state with result.code = clean.

## Next
1. Unit test read-only API transport against a fake Unix socket server; verify the installed API contract.
2. Build unprivileged mock UI and connection state machine.
3. Design and audit restricted privileged intermediary and authorization, including credential handling.
4. Implement authentication and connection management only after security review.
5. Test failure handling, DNS restoration, kill switch and IPv4/IPv6 leaks on target machine.
6. Package for Arch Linux.

## Blockers
Live authentication previously returned HTTP 401 or timed out. No live VPN connection has been verified. The development socket remains root-only. Do not loosen its permissions to run the GUI.

## Local mock UI
From the checkout, install python-pyside6 via pacman and run `PYTHONPATH=src python -m hideme_gui` as a normal user. This does not connect to a VPN.
