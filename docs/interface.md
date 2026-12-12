# Dashboard and tray

`hideme-gui` starts an offline simulation. Expand **Details** to select a scenario. Simulated connections provide no VPN protection. The separate `hideme-gui --live-check` window performs a read-only check on request. Use `hideme-gui --live` for the installed experimental controller.

## Reading the dashboard

| Signal | How to interpret it |
|---|---|
| Purple simulation icon | All actions affect a fake session |
| Grey disconnected icon | The live dashboard observes an idle session |
| Blue connection progress | Wait for authorization and routing to settle |
| Green connected icon | A managed session and sampled routing were observed. External exposure is unverified |
| Recovery or guard warning | Pause sensitive traffic and review [connection recovery](connections.md) |

**Details** shows diagnostic state. Review the preview before choosing **Copy diagnostics**. Requested country is unverified. Statistics describe the observed part of a session. They can reset after a long observation gap, counter regression or interface change. A read-only authorization prompt should leave a continuing session intact.

## Window and session lifetime

With a working tray, left-click toggles visibility. Right-click to show or hide the window, connect to the selected country, disconnect or quit. Conflicting actions are unavailable during a pending operation. A hidden window keeps monitoring. Selecting a desktop notification restores the dashboard where supported.

- **Minimise and close.** With tray preferences enabled, minimising or pressing **X** hides the window. With close-to-tray disabled, **X** can exit the application while leaving the VPN running after a warning.
- **Quit hide.me GUI.** When connected, confirm **Disconnect and quit?** if prompted, then authorize disconnection. Declining keeps the session open. Disabling confirmation leaves administrator authorization in place.
- **Settings.** Use the cog in live mode. Save applies preferences and Cancel discards edits. Launch on login starts the live controller without connecting. Start minimised depends on tray availability. Server memory stores the selection separately from the observed session. Disable it and save to clear the saved choice.

See [privacy](privacy.md) for settings, notifications and clipboard retention. [Earlier interface notes](https://github.com/wtfmekk/hideme-gui/blob/574effe08f23f45a1feebaf1a082b44fccab49a43d8f430e18b85941c28740ac/docs/interface.md) preserve historical checks.
