"""Pure visual state mapping; never infer packet protection from observations."""
from dataclasses import dataclass

from . import __version__
from .helper_client import AUTH_MESSAGES


def live_hero(state, recovery, paused, operation):
    if recovery:
        return "Recovery required", "warning"
    if paused:
        return {
            "connect": ("Connecting", "pending"),
            "switch": ("Switching server", "pending"),
            "disconnect": ("Disconnecting", "pending"),
        }.get(operation, ("Checking connection", "pending"))
    return {
        "routes": ("VPN connected", "connected"),
        "guarded": ("Guard unverified", "warning"),
        "idle": ("Disconnected", "idle"),
        "degraded": ("Connection uncertain", "warning"),
        "transition": ("Changing connection", "pending"),
        "recovery": ("Recovery required", "warning"),
    }.get(state, ("Status unknown", "warning"))


def live_subtitle(state, recovery, paused, operation):
    if recovery:
        return "Use Disconnect / recovery before reconnecting."
    if paused:
        return "Local observations paused; protection unverified."
    return {
        "routes": "IPv4 and IPv6 route samples use VPN.",
        "guarded": "Routes observed. Check guard status in Details.",
        "idle": "Known VPN routes absent.",
        "degraded": "Expected tunnel routes missing or unverified.",
        "transition": "Backend changing state; protection unverified.",
        "recovery": "Routing residue or backend failure detected.",
    }.get(state, "Waiting for verified local observations.")


@dataclass(frozen=True)
class LiveControls:
    connect_visible: bool
    disconnect_visible: bool
    cancel_visible: bool
    connect_text: str
    disconnect_text: str
    cancel_text: str
    connect_enabled: bool
    disconnect_enabled: bool
    cancel_enabled: bool
    servers_enabled: bool
    details_enabled: bool
    disconnect_primary: bool


def live_controls(state, recovery, busy, paused, operation, kind,
                  cancel_available, cancel_requested):
    """Only presentation; kind is the existing controller's allowed action."""
    routed = state == "routes" and not recovery and not paused
    idle = state == "idle" and not recovery and not paused
    connecting = busy and operation in ("connect", "switch")
    # The main action is Cancel during connect/switch, even when waiting for
    # authorization. Its enabled state still follows the cooperative gate.
    show_connect = not connecting and (idle or (routed and kind == "switch"))
    show_disconnect = not connecting and not idle
    if busy and operation == "disconnect":
        show_connect, show_disconnect = False, True
    cancel_text = ("Cancellation requested…" if cancel_requested else
                   "Cancel switch" if operation == "switch" else "Cancel connection")
    return LiveControls(
        show_connect, show_disconnect, connecting,
        "Switch (experimental)" if routed else "Connect",
        "Disconnect" if routed else "Disconnect / recovery",
        cancel_text,
        show_connect and not busy and kind is not None,
        show_disconnect and not busy,
        connecting and cancel_available,
        not busy and not recovery and state in ("idle", "routes"),
        not busy,
        routed or not idle,
    )


def diagnostics(*, live, state=None, operation=None, stage=None, result=None,
                recovery=False, paused=False, requested=None, cancelling=False,
                uncertain=False):
    """Build the entire clipboard preview from fixed vocabulary only."""
    header = "hideme-gui " + __version__
    if not live:
        from .workflow import Stage
        simulated = state.value if isinstance(state, Stage) else "Unknown"
        return (header + " · Offline simulation\nSimulated state: " + simulated
                + "\nNo real VPN protection.")

    from .live_client import MESSAGES
    from .live_protocol import PROGRESS_MESSAGES, SERVERS
    from .monitor import MESSAGES as observations
    recovery = recovery or state == "recovery"
    server = "Unknown"
    if state == "routes" and not recovery and not paused:
        server = next((name for name, _ in SERVERS if name == requested), server)
    activity = {None: "None", "connect": "Connect", "disconnect": "Disconnect",
                "status": "Status check", "switch": "Experimental switch"}
    lines = [
        header + " · Experimental live",
        "Observation: " + ("Paused" if paused else observations.get(state, observations["unknown"])),
        "Recovery required: " + ("Yes" if recovery else "Not flagged"),
        "Requested server: " + server + " (exit unverified)",
        "Operation: " + activity.get(operation, "Unknown"),
    ]
    if operation is not None:
        lines.append("Progress: " + ("Awaiting authorization or first stage" if stage is None
                                     else PROGRESS_MESSAGES.get(stage, "Unknown")))
        if cancelling:
            lines.append("Cancellation: delivery uncertain" if uncertain else
                         "Cancellation requested, awaiting result")
    lines.append("Last result: " + ("None" if result is None else MESSAGES.get(result, "Unknown")))
    lines.append("Traffic and leak protection unverified.")
    return "\n".join(lines)


def tray_status(live, title, tone):
    """Mirror the dashboard observation, keeping offline results distinct."""
    if not live:
        return "Simulation · " + title + " · No VPN protection", "simulation"
    if tone not in ("connected", "pending", "idle", "warning"):
        title, tone = "Status unknown", "warning"
    return "Experimental live · " + title + " · Protection unverified", tone


class LiveNotices:
    """One-shot events, independent of Qt, poll frequency and raw helper data."""
    def __init__(self):
        self.await_routes = False
        self.recovery_reported = False

    def observe(self, state, recovery):
        if state == "guarded":
            self.await_routes = False
        if recovery:
            self.await_routes = False
            if not self.recovery_reported:
                self.recovery_reported = True
                return "recovery"
        else:
            self.recovery_reported = False
            if self.await_routes and state == "routes":
                self.await_routes = False
                return "connected"
        return None

    def result(self, operation, code, recovery):
        from .live_protocol import CANCEL_RESULTS
        if operation in ("connect", "disconnect", "switch"):
            self.await_routes = False
        if recovery:
            return self.observe(None, True)
        self.recovery_reported = False
        if code == "connected":
            if operation in ("connect", "switch"):
                self.await_routes = True
            return None
        if code in ("stopped", "stopped_dns_verified"):
            return "disconnected" if operation == "disconnect" else None
        if code in AUTH_MESSAGES or code == "denied":
            return code
        if code in CANCEL_RESULTS or code == "switch_cancelled_unchanged":
            return None
        return "failed"
