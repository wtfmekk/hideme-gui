"""Experimental opt-in GUI; no automatic connect, polling or retry."""
import os
import sys

from .live_client import COMMAND, decode_result
from .live_protocol import SERVERS, MESSAGES


def build_window():
    from PySide6.QtCore import QProcess
    from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QComboBox, QPushButton, QMessageBox

    class Window(QWidget):
        def closeEvent(self, event):
            if process.state() != QProcess.ProcessState.NotRunning:
                event.ignore()
                status.setText("Operation in progress; wait for its result before closing.")
                return
            if last[0] not in ("stopped", "failed_clean"):
                answer = QMessageBox.question(self, "Close live controller?",
                    "A VPN connection may remain active. Close anyway? "
                    "Use hideme-gui-live disconnect to stop it later.")
                if answer != QMessageBox.StandardButton.Yes:
                    event.ignore()
                    return
            event.accept()

    window = Window()
    window.setWindowTitle("hide.me GUI — Experimental live")
    window.resize(460, 320)
    layout = QVBoxLayout(window)
    label = QLabel("EXPERIMENTAL • Leak and DNS tests pending. Do not rely on this for privacy.")
    label.setWordWrap(True)
    layout.addWidget(label)
    status = QLabel("State unknown. Check status before connecting.")
    status.setWordWrap(True)
    layout.addWidget(status)
    servers = QComboBox()
    for name, host in SERVERS:
        servers.addItem(name, host)
    servers.setCurrentIndex(len(SERVERS) - 1)
    layout.addWidget(servers)
    connect = QPushButton("Connect (live)")
    disconnect = QPushButton("Disconnect / recovery")
    inspect = QPushButton("Check status")
    for button in (connect, disconnect, inspect):
        layout.addWidget(button)
    layout.addStretch()

    process = QProcess(window)
    process.setProgram(COMMAND[0])
    process.setWorkingDirectory("/")
    process.setStandardInputFile(QProcess.nullDevice())
    process.setStandardErrorFile(QProcess.nullDevice())
    last = ["unavailable"]

    def update(code):
        last[0] = code
        status.setText(MESSAGES[code])
        if sys.stderr and sys.stderr.isatty():
            print("[LIVE] " + MESSAGES[code], file=sys.stderr, flush=True)
        connect.setEnabled(code in ("stopped", "failed_clean"))
        disconnect.setEnabled(True)
        inspect.setEnabled(True)
        servers.setEnabled(connect.isEnabled())

    def start(args):
        if process.state() != QProcess.ProcessState.NotRunning:
            return
        if not os.path.isfile(COMMAND[1]):
            update("unavailable")
            return
        for button in (connect, disconnect, inspect, servers):
            button.setEnabled(False)
        status.setText("Awaiting authorization / backend operation…")
        if sys.stderr and sys.stderr.isatty():
            print("[LIVE] " + args[0], file=sys.stderr, flush=True)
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
    connect.setEnabled(False)
    servers.setEnabled(False)
    return window
