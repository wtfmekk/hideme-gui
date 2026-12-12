"""Per-user preferences for the installed live dashboard only."""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from .live_protocol import HOSTS


DEFAULTS = dict(minimise=True, close=True, start_hidden=False, notifications=True,
                remember=True, confirm=True)
ENTRY = b"""[Desktop Entry]
Type=Application
Name=hide.me GUI
Exec=/usr/bin/hideme-gui --live
TryExec=/usr/bin/hideme-gui
Terminal=false
"""


def validated(data):
    if not isinstance(data, dict):
        data = {}
    result = {key: data[key] if type(data.get(key)) is bool else default
              for key, default in DEFAULTS.items()}
    server = data.get("server")
    if result["remember"] and isinstance(server, str) and server in HOSTS:
        result["server"] = server
    return result


class Preferences:
    def __init__(self):
        root = Path(os.environ.get("XDG_CONFIG_HOME", ""))
        if not root.is_absolute():
            root = Path.home() / ".config"
        self.path = root / "hideme-gui" / "settings.json"
        self.login = root / "autostart" / "hideme-gui-live.desktop"
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError, RecursionError):
            data = {}
        self.values = validated(data)

    def login_state(self):
        """None denotes a conflicting or unreadable entry. Leave it untouched."""
        try:
            if self.login.is_symlink():
                return None
            return True if self.login.read_bytes() == ENTRY else None
        except FileNotFoundError:
            return False
        except OSError:
            return None

    def set_login(self, enabled):
        current = self.login_state()
        if current is None:
            raise FileExistsError("Unmanaged login entry")
        if current == enabled:
            return
        if not enabled:
            self.login.unlink()
            return
        self.login.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=self.login.parent) as tmp:
            tmp.write(ENTRY)
            tmp.flush()
            os.link(tmp.name, self.login)

    def save(self, values, *, login=None):
        data = validated(values)
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        tmp = NamedTemporaryFile(dir=self.path.parent, delete=False)
        path = Path(tmp.name)
        try:
            with tmp:
                tmp.write((json.dumps(data, indent=2) + "\n").encode())
            change = login is not None and login != self.login_state()
            if change:
                self.set_login(login)
            try:
                path.replace(self.path)
            except OSError:
                if change:
                    self.set_login(not login)
                raise
        finally:
            path.unlink(missing_ok=True)
        self.values = data

    def select(self, host):
        if self.values["remember"] and host in HOSTS and host != self.values.get("server"):
            self.save(dict(self.values, server=host))


def edit_settings(window, prefs, selected):
    from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QMessageBox, QVBoxLayout
    from .dashboard import label, divider

    dialog = QDialog(window)
    dialog.setWindowTitle("hide.me GUI — Settings")
    dialog.setMinimumWidth(340)
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(18, 16, 18, 16)
    layout.setSpacing(10)
    boxes = {}

    def option(key, text):
        box = boxes[key] = QCheckBox(text)
        box.setChecked(prefs.values.get(key, False))
        layout.addWidget(box)

    layout.addWidget(label("Window and startup", "sectionTitle"))
    option("minimise", "Minimise to tray")
    option("close", "Close to tray")
    option("start_hidden", "Start minimised in the tray")
    option("login", "Launch on login")
    login = prefs.login_state()
    boxes["login"].setChecked(login is True)
    boxes["login"].setEnabled(login is not None)
    hint = ("Existing login entry is unmanaged." if login is None else
            "Login opens the installed app without connecting.")
    layout.addWidget(label(hint, "muted", True))
    layout.addWidget(divider())
    layout.addWidget(label("Connection", "sectionTitle"))
    option("notifications", "Desktop notifications")
    option("remember", "Remember selected server")
    option("confirm", "Confirm disconnect on Quit")
    layout.addWidget(label("Quit still requires authorization to disconnect. "
                           "Hiding the window keeps the VPN running.", "muted", True))
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save |
                               QDialogButtonBox.StandardButton.Cancel)
    buttons.setMinimumHeight(46)
    layout.addWidget(buttons)
    buttons.rejected.connect(dialog.reject)

    def save():
        data = {key: boxes[key].isChecked() for key in DEFAULTS}
        data["server"] = selected or prefs.values.get("server")
        change = login is not None and boxes["login"].isChecked() != login
        try:
            prefs.save(data, login=not login if change else None)
        except OSError:
            QMessageBox.warning(dialog, "Settings", "Could not save settings. Check configuration "
                                "and autostart permissions.")
            return
        dialog.accept()

    buttons.accepted.connect(save)
    dialog.ensurePolished()
    dialog.resize(360, layout.totalHeightForWidth(360))
    dialog.exec()
    dialog.deleteLater()
