"""Opt-in live diagnostics only; no tunnel mutations."""
import os

from .helper_client import PKEXEC_ERRORS
from .preflight_client import COMMAND, parse_reply, summary


def build_window():
    from PySide6.QtCore import QProcess, QTimer
    from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton

    from .dashboard import alpha_warning

    window = QWidget()
    window.setWindowTitle("hide.me GUI — Live preflight")
    window.resize(470, 390)
    layout = QVBoxLayout(window)
    layout.addWidget(alpha_warning())
    layout.addWidget(QLabel("Live diagnostics • Read only • No VPN protection"))
    status = QLabel("Run a preflight to inspect the actual system.")
    status.setWordWrap(True)
    layout.addWidget(status)
    button = QPushButton("Run live preflight")
    layout.addWidget(button)
    layout.addStretch()

    process = QProcess(window)
    process.setProgram(COMMAND[0])
    process.setArguments(list(COMMAND[1:]))
    process.setWorkingDirectory("/")
    process.setStandardInputFile(QProcess.nullDevice())
    process.setStandardErrorFile(QProcess.nullDevice())
    timer = QTimer(window)
    timer.setSingleShot(True)

    def finish(code, exit_status):
        timer.stop()
        button.setEnabled(True)
        raw = bytes(process.readAllStandardOutput())
        if exit_status == QProcess.ExitStatus.NormalExit and code in PKEXEC_ERRORS:
            status.setText(PKEXEC_ERRORS[code].value)
            return
        try:
            if code != 0 or exit_status != QProcess.ExitStatus.NormalExit:
                raise ValueError
            status.setText(summary(parse_reply(raw)))
        except (ValueError, RecursionError):
            status.setText("Preflight unavailable or invalid response.")

    def failed(_error):
        timer.stop()
        status.setText("Preflight helper unavailable or interrupted.")
        button.setEnabled(True)

    def start():
        if process.state() != QProcess.ProcessState.NotRunning:
            return
        if not os.path.isfile(COMMAND[1]):
            status.setText("Install the packaged preflight helper first.")
            return
        button.setEnabled(False)
        status.setText("Waiting for authorization and read-only checks…")
        timer.start(180000)
        process.start()

    def timeout():
        process.kill()
        status.setText("Preflight timed out.")

    process.finished.connect(finish)
    process.errorOccurred.connect(failed)
    timer.timeout.connect(timeout)
    button.clicked.connect(start)
    return window
