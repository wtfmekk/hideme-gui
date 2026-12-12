"""Unprivileged, read-only inspection of installed security-critical files."""
import os
import stat
from pathlib import Path

FILES = {
    "/usr/lib/hideme-gui/app/hideme_gui/dashboard.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/tray.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/settings.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/presentation.py": 0o644,
    "/usr/lib/hideme-gui/private/hideme_gui/switch_guard.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/session_stats.py": 0o644,
    "/usr/lib/hideme-gui/private/hideme_gui/recovery.py": 0o644,
    "/usr/bin/hideme-gui-leak-check": 0o755,
    "/usr/lib/hideme-gui/app/hideme_gui/leak_check.py": 0o644,
    "/usr/lib/hideme-gui/private/hideme_gui/dns_guard.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/monitor.py": 0o644,
    "/usr/bin/hideme-gui-monitor": 0o755,
    "/usr/lib/hideme-gui/live-helper": 0o755,
    "/usr/share/polkit-1/actions/org.hideme_gui.live.policy": 0o644,
    "/usr/lib/systemd/system/hideme-gui-live.service": 0o644,
    "/usr/lib/hideme-gui/private/hideme_gui/live_ops.py": 0o644,
    "/usr/lib/hideme-gui/private/hideme_gui/live_protocol.py": 0o644,
    "/usr/bin/hideme-gui-live": 0o755,
    "/usr/lib/hideme-gui/preflight-helper": 0o755,
    "/usr/share/polkit-1/actions/org.hideme_gui.preflight.policy": 0o644,
    "/usr/lib/hideme-gui/private/hideme_gui/preflight.py": 0o644,
    "/usr/bin/hideme-gui-preflight": 0o755,
    "/usr/lib/hideme-gui/token-helper": 0o755,
    "/usr/share/polkit-1/actions/org.hideme_gui.token.policy": 0o644,
    "/usr/lib/hideme-gui/private/hideme_gui/token_ops.py": 0o644,
    "/usr/bin/hideme-gui-token": 0o755,
    "/usr/lib/hideme-gui/status-helper": 0o755,
    "/usr/share/polkit-1/actions/org.hideme_gui.status.policy": 0o644,
    "/usr/lib/hideme-gui/private/hideme_gui/__init__.py": 0o644,
    "/usr/lib/hideme-gui/private/hideme_gui/backend.py": 0o644,
    "/usr/lib/hideme-gui/private/hideme_gui/privileged.py": 0o644,
    "/usr/bin/hideme-gui": 0o755,
    "/usr/bin/hideme-gui-status": 0o755,
    "/usr/bin/hideme-gui-check": 0o755,
}


def check_file(path, mode, owner=0):
    """Return a fixed result; do not follow symlinks or access file contents."""
    path = Path(path)
    try:
        for parent in path.parents:
            info = parent.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != owner or info.st_mode & 0o022:
                return "unsafe directory"
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode):
            return "not a regular file"
        if info.st_uid != owner or stat.S_IMODE(info.st_mode) != mode:
            return "incorrect ownership or mode"
    except OSError:
        return "missing or inaccessible"
    return "OK"


def main():
    if os.geteuid() == 0:
        print("Run as a normal user.")
        return 2
    results = [(path, check_file(path, mode)) for path, mode in FILES.items()]
    for path, result in results:
        print(f"{result}: {path}")
    print("Ownership/mode checks only; not an audit of file contents or PolicyKit behavior.")
    return 0 if all(result == "OK" for _, result in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
