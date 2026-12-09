"""Experimental live controller with unprivileged passive observations."""
import os
import sys
import time

from .live_client import COMMAND, decode_result
from .live_protocol import SERVERS, MESSAGES, CLEAN_STAGE_RESULTS
from .monitor import MESSAGES as MONITOR_MESSAGES, parse_reply

MONITOR = "/usr/bin/hideme-gui-monitor"
CLEAN_RESULTS = frozenset(("stopped", "stopped_dns_verified", "failed_clean", "failed_dns_verified"))
RECOVERY_RESULTS = frozenset(("recovery", "dns_recovery", "unavailable", "busy"))


def build_window():
    from PySide6.QtCore import QProcess, QTimer
    from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QComboBox, QPushButton, QMessageBox

    class Window(QWidget):
        def closeEvent(self, event):
            if busy[0]:
                event.ignore()
                action.setText("Operation in progress; wait for its result before closing.")
                return
            if observed[0] != "idle" or recovery[0]:
                answer = QMessageBox.question(self, "Close live controller?",
                    "A VPN connection or recovery issue may remain. Close anyway? "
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

    window = Window()
    window.setWindowTitle("hide.me GUI — Experimental live")
    window.resize(480, 400)
    layout = QVBoxLayout(window)
    label = QLabel("EXPERIMENTAL • Leak tests pending. Do not rely on this for privacy.")
    label.setWordWrap(True)
    layout.addWidget(label)
    status = QLabel(MONITOR_MESSAGES["unknown"])
    status.setWordWrap(True)
    layout.addWidget(status)
    action = QLabel("No authorized operation yet.")
    action.setWordWrap(True)
    layout.addWidget(action)
    stats = QLabel("Observed routed time: —\nInterface received: — | sent: —")
    stats.setWordWrap(True)
    layout.addWidget(stats)
    servers = QComboBox()
    for name, host in SERVERS:
        servers.addItem(name, host)
    servers.setCurrentIndex(len(SERVERS) - 1)
    layout.addWidget(servers)
    connect = QPushButton("Connect (live)")
    disconnect = QPushButton("Disconnect / recovery")
    inspect = QPushButton("Check status (authorized)")
    for button in (connect, disconnect, inspect):
        layout.addWidget(button)
    layout.addStretch()

    process = QProcess(window)
    process.setProgram(COMMAND[0])
    watcher = QProcess(window)
    watcher.setProgram(MONITOR)
    for proc in (process, watcher):
        proc.setWorkingDirectory("/")
        proc.setStandardInputFile(QProcess.nullDevice())
        proc.setStandardErrorFile(QProcess.nullDevice())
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
    routed_since = [None]
    expected_routes = [False]

    def log(message):
        if sys.stderr and sys.stderr.isatty():
            print(time.strftime("%H:%M:%S") + " [LIVE] " + message, file=sys.stderr, flush=True)

    def buttons():
        allowed = not busy[0] and observed[0] == "idle" and not recovery[0]
        connect.setEnabled(allowed)
        servers.setEnabled(allowed)
        disconnect.setEnabled(not busy[0])
        inspect.setEnabled(not busy[0])

    def apply(obj):
        state = obj["state"]
        if state == "recovery" or (expected_routes[0] and state != "routes"):
            recovery[0] = True
        if state != observed[0]:
            log("Monitor: " + state)
        observed[0] = state
        status.setText(MONITOR_MESSAGES[state] + (
            "\nRecovery required before another connection." if recovery[0] else ""))
        if state == "routes":
            expected_routes[0] = True
            if routed_since[0] is None:
                routed_since[0] = time.monotonic()
            seconds = int(time.monotonic() - routed_since[0])
            fmt = lambda value: "—" if value is None else f"{value / 1024**2:.2f} MiB"
            stats.setText(f"Observed routed time: {seconds // 60:02d}:{seconds % 60:02d}\n"
                          f"Interface received: {fmt(obj['rx'])} | sent: {fmt(obj['tx'])}")
        else:
            routed_since[0] = None
            stats.setText("Observed routed time: —\nInterface received: — | sent: —")
        buttons()

    def unknown():
        apply({"state": "unknown", "rx": None, "tx": None})

    def poll():
        if busy[0] or watcher.state() != QProcess.ProcessState.NotRunning:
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
        if busy[0] or sample_generation[0] != generation[0]:
            return
        try:
            if code != 0 or exit_status != QProcess.ExitStatus.NormalExit:
                raise ValueError
            apply(parse_reply(raw))
        except (ValueError, RecursionError):
            unknown()

    def monitor_error(_error):
        watchdog.stop()
        if not busy[0] and sample_generation[0] == generation[0]:
            unknown()

    def monitor_timeout():
        if not busy[0] and sample_generation[0] == generation[0]:
            unknown()
        sample_generation[0] = -1
        watcher.kill()

    def update(code):
        busy[0] = False
        generation[0] += 1
        action.setText("Last authorized result: " + MESSAGES[code])
        log(MESSAGES[code])
        if code in CLEAN_RESULTS or code in CLEAN_STAGE_RESULTS:
            recovery[0] = False
            expected_routes[0] = False
        elif code == "connected":
            expected_routes[0] = True
        elif code in RECOVERY_RESULTS:
            recovery[0] = True
        observed[0] = "unknown"
        status.setText("Refreshing local observations…")
        routed_since[0] = None
        stats.setText("Observed routed time: —\nInterface received: — | sent: —")
        buttons()
        poll()

    def start(args):
        if busy[0] or process.state() != QProcess.ProcessState.NotRunning:
            return
        if not os.path.isfile(COMMAND[1]):
            update("unavailable")
            return
        busy[0] = True
        generation[0] += 1
        buttons()
        status.setText("Local monitoring paused during authorized operation.")
        action.setText("Awaiting authorization / backend operation…")
        stats.setText("Observed routed time: —\nInterface received: — | sent: —")
        log(args[0])
        process.setArguments([COMMAND[1], *args])
        process.start()

    def finish(code, exit_status):
        raw = bytes(process.readAllStandardOutput())
        update(decode_result(code, raw) if exit_status == QProcess.ExitStatus.NormalExit
               else "unavailable")

    def failed(_error):
        update("unavailable")

    connect.clicked.connect(lambda: start(["connect", servers.currentData()]))
    disconnect.clicked.connect(lambda: start(["disconnect"]))
    inspect.clicked.connect(lambda: start(["status"]))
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
