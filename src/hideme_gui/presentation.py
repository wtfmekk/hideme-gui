"""Pure visual state mapping; never infer packet protection from observations."""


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
        "idle": ("Disconnected", "idle"),
        "degraded": ("Connection uncertain", "warning"),
        "transition": ("Changing connection", "pending"),
        "recovery": ("Recovery required", "warning"),
    }.get(state, ("Status unknown", "warning"))
