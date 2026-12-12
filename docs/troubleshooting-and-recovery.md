# Troubleshooting and recovery

**If the tunnel drops, pause sensitive traffic.** Use a local console. Disconnection can restore ordinary Internet access outside the VPN. Keep the package installed, stay on the same boot and leave private recovery files untouched.

## Recover a managed session

1. Wait for any connection, cancellation or authorization to finish. Restore the dashboard from the tray or open `hideme-gui --live`. A passive status refresh cannot clear a latched recovery warning.
2. Choose **Details → Disconnect / recovery** and approve the live controller request. If the window is unavailable, run `hideme-gui-live disconnect` as your normal user instead. Wait for the final result. Dismissing authorization before work starts leaves cleanup pending.
3. Check the result. `stopped_dns_verified` means known routes cleared and resolver file bytes matched the baseline. `stopped` leaves DNS unverified. A recovery refusal, pending operation or **Guard unverified** requires further investigation. Keep traffic paused.
4. Inspect the following locally. The first command requires authorization. The last three checks can expose host-specific information.

```sh
hideme-gui-live status
hideme-gui-leak-check
systemctl show hideme-gui-live.service -p ActiveState -p SubState -p MainPID
readlink -f /etc/resolv.conf
sha256sum /etc/resolv.conf
```

5. Expect an inactive, dead unit with main PID zero, no unexplained hold, and no remaining managed interface, rules or routes. Compare both families and the resolver target and checksum with the [pre-connection baseline](installation.md). DHCP and other resolver managers can legitimately change the file. If no baseline exists, report DNS as unverified.
6. Run `hideme-gui-preflight` to check for conflicts before reconnecting. If anything remains unexplained, stop. Keep the same boot and seek help with the build, operation and sanitized state labels. Never flush routing tables or firewall rules, replace `/etc/resolv.conf`, delete records or loosen their permissions to force a retry.

## Interpret the checks

| Observation | Meaning and next action |
|---|---|
| Preflight shows `present_unverified` and all seven checks clear | Local prerequisites passed at that instant. The message “Snapshot clear; live connections still disabled.” refers to the check-only workflow. Launch `hideme-gui --live` separately to control a session. |
| Conflict | Check for an existing `hide.me` process, `hide.me@*.service` instance, `vpn` interface or IPv4/IPv6 policy rules and routes involving table 55555. An active session can explain a conflict. Disconnect through its owning manager. Never remove unknown routes by number. |
| Unknown or incomplete | An inspection failed or yielded inadequate evidence. Check [package integrity and dependencies](installation.md). Do not infer a clean machine. |
| Route samples `vpn`, `other`, `loopback_hold` or `unknown` | The diagnostic asks the kernel about two destinations per address family without sending test traffic. During a connection, investigate unexpected paths. After disconnect ordinary non-VPN paths are expected. |
| Hold present or partial | Hold indicators may coexist with an active tunnel. Unexpected remnants after disconnect warrant recovery. A marker or loopback route cannot establish full traffic blocking. |
| Resolver `local_stub_unverified` | The local stub's upstream path is unknown. Inspect the system resolver configuration privately. A route to a configured resolver cannot establish where a browser sends DNS. |

`hideme-gui-leak-check` can exit successfully with concerning findings. Read each field. A missing token can fail preflight even after successful network cleanup.

## Why recovery may refuse

Before connecting, the controller prepares a resolver fingerprint in `/run/hideme-gui-controller/dns-baseline` and recovery information in `/run/hideme-gui-controller/recovery.json`. A confirmed session records network ownership evidence and resolver contents. A crash during preparation can leave insufficient evidence.

After stopping the managed unit, targeted cleanup requires matching same-boot ownership, no competing clients and remaining objects consistent with the recorded inventory. A reused interface name alone is insufficient. Resolver restoration checks the trusted file identity and recorded contents before writing in place and rereading the result. Independent changes can prevent restoration. Reboot can destroy volatile evidence. A fresh dashboard cannot reconstruct all private state from passive observations.

## Other failures

- **Token missing, expired or rejected.** Run `hideme-gui-token check`. File readiness says nothing about expiry. A timeout is inconclusive. Follow [renewal requirements](tokens.md) before `hideme-gui-token refresh`. Renewal needs a clean development socket, the managed service stopped and no pending recovery. For a rejected or absent credential, use official provisioning outside the GUI.
- **No authorization dialog.** Check the four actions in [installation](installation.md). On a minimal Wayland compositor or window manager, ensure a PolicyKit authentication agent is running in the active desktop session. Retry a read-only preflight. Never launch the GUI through sudo. A lost response after progress began leaves the outcome uncertain, so inspect state before retrying.
- **Busy.** Wait for the previous live command or token renewal. Do not remove the operation lock.
- **Development status unavailable.** `hideme-gui-status` uses a separate development socket. Use `hideme-gui-live status` for the managed service.

## Deliberate interruption is a lab test

`hideme-gui-live test-hold` can cut off Internet access. It is a separate authorized CLI operation with no automatic VM check. It requires a connected managed session and pending DNS baseline and conflicts with a retained switching guard. Never use it as a repair command.

Use only a disposable guest with a local console, a known-good snapshot, no sensitive workloads and a recorded disconnected baseline. Check ordinary recovery first. After a deliberate interruption, record local indicators, explicitly disconnect and repeat the baseline checks. Restore the guest snapshot if recovery fails. Keep [guarded switching](guarded-switch-lab.md) in a separate experiment.
