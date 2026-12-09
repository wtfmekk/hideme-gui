# Connection workflow (offline v0.0.6)

This release implements the connection controller against a deterministic in-memory simulator only. The GUI has a scenario selector for success, missing token, renewal success/failure, second rejection, connect timeout, failed cleanup, lost cleanup reply, unavailable cleanup status, existing session, configuration failure and forbidden request. No simulator action invokes pkexec, the official client, actual sockets, DNS or routing. Token operations in the existing separate CLI are unchanged.

## Upstream contract

Verified against v0.9.14 [control methods](https://github.com/eventure/hide.client.linux/blob/v0.9.14/control/methods.go), [server routes](https://github.com/eventure/hide.client.linux/blob/v0.9.14/control/server.go) and [REST client](https://github.com/eventure/hide.client.linux/blob/v0.9.14/rest/client.go).

- GET /state before proceeding: only clean is acceptable; do not modify an existing routed or connected session.
- Local readiness check: a present token is not proof of validity.
- POST /configuration with only Rest.Host, generated from the free server allowlist. The upstream version logs configuration POST bodies, so no credentials, access tokens or arbitrary fields belong in that request.
- GET /connect can initialize routing before authentication and returns nested JSON errors under HTTP 200; exact connect/bad HTTP status 401 triggers the one-renewal policy. Other errors, forbidden responses and timeouts are not treated as proof of invalid token.
- After any failed connection attempt, GET /destroy then GET /state. GET /disconnect alone leaves routed and may leave leak protection active. Do not claim cleanup until clean is observed. A lost cleanup response still requires state verification.
- If the token was explicitly rejected, and cleanup was verified, try renewal at most once. Recheck clean state before retrying. Missing tokens cannot be provisioned anonymously by the documented upstream CLI.
- Disconnect uses destroy and verifies clean. Unknown or nonclean cleanup state requires recovery before new connection attempts.
- Timer generation guards reject stale simulated operations after cancellation. They do not cancel real upstream requests.

## Live deployment gate

No live connect or destroy adapter, privileged launcher, or PolicyKit mutation policy is installed. Real connection implementation needs separately authorized operations, service ownership/serialization across root tools, verified upstream configuration, timeout reconciliation (upstream may continue after client timeout), token cache reload, route and DNS restoration, kill-switch behavior, IPv4/IPv6 leak validation and a legitimate token. The simulator is not evidence of actual network recovery. Never connect two VPNs simultaneously during live testing. The GUI labels every state simulated and does not claim protection.

No telemetry, analytics, account login or additional dependencies.

## Terminal diagnostics (0.0.6.dev1)

Launch `PYTHONPATH=src python -m hideme_gui` or the installed `hideme-gui` in an interactive terminal to see timestamped `[SIM]` messages: scenario, allowlisted simulated server, stages, API operation names, sanitized outcomes, token renewal and cleanup. For non-interactive or redirected output, pass `--simulation-logs` explicitly. Logs use stderr and flush immediately. No automatic log files, raw API bodies, exception messages, token contents or real network traffic. Your terminal, shell redirection or external logging tools may retain the output. Desktop launches without an interactive stderr remain quiet by default.

## Live preflight (0.0.6.dev2)

A controlled foreground CLI test on CachyOS on 2026-12-10 accepted an existing token, brought up WireGuard, transferred bytes, and reported DNS and route cleanup on Ctrl+C. Independent cleanup and leak tests are still pending. Earlier the official hide.me@free-us.service repeatedly failed adding an existing DHCP bypass route in table 55555; its Restart=always setting caused over 3,200 restarts. Reboot restored normal connectivity.

After reviewing and installing the development package, run `hideme-gui-preflight` or `hideme-gui --live-check` as a normal user. Explicit administrator approval is required for each snapshot. This checks root-protected token readiness, hide.me processes, official service instances, both IP families' policy rules and table 55555, and the vpn interface. Any conflict or unknown blocks readiness. It never deletes routes, stops services, renews tokens, sends external requests, or connects. No raw command output is returned. The normal GUI remains offline by default. The snapshot is not atomic, cannot detect all third-party VPNs, assumes upstream default routing identifiers, and does not prove DNS restoration or leak protection. Stop any competing VPN yourself before a future controlled test. No new live mutation operation is installed.

## Experimental live controller (0.0.6.dev3)

User confirmed clean / conflict / clean preflight around a real foreground CLI connection. Dev3 introduces an opt-in live path, not a release-ready VPN. The default desktop launcher is still the simulator. The package installs a separate disabled-by-design systemd unit (no Install section, Restart=no) and fixed PolicyKit helper. No service starts at installation. The private socket is /run/hideme-gui-live/control.sock; the root helper checks its directory and the peer PID against the dedicated service MainPID. Only state, allowlisted Rest.Host configuration, connect and destroy are requested. Upstream raw responses and output are discarded. The GUI receives coarse outcomes only.

Each explicit status/connect/disconnect action requires administrator authorization. The root helper serializes its own operations with a private runtime flock. Connect requires stopped service, token readiness, and all known preflight checks clear. On error or timeout, attempt destroy, stop the dedicated unit and independently check known routing residue. No automatic retries, route flushing, or token renewal by the GUI. Upstream may independently reconnect after DPD or refresh a stale token. No coordination with unrelated root tools; do not run concurrent VPNs. Upstream may finish a request after a client timeout; cleanup falls back to stopping the dedicated service. If cleanup cannot be verified, the GUI reports recovery required. DNS restoration and leak protection are not verified by these checks.

After installing and reviewing, run `hideme-gui --live` or `hideme-gui-live status`, `hideme-gui-live connect free-us`, `hideme-gui-live disconnect`. The GUI blocks normal window close during an operation, asks before closing when the service may remain active, and does not poll. Forced application termination may leave the dedicated service active. Recovery: `hideme-gui-live disconnect` or, if the helper is unavailable, `sudo systemctl stop hideme-gui-live.service`, then `hideme-gui-preflight`. Do not blindly remove routes; reboot if normal access remains blocked and no other VPN needs preserving. Never treat a backend connected reply as proof of traffic protection. Do not test remotely over a connection that could be interrupted. Real DNS/IPv4/IPv6/authorization tests are still required.

## Passive monitoring and DNS recovery (0.0.6.dev4)

Normal GUI-controlled free-us connection, IPv4/IPv6 public egress tests, route lookups, graceful disconnect, original IPv4 and resolv.conf contents restoration and clean preflight were user-verified on CachyOS. No public addresses, resolver digests or raw logs are recorded here.

The opt-in live GUI now starts a fixed unprivileged local observer approximately every two seconds when no authorized operation is pending. It reads the dedicated systemd unit, kernel route lookups (no packets sent), known routing residue and vpn interface byte counters. No pkexec polling, external IP services, raw backend API access or new authorization policy. Route observations are not a WireGuard handshake, DNS leak test, or proof all traffic is protected. Observed routed duration is measured from the GUI's first continuous route sample, not the server's connection timestamp. Counter totals are interface-level, not per-app statistics. The display can be stale between samples; unknown or degraded state is never presented as verified protection. A lost observed route or failed unit latches recovery before another connect. No unattended reconnect or cleanup; use the explicit Disconnect/recovery button. The root preflight still runs on every connect.

Before starting the dedicated unit, the authorized helper records only a bounded SHA-256 fingerprint of /etc/resolv.conf in a root-only 0600 file under /run/hideme-gui-controller. After stop and known route cleanup, it compares the contents and removes the fingerprint only on a match. A mismatch or unreadable file is reported separately and blocks a new connection. The helper never writes resolver configuration or flushes routes. A changed network can legitimately change DNS; compare/restore through the normal network manager before retrying recovery. If the fingerprint cannot be reconciled, stop the dedicated service and reboot if appropriate; the runtime baseline is not persisted across reboot. A matching fingerprint does not establish DNS reachability, resolver symlink identity, systemd-resolved per-link configuration, or leak protection. No baseline from a previous dev3 session is available; stop it before upgrading. No automatic telemetry.

## Dev5 validation tooling

The user confirmed the dev4 normal connection cycle, automatic idle/routed monitoring, DNS fingerprint match and external graceful service stop followed by a recovery lock and successful explicit recovery. Dev5 adds hideme-gui-leak-check (read-only, unprivileged, no external requests) and an explicit authorized terminal-only test-hold operation for the managed connected service. It invokes upstream disconnect without destroy to inspect the routed hold state, and requires explicit recovery afterward. No GUI test button, automatic fault injection, automatic route deletion or DNS rewrite is installed. See [validation](validation.md) for the staged procedure and limitations. Hard crash, timeout on target and leak tests remain pending.
