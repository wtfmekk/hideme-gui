"""Optional desktop controls. All close decisions belong to the main window."""
from PySide6.QtCore import Qt, QTimer, QRectF, QPointF
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from .helper_client import AUTH_MESSAGES
from .presentation import tray_status


NOTICES = {
    **AUTH_MESSAGES,
    "connected": "VPN connected. Route samples use the VPN. Protection unverified.",
    "disconnected": "VPN disconnected.",
    "recovery": "Recovery required. Open hide.me GUI and use Disconnect / recovery.",
    "failed": "VPN operation failed. Open hide.me GUI for details.",
    "denied": "Administrator authorization denied.",
}


def power_icon(color):
    icon = QIcon()
    for size in (16, 22, 32, 64):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(size / 24, size / 24)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#141b24"))
        painter.drawEllipse(QRectF(0, 0, 24, 24))
        painter.setPen(QPen(QColor(color), 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(QRectF(4.5, 4.5, 15, 15), 128 * 16, 284 * 16)
        painter.drawLine(QPointF(12, 3), QPointF(12, 11))
        painter.end()
        icon.addPixmap(pixmap)
    return icon


class WindowTray(QSystemTrayIcon):
    def __init__(self, window, live, colors):
        super().__init__(window)
        self.window = window
        self.request_close = window.close
        self.live = live
        self.notifications = True
        self.colors = dict(colors, simulation="#be9cff")
        self.last_status = None
        self.busy = False
        self.menu = QMenu(window)
        self.summary = self.menu.addAction("")
        self.summary.setEnabled(False)
        self.menu.addSeparator()
        if live:
            for line in ("⚠ Tested only on the developer’s machine",
                         "No independent leak or interruption tests"):
                self.menu.addAction(line).setEnabled(False)
            self.menu.addSeparator()
            self.requested = self.menu.addAction("Requested server: Unknown (exit unverified)")
            self.requested.setEnabled(False)
            self.connect_action = self.menu.addAction("Connect")
            self.disconnect_action = self.menu.addAction("Disconnect")
            self.connect_action.setEnabled(False)
            self.disconnect_action.setEnabled(False)
            self.menu.addSeparator()
            self.messageClicked.connect(self.restore)
        self.menu.addAction("Show window").triggered.connect(self.restore)
        self.menu.addAction("Hide window").triggered.connect(self.hide_window)
        self.menu.addSeparator()
        self.quit_action = QAction("Quit hide.me GUI", self.menu)
        self.quit_action.setMenuRole(QAction.MenuRole.NoRole)
        self.menu.addAction(self.quit_action)
        self.quit_timer = QTimer(self)
        self.quit_timer.setSingleShot(True)
        self.quit_timer.timeout.connect(self._close_window)
        self.quit_action.triggered.connect(self.quit_window)
        self.setContextMenu(self.menu)
        self.activated.connect(self.activate_window)
        self.watch = QTimer(self)
        self.watch.setInterval(2000)
        self.watch.timeout.connect(self.check_host)
        self.update_status("Status unknown", "warning")
        if self.isSystemTrayAvailable():
            self.show()

    def can_start(self):
        return self.quit_action.isEnabled() and QApplication.activeModalWidget() is None

    def set_connection(self, selected, requested, can_connect, can_disconnect, busy):
        self.busy = busy
        self.requested.setText("Requested server: " + (requested or "Unknown") + " (exit unverified)")
        self.connect_action.setText("Connect to " + selected if selected else "Connect")
        self.connect_action.setEnabled(can_connect and not busy)
        self.disconnect_action.setEnabled(can_disconnect and not busy)
        if not self.quit_timer.isActive():
            self.quit_action.setEnabled(not busy)

    def notify(self, event):
        if (not self.live or not self.notifications or event not in NOTICES
                or not self.isVisible() or not self.supportsMessages()):
            return
        icon = (self.MessageIcon.Information if event in ("connected", "disconnected")
                else self.MessageIcon.Warning)
        self.showMessage("hide.me GUI", NOTICES[event], icon, 5000)

    def update_status(self, title, tone):
        status = tray_status(self.live, title, tone)
        if status == self.last_status:
            return
        text, key = status
        if self.last_status is None or key != self.last_status[1]:
            self.setIcon(power_icon(self.colors[key]))
        self.summary.setText(text)
        self.setToolTip("hide.me GUI · " + text)
        self.last_status = status

    def restore(self):
        self.watch.stop()
        if self.window.isMinimized():
            self.window.showNormal()
        else:
            self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def hide_window(self):
        if (self.isVisible() and self.isSystemTrayAvailable()
                and QApplication.activeModalWidget() is None):
            self.window.hide()
            self.watch.start()
            return True
        return False

    def check_host(self):
        if not self.isSystemTrayAvailable():
            self.restore()

    def activate_window(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            if self.window.isVisible() and not self.window.isMinimized():
                self.hide_window()
            else:
                self.restore()

    def quit_window(self):
        # Leave the native menu activation before entering a modal close prompt.
        if self.quit_action.isEnabled():
            self.quit_action.setEnabled(False)
            self.menu.close()
            self.quit_timer.start(0)

    def _close_window(self):
        dialog = QApplication.activeModalWidget()
        if dialog is not None:
            dialog.raise_()
            dialog.activateWindow()
            self.quit_action.setEnabled(True)
            return
        self.restore()
        # The controller owns busy checks, confirmation and watcher shutdown.
        if not self.request_close():
            if not self.busy:
                self.quit_action.setEnabled(True)
            return
        self.finish_quit()

    def finish_quit(self):
        self.hide()
        QApplication.quit()
