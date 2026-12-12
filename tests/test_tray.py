"""Offscreen tray lifecycle checks without a real desktop or VPN."""
import unittest
from contextlib import ExitStack
from unittest.mock import patch

try:
    from PySide6.QtWidgets import QApplication, QWidget, QSystemTrayIcon
    from hideme_gui.tray import WindowTray
except ModuleNotFoundError as error:
    if error.name != "PySide6":
        raise
    QApplication = None


@unittest.skipUnless(QApplication is not None, "PySide6 not installed")
class TrayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.dict("os.environ", {"QT_QPA_PLATFORM": "offscreen"}):
            cls.app = QApplication.instance() or QApplication(["tray-test"])

    def setUp(self):
        class Window(QWidget):
            reject_close = False

            def closeEvent(self, event):
                event.setAccepted(not self.reject_close)

        self.window = Window()
        self.window.show()
        with patch.object(WindowTray, "isSystemTrayAvailable", return_value=False):
            self.tray = WindowTray(self.window, True, {"warning": "#efb96c", "connected": "#54d6ad"})

    def tearDown(self):
        self.window.reject_close = False
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def hide(self):
        with patch.object(WindowTray, "isVisible", return_value=True), \
                patch.object(WindowTray, "isSystemTrayAvailable", return_value=True):
            self.tray.activate_window(QSystemTrayIcon.ActivationReason.Trigger)
        self.assertTrue(self.window.isHidden())
        self.assertTrue(self.tray.watch.isActive())

    def test_no_host_never_hides(self):
        self.assertFalse(self.tray.isVisible())
        self.tray.hide_window()
        self.assertTrue(self.window.isVisible())

    def test_host_loss_restores_window(self):
        self.hide()
        with patch.object(WindowTray, "isSystemTrayAvailable", return_value=False):
            self.tray.check_host()
        self.assertTrue(self.window.isVisible())
        self.assertFalse(self.tray.watch.isActive())

    def test_status_updates_while_hidden(self):
        self.hide()
        self.tray.update_status("VPN connected", "connected")
        self.assertIn("VPN connected", self.tray.toolTip())
        self.assertFalse(self.tray.icon().isNull())
        self.assertTrue(self.window.isHidden())
        self.tray.activate_window(QSystemTrayIcon.ActivationReason.Trigger)
        self.assertTrue(self.window.isVisible())

    def test_quit_respects_close_rejection(self):
        self.hide()
        self.window.reject_close = True
        with patch("hideme_gui.tray.QApplication") as qt:
            qt.activeModalWidget.return_value = None
            self.tray.menu.actions()[-1].trigger()
            self.app.processEvents()
            self.assertTrue(self.window.isVisible())
            self.assertTrue(self.tray.quit_action.isEnabled())
            qt.quit.assert_not_called()

    def test_open_menu_quit_defers_then_exits_once(self):
        self.tray.menu.show()
        with patch("hideme_gui.tray.QApplication") as qt, patch.object(self.tray, "hide") as hide:
            qt.activeModalWidget.return_value = None
            self.tray.quit_action.trigger()
            self.tray.quit_window()
            self.assertFalse(self.tray.menu.isVisible())
            self.assertTrue(self.window.isVisible())
            qt.quit.assert_not_called()
            self.app.processEvents()
            self.assertTrue(self.window.isHidden())
            hide.assert_called_once_with()
            qt.quit.assert_called_once_with()

    def test_hidden_quit_exits(self):
        self.hide()
        with patch("hideme_gui.tray.QApplication") as qt:
            qt.activeModalWidget.return_value = None
            self.tray.quit_action.trigger()
            self.app.processEvents()
            qt.quit.assert_called_once_with()

    def test_existing_modal_blocks_quit_and_allows_retry(self):
        with patch("hideme_gui.tray.QApplication") as qt:
            self.tray.quit_action.trigger()
            self.app.processEvents()
            qt.activeModalWidget.return_value.activateWindow.assert_called_once()
            qt.quit.assert_not_called()
            self.assertTrue(self.tray.quit_action.isEnabled())
            self.assertTrue(self.window.isVisible())

    def test_context_click_does_not_hide(self):
        self.tray.activate_window(QSystemTrayIcon.ActivationReason.Context)
        self.assertTrue(self.window.isVisible())


@unittest.skipUnless(QApplication is not None, "PySide6 not installed")
class LiveQuitTests(unittest.TestCase):
    def setUp(self):
        from PySide6.QtCore import QProcess, Signal
        from PySide6.QtWidgets import QMessageBox
        from hideme_gui import live_ui

        with patch.dict("os.environ", {"QT_QPA_PLATFORM": "offscreen"}):
            self.app = QApplication.instance() or QApplication(["live-quit-test"])

        class OfflineProcess(QProcess):
            completed = Signal(int, object)

            @property
            def finished(self):
                return self.completed

            calls = 0
            reply = b'{"version":2,"state":"routes","identity":[1,2],"rx":1,"tx":2}'

            def start(self):
                self.calls += 1

            def readAllStandardOutput(self):
                return self.reply

            def readAllStandardError(self):
                return b""

            def complete(self, code=0):
                self.finished.emit(code, QProcess.ExitStatus.NormalExit)

        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch("PySide6.QtCore.QProcess", OfflineProcess))
        stack.enter_context(patch.object(WindowTray, "isSystemTrayAvailable", return_value=False))
        stack.enter_context(patch("hideme_gui.live_ui.os.path.isfile", return_value=True))
        self.question = stack.enter_context(patch.object(QMessageBox, "question",
                                          return_value=QMessageBox.StandardButton.Yes))
        self.qt = stack.enter_context(patch("hideme_gui.tray.QApplication"))
        self.qt.activeModalWidget.return_value = None
        self.window = live_ui.build_window()
        self.window.show()
        self.app.processEvents()
        self.tray = self.window.findChild(WindowTray)
        self.helper, monitor = self.window.findChildren(OfflineProcess)
        monitor.complete()
        self.assertIn("VPN connected", self.tray.toolTip())

    def tearDown(self):
        self.window.hide()
        self.window.deleteLater()
        self.app.processEvents()

    def request(self):
        self.tray.quit_action.trigger()
        self.app.processEvents()

    def result(self, name):
        self.helper.reply = ('{"version":1,"result":"' + name + '"}').encode()
        self.helper.complete()

    def test_wait_for_disconnect_then_quit_without_second_prompt(self):
        self.request()
        self.assertEqual(self.helper.arguments()[-1], "disconnect")
        self.assertTrue(self.window.isVisible())
        self.qt.quit.assert_not_called()
        self.request()
        self.assertEqual(self.helper.calls, 1)
        self.result("stopped_dns_verified")
        self.question.assert_called_once()
        self.assertTrue(self.window.isHidden())
        self.qt.quit.assert_called_once_with()

    def test_no_leaves_session_alone(self):
        from PySide6.QtWidgets import QMessageBox
        self.question.return_value = QMessageBox.StandardButton.No
        self.request()
        self.assertEqual(self.helper.calls, 0)
        self.assertTrue(self.window.isVisible())
        self.qt.quit.assert_not_called()

    def test_denial_keeps_connection_and_allows_retry(self):
        self.request()
        self.helper.complete(126)
        self.assertIn("VPN connected", self.tray.toolTip())
        self.qt.quit.assert_not_called()
        self.request()
        self.result("stopped")
        self.qt.quit.assert_called_once_with()

    def test_recovery_does_not_quit_or_arm_later_disconnect(self):
        from PySide6.QtWidgets import QPushButton
        self.request()
        self.result("dns_recovery")
        self.assertIn("Recovery required", self.tray.toolTip())
        button = next(b for b in self.window.findChildren(QPushButton)
                      if b.text() == "Disconnect / recovery" and b.isVisible())
        button.click()
        self.assertEqual(self.helper.calls, 2)
        self.result("stopped_dns_verified")
        self.assertTrue(self.window.isVisible())
        self.qt.quit.assert_not_called()
