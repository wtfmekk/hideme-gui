"""Offline Qt widget checks. No helper calls, network or real VPN operations."""
import unittest
from unittest.mock import patch

try:
    from PySide6.QtWidgets import QApplication, QWidget, QPushButton
except ImportError:
    QApplication = None

from hideme_gui.live_protocol import SERVERS
from hideme_gui.session_stats import Reading


@unittest.skipUnless(QApplication is not None, "PySide6 not installed")
class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.dict("os.environ", {"QT_QPA_PLATFORM": "offscreen"}):
            cls.app = QApplication.instance() or QApplication(["dashboard-test"])

    def setUp(self):
        from hideme_gui.dashboard import Dashboard
        self.window = QWidget()
        self.view = Dashboard(self.window, SERVERS, live=True, default_index=6)

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def test_fixed_locations_and_default(self):
        picker = self.view.servers
        self.assertEqual(picker.list.count(), 7)
        self.assertEqual(picker.currentData(), "free-us")
        self.assertEqual(picker.currentText(), "United States")

    def test_filter_does_not_choose_new_target(self):
        picker = self.view.servers
        picker.search.setText("Germany")
        self.assertIsNone(picker.currentData())
        self.assertEqual(sum(not item.isHidden() for item in picker.items), 1)
        picker.list.setCurrentRow(2)
        self.assertEqual(picker.currentData(), "free-de")
        picker.search.clear()
        self.assertEqual(picker.currentData(), "free-de")

    def test_no_matches_blocks_connection_target(self):
        picker = self.view.servers
        picker.search.setText("not a country")
        self.assertIsNone(picker.currentData())
        self.assertTrue(all(item.isHidden() for item in picker.items))

    def test_requested_is_distinct_from_selection(self):
        self.view.set_requested("Germany")
        self.assertEqual(self.view.servers.currentData(), "free-us")
        from hideme_gui.dashboard import ACTIVE_ROLE
        self.assertTrue(self.view.servers.items[2].data(ACTIVE_ROLE))
        self.assertFalse(self.view.servers.items[6].data(ACTIVE_ROLE))
        self.assertIn("exit unverified", self.view.server_status.text())
        self.view.set_requested(None)
        self.assertFalse(self.view.servers.items[2].data(ACTIVE_ROLE))
        self.assertEqual(self.view.servers.items[2].text(), "Germany")

    def test_stats_and_reset(self):
        self.view.set_reading(Reading(61, 2048, 1024, 2000000, 1000))
        self.assertEqual(self.view.values["duration"].text(), "00:01:01")
        self.assertEqual(self.view.values["down"].text(), "2.00 Mbit/s")
        self.assertEqual(self.view.values["received"].text(), "2.00 KiB")
        self.view.set_reading(Reading())
        self.assertTrue(all(value.text() == "—" for value in self.view.values.values()))

    def test_details_toggle_and_primary_action(self):
        self.assertTrue(self.view.details.isHidden())
        self.view.details_toggle.click()
        self.assertFalse(self.view.details.isHidden())
        self.view.details_toggle.click()
        self.assertTrue(self.view.details.isHidden())
        button = QPushButton("Connect")
        self.view.add_action(button, primary=True)
        self.assertTrue(button.property("primary"))

    def test_hero_tone(self):
        self.view.set_hero("Recovery required", "warning")
        self.assertEqual(self.view.title.text(), "Recovery required")
        self.assertEqual(self.view.power.tone, "warning")

    def test_window_width_bounded(self):
        self.assertEqual(self.window.maximumWidth(), 580)
        self.assertEqual(self.window.width(), 520)

    def test_locked_picker_keeps_requested_identity(self):
        from hideme_gui.dashboard import ACTIVE_ROLE
        picker = self.view.servers
        self.view.set_requested("United States")
        picker.setEnabled(False)
        self.assertFalse(picker.list.isEnabled())
        self.assertEqual(picker.currentData(), "free-us")
        self.assertTrue(picker.items[6].data(ACTIVE_ROLE))
        self.assertFalse(picker.items[0].data(ACTIVE_ROLE))
        self.assertIn("exit unverified", self.view.server_status.text())

    def test_simulation_location_label_never_claims_real_exit(self):
        from hideme_gui.dashboard import Dashboard
        window = QWidget()
        view = Dashboard(window, SERVERS, live=False)
        view.set_requested("Finland")
        self.assertEqual(view.server_status.text(), "Simulated: Finland")
        window.close()
        window.deleteLater()


    def test_alpha_warning_stays_visible_above_scrolling_content(self):
        self.window.resize(360, 480)
        self.window.show()
        notice = self.view.alpha_notice
        self.assertIs(notice.parentWidget(), self.window)
        self.assertTrue(notice.wordWrap())
        self.assertIn("only on the developer", notice.text())
        self.assertIn("No independent testing", notice.text())
        self.assertIn("VPN leaks or connection interruptions", notice.text())
        self.view.details_toggle.click()
        self.app.processEvents()
        self.assertTrue(notice.isVisible())
        self.assertGreaterEqual(notice.height(), notice.heightForWidth(notice.width()))

    def test_preflight_has_same_warning(self):
        from hideme_gui.live_check_ui import build_window
        window = build_window()
        self.addCleanup(window.deleteLater)
        self.assertEqual(window.layout().itemAt(0).widget().text(),
                         self.view.alpha_notice.text())

    def test_live_footer_is_pinned(self):
        self.assertIsNone(self.view.mode_banner)
        self.assertIn("Experimental", self.view.footer_warning.text())
        self.assertIn("Protection unverified", self.view.footer_warning.text())
        # Footer must not be a child of the scrollable dashboard body.
        self.assertIs(self.view.footer_warning.parentWidget().parentWidget(), self.window)

    def test_simulation_retains_explicit_warning(self):
        from hideme_gui.dashboard import Dashboard
        window = QWidget()
        view = Dashboard(window, SERVERS, live=False)
        self.assertIn("No real VPN protection", view.mode_banner.text())
        self.assertIn("No VPN protection", view.footer_warning.text())
        window.close()
        window.deleteLater()

    def test_copy_only_on_click_uses_preview(self):
        with patch("hideme_gui.dashboard.QApplication") as qt:
            self.view.details_toggle.click()
            self.view.set_diagnostics(state="routes", requested="Germany")
            qt.clipboard.assert_not_called()
            self.view.copy_button.click()
            qt.clipboard.return_value.setText.assert_called_once_with(self.view.preview.text())
            self.view.set_diagnostics(state="idle")
            self.assertEqual(self.view.copy_button.text(), "Copy diagnostics")
            qt.clipboard.return_value.setText.assert_called_once()
