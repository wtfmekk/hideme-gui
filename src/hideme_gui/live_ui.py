"""Experimental live controller with unprivileged passive observations."""
import os
import sys
import time

from .helper_client import AUTH_MESSAGES
from .live_client import COMMAND, decode_result, MESSAGES
from .live_protocol import SERVERS, CLEAN_STAGE_RESULTS, PROGRESS_MESSAGES, ProgressReader, CANCEL_BYTE, CANCEL_RESULTS, CancelControl, SWITCH_UNCHANGED_RESULTS, SWITCH_WARNING, connection_action
from .monitor import parse_reply
from .session_stats import SessionStats, RequestedServer, Reading
from .presentation import live_hero, live_subtitle, live_controls, LiveNotices

MONITOR = "/usr/bin/hideme-gui-monitor"
STOP_RESULTS = frozenset(("stopped", "stopped_dns_verified"))
ROLLBACK_RESULTS = frozenset(("failed_clean", "failed_dns_verified")) | CANCEL_RESULTS | CLEAN_STAGE_RESULTS
RECOVERY_RESULTS = frozenset(("recovery", "dns_recovery", "unavailable", "busy", "switch_new_blocked", "switch_guard_recovery", "switch_cancelled_held", "switch_failed_held"))


def result_state(operation, code, recovery, expected_routes):
    """Return (recovery required, routes expected) after a final reply."""
    if operation == "disconnect" and code in STOP_RESULTS:
        return False, False
    if code in STOP_RESULTS:
        # Status can detect unexpected loss, never authorize clearing a latch.
        return recovery or expected_routes, expected_routes
    if code in ROLLBACK_RESULTS:
        return recovery, False
    if code == "connected":
        return recovery, True
    return recovery or code in RECOVERY_RESULTS, expected_routes


class ObservationGate:
    """Keep local observations alive until an operation may mutate networking.

    Progress is advisory, so missing frames never prove an operation was
    read-only. Only explicit unchanged final results preserve observations.
    """
    READ_ONLY_STAGES = frozenset(("switch_check", "preflight", "status"))

    def __init__(self):
        self.reset()

    def reset(self):
        self.started = False
        self.paused = False

    def observe_stage(self, stage):
        self.started = True
        if not self.paused and stage not in self.READ_ONLY_STAGES:
            self.paused = True
            return True
        return False

    def preserve_result(self, operation, code, state=None, recovery=False):
        if self.paused:
            return False
        if code in AUTH_MESSAGES or code == "denied":
            return not self.started
        if operation == "status" and code == "connected":
            # Read-only confirmation cannot recreate a lost observation or
            # clear a recovery latch. Preserve only the current routed display.
            return state == "routes" and not recovery
        return operation == "switch" and code in SWITCH_UNCHANGED_RESULTS


def build_window():
    from PySide6.QtCore import QEvent, QProcess, QTimer
    from PySide6.QtWidgets import QWidget, QPushButton, QMessageBox
    from .dashboard import Dashboard, label

    from .settings import Preferences, edit_settings

    prefs = Preferences()

    class Window(QWidget):
        quit_pending = False
        quitting = False

        def show_initial(self):
            if not prefs.values["start_hidden"] or not view.tray.hide_window():
                self.show()

        def changeEvent(self, event):
            super().changeEvent(event)
            if event.type() == QEvent.Type.WindowStateChange and self.isMinimized():
                QTimer.singleShot(0, self.minimise_if_needed)

        def minimise_if_needed(self):
            if self.isMinimized() and self.isVisible() and prefs.values["minimise"]:
                view.tray.hide_window()

        def finish_close(self):
            self.quitting = True
            try:
                return self.close()
            finally:
                self.quitting = False

        def tray_close(self):
            if busy[0] or (observed[0] == "idle" and not recovery[0]):
                return self.finish_close()
            if not prefs.values["confirm"] and observed[0] == "routes" and not recovery[0]:
                start(["disconnect"], quit_after=True)
                return False
            answer = QMessageBox.question(self, "Disconnect and quit?",
                "Disconnect the managed VPN and quit? Administrator authorization "
                "may be required. The app will stay open if disconnect fails.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)
            if answer == QMessageBox.StandardButton.Yes:
                start(["disconnect"], quit_after=True)
            return False

        def closeEvent(self, event):
            if busy[0]:
                event.ignore()
                action.setText("Operation in progress; wait for its result before closing.")
                return
            if not self.quitting and prefs.values["close"] and view.tray.hide_window():
                event.ignore()
                return
            if not self.quitting and (observed[0] != "idle" or recovery[0]):
                answer = QMessageBox.question(self, "Close live controller?",
                    "Close the GUI without disconnecting? A VPN connection or recovery issue may remain. "
                    "Use hideme-gui-live disconnect to stop it later.")
                if answer != QMessageBox.StandardButton.Yes:
                    event.ignore()
                    return
            timer.stop()
            watchdog.stop()
            if watcher.state() != QProcess.ProcessState.NotRunning:
                watcher.kill()
                watcher.waitForFinished(1000)
            event.accept()
            if not self.quitting:
                # A title-bar close can leave the tray event loop running.
                # Dispatch after closeEvent to avoid recursive close requests.
                QTimer.singleShot(0, view.tray.finish_quit)

    window = Window()
    window.setWindowTitle("hide.me GUI — Experimental live")
    index = next((i for i, (_, host) in enumerate(SERVERS)
                  if host == prefs.values.get("server")), len(SERVERS) - 1)
    view = Dashboard(window, SERVERS, live=True, default_index=index)
    view.enable_tray(window)
    view.tray.request_close = window.tray_close
    view.tray.notifications = prefs.values["notifications"]
    status, action, servers = view.status, view.action, view.servers
    status.setText(live_subtitle("unknown", False, False, None))
    action.setText("No authorized operation yet.")
    view.set_requested(None)
    connect = QPushButton("Connect")
    cancel = QPushButton("Cancel connection")
    cancel.setVisible(False)
    disconnect = QPushButton("Disconnect / recovery")
    inspect = QPushButton("Check status (authorized)")
    view.add_action(connect, primary=True)
    view.add_action(disconnect)
    view.add_action(cancel, primary=True)
    recover_button = QPushButton("Disconnect / recovery")
    recover_button.setToolTip("Explicit cleanup, including when no tunnel routes are observed.")
    view.details_layout.addWidget(label("Authorized actions", "sectionTitle"))
    view.details_layout.addWidget(inspect)
    view.details_layout.addWidget(recover_button)

    process = QProcess(window)
    process.setProgram(COMMAND[0])
    watcher = QProcess(window)
    watcher.setProgram(MONITOR)
    for proc in (process, watcher):
        proc.setWorkingDirectory("/")
    watcher.setStandardInputFile(QProcess.nullDevice())
    watcher.setStandardErrorFile(QProcess.nullDevice())
    timer = QTimer(window)
    timer.setInterval(2000)
    watchdog = QTimer(window)
    watchdog.setSingleShot(True)
    watchdog.setInterval(6000)
    busy = [False]
    observed = ["unknown"]
    recovery = [False]
    generation = [0]
    sample_generation = [-1]
    session = SessionStats()
    requested = RequestedServer()
    latest_stage = [None]
    last_result = [None]
    operation = [None]
    requested_name = [None]
    expected_routes = [False]
    progress = [ProgressReader()]
    cancellation = CancelControl()
    observation = ObservationGate()
    notices = LiveNotices()

    def log(message):
        if sys.stderr and sys.stderr.isatty():
            print(time.strftime("%H:%M:%S") + " [LIVE] " + message, file=sys.stderr, flush=True)

    def selected_action():
        current = next((host for name, host in SERVERS if name == requested.name), None)
        return connection_action(observed[0], busy[0], recovery[0], current, servers.currentData())

    def buttons():
        view.set_diagnostics(state=observed[0], operation=operation[0],
                             stage=latest_stage[0], result=last_result[0],
                             recovery=recovery[0], paused=observation.paused,
                             requested=requested.name, cancelling=cancellation.requested,
                             uncertain=cancellation.delivery_uncertain)
        kind = selected_action()
        controls = live_controls(observed[0], recovery[0], busy[0], observation.paused,
                                 operation[0], kind, cancellation.available,
                                 cancellation.requested)
        routed = observed[0] == "routes" and not recovery[0] and not observation.paused
        view.tray.set_connection(
            servers.currentText() if servers.currentData() else None,
            requested.name if routed else None,
            kind == "connect" and controls.connect_enabled,
            routed and controls.disconnect_enabled, busy[0])
        view.set_hero(*live_hero(observed[0], recovery[0], observation.paused, operation[0]))
        status.setText(live_subtitle(observed[0], recovery[0], observation.paused, operation[0]))
        connect.setText(controls.connect_text)
        connect.setVisible(controls.connect_visible)
        connect.setEnabled(controls.connect_enabled)
        disconnect.setText(controls.disconnect_text)
        disconnect.setVisible(controls.disconnect_visible)
        disconnect.setEnabled(controls.disconnect_enabled)
        cancel.setText(controls.cancel_text)
        cancel.setVisible(controls.cancel_visible)
        cancel.setEnabled(controls.cancel_enabled)
        view.primary(connect, not controls.disconnect_primary)
        view.primary(disconnect, controls.disconnect_primary)
        servers.setEnabled(controls.servers_enabled)
        view.settings_button.setEnabled(not busy[0])
        inspect.setEnabled(controls.details_enabled)
        recover_button.setEnabled(controls.details_enabled)

    def apply(obj):
        state = obj["state"]
        has_routes = state in ("routes", "guarded")
        if state == "recovery" or (expected_routes[0] and not has_routes):
            recovery[0] = True
        if state != observed[0]:
            log("Monitor: " + state)
        observed[0] = state
        if has_routes:
            expected_routes[0] = True
        # Do not display normal statistics or a server claim while recovery is latched.
        display = obj if not recovery[0] else {"state": "unknown"}
        view.set_reading(session.observe(display, time.monotonic()))
        name = requested.observe(display)
        view.set_requested(name)
        buttons()
        view.tray.notify(notices.observe(state, recovery[0]))

    def unknown():
        apply({"state": "unknown", "rx": None, "tx": None, "identity": None})

    def poll():
        if observation.paused or watcher.state() != QProcess.ProcessState.NotRunning:
            return
        if not os.path.isfile(MONITOR):
            unknown()
            return
        sample_generation[0] = generation[0]
        watchdog.start()
        watcher.start()

    def monitor_done(code, exit_status):
        watchdog.stop()
        raw = bytes(watcher.readAllStandardOutput())
        if observation.paused or sample_generation[0] != generation[0]:
            return
        try:
            if code != 0 or exit_status != QProcess.ExitStatus.NormalExit:
                raise ValueError
            apply(parse_reply(raw))
        except (ValueError, RecursionError):
            unknown()

    def monitor_error(_error):
        watchdog.stop()
        if not observation.paused and sample_generation[0] == generation[0]:
            unknown()

    def monitor_timeout():
        if not observation.paused and sample_generation[0] == generation[0]:
            unknown()
        sample_generation[0] = -1
        watcher.kill()

    def update(code):
        # A real PolicyKit denial cannot follow a root-controller stage.
        # Treat contradictory evidence as unknown, not unchanged.
        if (code in AUTH_MESSAGES or code == "denied") and observation.started:
            code = "unavailable"
        preserve = observation.preserve_result(operation[0], code, observed[0], recovery[0])
        quitting = window.quit_pending and operation[0] == "disconnect"
        window.quit_pending = False
        busy[0] = False
        if quitting and code in STOP_RESULTS:
            if window.finish_close():
                view.tray.finish_quit()
                return
        if quitting:
            view.tray.restore()
        observation.reset()
        last_result[0] = code
        message = MESSAGES[code]
        if cancellation.requested and code == "connected":
            message = ("Cancellation was not accepted before connection completed. "
                       "Use Disconnect / recovery to stop the connection. " + message)
        elif cancellation.requested and code == "unavailable":
            message = "Cancellation outcome unknown. " + message
        action.setText("Last result: " + message)
        log(message)
        cancellation.reset()
        if preserve:
            view.tray.notify(notices.result(operation[0], code, recovery[0]))
            # Keep the latest real monitor state, recovery latch, server identity
            # and counters. An in-flight read-only sample is still eligible.
            operation[0] = requested_name[0] = None
            buttons()
            poll()
            return
        generation[0] += 1
        recovery[0], expected_routes[0] = result_state(
            operation[0], code, recovery[0], expected_routes[0])
        view.tray.notify(notices.result(operation[0], code, recovery[0]))
        if code == "connected" and operation[0] in ("connect", "switch"):
            requested.connected(requested_name[0])
        elif code != "connected" or recovery[0]:
            requested.clear()
        operation[0] = requested_name[0] = None
        observed[0] = "unknown"
        session.reset()
        view.set_reading(Reading())
        view.set_requested(None)
        buttons()
        poll()

    def start(args, *, quit_after=False):
        if busy[0] or process.state() != QProcess.ProcessState.NotRunning:
            return
        if not os.path.isfile(COMMAND[1]):
            update("unavailable")
            return
        window.quit_pending = quit_after
        latest_stage[0] = None
        operation[0] = args[0]
        requested_name[0] = servers.currentText() if args[0] in ("connect", "switch") else None
        progress[0] = ProgressReader()
        cancellation.reset()
        observation.reset()
        busy[0] = True
        buttons()
        action.setText("Awaiting administrator authorization…")
        # Authorization does not itself change networking. Continue monitoring
        # and keep the current display; controls are still locked by busy.
        log(args[0] + ": awaiting administrator authorization")
        process.setArguments([COMMAND[1], *args])
        process.start()

    def request_cancel():
        if not busy[0] or operation[0] not in ("connect", "switch") or not cancellation.request():
            return
        if process.state() != QProcess.ProcessState.Running or process.write(CANCEL_BYTE) != len(CANCEL_BYTE):
            cancellation.delivery_uncertain = True
        message = ("Cancellation delivery uncertain; awaiting authorized result."
                   if cancellation.delivery_uncertain else
                   "Cancellation requested; waiting for a safe boundary…")
        action.setText(message)
        log(message)
        buttons()

    def pause_observations():
        generation[0] += 1
        session.reset()
        view.set_reading(Reading())
        view.set_requested(None)

    def progress_ready():
        raw = bytes(process.readAllStandardError())
        if not busy[0]:
            return
        for stage in progress[0].feed(raw):
            if observation.observe_stage(stage):
                pause_observations()
            latest_stage[0] = stage
            cancellation.observe(stage)
            message = PROGRESS_MESSAGES[stage]
            if cancellation.requested and cancellation.eligible:
                prefix = ("Cancellation delivery uncertain — " if cancellation.delivery_uncertain
                          else "Cancellation requested — ")
                message = prefix + message
            action.setText(message)
            log(message)
        buttons()

    def finish(code, exit_status):
        progress_ready()
        raw = bytes(process.readAllStandardOutput())
        update(decode_result(code, raw, started=observation.started)
               if exit_status == QProcess.ExitStatus.NormalExit
               else "unavailable")

    def failed(error):
        # A write error must not unlock controls while a privileged operation
        # is still running. Crashes report their final status via finished.
        if error == QProcess.ProcessError.FailedToStart:
            update("unavailable")
        elif error == QProcess.ProcessError.WriteError and busy[0] and cancellation.requested:
            cancellation.delivery_uncertain = True
            action.setText("Cancellation delivery uncertain; awaiting authorized result.")
            buttons()
            log("Cancellation delivery uncertain; awaiting authorized result.")

    def connect_or_switch():
        kind = selected_action()
        if kind is None:
            return
        host = servers.currentData()
        if kind == "switch":
            answer = QMessageBox.question(window, "Switch VPN server?", SWITCH_WARNING,
                                          QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                          QMessageBox.StandardButton.No)
            if answer != QMessageBox.StandardButton.Yes:
                return
            # Modal dialog can run monitor events. Recheck before starting.
            if selected_action() != kind or servers.currentData() != host:
                return
        start([kind, host])

    def tray_connect():
        if selected_action() == "connect" and view.tray.can_start():
            start(["connect", servers.currentData()])

    def tray_disconnect():
        if (observed[0] == "routes" and not recovery[0] and not busy[0]
                and view.tray.can_start()):
            start(["disconnect"])

    view.tray.connect_action.triggered.connect(tray_connect)
    view.tray.disconnect_action.triggered.connect(tray_disconnect)
    def settings():
        edit_settings(window, prefs, servers.currentData())
        view.tray.notifications = prefs.values["notifications"]

    def selection_changed(_index):
        buttons()
        try:
            prefs.select(servers.currentData())
        except OSError:
            action.setText("Could not remember the selected server. Check configuration permissions.")

    view.settings_button.clicked.connect(settings)
    servers.currentIndexChanged.connect(selection_changed)
    connect.clicked.connect(connect_or_switch)
    cancel.clicked.connect(request_cancel)
    disconnect.clicked.connect(lambda: start(["disconnect"]))
    recover_button.clicked.connect(lambda: start(["disconnect"]))
    inspect.clicked.connect(lambda: start(["status"]))
    process.readyReadStandardError.connect(progress_ready)
    process.finished.connect(finish)
    process.errorOccurred.connect(failed)
    watcher.finished.connect(monitor_done)
    watcher.errorOccurred.connect(monitor_error)
    watchdog.timeout.connect(monitor_timeout)
    timer.timeout.connect(poll)
    buttons()
    timer.start()
    QTimer.singleShot(0, poll)
    return window
