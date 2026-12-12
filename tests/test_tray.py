"""Offscreen tray lifecycle checks without a real desktop or VPN."""
import unittest
from tempfile import TemporaryDirectory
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

    def test_live_menu_warns_before_connect(self):
        actions = self.tray.menu.actions()
        before = actions[:actions.index(self.tray.connect_action)]
        notices = [a.text() for a in before if not a.isEnabled()]
        self.assertTrue(any("only on the developer" in s for s in notices))
        self.assertIn("No independent leak or interruption tests", notices)

    def test_simulation_has_no_live_controls_or_messages(self):
        tray = WindowTray(self.window, False, {"simulation": "#be9cff"})
        self.assertFalse(hasattr(tray, "connect_action"))
        self.assertFalse(hasattr(tray, "disconnect_action"))
        with patch.object(WindowTray, "showMessage") as show:
            tray.notify("connected")
            show.assert_not_called()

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
        root = stack.enter_context(TemporaryDirectory())
        stack.enter_context(patch.dict("os.environ", {"XDG_CONFIG_HOME": root}))
        from hideme_gui.settings import Preferences
        self.prefs = Preferences()
        stack.enter_context(patch("hideme_gui.settings.Preferences", return_value=self.prefs))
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
        self.helper, self.monitor = self.window.findChildren(OfflineProcess)
        self.monitor.complete()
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

    def idle(self):
        self.tray.disconnect_action.trigger()
        self.result("stopped_dns_verified")
        self.monitor.reply = b'{"version":2,"state":"idle","identity":null,"rx":null,"tx":null}'
        self.monitor.complete()

    def test_hidden_tray_disconnect_locks_controls_and_stays_open(self):
        self.window.hide()
        self.assertFalse(self.tray.connect_action.isEnabled())
        self.tray.disconnect_action.trigger()
        self.assertEqual(self.helper.arguments()[-1], "disconnect")
        self.assertFalse(self.tray.disconnect_action.isEnabled())
        self.assertFalse(self.tray.quit_action.isEnabled())
        self.tray.connect_action.trigger()
        self.assertEqual(self.helper.calls, 1)
        self.result("stopped")
        self.assertTrue(self.window.isHidden())
        self.assertTrue(self.tray.quit_action.isEnabled())
        self.qt.quit.assert_not_called()

    def test_selection_and_requested_server_are_distinct(self):
        from hideme_gui.dashboard import ServerPicker
        self.idle()
        picker = self.window.findChild(ServerPicker)
        picker.list.setCurrentRow(2)
        self.assertIn("Germany", self.tray.connect_action.text())
        self.tray.connect_action.trigger()
        self.assertEqual(self.helper.arguments()[-2:], ["connect", "free-de"])
        self.assertFalse(self.tray.connect_action.isEnabled())
        self.result("connected")
        self.assertNotIn("Germany", self.tray.requested.text())
        self.monitor.reply = b'{"version":2,"state":"routes","identity":[2,3],"rx":1,"tx":2}'
        self.monitor.complete()
        picker.list.setCurrentRow(1)
        self.assertIn("Germany", self.tray.requested.text())
        self.assertIn("exit unverified", self.tray.requested.text())
        self.assertFalse(self.tray.connect_action.isEnabled())
        self.assertTrue(self.tray.disconnect_action.isEnabled())

    def test_filtered_selection_cannot_connect(self):
        from hideme_gui.dashboard import ServerPicker
        self.idle()
        self.window.findChild(ServerPicker).search.setText("no match")
        self.assertFalse(self.tray.connect_action.isEnabled())
        self.tray.connect_action.trigger()
        self.assertEqual(self.helper.calls, 1)

    def test_modal_blocks_tray_action(self):
        self.qt.activeModalWidget.return_value = self.window
        self.tray.disconnect_action.trigger()
        self.assertEqual(self.helper.calls, 0)

    def test_recovery_notification_once_and_actions_locked(self):
        with patch.object(WindowTray, "isVisible", return_value=True), \
                patch.object(WindowTray, "supportsMessages", return_value=True), \
                patch.object(WindowTray, "showMessage") as show:
            self.monitor.reply = b'{"version":2,"state":"idle","identity":null,"rx":null,"tx":null}'
            self.monitor.complete()
            self.monitor.complete()
            show.assert_called_once()
            self.assertIn("Recovery required", show.call_args.args[1])
            self.assertFalse(self.tray.connect_action.isEnabled())
            self.assertFalse(self.tray.disconnect_action.isEnabled())

    def test_live_notification_sequence_and_privacy(self):
        with patch.object(WindowTray, "isVisible", return_value=True), \
                patch.object(WindowTray, "supportsMessages", return_value=True), \
                patch.object(WindowTray, "showMessage") as show:
            self.idle()
            show.assert_called_once()
            self.assertIn("disconnected", show.call_args.args[1])
            self.tray.connect_action.trigger()
            self.result("connected")
            self.assertEqual(show.call_count, 1)
            self.monitor.reply = b'{"version":2,"state":"routes","identity":[3,4],"rx":1,"tx":2}'
            self.monitor.complete()
            self.monitor.complete()
            self.assertEqual(show.call_count, 2)
            message = show.call_args.args[1]
            self.assertIn("VPN connected", message)
            self.assertIn("unverified", message)
            self.assertNotIn("United States", message)

    def test_unsupported_notifications_do_not_block_disconnect(self):
        with patch.object(WindowTray, "isVisible", return_value=True), \
                patch.object(WindowTray, "supportsMessages", return_value=False), \
                patch.object(WindowTray, "showMessage") as show:
            self.idle()
            show.assert_not_called()
            self.assertTrue(self.tray.connect_action.isEnabled())

    def test_close_to_tray_preserves_connection(self):
        with patch.object(WindowTray, "isVisible", return_value=True), \
                patch.object(WindowTray, "isSystemTrayAvailable", return_value=True):
            self.assertFalse(self.window.close())
            self.assertTrue(self.window.isHidden())
            self.assertTrue(self.tray.watch.isActive())
            self.question.assert_not_called()
            self.assertEqual(self.helper.calls, 0)
            self.request()
            self.result("stopped")
            self.qt.quit.assert_called_once_with()

    def test_no_tray_falls_back_to_visible_start_and_normal_close(self):
        self.prefs.values["start_hidden"] = True
        self.window.hide()
        self.window.show_initial()
        self.assertTrue(self.window.isVisible())
        self.assertTrue(self.window.close())
        self.question.assert_called_once()

    def test_skip_prompt_still_requires_disconnect(self):
        self.prefs.values["confirm"] = False
        self.request()
        self.question.assert_not_called()
        self.assertEqual(self.helper.arguments()[-1], "disconnect")
        self.helper.complete(126)
        self.qt.quit.assert_not_called()
        self.assertTrue(self.window.isVisible())

    def test_skip_prompt_does_not_apply_to_recovery(self):
        self.prefs.values["confirm"] = False
        self.monitor.reply = b'{"version":2,"state":"idle","identity":null,"rx":null,"tx":null}'
        self.monitor.complete()
        self.request()
        self.question.assert_called_once()

    def test_notifications_disabled(self):
        self.tray.notifications = False
        with patch.object(WindowTray, "isVisible", return_value=True), \
                patch.object(WindowTray, "supportsMessages", return_value=True), \
                patch.object(WindowTray, "showMessage") as show:
            self.idle()
            show.assert_not_called()

    def test_start_hidden_and_restore(self):
        self.prefs.values["start_hidden"] = True
        self.window.hide()
        with patch.object(WindowTray, "isVisible", return_value=True), \
                patch.object(WindowTray, "isSystemTrayAvailable", return_value=True):
            self.window.show_initial()
            self.assertTrue(self.window.isHidden())
            self.assertTrue(self.tray.watch.isActive())
            self.tray.restore()
            self.assertTrue(self.window.isVisible())

    def test_minimise_respects_preference(self):
        with patch.object(WindowTray, "isVisible", return_value=True), \
                patch.object(WindowTray, "isSystemTrayAvailable", return_value=True):
            self.prefs.values["minimise"] = False
            self.window.showMinimized()
            self.app.processEvents()
            self.assertFalse(self.window.isHidden())
            self.window.showNormal()
            self.prefs.values["minimise"] = True
            self.window.showMinimized()
            self.app.processEvents()
            self.assertTrue(self.window.isHidden())

    def test_dialog_save_and_cancel(self):
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QPushButton, QCheckBox, QDialogButtonBox
        gear = self.window.findChild(QPushButton, "settingsButton")
        for choice in (QDialogButtonBox.StandardButton.Cancel, QDialogButtonBox.StandardButton.Save):
            def edit():
                dialog = self.app.activeModalWidget()
                for box in dialog.findChildren(QCheckBox):
                    if box.text() == "Desktop notifications":
                        box.click()
                dialog.findChild(QDialogButtonBox).button(choice).click()
            QTimer.singleShot(0, edit)
            gear.click()
            self.assertEqual(self.tray.notifications, choice == QDialogButtonBox.StandardButton.Cancel)
        self.assertTrue(self.prefs.path.exists())
        self.assertFalse(self.prefs.values["notifications"])

    def test_close_disabled_idle_exits_even_with_tray(self):
        self.idle()
        self.prefs.values["close"] = False
        with patch.object(WindowTray, "isVisible", return_value=True), \
                patch.object(WindowTray, "isSystemTrayAvailable", return_value=True), \
                patch.object(self.tray, "hide") as hide:
            self.assertTrue(self.window.close())
            self.app.processEvents()
            hide.assert_called_once_with()
            self.qt.quit.assert_called_once_with()
            self.question.assert_not_called()

    def test_close_disabled_connected_decline_then_accept_gui_only(self):
        from PySide6.QtWidgets import QMessageBox
        self.prefs.values["close"] = False
        self.question.side_effect = [QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes]
        with patch.object(WindowTray, "isVisible", return_value=True), \
                patch.object(WindowTray, "isSystemTrayAvailable", return_value=True), \
                patch.object(self.tray, "hide") as hide:
            self.assertFalse(self.window.close())
            self.app.processEvents()
            self.assertTrue(self.window.isVisible())
            hide.assert_not_called()
            self.qt.quit.assert_not_called()
            self.assertTrue(self.window.close())
            self.app.processEvents()
            self.assertEqual(self.helper.calls, 0)
            hide.assert_called_once_with()
            self.qt.quit.assert_called_once_with()

    def test_close_disabled_busy_stays_open(self):
        self.prefs.values["close"] = False
        self.tray.disconnect_action.trigger()
        self.assertFalse(self.window.close())
        self.app.processEvents()
        self.assertTrue(self.window.isVisible())
        self.qt.quit.assert_not_called()

    def check_status(self, reply):
        from PySide6.QtWidgets import QPushButton
        button = next(b for b in self.window.findChildren(QPushButton)
                      if b.text() == "Check status (authorized)")
        button.click()
        self.assertEqual(self.helper.arguments()[-1], "status")
        self.result(reply)

    def observe_state(self, state):
        import json
        self.monitor.reply = json.dumps(dict(version=2, state=state, identity=None,
                                             rx=None, tx=None)).encode()
        self.monitor.complete()

    def test_status_cannot_release_recovery_then_disconnect_can(self):
        from PySide6.QtWidgets import QPushButton
        self.observe_state("idle")
        self.assertIn("Recovery required", self.tray.toolTip())
        self.check_status("stopped")
        self.observe_state("idle")
        self.assertIn("Recovery required", self.tray.toolTip())
        self.assertFalse(self.tray.connect_action.isEnabled())
        button = next(b for b in self.window.findChildren(QPushButton)
                      if b.text() == "Disconnect / recovery" and b.isVisible())
        button.click()
        self.result("stopped_dns_verified")
        self.observe_state("idle")
        self.assertTrue(self.tray.connect_action.isEnabled())
        self.assertIn("Disconnected", self.tray.toolTip())

    def test_status_detects_loss_before_next_poll(self):
        self.check_status("stopped")
        self.observe_state("idle")
        self.assertIn("Recovery required", self.tray.toolTip())
        self.assertFalse(self.tray.connect_action.isEnabled())

    def test_guarded_routes_remain_qualified_after_status(self):
        self.observe_state("guarded")
        self.assertIn("Guard", self.tray.toolTip())
        self.assertFalse(self.tray.connect_action.isEnabled())
        self.check_status("connected")
        self.observe_state("guarded")
        self.assertIn("Guard", self.tray.toolTip())
        self.assertNotIn("VPN connected", self.tray.toolTip())
        self.check_status("switch_guard_recovery")
        self.observe_state("guarded")
        self.assertIn("Recovery required", self.tray.toolTip())

    def test_idle_restart_with_pending_dns_blocks_connection(self):
        self.idle()
        self.check_status("dns_recovery")
        self.observe_state("idle")
        self.assertFalse(self.tray.connect_action.isEnabled())
        self.assertIn("Recovery required", self.tray.toolTip())

    def test_prestart_outcomes_preserve_session_and_report_distinct_messages(self):
        from PySide6.QtWidgets import QLabel
        from hideme_gui.tray import NOTICES
        for exit_code, result in ((126, "dismissed"), (127, "authorization_failed")):
            self.tray.disconnect_action.trigger()
            self.helper.reply = b"private data"
            self.helper.complete(exit_code)
            self.assertIn("VPN connected", self.tray.toolTip())
            self.assertTrue(self.tray.disconnect_action.isEnabled())
            text = "\n".join(widget.text() for widget in self.window.findChildren(QLabel))
            self.assertIn("Last result: " + NOTICES[result], text)
            self.assertNotIn("private data", text)
        self.assertNotEqual(NOTICES["dismissed"], NOTICES["authorization_failed"])

    def test_launch_failure_after_progress_requires_recovery(self):
        self.tray.disconnect_action.trigger()
        with patch.object(self.helper, "readAllStandardError", return_value=b"HIDEME_GUI_STAGE shutdown\n"):
            self.helper.complete(127)
        self.assertIn("Recovery required", self.tray.toolTip())
        self.assertFalse(self.tray.connect_action.isEnabled())
