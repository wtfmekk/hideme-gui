"""Unprivileged, read-only inspection of installed security-critical files."""
import os
import stat
from pathlib import Path

FILES = {
    "/usr/share/licenses/hideme-gui-dev/LICENSE": 0o644,
    "/usr/bin/hideme-gui": 0o755,
    "/usr/bin/hideme-gui-check": 0o755,
    "/usr/bin/hideme-gui-leak-check": 0o755,
    "/usr/bin/hideme-gui-live": 0o755,
    "/usr/bin/hideme-gui-monitor": 0o755,
    "/usr/bin/hideme-gui-preflight": 0o755,
    "/usr/bin/hideme-gui-status": 0o755,
    "/usr/bin/hideme-gui-token": 0o755,
    "/usr/lib/hideme-gui/app/hideme_gui/__init__.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/__main__.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/backend.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/crash.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/dashboard.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/diagnostics.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/helper_client.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/install_check.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/leak_check.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/live_check_ui.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/live_client.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/live_protocol.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/live_ui.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/mock.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/monitor.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/preflight_client.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/presentation.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/session_stats.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/settings.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/simulation.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/simulation_log.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/token_client.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/tray.py": 0o644,
    "/usr/lib/hideme-gui/app/hideme_gui/workflow.py": 0o644,
    "/usr/lib/hideme-gui/live-helper": 0o755,
    "/usr/lib/hideme-gui/preflight-helper": 0o755,
    "/usr/lib/hideme-gui/private/hideme_gui/__init__.py": 0o644,
    "/usr/lib/hideme-gui/private/hideme_gui/backend.py": 0o644,
    "/usr/lib/hideme-gui/private/hideme_gui/dns_guard.py": 0o644,
    "/usr/lib/hideme-gui/private/hideme_gui/live_ops.py": 0o644,
    "/usr/lib/hideme-gui/private/hideme_gui/live_protocol.py": 0o644,
    "/usr/lib/hideme-gui/private/hideme_gui/preflight.py": 0o644,
    "/usr/lib/hideme-gui/private/hideme_gui/privileged.py": 0o644,
    "/usr/lib/hideme-gui/private/hideme_gui/recovery.py": 0o644,
    "/usr/lib/hideme-gui/private/hideme_gui/switch_guard.py": 0o644,
    "/usr/lib/hideme-gui/private/hideme_gui/token_ops.py": 0o644,
    "/usr/lib/hideme-gui/status-helper": 0o755,
    "/usr/lib/hideme-gui/token-helper": 0o755,
    "/usr/lib/systemd/system/hideme-gui-live.service": 0o644,
    "/usr/share/applications/hideme-gui.desktop": 0o644,
    "/usr/share/doc/hideme-gui/connections.md": 0o644,
    "/usr/share/doc/hideme-gui/guarded-switch-lab.md": 0o644,
    "/usr/share/doc/hideme-gui/installation.md": 0o644,
    "/usr/share/doc/hideme-gui/interface.md": 0o644,
    "/usr/share/doc/hideme-gui/privacy.md": 0o644,
    "/usr/share/doc/hideme-gui/security.md": 0o644,
    "/usr/share/doc/hideme-gui/tokens.md": 0o644,
    "/usr/share/doc/hideme-gui/validation.md": 0o644,
    "/usr/share/polkit-1/actions/org.hideme_gui.live.policy": 0o644,
    "/usr/share/polkit-1/actions/org.hideme_gui.preflight.policy": 0o644,
    "/usr/share/polkit-1/actions/org.hideme_gui.status.policy": 0o644,
    "/usr/share/polkit-1/actions/org.hideme_gui.token.policy": 0o644,
}


def verify_stage(root):
    """Compare the unprivileged package staging tree with the installed manifest."""
    root = Path(root)
    actual = {}
    for path in root.rglob("*"):
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            continue
        name = "/" + path.relative_to(root).as_posix()
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("Unexpected file type: " + name)
        actual[name] = stat.S_IMODE(info.st_mode)
    mismatch = sorted(name for name in FILES.keys() | actual.keys()
                      if FILES.get(name) != actual.get(name))
    if mismatch:
        raise ValueError("Package manifest mismatch: " + ", ".join(mismatch))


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
