# hideme-gui

An unofficial, lightweight Linux desktop frontend for the hide.me VPN client, using Python and Qt 6 (PySide6).

**Status:** early development; not yet suitable for live VPN use. Not affiliated with hide.me.

Initial target: CachyOS / Arch Linux with hide-client 0.9.14. Development takes place on the `develop` branch. The GUI will run without root privileges; privileged operations will be isolated behind a restricted interface.

Do not commit VPN credentials, access tokens, raw API responses, or session keys.
