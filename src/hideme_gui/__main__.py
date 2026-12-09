"""Unprivileged simulation UI and opt-in live diagnostics."""
import os
import sys

from .crash import install_crash_hook
from .mock import FREE_SERVERS
from .simulation import Scenario, SimulatedService
from .simulation_log import terminal_logger
from .workflow import PENDING, Stage, Workflow


def main():
    if os.geteuid() == 0:
        raise SystemExit("Do not run this GUI as root.")
    install_crash_hook()
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import (
        QApplication, QWidget, QVBoxLayout, QLabel, QComboBox, QPushButton,
    )

    # Strip our option before handing arguments to Qt.
    force_logs = "--simulation-logs" in sys.argv[1:]
    args = [sys.argv[0], *(arg for arg in sys.argv[1:] if arg not in ("--simulation-logs", "--live-check", "--live"))]
    logger = terminal_logger(enabled=True if force_logs else None)
    app = QApplication(args)
    if "--live" in sys.argv[1:]:
        from .live_ui import build_window
        window = build_window()
        window.show()
        return app.exec()
    if "--live-check" in sys.argv[1:]:
        from .live_check_ui import build_window
        window = build_window()
        window.show()
        return app.exec()
    workflow = Workflow(SimulatedService(), logger=logger)
    if logger:
        logger.info("Offline simulation ready; no real VPN protection")
    window = QWidget()
    window.setWindowTitle("hide.me GUI — Development")
    window.resize(440, 340)
    layout = QVBoxLayout(window)
    layout.addWidget(QLabel("hide.me — unofficial client"))
    layout.addWidget(QLabel("Mock mode • No real VPN protection"))
    status = QLabel()
    detail = QLabel()
    detail.setWordWrap(True)
    layout.addWidget(status)
    layout.addWidget(detail)
    layout.addWidget(QLabel("Server"))
    servers = QComboBox()
    for name, host in FREE_SERVERS:
        servers.addItem(name, host)
    layout.addWidget(servers)
    layout.addWidget(QLabel("Simulation scenario"))
    scenarios = QComboBox()
    for scenario in Scenario:
        scenarios.addItem(scenario.value, scenario.name)
    layout.addWidget(scenarios)
    button = QPushButton()
    layout.addWidget(button)
    layout.addStretch()

    def refresh():
        stage = workflow.stage
        status.setText("Simulated: " + stage.value)
        detail.setText(workflow.detail + "\nSimulated routing state: " + workflow.route_state)
        editable = stage in (Stage.IDLE, Stage.ERROR)
        servers.setEnabled(editable)
        scenarios.setEnabled(editable)
        button.setEnabled(stage not in (Stage.CLEANUP, Stage.VERIFY))
        button.setText({
            Stage.CONNECTED: "Simulate disconnect",
            Stage.RECOVERY: "Retry simulated cleanup",
            Stage.CLEANUP: "Cleaning up…",
            Stage.VERIFY: "Verifying cleanup…",
        }.get(stage, "Cancel simulation" if stage in PENDING else "Simulate connect"))

    def schedule(generation):
        def tick():
            if workflow.step(generation):
                refresh()
                if workflow.stage in PENDING:
                    schedule(generation)
        QTimer.singleShot(350, tick)

    def toggle():
        nonlocal workflow
        if workflow.stage in (Stage.IDLE, Stage.ERROR):
            # A new fake service for each independent test scenario. The
            # workflow object persists so its generation stays monotonic.
            selected = Scenario[scenarios.currentData()]
            workflow.service = SimulatedService(selected)
            if logger:
                logger.info("Scenario: %s", selected.name)
            generation = workflow.start(servers.currentData())
        else:
            generation = workflow.stop()
        refresh()
        if workflow.stage in PENDING:
            schedule(generation)

    button.clicked.connect(toggle)
    refresh()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
