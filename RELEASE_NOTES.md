# hideme-gui v0.1.0-alpha.1

> [!WARNING]
> **Tested only on the developer’s machine.** No independent tests have assessed traffic or DNS leaks or what happens during connection interruptions. A green indicator cannot establish continuous protection. **Do not use this alpha for sensitive traffic.**

This first public alpha invites CachyOS and Arch Linux users to test an unofficial desktop frontend for hide-client 0.9.14. The package remains `hideme-gui-dev` so existing testers can upgrade in place. Python reports `0.1.0a1` and the Arch package version is `0.1.0a1-1`.

## Try it safely

1. Read the [installation and removal guide](docs/installation.md). Build from the release tag in a Git checkout with an external build directory. Never run the GUI or build as root.
2. Start `hideme-gui` for offline simulation. Try cancellation and cleanup scenarios without changing networking. Simulation provides no VPN protection.
3. Use `hideme-gui --live-check` for a read-only readiness check. The backend and an existing token are separate prerequisites for live use.
4. Only use `hideme-gui --live` if you can tolerate interrupted connectivity and have local console access. Record your network baseline first. If the tunnel drops, pause sensitive traffic and follow [same-boot recovery](docs/troubleshooting-and-recovery.md) before rebooting or uninstalling.

## What to test

Try the dashboard and tray controls, saved preferences, session counters and diagnostic preview. Check that the warning remains visible while connected. The requested location reflects the selection. Local route samples cannot verify the exit country or external exposure.

Guarded switching remains disabled by default. Reserve deliberate interruption tests for disposable virtual machines. Recovery can refuse cleanup when ownership or resolver contents have changed.

When reporting issues, include the package version, desktop environment, steps and sanitized result. Omit tokens, addresses, private paths, raw logs and recovery files. Review the [privacy guide](docs/privacy.md) before sharing diagnostics.
