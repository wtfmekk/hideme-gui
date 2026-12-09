"""In-memory statistics for uninterrupted, locally observed routed intervals.

No active probes, persistent history, network identifiers in logs, or claims
of protection. Rates are averages between monotonic counter observations.
"""
from dataclasses import dataclass
import math

MAX_GAP = 8.0
EMPTY = "—"


@dataclass(frozen=True)
class Reading:
    seconds: int | None = None
    received: int | None = None
    sent: int | None = None
    down_bps: float | None = None
    up_bps: float | None = None


class SessionStats:
    def __init__(self):
        self.reset()

    def reset(self):
        self.identity = self.started = self.previous = self.baseline = None

    def observe(self, sample, now):
        identity = sample.get("identity")
        rx, tx = sample.get("rx"), sample.get("tx")
        if (sample.get("state") != "routes" or identity is None
                or rx is None or tx is None or not math.isfinite(now)):
            self.reset()
            return Reading()
        identity = tuple(identity)
        counters = (rx, tx)
        if self.previous is not None:
            old_time, old_rx, old_tx = self.previous
            elapsed = now - old_time
            if (identity != self.identity or not 0 < elapsed <= MAX_GAP
                    or rx < old_rx or tx < old_tx):
                self.reset()
        if self.previous is None:
            self.identity = identity
            self.started = now
            self.baseline = counters
            self.previous = (now, rx, tx)
            return Reading(0, 0, 0)
        old_time, old_rx, old_tx = self.previous
        elapsed = now - old_time
        self.previous = (now, rx, tx)
        return Reading(int(now - self.started), rx - self.baseline[0],
                       tx - self.baseline[1], (rx - old_rx) * 8 / elapsed,
                       (tx - old_tx) * 8 / elapsed)


class RequestedServer:
    """Remember only a successful connect request from this GUI instance.

    Bind it to the first identifiable routed sample. Never infer location
    from counters or from a successful status query.
    """
    def __init__(self):
        self.clear()

    def clear(self):
        self.name = self.identity = None

    def connected(self, name):
        self.clear()
        self.name = name

    def observe(self, sample):
        identity = sample.get("identity")
        if sample.get("state") != "routes" or identity is None:
            self.clear()
        elif self.name is not None:
            identity = tuple(identity)
            if self.identity is None:
                self.identity = identity
            elif identity != self.identity:
                self.clear()
        return self.name


def format_rate(value):
    if value is None:
        return EMPTY
    if value >= 1_000_000_000:
        return f"{value / 1_000_000_000:.2f} Gbit/s"
    if value >= 1_000_000:
        return f"{value / 1_000_000:.2f} Mbit/s"
    if value >= 1_000:
        return f"{value / 1_000:.2f} kbit/s"
    return f"{value:.0f} bit/s"


def format_bytes(value):
    if value is None:
        return EMPTY
    for exponent, unit in ((4, "TiB"), (3, "GiB"), (2, "MiB"), (1, "KiB")):
        if value >= 1024**exponent:
            return f"{value / 1024**exponent:.2f} {unit}"
    return f"{value} B"


def format_duration(seconds):
    if seconds is None:
        return EMPTY
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def format_reading(reading):
    return (f"Observed session: {format_duration(reading.seconds)}\n"
            f"Download: {format_rate(reading.down_bps)} | Upload: {format_rate(reading.up_bps)}\n"
            f"Received: {format_bytes(reading.received)} | Sent: {format_bytes(reading.sent)}")
