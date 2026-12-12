# Interface — 0.0.8.dev1

The default launch is an offline simulation. Use `PYTHONPATH=src python -m hideme_gui` from the checkout to preview the interface without installing privileged code or connecting to a VPN. The installed `hideme-gui` command has the same default.

The first visual pass uses a fixed dark theme, a power indicator, two speed cards, duration and usage, searchable country rows, a Details drawer and protocol footer. The country flag icons and power mark are painted locally. No images, telemetry or fonts are downloaded. Simulation scenarios are in Details; statistics remain unavailable because no real packets are sent.

The opt-in installed `hideme-gui --live` uses the existing controller and passive monitor. Only known routed observations with no recovery latch display VPN connected. Neither a green icon nor the footer establishes actual protection. Requested server and selected server are distinct; the requested name is cleared when identity or route continuity is lost. Search only filters the fixed allowlist. A hidden selection cannot start a connection. Recovery and authorized status remain accessible. Default guarded switching still refuses at the privileged helper; no unsafe fallback. The visible experimental switch action uses the existing warning and authorization. Pending authorization preserves existing observations, while mutating stages pause/reset them as before.

## Target validation

- Run all unit tests, including the offscreen Qt presentation checks if PySide6 is installed.
- Preview simulation: inspect spacing, scaling, keyboard focus, every location, search including no matches, Details, success, timeout/cancellation and recovery scenarios.
- After reviewing the source, build the package while disconnected. Normal live connect/disconnect, authorization denial, stats, requested server, cancellation and recovery must remain unchanged. Do not activate the lab firewall on the main host.
- The fixed dark palette is intentional for the initial design; KDE theme integration and visual refinement remain follow-up work. Full packet-level security validation and VM setup are deferred, not waived.

## Dev1-2 visual refinement
Compact 520 × 780 default window with width capped at 580 logical pixels. Custom location delegate keeps flags in colour even when controls are disabled; disabled controls remain locked. Blue-grey selection is distinct from green requested/connected location, with a right-hand check indicator. Search/shield icons are locally painted; selection and requested location share one line. Screenshot-driven refinement only; no changes to controller, authorization or recovery behavior. Qt rendering and regression tests remain target checks.

## Dev2 live presentation
The live mode banner above the power icon is removed; the experimental/unverified protection warning now stays in a fixed footer outside the scrolling content. Simulation retains its explicit banner. The main screen shows concise local observation text; Details retains the full monitor description and authorized status/cleanup controls. Normal idle and connected states show a single main Connect or Disconnect action respectively (the existing experimental switch action may also appear for a different selected server). During a connect/switch operation only the cooperative Cancel action is shown, disabled until a safe controller stage allows it. Recovery remains available from Details even when the monitor is idle, and is the main action when state is uncertain. A successful read-only connected status query preserves current healthy routed observations and counters; it never clears recovery or resurrects missing observations. No changes to monitor protocol, root helper, service, firewall, or cancellation bytes. Verify on the target before further development.

## Dev3 diagnostics
Expand Details to review the plain-text summary. Copy diagnostics writes that preview to the desktop clipboard only on click. Clipboard managers may retain it. Review the requested country before sharing. The app stores no diagnostic history and sends nothing. Copying requires no authorization or new observation. Authorized status and recovery controls remain separate.

The live preview shows a local observation, recovery flag, requested country only for healthy routed observations with an established request, active operation and advisory progress, cancellation pending or uncertain, and the previous controller result. A previous result may be stale. Neither route samples nor a requested country verify protection or exit location. Simulation reports only the app version, offline mode, simulated stage and warning.

## 0.0.9.dev1 system tray
Live and simulation dashboards register a power icon if Qt detects a tray at startup. The separate live-check window is unchanged. Live colours follow the dashboard (grey idle, blue pending, green routed, amber warning). A read-only authorization prompt can retain the observed colour. Green does not verify traffic protection. Simulation always uses purple and labels its simulated stage in the menu and tooltip.

Use Show window or Hide window from the tray menu. Primary click toggles visibility on desktops that forward it. Hiding keeps the session and monitoring running. If Qt reports tray loss while hidden, the window returns on the next two-second check. Without a detected tray, use normal window controls. Restart the GUI if the tray only becomes available later.

Tray Quit brings the window forward. Simulation and idle live sessions without a recovery flag close directly. Otherwise live mode asks whether to disconnect and quit, defaulting to No. Yes requests the existing authorized Disconnect / recovery action. The app waits for a stopped or stopped_dns_verified result from that request. Both indicate backend shutdown and known route cleanup. Only the latter confirms a DNS baseline match. Authorization denial, failed cleanup and uncertain results keep the GUI open. Busy operations block closing.

The title-bar X still allows closing the GUI without disconnecting after confirmation. Hide window leaves the session running. No separate tray Connect button, notifications or stored preferences yet.

## 0.0.9.dev2 tray controls and notifications
In live mode select a location in the dashboard, then use Connect to that country from the tray, even with the window hidden. Filtering out the selection disables Connect. The requested country appears separately after a healthy routed observation with a known request. It does not verify the exit location. Selecting another country while connected never enables switching from the tray. Disconnect is available for healthy routed sessions and keeps the app running. Use the dashboard for cancellation or recovery. Busy operations lock both actions and Quit. Existing administrator authorization still applies.

Live desktop notifications use fixed text without server names, addresses, counters or raw errors. Desktop notification history or lock screens may show VPN activity. A successful connection request needs a fresh routed observation before a connected alert. Ordinary confirmed disconnect, failure, denial and entry into recovery can also notify. Repeated observations, routine status success, clean cancellation, startup connections, successful Quit and simulation are silent. Delivery and click-to-restore depend on desktop support. The dashboard remains available if notifications are suppressed.

## 0.0.9.dev3 live settings
Open the cog next to Details. Save applies changes and Cancel discards edits. The default simulation and live-check windows do not manage live preferences.

- Minimise to tray and Close to tray default on. With a working tray, X hides the live dashboard and leaves the connection running. Use tray Quit to disconnect and exit. With Close to tray off or no tray, X uses the previous GUI-only close warning. A busy operation still blocks closing.
- Start minimised in the tray and Launch on login default off. Start minimised applies on next live launch. If no tray is detected the window opens visibly. Launch on login explicitly creates a per-user XDG entry for the installed /usr/bin/hideme-gui --live. It never requests a VPN connection.
- Desktop notifications default on. Disabling them suppresses all live alerts including recovery. The dashboard and tray still show warnings.
- Remember selected server defaults on. Only the last valid selection is retained. Disabling and saving clears it. A filtered-out selection cannot become a new target.
- Confirm disconnect on Quit defaults on. Turning it off skips the question only for healthy routed connections. Authorization, successful cleanup and recovery safeguards still apply.

Settings use $XDG_CONFIG_HOME/hideme-gui/settings.json (normally ~/.config/hideme-gui/settings.json). The separate autostart/hideme-gui-live.desktop entry determines login state. Modified or unrelated entries at this path are left alone. Disable Launch on login before uninstalling to remove the entry. No passwords, tokens, session history or diagnostic reports are stored in preferences.

### 0.0.9.dev3-2 title-bar exit
With Close to tray off, an accepted X close explicitly removes the tray icon and exits the GUI. If connected, accepting the GUI-only warning leaves the VPN running. Declining keeps the window and tray open. Use tray Quit to disconnect before exit. Minimise to tray is independent.

## 0.0.10.dev1 recovery and observations
After recovery is flagged, a read-only status check cannot clear it. If a previously expected session stops unexpectedly, even a stopped status before the next monitor poll raises recovery. Use Disconnect / recovery. Only a successful explicit disconnect result can release an existing warning. A stopped result alone does not verify DNS restoration. Healthy connected status checks still preserve statistics.

The passive monitor cannot inspect private DNS or recovery records. After restarting, Disconnected describes local observations only. Details explains this limitation. Use the authorized status check for additional evidence. The helper still checks for pending cleanup before connecting.

An active session with sampled VPN routes and a retained experimental marker displays Guard unverified. The marker alone proves neither success nor failure. No green indicator, ordinary connection alert, counters or requested-country claim is shown. An authorized status result is a point-in-time check. The passive display stays qualified while the marker remains. A marker without expected routes on an active session raises recovery. No guard activation or additional automatic authorization is introduced.

## 0.0.10.dev3 authorization outcomes
The GUI, tray, copied diagnostics and command-line clients distinguish a dismissed administrator prompt (pkexec exit 126) from a broader authorization or helper launch failure (127). The latter includes policy refusal, authentication failure and other errors. The client cannot infer which occurred. See the [pkexec return values](https://polkit.pages.freedesktop.org/polkit/pkexec.1.html).

Before any controller progress, both outcomes preserve current passive observations and any existing recovery warning. Neither confirms a connection or a disconnect. If either code follows a controller stage, the live client treats the result as uncertain and requires recovery. Missing or invalid helper responses remain separate. No raw authorization output appears in notifications or diagnostics.
