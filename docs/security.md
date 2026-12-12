# Security model

**Never run the GUI as root.** Use the installed package from a normal desktop session. The Qt window, tray, preferences, clipboard and diagnostic rendering all run as your user. Simulation has no authority over the real VPN.

## What runs with privilege

The design limits what a compromised desktop process can request through the installed helpers. It assumes a trusted kernel, system services, package source, administrator, hide-client and local authorization configuration. A malicious process in your session can imitate prompts or read your clipboard. Reject unexpected requests. Root compromise and independent network managers are outside this boundary.

| PolicyKit action | Installed helper under `/usr/lib/hideme-gui/` | Authorized scope |
|---|---|---|
| `org.hideme_gui.status` | `status-helper` | Read the development service through `/run/hideme-dev/control.sock` |
| `org.hideme_gui.preflight` | `preflight-helper` | Inspect routing conflicts and local token readiness without connecting |
| `org.hideme_gui.token` | `token-helper` | Check an existing token or explicitly renew it |
| `org.hideme_gui.live` | `live-helper` | Read managed status or perform a requested connection, disconnection, recovery or lab operation |

The package supplies action definitions in `/usr/share/polkit-1/actions/`. Each binds a helper path to `pkexec`. Packaged defaults require `auth_admin` for active sessions and deny inactive and other callers. Local policy can change the result. See [installation](installation.md) for exact messages and registration checks. An application confirmation has no power to grant authorization.

The installed launchers use isolated Python (`-IS`), trusted installation paths and constrained operations. The GUI cannot supply an arbitrary command, socket endpoint or route deletion. `hideme-gui-check` inspects installation metadata including parent directories. It cannot authenticate package provenance or detect every edit to file contents.

## Managed connection boundary

The controller starts `hideme-gui-live.service` on demand. The root service uses a private runtime directory, `/run/hideme-gui-live/control.sock`, a restrictive umask and no automatic restart. The live client checks Unix peer credentials against root and the service main PID. The service discards standard output and error. System service metadata can still be recorded.

Live operations and [token renewal](tokens.md) share a nonblocking lock at `/run/hideme-gui-controller/operation.lock`. This coordinates participating helpers only. Avoid concurrent clients or manual changes. Renewal stages a replacement privately and validates the result before replacing the local file. A failed local write cannot undo a provider-side rotation.

## What can still fail

- Passive observations can be stale or incomplete. A green indicator and the upstream kill-switch option cannot establish continuous protection across IPv4, IPv6, DNS or tunnel loss.
- A crash can leave network changes behind. Explicit recovery relies on a matching, confirmed same-boot inventory. Ambiguous ownership or modified resolver state can require operator intervention. Preserve the records and follow [recovery instructions](https://github.com/wtfmekk/hideme-gui/blob/develop/docs/troubleshooting-and-recovery.md).
- Guarded switching requires a separate lab opt-in. A guard marker alone cannot establish firewall enforcement. The authorized `test-hold` operation can interrupt connectivity independently of that opt-in.

Report suspected issues privately with the build version, operation and sanitized outcome. Exclude credentials, resolver files, journals and raw service output.
