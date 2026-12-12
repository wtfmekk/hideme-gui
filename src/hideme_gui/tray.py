"""Optional desktop controls. All close decisions belong to the main window."""
from PySide6.QtCore import Qt, QTimer, QRectF, QPointF
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from .presentation import tray_status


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
        self.colors = dict(colors, simulation="#be9cff")
        self.last_status = None
        self.menu = QMenu(window)
        self.summary = self.menu.addAction("")
        self.summary.setEnabled(False)
        self.menu.addSeparator()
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
            self.quit_action.setEnabled(True)
            return
        self.finish_quit()

    def finish_quit(self):
        self.hide()
        QApplication.quit()
