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
