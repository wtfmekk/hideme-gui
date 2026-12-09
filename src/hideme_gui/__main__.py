"""Unprivileged mock-mode GUI scaffold."""
import os
import sys


def main():
    if os.geteuid() == 0:
        raise SystemExit('Do not run this GUI as root.')
    from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QLabel, QComboBox, QPushButton
    app = QApplication(sys.argv)
    window = QWidget()
    window.setWindowTitle('hide.me GUI — Development')
    window.resize(380, 280)
    layout = QVBoxLayout(window)
    layout.addWidget(QLabel('hide.me — unofficial client'))
    layout.addWidget(QLabel('Mock mode • No VPN connection'))
    servers = QComboBox()
    for name, host in [('Finland', 'free-fi'), ('France', 'free-fr'), ('Germany', 'free-de'), ('Netherlands', 'free-nl'), ('Switzerland', 'free-ch'), ('United Kingdom', 'free-uk'), ('United States', 'free-us')]:
        servers.addItem(name, host)
    layout.addWidget(servers)
    button = QPushButton('Connect (not implemented)')
    button.setEnabled(False)
    layout.addWidget(button)
    layout.addStretch()
    window.show()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
