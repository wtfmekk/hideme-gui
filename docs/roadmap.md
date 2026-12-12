# Roadmap

> Historical development notes. Use the [current guide](https://github.com/wtfmekk/hideme-gui/blob/develop/README.md) for supported behaviour.

## Verified on target machine
- hide-client 0.9.14-1 service mode returns clean on protected socket.
- Python 3.14 and PySide6 launch the GUI on CachyOS.
- v0.0.2: 16 tests passed, mock connections work.
- v0.0.3: 34 tests passed in 0.011s; missing helper reports Service unavailable.
- v0.0.4: 45 tests passed in 0.014s, package built and installed, eight ownership/mode checks passed, pacman found zero altered files, PolicyKit registered with intended defaults, direct unprivileged helper invocation exited 2, authorized status returned clean and a denied request returned Service access denied (user-reported). Inactive-session enforcement and a full security audit remain outstanding.

## Implemented in 0.0.5.dev0
- Separate PolicyKit token check/refresh helper with safe file checks, fixed official CLI renewal, staged replacement and coarse responses.
- No credential login, token fabrication or automatic anonymous issuance. Existing token required by v0.9.14. Live connection/cleanup deferred pending review and token testing.

- User verified missing token handling for check and refresh; generic free endpoint returned HTTP 401. Full v0.0.5 suite and successful renewal not yet confirmed.

## Implemented in 0.0.6.dev0 (awaiting testing)
- Offline connection workflow and version-specific request/response contract, GUI failure scenario selector, one renewal retry, cancellation and confirmed simulated cleanup.
- No live connect, disconnect, or routing mutation adapter. See [connections](connections.md).

- v0.0.6 simulation reported working by user; full test output not provided.
- v0.0.6.dev1: local timestamped terminal diagnostics and log privacy tests; user reported all 93 tests passing.

## Upcoming
- Validate token helper on CachyOS and identify an officially supported initial token provisioning method. No username/password sign-in or registration.
- Live connect/disconnect and cleanup remain gated on legitimate token, authorization design, upstream configuration/timeout reconciliation and network recovery verification.
- 0.0.7: live statistics and connection management.
- 0.0.8: GUI redesign.
- 0.0.9: tray and settings.
- 0.1.0: security and leak tests, DNS restoration, failure handling and first alpha when verified.

## Blockers
Live authentication previously returned HTTP 401 or timed out. On 2026-12-10 the user generated an access token via official CLI and a foreground free-us connection accepted it and transferred bytes; graceful cleanup was reported. Independent kernel cleanup, DNS restoration and leak validation are pending. Anonymous provisioning remains unverified. The GUI stays in mock mode; status helper reads status only; token helper can explicitly renew an existing token. No telemetry or automatic crash uploads.

See [installation](installation.md), [security](security.md) and [privacy](privacy.md).

## 0.0.6.dev2 (target preflight validated)
- Opt-in live preflight CLI and GUI; separate read-only PolicyKit helper.
- Detect known table 55555 conflicts, official restart loops, hide.me processes and vpn interface before future live mutation. Fail closed on unknown diagnostics.
- No actual connect controls yet. Next: independently verify clean state, installed authorization including cancellation and inactive sessions, design serialized backend ownership and timeout reconciliation, then add controlled live operations.

## 0.0.6.dev3 (normal connection workflow validated)
- User confirmed clear preflight before and after foreground connection and correct conflict detection during it.
- Dedicated opt-in live controller, separate administrator action, protected socket and no systemd restart loop.
- Manual status, connect and disconnect; bounded backend requests, cleanup verification and coarse terminal diagnostics.
- Pending: installed authorization including cancellation/inactive sessions, controlled live success/failure, DNS restoration, independent IPv4/IPv6 traffic and leak tests. No claim of reliable VPN protection.

- User verified actual GUI connection and disconnection, administrator denial, IPv4/IPv6 external traffic via vpn, original IPv4 and resolver file contents restoration, and known routing cleanup. Unexpected failures and leaks remain unverified.

## 0.0.6.dev4 (normal and external stop validated)
- Unprivileged passive monitoring, observed routed time, interface counters and recovery latch.
- Root-side DNS fingerprint comparison and conservative failure reconciliation.
- No automatic repair/reconnect; fault injection and leak validation still required.

- User confirmed normal GUI connection/disconnection, monitoring, resolver fingerprint match, external graceful stop detection, recovery latch and release after explicit recovery.

## 0.0.6.dev5 (awaiting target validation)
- Local dual-stack route and configured resolver diagnostic, loopback hold structure checks, and authorized terminal-only routed hold test.
- Staged validation guide for real egress, DNS leakage, controlled hold, crash and timeout; VM-first for destructive fault injection. No raw network identifiers in diagnostic output, no auto repair.
- Hard-crash recovery, DNS leak and kill-switch packet testing not yet validated. Normal flow remains experimental and simulation remains default.

## 0.0.6.dev5 target results
- Controlled hold blocked both tested ipify HTTPS requests; dual-stack loopback hold routes were present and explicit recovery returned the baseline. Direct Cloudflare probes were inconclusive.
- Firefox extended DNS leak test showed no Australian resolvers after manually disabling DoH; hide.me checker reported the selected US exit despite another database labeling the address Swiss. This is browser-specific evidence, not a system-wide leak guarantee.
- SIGKILL left vpn, table 55555 and both policy rules behind. GUI detected recovery required and blocked reconnection; explicit cleanup failed. User later confirmed clear state. Real timeout recovery remains unverified.

## 0.0.6.dev6 (awaiting target validation)
- Same-boot root-only recovery journal, resolver backup and exact managed session inventory; tagged WireGuard link.
- Explicit authorized recovery of recorded residue only; refuse unconfirmed sessions or foreign changes. No automatic repair and no blanket flush. VM-first testing.

## 0.0.6.dev6-3 target results (2026-12-10)
- Numeric iproute2 compatibility corrected; normal connection/disconnection and root:root 0600 journal creation/removal reported successful.
- After SIGKILL, user observed the failed unit, orphaned rules/routes/interface and retained journal. Following recovery, preflight and known routing checks were clear, journal absent, backend inactive, HTTPS request returned 200 and reconnection worked. User-reported target evidence for this specific crash/recovery path.
- Real timeout recovery, unconfirmed-session crash cases, installed inactive-session authorization, independent packet/DNS leakage and broader security review remain alpha gates. No general kill-switch or leak-free claim.

## 0.0.7.dev0 (awaiting target validation)
- Passive session statistics: measured interval download/upload bit rates, received/sent byte deltas and observed duration; in-memory only. Discontinuities reset rather than create spikes.
- Monitor protocol v2 adds local service PID/interface index for counter continuity; no new root privileges or external requests.
- Requested location from a successful GUI connect, scoped to the observed local identity; actual exit location not independently verified. Existing externally initiated connection location is unknown.
- Simulation remains default; no changes to recovery/PolicyKit/live helper. Further connection management and the full redesign remain future work.

## 0.0.7.dev0 target results
- User reported all nine live checks passed: connection, requested location, duration, download and upload speeds, accumulating usage, reset on disconnect and reconnect, normal DNS/routing cleanup.

## 0.0.7.dev1 (part 1: descriptive stages; awaiting validation)
- Actual controller stages and rollback/cleanup progress in live GUI and CLI. No simulated percent or raw backend logs.
- Part 2 (pending): safe cancellation at bounded operation boundaries, with verified rollback.
- Part 3 (pending): explicit server switching after verified cleanup; assess direct-traffic gap before design.
- Scope deliberately excludes graphs, peak/average rates and last-session history. No changes to authorization, recovery algorithms or monitor protocol in part 1. Real timeout validation remains an alpha gate.

## 0.0.7.dev1 part 1 target results
- User reported seven of seven live checks passed, including both GUI and terminal stages, normal VPN/stats, cleanup and denied authorization.

## 0.0.7.dev1-2 (part 2: cooperative cancellation; awaiting validation)
- Cancel button during authorized connect stages. Fixed one-byte request through the existing helper stdin pipe. No new privileged action, signal or filesystem channel.
- Check at preflight and after bounded steps, perform existing failure rollback and require DNS fingerprint match before declaring cancelled cleanup. Late requests can lose the final-result race; display the actual result and offer normal Disconnect/recovery.
- Server switching remains pending. Cancellation during authorization uses the existing PolicyKit dialog; CLI cancellation not added.

## 0.0.7.dev1-2 target results
- User reported all ten cancellation checks passed, including GUI responsiveness, accepted cancellation, routing/DNS cleanup, journal removal, Internet restoration and reconnection.

## 0.0.7.dev1-3 (part 3: server switching; awaiting validation)
- One authorized switch operation under the existing lock. Require connected managed backend, confirmed journal/tag and pending DNS baseline; verify graceful old-session cleanup and DNS match before fresh connection. No automatic recovery deletion or retry.
- Explicit transition warning: not seamless or leak-free; direct Internet traffic may be possible while disconnected. Reuse stage messages and cooperative cancellation. Old connection remains if cancellation is accepted before teardown; after teardown cancellation leaves the user disconnected or recovery required.
- New requested location and observed statistics only after successful new connection. No additional monitoring features. GUI redesign next after validation; real timeout, packet leakage and broader security testing remain alpha gates.

## 0.0.7.dev1-3 target results
- User reported 10 of 12 switch checks passed, including successful single-authorization switching, location/statistics updates and cleanup. Authorization denial and switch cancellation raised concerns about temporary direct traffic; not counted as passed.
- During a subsequent denial diagnostic, the user supplied repeated one-second local monitor observations with uninterrupted routed state, unchanged PID/interface identity and increasing counters. This supports continuity of sampled routes, not absence of brief traffic leaks. GUI was clearing statistics and pausing monitoring before authorization.

## 0.0.7.dev1-4 (GUI authorization continuity; awaiting validation)
- Keep passive monitor and existing session display active during authorization and read-only stages. Lock operation controls independently. Pause only on stages that may mutate networking; explicit unchanged results preserve current observations, including any recovery warning, instead of reconstructing a connection from stale values.
- No root helper, networking, authorization policy, recovery or cancellation protocol changes. Fail-closed server switching remains a separate unresolved design/validation task. Do not treat this display fix as leak protection.

## 0.0.7.dev1-4 target results
- User confirmed session duration, rates and byte counters reset only on successful switching, not on authorization denial. Current session remains active during denied authorization. No packet-level conclusion from display validation.

## 0.0.7.dev1-5 (guarded switching candidate; VM-only, awaiting validation)
- Reviewed upstream v0.9.14 routed hold, direct throw-route exceptions, mark option and stale endpoint fallback. Retained hold alone does not satisfy a strict fail-closed requirement.
- Default switching disabled; explicit root-owned VM gate, exact marked transport checks and optional nftables/wireguard-tools prerequisites.
- Independent tagged dual-stack nftables output/postrouting guard installed and structurally verified before teardown; retained after success, cancellation, failure and until explicit verified disconnect. No rule flush; modified/foreign tables are not removed.
- Normal connections remain unchanged unless the operator explicitly configures the marked backend in a VM. Full packet-level validation, mark/bypass limitations, timeout, crash and cleanup tests remain outstanding. See guarded-switch-lab.md; no main-host activation or alpha protection claim.

## 0.0.7.dev1-5 target results
- User ran the full unit suite: 306 tests passed in 0.117 seconds, no errors or failures.
- VM/live packet validation deferred by the user. Default switching restriction remains in effect; no alpha protection claim.

## 0.0.8.dev1 (first visual redesign)
- User-selected dark mockup: community-client header, circular status mark, primary actions, speed cards, compact observed duration/usage, searchable flag rows, details drawer and WireGuard footer.
- Shared Qt presentation for default offline simulation and opt-in live UI. Real session values remain sourced from the existing passive monitor; no fake speeds in simulation. Requested location is not exit verification.
- Preserve existing root helper, PolicyKit, recovery journal, monitor protocol, cancellation and switch gate. No new privileged operations. Protection wording remains explicitly unverified.
- Initial fixed dark theme; adaptive system theme, further polish, tray and settings remain future work. Validate layout, keyboard navigation, filtering and state transitions on target.

## 0.0.8.dev1-2 (visual refinement)
- User supplied actual simulation screenshots in disconnected, pending and connected states; green and blue status indicators displayed correctly. Refine compact dimensions, row spacing and status/selection distinction; retain coloured flags while locked, add local shield/search icons and consolidate location metadata.
- No privileged changes; VM firewall validation remains deferred. New offscreen widget checks pending target execution.

## 0.0.8.dev2 (live presentation and target validation)
- User accepted the compact visual direction after simulation previews. Move live warning into a pinned footer; keep simulation explicit. Simplify main controls, retain full monitor details and explicit recovery access, and preserve uninterrupted healthy session display during read-only connected status confirmation.
- Continue using existing real passive counters, requested-location identity, authorization and cooperative cancellation. No new networking operations, firewall policy or privilege changes. VM guarded-switch tests remain deferred.
- Unit suite and installed live GUI regression checks pending target execution.

## 0.0.8.dev2 target results
- User reported 12/12 live GUI checks passed: compact layout without unnecessary scrolling, ordinary VPN connection, green indicator after routed observation, requested location highlighting, responsive download/upload rates, increasing duration and usage counters, preserved statistics during authorized status check and authorization denial, cleared stats on disconnect, fresh session on reconnect, and cooperative cancellation.
- These are user-reported target observations, not independent packet-level verification. Dev2 unit-test output has not been supplied; 336 expected tests are not recorded as passed. The VM-only switch guard remains unvalidated and disabled by default. Dev3 diagnostics and polish are next; system tray/settings and experimental alpha remain later milestones.

## 0.0.8.dev3 diagnostics
- Added an allowlisted Details preview and explicit local clipboard action in both modes. No privileged or networking changes.
- Focused development run (presentation, observation gate, session stats and dashboard) passed 53 tests with 13 Qt skips because PySide6 was unavailable. Seven new formatter tests passed. The new clipboard widget test awaits Qt execution.
- Expected full suite 344 (336 expected in dev2 plus eight). Full suite, package build, desktop clipboard and live target checks pending. Verify copy during idle, authorization and normal connection, preserved counters and recovery access, simulation labels and collapsed layout. VM/firewall testing remains deferred. No new protection guarantee.

## 0.0.8.dev3 target results
- User reported 10/10 checks passed on CachyOS. The collapsed dashboard stayed unchanged, Details toggled correctly, diagnostics fit without horizontal clipping and copied text matched the preview.
- Simulation explicitly stated there was no real VPN protection. Live diagnostics reflected disconnected and connected states, authorization and cancellation progress displayed correctly, authorized status checks preserved statistics and Disconnect/recovery remained accessible.
- The user found no credentials, IP addresses or raw logs in the copied samples. This covers the tested samples only. Full unit-suite output remains unconfirmed (344 expected). Independent leak and VM/firewall checks remain outstanding.

## 0.0.9.dev1 system tray
- Added state indicator, Show/Hide and normal guarded Quit for simulation and live dashboards. Included the unprivileged tray module in packaging and installation checks. No backend changes.
- Eight new tests (three state mappings and five Qt lifecycle checks), plus manifest coverage. Expected full suite 352 based on the prior 344 estimate.
- Focused run passed 67 with 18 Qt skips because PySide6 was unavailable. A separate offscreen PySide2 compatibility copy passed 85 with an adapter for the older signal blocker API. Full PySide6 suite, Arch build, desktop tray behaviour and live checks await CachyOS validation. VM/firewall validation remains deferred.

## 0.0.9.dev1-2 tray Quit follow-up
- User reported 10/12 dev1 checks passed. Tray Quit did nothing in both connected and disconnected live states. Native cause unconfirmed.
- Keep an explicit non-special Quit action, close the menu and defer the window close request. Retain busy and confirmation checks. Only after acceptance hide the icon and explicitly quit Qt.
- Three additional tests (355 expected overall). Focused run passed 67 with 21 Qt skips. Separate adapted PySide2 offscreen copy passed 88 and a real event loop exited after a rejected then accepted close with automatic last-window quit disabled. PySide6 desktop retest pending, including hidden and visible windows, declined confirmation and idle exit.

## 0.0.9.dev1-3 disconnect on tray Quit
- User reported all five dev1-2 Quit checks passed. The previous confirmation closed only the GUI, leaving the managed VPN connected.
- Tray Quit now offers authorized disconnect before exit for non-idle or recovery states. Only explicit successful disconnect results allow automatic exit. No backend changes. Title-bar close remains a separate GUI-only choice.
- Four additional offline controller tests cover success, busy protection, refusal, denial, retry and recovery. Focused run passed 67 with 25 Qt skips. Adapted PySide2 offscreen run passed 92 using simulated processes. Full suite (359 expected), PySide6 and real target disconnect validation pending.

## 0.0.9.dev1-3 target results
- User reported 7/7 tray Quit checks passed on CachyOS. Idle Quit exited normally. Connected Quit prompted for disconnect. Selecting No preserved the connection and denying authorization preserved both the session and GUI.
- After approval, the VPN disconnected before the application exited. Reopening showed Disconnected. This resolves the reported tray Quit issue.
- Full unit-suite output remains unconfirmed (359 expected). Independent leak and VM/firewall validation remain outstanding.

## 0.0.9.dev2 live tray actions and notifications
- Added live-only Connect and Disconnect through the existing controller, a separate requested location, busy locks and fixed-text desktop alerts. No privileged changes, tray switching or persistent settings.
- Added 12 tests covering event ordering, recovery, selection, control locks, simulation and notification delivery. Focused run passed 71 with 33 Qt skips. An adapted PySide2 offscreen copy passed all 104 with fake processes and mocked notification delivery.
- Full suite (371 expected based on the prior estimate), PySide6, Arch packaging, native desktop messages, hidden PolicyKit prompts and live Quit regression await target testing. VM/firewall checks remain deferred.

## 0.0.9.dev2 target results
- User reported 14/14 live CachyOS checks passed. The tray showed Connect and Disconnect, tracked the selected country and displayed the requested server correctly. Both actions worked with the dashboard hidden. Authorization appeared normally and conflicting actions were disabled during connection.
- The connected notification appeared once after routed observation. Disconnect produced a notification. Denying authorization produced a notification and preserved the connection. Clicking a notification restored the dashboard. Disconnect and Quit still worked.
- Full unit-suite output remains unconfirmed (371 expected). Failure and recovery notifications were not exercised in this checklist. Independent leak and VM/firewall validation remain outstanding.

## 0.0.9.dev3 live preferences
- Added the live settings cog, per-user window and notification preferences, opt-in login launch, server recall and optional healthy-session Quit confirmation. No auto-connect or privileged changes.
- Added 16 tests plus installation manifest assertions. Focused run passed 79 with 41 Qt skips. Adapted PySide2 offscreen run passed 120 using simulated processes, isolated settings directories and mock tray availability. Inspected offscreen header and settings layout.
- Full suite (387 expected from the prior estimate), Arch package, PySide6 desktop tray, login session and real authorization behaviour await target checks. Independent leak and VM/firewall testing remain deferred.

## 0.0.9.dev3-2 title-bar exit
- User reported 14/15 dev3 checks passed on CachyOS, including login launch. With Close to tray disabled, X closed the window but left the tray running.
- Accepted title-bar closes now schedule explicit tray shutdown after closeEvent. Busy and declined closes stay open. Tray Quit retains its authorized disconnect flow.
- Added three tests (390 expected overall). Two failed before the fix. Adapted PySide2 offscreen run passed 123 after the fix. A separate offscreen event loop with automatic last-window quit disabled exited with the tray hidden. Focused run passed 79 with 44 Qt skips. Native CachyOS retest pending.

## 0.0.9.dev3-2 target results
- User reported 5/5 focused retest checks passed on CachyOS. With Close to tray enabled, X hid the window. With it disabled and the VPN disconnected, X exited the application completely and removed the tray icon. Minimise to tray remained independent. Tray Quit still disconnected and exited correctly.
- The reported close-to-tray issue is resolved. Full unit-suite output remains unconfirmed (390 expected). Independent leak and VM/firewall checks remain outstanding.

## 0.0.10.dev1 recovery and observation consistency
- H-01: only successful explicit disconnect can release an existing recovery latch. A stopped status while routes are expected detects loss even before the next monitor poll.
- M-01: qualify routed observations with a switch marker, suppress ordinary success presentation and explain private recovery visibility in idle Details. No journal access from the GUI. Recovery flags are per process. Restart checks for private state still require explicit authorization.
- M-02: privileged preflight treats empty IPv4 or IPv6 policy-rule inventories as unknown, matching the passive monitor. Empty route lists remain distinct. No changes to network mutation, policy files, guard activation or authorization.
- Added 14 tests. Seven new regression cases failed against dev3-2 before correction. Focused run passed 181 with 48 Qt skips. Adapted PySide2 offscreen run passed all 229 focused checks. Full discovery ran 404 with 48 skips, two failures and 12 error records in the same socket and temporary-directory cases as the review environment. PySide6, Arch build and live validation pending. VM and packet testing remain deferred.

## 0.0.10.dev1 CachyOS results
- User reported 12/12 target checks passed, including the full unit suite, installation check, preflight and normal startup. The review environment discovered 404 tests. Target counts and skips were not supplied.
- Normal connection, green dashboard and tray indicators, statistics continuity through authorized status, session preservation on authorization denial, disconnect, fresh statistics on reconnect, Disconnect and Quit, and preferences across the upgrade all passed.
- Recovery failure scenarios remain covered by offline regression tests. Independent packet-level and VM/firewall validation remain outstanding.

## 0.0.10.dev2 installation and token coordination
- M-03: extended ownership, type and permission checks to all 60 expected package files including all 24 app and 10 private modules. Added a staged package comparison and regression tests. File contents remain outside the metadata check.
- M-04: token refresh shares the nonblocking controller lock through replacement. It also requires an inactive dedicated service, no pending recovery, DNS or guard records, and a clean protected development backend. No automatic token renewal, live network tests or service changes.
- Added 10 tests and made the unsafe-parent token fixture explicitly set its own permissions. The unprivileged package staging dry run matched all 60 files. Focused tests passed 139/139. The separate adapted PySide2 run passed 337/337. Full discovery ran 414 with 48 Qt skips, one failure and 12 error records from the environment's Unix socket restrictions. Native Arch build and CachyOS verification pending.

## 0.0.10.dev2 CachyOS results
- User reported 11/11 checks passed, including all 414 tests, package build, all 60 installed file checks, pacman verification, preflight, startup, preserved settings, normal connection, authorized status, tray controls and Disconnect and Quit.
- Contention and token replacement were tested offline. This checklist did not require live token renewal or independent leak testing.

## 0.0.10.dev3 crash metadata and authorization reporting
- L-01: one runtime version for diagnostics and crash reports, cross-checked against PKGBUILD and pyproject.toml. The crash frame allowlist covers all 24 packaged frontend modules. No raw exception messages or locals.
- L-02: distinguish pkexec dismissal from broader authorization or launch failure across the status, live, preflight and token clients. Client-only outcomes do not expand the privileged reply schema. Pre-start outcomes preserve observations. Contradictory exits after controller progress are treated as uncertain.
- Added 12 tests. Focused run passed 166. Separate adapted PySide2 offscreen run passed 356. Package staging matched 60 files and the version check rejected a stale runtime version. Full discovery ran 426 with 50 Qt skips, one failure and 12 error records in the same restricted Unix socket cases. Native CachyOS checks pending. VM and independent leak validation remain deferred.

## 0.0.10.dev3 CachyOS results
- User reported all 13 validation checks passed, including all 426 unit tests, package build, 60 installed file checks, pacman verification, startup and the 0.0.10.dev3 diagnostics version.
- Dismissing authorization displayed appropriate messages and preserved the VPN connection and session statistics. Tray notifications, normal connect and disconnect, Disconnect and Quit, and settings persistence also passed.
- Crash metadata and contradictory authorization outcomes were covered by offline tests. Independent leak and VM/firewall validation remain outstanding.

## 0.0.10.dev3 pre-alpha regression at `3349310`

The maintainer reported 426 native tests, 7 package checks, 37 GUI checks and 12 reinstallation checks passed on CachyOS. Removing the GUI package preserved the resolver checksum and observed routing rules. The only observed controller remnant was an empty root-only `operation.lock`. Reinstallation and subsequent live use succeeded. No independent external leak result is implied.

## 0.0.10.dev4 release preparation

Added GPL-3.0-only metadata and licence packaging, updated the manifest to 61 files and corrected the shared preflight success message.

### Dev4 CachyOS results

The maintainer restored tracked sources after an in-tree clean build removed them. With an external build directory, both direct and package runs passed 428 tests and the checkout remained clean. All ten upgrade and desktop checks passed, including 61 installation checks, zero altered files, corrected preflight wording in both interfaces, preferences, connection statistics and Disconnect and Quit.

The clean removal and reinstall evidence comes from Dev3. The public alpha still needs a versioned candidate and [final sign-off](validation.md).
