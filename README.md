# hideme-gui

An unofficial, lightweight Linux desktop frontend for hide.me VPN using Python and Qt 6 (PySide6). Not affiliated with hide.me.

**Status:** early development, offline mock mode only. No real VPN connection or protection is provided by this GUI yet.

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

## Privacy

No tracking or automatic telemetry. Minimal crash reports remain on the local machine. See [privacy](docs/privacy.md), [roadmap](docs/roadmap.md) and [development guidelines](AGENTS.md).

Do not commit VPN credentials, access tokens, raw API responses, or session keys.
