"""Minimal local-only crash reports. No uploader, identifiers or raw exception text."""
import json
import os
from pathlib import Path
import sys
import tempfile
from datetime import datetime, timezone

from . import __version__ as APP_VERSION

# Explicit frontend filenames only. Never include arguments, paths or raw text.
_MODULES = frozenset({
    "__init__.py", "__main__.py", "backend.py", "crash.py", "dashboard.py",
    "diagnostics.py", "helper_client.py", "install_check.py", "leak_check.py",
    "live_check_ui.py", "live_client.py", "live_protocol.py", "live_ui.py",
    "mock.py", "monitor.py", "preflight_client.py", "presentation.py",
    "session_stats.py", "settings.py", "simulation.py", "simulation_log.py",
    "token_client.py", "tray.py", "workflow.py",
})
_KINDS = {RuntimeError, ValueError, TypeError, AttributeError, OSError,
          ImportError, KeyError, IndexError, AssertionError, MemoryError}


def make_report(exc_type, tb):
    frames = []
    package = Path(__file__).resolve().parent
    while tb is not None:
        path = Path(tb.tb_frame.f_code.co_filename)
        if path.name in _MODULES and path.resolve().parent == package:
            frames.append({"module": path.name, "line": tb.tb_lineno})
        tb = tb.tb_next
    return {
        "version": APP_VERSION,
        "time_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "exception": exc_type.__name__ if exc_type in _KINDS else "OtherError",
        "frames": frames[-20:],
    }


def report_directory():
    state_home = os.environ.get("XDG_STATE_HOME")
    base = Path(state_home) if state_home and Path(state_home).is_absolute() else Path.home() / ".local/state"
    return base / "hideme-gui"


def write_report(report, directory=None):
    """Keep only the latest report, atomically written with mode 0600."""
    directory = Path(directory) if directory is not None else report_directory()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".crash-", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
        os.replace(name, directory / "crash.json")
    finally:
        if os.path.exists(name):
            os.unlink(name)


def install_crash_hook():
    def hook(exc_type, exc, tb):
        if issubclass(exc_type, (KeyboardInterrupt, SystemExit)):
            return
        try:
            write_report(make_report(exc_type, tb))
            print("hide.me GUI: unexpected error; local crash report saved.", file=sys.stderr)
        except Exception:
            print("hide.me GUI: unexpected error; report unavailable.", file=sys.stderr)
    sys.excepthook = hook
