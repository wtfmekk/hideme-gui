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
