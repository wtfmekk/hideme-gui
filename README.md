# hideme-gui

> [!WARNING]
> **Tested only on the developer’s machine.** No independent testing has assessed VPN leaks or what happens when the connection drops. Traffic or DNS requests could leave the VPN tunnel, even if the dashboard shows a connection. **Do not rely on this build for sensitive traffic.**

A lightweight Qt 6 desktop client for hide.me on CachyOS and Arch Linux. Choose a free server, manage a connection from the dashboard or tray, and see transfer rates and session totals without running the desktop as root.

> **Unofficial · Experimental alpha software**  
> This community project is independent of hide.me. The default launch is an offline simulation. Live mode can change routing and DNS, interrupt connectivity, or leave cleanup pending.

**[Alpha 1 release notes](RELEASE_NOTES.md)** · `v0.1.0-alpha.1` · Arch package `hideme-gui-dev 0.1.0a1-1`

## Choose a starting point

Run these commands as a normal desktop user after [installing the Arch package](docs/installation.md). Choose one mode per launch.

| Goal | Command | What happens |
|---|---|---|
| Explore offline | `hideme-gui` | Opens the simulator. No VPN account, token, helper authorization or network connection is needed. The desktop launcher opens this mode too. |
| Inspect the machine | `hideme-gui --live-check` | Opens a read-only window. Select **Run live preflight** to request administrator authorization for local checks. It cannot connect. |
| Manage a real session | `hideme-gui --live` | Opens the experimental controller. It starts with passive observations. Connecting, disconnecting and recovery require explicit authorization. Launching does not request a new connection. |

**Never run the GUI or build the package as root.** Use the installed PolicyKit helpers for privileged actions. Do not grant the GUI access to the backend control socket.

### Try the simulator from source

With Git, Python and PySide6 installed, run the following in a fresh working directory.

```sh
git clone --branch develop https://github.com/wtfmekk/hideme-gui.git
cd hideme-gui
PYTHONPATH=src python -m hideme_gui
```

Open **Details** and try **Valid token**, **Missing token** or **Connect timeout after routing**. These scenarios use simulated data. A successful simulation leaves the machine's network unchanged.

### Before the first live connection

The target stack is CachyOS or Arch Linux with systemd, Python 3.10 or newer, PySide6 6.6 or newer within Qt 6, and `hide-client` 0.9.14 for live use. A desktop PolicyKit agent must be available. The app uses an existing, root-protected access token. It has no account registration or password login.

1. Follow the [installation and baseline checks](docs/installation.md). Resolve any conflicts before connecting.
2. Run `hideme-gui-preflight` for the authorized terminal check. A clear snapshot cannot establish that the server will accept the token.
3. Open `hideme-gui --live`, select a country and choose **Connect**. Review the authorization request before approving it.
4. To leave the VPN, use **Disconnect** or **Quit hide.me GUI** in the tray. Wait for completion. By default, **X hides the window** when the tray is available. Hiding it leaves the VPN running.

If the app displays **Recovery required**, use **Details → Disconnect / recovery** while the helpers are still installed. See [safe cleanup](docs/installation.md#disconnect-before-removal). A status check alone cannot clear a recovery warning.

## What the dashboard can tell you

- **Connection state.** The passive monitor checks the managed service and samples local IPv4 and IPv6 routing decisions. These snapshots cannot prove where all traffic goes.
- **Session statistics.** Rates, transferred bytes and duration come from local observations held in memory. They can reset when observations or interface identity change. The app does not run a background speed test.
- **Location.** The requested country is the last request the GUI can associate with the observed session. It is not an independent measurement of the exit location.
- **Diagnostics.** `hideme-gui-leak-check` inspects local routes, hold indicators and configured resolver paths without sending test packets. Its exit status indicates command completion. External leak and interruption testing remain outstanding.

The frontend sends no tracking or analytics and does not upload crash reports. Live VPN use and explicit token renewal communicate with hide.me. Saved preferences may include the selected server. Notifications, clipboard managers and terminal capture can retain information outside the app.

> **Lab only.** Guarded server switching is disabled by default. The separate `hideme-gui-live test-hold` operation deliberately interrupts an active tunnel and can block Internet access. Neither is a routine diagnostic. Restrict disruptive tests to a disposable VM with a local console and a rollback snapshot.

## Documentation

| Guide | Use it for |
|---|---|
| [Installation and removal](docs/installation.md) | Build, inspect, install, verify and remove the package safely |
| [Features and limits](docs/features-and-limitations.md) | Current capabilities and alpha constraints |
| [Troubleshooting and recovery](docs/troubleshooting-and-recovery.md) | Resolve conflicts and check DNS after a dropped tunnel |
| [Changelog](CHANGELOG.md) | Development history and upcoming alpha |
| [Interface](docs/interface.md) | Dashboard, tray, notifications, settings and diagnostics |
| [Tokens](docs/tokens.md) | Existing-token requirements and separately authorized renewal |
| [Connection workflow](docs/connections.md) | Connection stages, cancellation and recovery |
| [Security](docs/security.md) | Privilege boundaries, authorization and operating assumptions |
| [Privacy](docs/privacy.md) | Local data, crash reports and diagnostic handling |
| [Validation](docs/validation.md) | Alpha sign-off checklist and regression evidence |
| [Guarded switching lab](docs/guarded-switch-lab.md) | Disposable-VM experiments only |
| [Roadmap](docs/roadmap.md) | Development milestones, target observations and outstanding validation |

Some guides preserve earlier development stages. For the current launch modes and package layout, use this page and the installation guide. The [development guidelines](AGENTS.md) apply to contributions. Never attach tokens, keys, raw API replies or unredacted network configuration to an issue.

## Licence

hideme-gui is licensed under the [GNU General Public License, version 3 only](LICENSE) (`GPL-3.0-only`). It comes without warranty to the extent permitted by law.

Python, PySide6, system tools and the separately installed [hide-client 0.9.14](https://github.com/eventure/hide.client.linux/blob/v0.9.14/LICENSE.md) retain their own licences. This package does not bundle the VPN backend.
