"""Shared allowlist and coarse reply schema; no privileged operations."""
import json

SERVERS = (
    ("Finland", "free-fi"), ("France", "free-fr"), ("Germany", "free-de"),
    ("Netherlands", "free-nl"), ("Switzerland", "free-ch"),
    ("United Kingdom", "free-uk"), ("United States", "free-us"),
)
HOSTS = frozenset(host for _, host in SERVERS)
# Reserved for the explicitly enabled VM-only switch transport.
SWITCH_MARK = 0x484d4755
SWITCH_MARKER = "/run/hideme-gui-switch-guard"
MESSAGES = {
    "hold_routed": "Lab hold: backend reports routed, not connected. Internet may be blocked. Run disconnect after testing.",
    "hold_blocked": "Lab hold requires a connected dedicated backend with a pending DNS baseline.",
    "connected": "Backend reports connected. Traffic and leak protection not verified.",
    "switch_lab_required": "Server switching disabled until the experimental egress guard is enabled and validated in a disposable VM.",
    "switch_guard_unavailable": "Guard prerequisites not met. Previous connection was not disconnected.",
    "switch_guard_recovery": "Switch guard or cleanup uncertain. Do not assume protection. Use Disconnect / recovery; do not flush firewall rules.",
    "switch_cancelled_held": "Switch cancelled; experimental egress guard retained. Use Disconnect / recovery to restore ordinary networking.",
    "switch_failed_held": "New connection failed; experimental egress guard retained. Use Disconnect / recovery to restore ordinary networking.",
    "switch_cancelled_unchanged": "Server switch cancelled before disconnecting; previous backend still reports connected.",
    "switch_cancelled_disconnected": "Server switch cancelled after disconnecting; known routes clear and resolver file contents restored.",
    "switch_token_missing": "Server switch blocked: token unavailable. Previous backend was not disconnected.",
    "switch_new_blocked": "Previous server disconnected; new connection blocked by preflight. Check recovery before reconnecting.",
    "cancelled_before_start": "Connection cancelled before network changes; known routing checks clear.",
    "cancelled_dns_verified": "Connection cancelled; known routes clear and resolver file contents restored.",
    "stopped": "Managed backend stopped; known hide.me routing checks clear. DNS not verified.",
    "stopped_dns_verified": "Managed backend stopped; known routes clear and resolver file contents restored.",
    "failed_dns_verified": "Connection failed; known routes clear and resolver file contents restored.",
    "dns_recovery": "DNS baseline unresolved or unavailable. Run Disconnect/recovery; inspect DNS before reconnecting.",
    "blocked": "Preflight blocked. Check token, competing VPN processes and routing.",
    "failed_clean": "Connection failed; backend stopped and known routing checks clear.",
    "recovery": "State or cleanup uncertain. Use Disconnect/recovery, then hideme-gui-preflight and hideme-gui-leak-check.",
    "busy": "Another live operation or token refresh is in progress. Check status after it finishes.",
    "denied": "Administrator authorization denied.",
    "unavailable": "Live controller unavailable or reply invalid. State unknown.",
}


FAILURE_STAGES = {
    "start": "backend start",
    "initial_state": "initial backend state",
    "configure": "server configuration",
    "connect": "backend connection",
    "connected_state": "backend connected-state verification",
    "journal": "recovery journal",
    "service": "managed process identity",
    "interface": "WireGuard interface identity",
    "inventory": "routing inventory validation",
    "resolver": "resolver identity/baseline",
    "tag": "interface tagging",
}
CLEAN_STAGE_RESULTS = frozenset("failed_at_" + stage for stage in FAILURE_STAGES)
for stage, description in FAILURE_STAGES.items():
    MESSAGES["failed_at_" + stage] = (
        "Connection failed at " + description +
        "; known routes clear and resolver file contents restored.")


def valid_args(args):
    return (args in (["status"], ["disconnect"], ["test-hold"]) or
            len(args) == 2 and args[0] in ("connect", "switch") and args[1] in HOSTS)


def parse_reply(raw):
    if len(raw) > 1024:
        raise ValueError
    obj = json.loads(raw)
    if (not isinstance(obj, dict) or set(obj) != {"version", "result"}
            or type(obj["version"]) is not int or obj["version"] != 1
            or not isinstance(obj["result"], str) or obj["result"] not in MESSAGES):
        raise ValueError
    return obj["result"]


# Progress is advisory only. Fixed ASCII frames travel over stderr; the
# single final JSON result on stdout remains the authority for state changes.
PROGRESS_MESSAGES = {
    "switch_check": "Checking current managed connection before switching…",
    "switch_guard": "Installing or verifying experimental dual-stack egress guard…",
    "switch_shutdown": "Disconnecting current server with experimental guard retained…",
    "switch_gap": "Previous server disconnected; guard retained while preparing new connection…",
    "switch_guard_retained": "New backend reports connected; experimental guard retained…",
    "switch_guard_release": "Explicit disconnect: verifying and releasing owned switch guard…",
    "preflight": "Checking network configuration and token readiness…",
    "prepare": "Preparing recovery journal and DNS baseline…",
    "start": "Starting VPN backend…",
    "initial_state": "Checking initial backend state…",
    "configure": "Configuring selected server…",
    "connect": "Establishing VPN connection…",
    "connected_state": "Checking backend connection state…",
    "journal": "Verifying recovery inventory and resolver identity…",
    "rollback": "Connection failed; rolling back…",
    "cancel_cleanup": "Cancellation accepted; stopping backend and cleaning up…",
    "shutdown": "Stopping managed VPN backend…",
    "verify_routes": "Checking routing cleanup…",
    "recover": "Attempting targeted recovery of recorded resources…",
    "verify_dns": "Checking DNS restoration…",
    "status": "Checking managed backend status…",
    "hold": "Checking and applying controlled lab hold…",
}
PROGRESS_PREFIX = b"HIDEME_GUI_STAGE "
MAX_PROGRESS_LINE = 128
MAX_PROGRESS_EVENTS = 24


def progress_frame(stage):
    if stage not in PROGRESS_MESSAGES:
        raise ValueError
    return PROGRESS_PREFIX + stage.encode("ascii") + b"\n"


class ProgressReader:
    """Bounded, incremental parser for a mixed diagnostic stderr stream.

    Drop unknown, oversized, and unterminated lines. Never render raw
    stderr, and never interpret a progress frame as a final result.
    """
    def __init__(self):
        self.partial = b""
        self.discard = False
        self.count = 0

    def feed(self, chunk):
        events = []
        parts = chunk.split(b"\n")
        for index, part in enumerate(parts):
            complete = index < len(parts) - 1
            if not self.discard:
                if len(self.partial) + len(part) > MAX_PROGRESS_LINE:
                    self.partial = b""
                    self.discard = True
                else:
                    self.partial += part
            if not complete:
                continue
            if not self.discard and self.count < MAX_PROGRESS_EVENTS:
                if self.partial.startswith(PROGRESS_PREFIX):
                    stage = self.partial[len(PROGRESS_PREFIX):].decode("ascii", errors="replace")
                    if stage in PROGRESS_MESSAGES:
                        events.append(stage)
                        self.count += 1
            self.partial = b""
            self.discard = False
        return events


# A single byte on the existing authorized connect helper's stdin pipe.
# No path, PID, signal, credential or extra privileged operation is accepted.
CANCEL_BYTE = b"C"
CANCEL_RESULTS = frozenset(("cancelled_before_start", "cancelled_dns_verified", "switch_cancelled_disconnected"))
SWITCH_UNCHANGED_RESULTS = frozenset(("switch_cancelled_unchanged", "switch_token_missing", "switch_lab_required", "switch_guard_unavailable", "denied"))
SWITCH_WARNING = ("Experimental VM-only guarded switching can interrupt all Internet and LAN IP traffic. "
                  "The guard remains until explicit Disconnect / recovery; packet protection is not validated. "
                  "Switching is disabled unless the lab prerequisites are met. "
                  "Continue switching?")
CANCELLABLE_STAGES = frozenset(("switch_check", "switch_guard", "switch_shutdown", "switch_gap",
                                "preflight", "prepare", "start", "initial_state",
                                "configure", "connect", "connected_state", "journal"))


class CancelControl:
    """GUI-only lifecycle; a request never means cleanup has completed."""
    def __init__(self):
        self.reset()

    def reset(self):
        self.eligible = False
        self.requested = False
        self.delivery_uncertain = False

    def observe(self, stage):
        self.eligible = stage in CANCELLABLE_STAGES

    @property
    def available(self):
        return self.eligible and not self.requested

    def request(self):
        if not self.available:
            return False
        self.requested = True
        return True


def connection_action(state, busy, recovery, current, selected):
    """Only a healthy observed state permits a new connect or switch."""
    if busy or recovery or selected not in HOSTS:
        return None
    if state == "idle":
        return "connect"
    if state == "routes" and current != selected:
        return "switch"
    return None
