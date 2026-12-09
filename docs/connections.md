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
