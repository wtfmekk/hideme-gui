# Privacy and crash reporting

The application does not send telemetry, analytics, usage statistics, identifiers, IP addresses, or crash reports to a developer or third-party server. Mock mode has no network activity. A real VPN connection, when implemented, necessarily communicates with hide.me; that is separate from application telemetry.

Unexpected uncaught Python exceptions in the GUI can produce a single local crash report (latest report replaces the previous one). The report contains only application version, UTC time, an allowlisted exception category and application module names/line numbers. No exception messages, raw tracebacks, local variables, full paths, usernames, tokens, keys, or VPN logs are recorded by this feature.

Location: `$XDG_STATE_HOME/hideme-gui/crash.json`, or `~/.local/state/hideme-gui/crash.json` by default. File mode is 0600. Delete it at any time. Nothing is uploaded; review it before sharing manually. Native Qt crashes, process kills, and some exceptions may not be captured. Operating system and upstream VPN logging are outside this feature.

No remote crash collector or analytics SDK will be added without an explicit design review and user consent. Any future submission must be optional, previewable and off by default.

Simulation terminal diagnostics are local only, enabled for an interactive stderr by default or explicitly with `--simulation-logs`. They contain simulated server selection, fixed operation names, stage transitions and sanitized outcomes, not credentials or raw responses. The app does not save these messages; external terminal/session capture or user redirection may retain them. Crash reporting is unchanged.

Live statistics (0.0.7.dev0) read local interface counters and use local process/interface identity for continuity. They remain in GUI memory only; no session history, automatic speed tests, public-IP lookups, external DNS lookups, analytics or uploads are added. The selected location label reflects a successful local request, not an external geolocation result. No raw identity or counters are added to terminal logs or crash reports.

## 0.0.10.dev3 crash metadata
Local crash reports and diagnostics use the same packaged application version. Only explicitly listed frontend module filenames with matching package directories and line numbers are eligible for the last 20 reported frames. The build and tests check version consistency and frontend coverage. The report format remains limited to version, UTC time, a fixed exception category and those frames. No upload, exception message, captured locals, process output or traceback text is added.
