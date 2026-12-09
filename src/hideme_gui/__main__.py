"""Unprivileged mock-mode GUI; never connects to the real VPN."""
import os
import sys

from .backend import ConnectionState
from .crash import install_crash_hook
from .mock import FREE_SERVERS, MockBackend


def main():
    if os.geteuid() == 0:
        raise SystemExit("Do not run this GUI as root.")
    install_crash_hook()
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import (
        QApplication, QWidget, QVBoxLayout, QLabel, QComboBox, QPushButton,
    )

    app = QApplication(sys.argv)
    backend = MockBackend()
    window = QWidget()
    window.setWindowTitle("hide.me GUI — Development")
    window.resize(380, 280)
    layout = QVBoxLayout(window)
    layout.addWidget(QLabel("hide.me — unofficial client"))
    layout.addWidget(QLabel("Mock mode • No real VPN protection"))
    status = QLabel()
    layout.addWidget(status)
    servers = QComboBox()
    for name, host in FREE_SERVERS:
        servers.addItem(name, host)
    layout.addWidget(servers)
    button = QPushButton()
    layout.addWidget(button)
    layout.addStretch()

    def refresh():
        phase = backend.phase
        status.setText("Simulated status: " + phase.value)
        if backend.error:
            status.setText("Simulated error: " + backend.error.value)
        servers.setEnabled(phase in (ConnectionState.DISCONNECTED, ConnectionState.ERROR))
        button.setEnabled(phase != ConnectionState.DISCONNECTING)
        button.setText({
            ConnectionState.CONNECTING: "Cancel simulation",
            ConnectionState.CONNECTED: "Simulate disconnect",
            ConnectionState.DISCONNECTING: "Disconnecting…",
        }.get(phase, "Simulate connect"))

    def complete_connect(generation):
        backend.finish_connect(generation)
        refresh()

    def complete_disconnect(generation):
        backend.finish_disconnect(generation)
        refresh()

    def toggle():
        if backend.phase in (ConnectionState.CONNECTING, ConnectionState.CONNECTED):
            generation = backend.begin_disconnect()
            QTimer.singleShot(400, lambda: complete_disconnect(generation))
        else:
            generation = backend.begin_connect(servers.currentData())
            QTimer.singleShot(800, lambda: complete_connect(generation))
        refresh()

    button.clicked.connect(toggle)
    refresh()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
