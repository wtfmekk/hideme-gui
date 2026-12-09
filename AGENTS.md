# Development guidelines

- Target Linux, initially Arch/CachyOS and hide-client 0.9.14.
- Python and PySide6; keep networking and UI separate.
- Never run the GUI as root or disable browser security. No embedded browser.
- Never grant the GUI unrestricted access to the upstream privileged REST API. Use a narrowly scoped, audited intermediary with authorization and validated inputs before enabling real connection controls.
- Never put passwords in command arguments, environment variables, logs, or committed files. Never log tokens, keys or raw API responses. Keep upstream TLS verification enabled.
- Use a protected filesystem Unix socket, never expose privileged REST over TCP.
- Mock mode is the default until real authentication, authorization, routing, DNS restoration and leak tests pass.
- Do not claim VPN protection based solely on a successful API request. Fail closed in UI state reporting.
- No user tracking, analytics, remote telemetry or automatic crash uploads. Local crash reports must exclude sensitive details, retain at most the latest report, and be user-reviewable. Any future upload requires explicit opt-in and review.
- Keep main stable; develop on develop or feature branches. Add tests for changes and document limitations. Do not install privileged code from a user-writable checkout.
