# Privacy and local data

The frontend sends no tracking events, analytics or crash uploads. It runs no automatic speed tests, public IP checks or external DNS leak probes. Offline simulation uses a fake service. In live mode, hide-client communicates with the provider to establish the VPN. Explicit token renewal also contacts the provider. These statements cover frontend behaviour only. This project cannot certify provider logging practices.

## What stays on the machine

| Data | Location and lifetime |
|---|---|
| Transfer rates, duration and byte totals | In memory for the observed session. Hiding the window keeps observation running. Restarting the GUI loses its history. |
| Settings and optional server choice | `~/.config/hideme-gui/settings.json`. Disable server memory and save to clear the stored selection. |
| Optional login launch | `~/.config/autostart/hideme-gui-live.desktop`. Disable launch on login and save to remove the managed entry. |
| Latest handled crash report | `~/.local/state/hideme-gui/crash.json`. The Python exception hook replaces the local file with mode `0600`. |
| Existing provider token | `/etc/hide.me/accessToken.txt`. Managed separately from user settings. Never share it. |
| Recovery records | Under `/run/hideme-gui-controller/` for this boot. The journal can contain original and connected resolver contents and network identifiers. Keep it private and intact until recovery finishes. |

The user paths show defaults. Absolute `XDG_CONFIG_HOME` and `XDG_STATE_HOME` overrides relocate configuration and state respectively. Package removal can leave user files and separately provisioned credentials behind. See [cleanup](installation.md).

The crash hook records version, UTC time, a restricted exception category and up to 20 approved module and line references. It omits exception messages, local variables, source lines and full paths. Native crashes or forced termination may bypass it. OS crash collection has its own retention policy.

## Before sharing a diagnostic

1. Expand **Details** and review the preview. The requested country may be visible. Copy only if the information is appropriate for the recipient.
2. Treat monitor output, shell history, screenshots, notifications and clipboard history separately. Other programs can retain these after the GUI closes. Disable desktop notifications if the screen is shared.
3. Share the smallest relevant state labels and build version. Omit addresses, personal paths, raw logs, token data and network configuration. Optional `--simulation-logs` output goes to the terminal and can be captured there.

Local route lookups describe selected destinations at one instant. A local stub hides its onward DNS path. Neither the preview nor these lookups measure external exposure.
