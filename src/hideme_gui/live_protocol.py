"""Shared allowlist and coarse reply schema; no privileged operations."""
import json

SERVERS = (
    ("Finland", "free-fi"), ("France", "free-fr"), ("Germany", "free-de"),
    ("Netherlands", "free-nl"), ("Switzerland", "free-ch"),
    ("United Kingdom", "free-uk"), ("United States", "free-us"),
)
HOSTS = frozenset(host for _, host in SERVERS)
MESSAGES = {
    "hold_routed": "Lab hold: backend reports routed, not connected. Internet may be blocked. Run disconnect after testing.",
    "hold_blocked": "Lab hold requires a connected dedicated backend with a pending DNS baseline.",
    "connected": "Backend reports connected. Traffic and leak protection not verified.",
    "stopped": "Managed backend stopped; known hide.me routing checks clear. DNS not verified.",
    "stopped_dns_verified": "Managed backend stopped; known routes clear and resolver file contents restored.",
    "failed_dns_verified": "Connection failed; known routes clear and resolver file contents restored.",
    "dns_recovery": "DNS baseline unresolved or unavailable. Run Disconnect/recovery; inspect DNS before reconnecting.",
    "blocked": "Preflight blocked. Check token, competing VPN processes and routing.",
    "failed_clean": "Connection failed; backend stopped and known routing checks clear.",
    "recovery": "State or cleanup uncertain. Use Disconnect/recovery, then hideme-gui-preflight and hideme-gui-leak-check.",
    "busy": "Another live operation is in progress. Check status after it finishes.",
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
            len(args) == 2 and args[0] == "connect" and args[1] in HOSTS)


def parse_reply(raw):
    if len(raw) > 1024:
        raise ValueError
    obj = json.loads(raw)
    if (not isinstance(obj, dict) or set(obj) != {"version", "result"}
            or type(obj["version"]) is not int or obj["version"] != 1
            or not isinstance(obj["result"], str) or obj["result"] not in MESSAGES):
        raise ValueError
    return obj["result"]
