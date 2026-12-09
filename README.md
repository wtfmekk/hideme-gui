# hideme-gui

An unofficial, lightweight Linux desktop frontend for hide.me VPN using Python and Qt 6 (PySide6). Not affiliated with hide.me.

**Status:** early development, offline mock GUI; experimental status, token renewal and live preflight helpers. An explicit experimental live controller is available for testing; reliable VPN protection has not been verified. The simulation scenario selector tests connection, token rejection and cleanup offline; see [connection workflow](docs/connections.md).

Initial target: CachyOS / Arch Linux, hide-client 0.9.14. Active development is on `develop`.

## Run the development GUI

```sh
sudo pacman -S --needed git python pyside6
PYTHONPATH=src python -m hideme_gui
```

Never run the GUI as root.

## Test

```sh
PYTHONPATH=src python -m unittest discover -s tests -v
```

Tests use temporary local sockets and simulated states, not VPN accounts or servers.

## Privileged status helper (development only)

An experimental Arch package installs the read-only PolicyKit status helper into root-owned system paths. It cannot connect, disconnect or change routing. The separately authorized token helper can check and renew an existing token. See [token workflow](docs/tokens.md). Build and review it as a normal user before installing with pacman. See [installation and live validation](docs/installation.md) and [security design](docs/security.md). Do not run checkout code as root.

## Privacy

No tracking or automatic telemetry. Minimal crash reports remain on the local machine. See [privacy](docs/privacy.md), [roadmap](docs/roadmap.md) and [development guidelines](AGENTS.md).

Do not commit VPN credentials, access tokens, raw API responses, or session keys.

## Live preflight (development only)

After installing the reviewed package, use `hideme-gui-preflight` in a terminal or `hideme-gui --live-check` for an opt-in read-only GUI. The check detects known hide.me routing conflicts and token readiness; it does not connect, clean up routes, or verify leak protection. See [connection workflow](docs/connections.md).

## Experimental live controller

After reviewing/installing the development package, launch `hideme-gui --live`. Use Check status before Connect, then Disconnect/recovery. Every action requires administrator authorization. The normal GUI remains a simulation. Read [connection workflow](docs/connections.md) before testing; a live tunnel may interrupt your internet and leak tests are pending.

Dev4 adds passive local observations and DNS-content restoration checks. The GUI does not need repeated administrator prompts for monitoring; explicit mutations still require authorization. See the [connection workflow](docs/connections.md) for limitations and recovery.

## Dev5 validation tools

Run hideme-gui-leak-check as a normal user for a local-only route and resolver diagnostic. The authorized terminal-only hideme-gui-live test-hold command deliberately removes the connected tunnel while leaving upstream leak-prevention routing installed for controlled testing. It may interrupt your network; do not run it casually or remotely. Follow [the staged validation guide](docs/validation.md) and use explicit disconnect/recovery afterward. No automated external probes or claim of verified leak protection.

Dev6 adds experimental same-boot journal-based recovery for confirmed managed sessions. Explicit administrator-authorized Disconnect/recovery can reconcile recorded orphan resources and restore matching DNS contents. Do not test destructive failures on a primary machine before VM validation. See [connections](docs/connections.md) and [validation](docs/validation.md).

0.0.7.dev0 introduces passive live transfer rates, observed session duration and data usage, and an explicitly unverified requested-location label. Statistics are local and in-memory, with no automatic speed tests or lookups. The live controller remains experimental; mock mode is the default.
