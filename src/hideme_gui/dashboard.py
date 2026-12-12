"""Shared, unprivileged Qt presentation for simulation and experimental live UI.

No backend access, timers, privilege handling, network requests or persisted stats.
"""
from PySide6.QtCore import Qt, QSize, QRectF, QPointF, Signal, QSignalBlocker
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication, QWidget, QFrame, QLabel, QPushButton, QVBoxLayout, QHBoxLayout, QScrollArea,
    QListWidget, QListWidgetItem, QLineEdit, QAbstractItemView, QStyledItemDelegate, QStyle,
)

from .presentation import diagnostics
from .session_stats import Reading, format_rate, format_bytes, format_duration

COLORS = {"connected": "#54d6ad", "idle": "#8392a3",
          "pending": "#74b7f4", "warning": "#efb96c"}

STYLE = """
QWidget#vpnWindow, QWidget#dashboardBody { background: #13171d; color: #e6edf5; }
QWidget { color: #e6edf5; font-size: 13px; }
QDialog, QMessageBox { background: #13171d; }
QLabel { background: transparent; }
QLabel#brand { font-size: 20px; font-weight: 700; }
QLabel#community { background: #272e37; color: #bcc6d2; border-radius: 7px; padding: 3px 8px; font-size: 11px; }
QLabel#muted { color: #a9b5c4; font-size: 12px; }
QLabel#heroTitle { font-size: 21px; font-weight: 700; }
QLabel#statValue { font-size: 18px; font-weight: 700; }
QLabel#miniValue { font-size: 13px; font-weight: 600; }
QLabel#sectionTitle { font-size: 13px; font-weight: 600; color: #c6d0dc; }
QFrame#divider { background: #2a313b; min-height: 1px; max-height: 1px; }
QFrame#statCard, QFrame#detailsPanel { background: #1b222c; border: 1px solid #25303c; border-radius: 8px; }
QPushButton { background: #252e3a; border: 1px solid #303b49; border-radius: 7px; padding: 8px 12px; min-height: 23px; }
QPushButton:hover { background: #303d4c; }
QPushButton:focus, QLineEdit:focus, QListWidget:focus { border: 1px solid #75b6f3; }
QPushButton:disabled { color: #86919e; background: #20262e; border-color: #252c36; }
QPushButton[primary="true"] { font-weight: 600; background: #253b4a; border-color: #426579; }
QPushButton[primary="true"]:hover { background: #304d60; }
QPushButton[primary="true"]:disabled { background: #222c35; color: #86919e; border-color: #303b49; }
QPushButton#settingsButton { padding: 2px; min-height: 24px; min-width: 24px; font-size: 17px; }
QPushButton#detailsToggle { padding: 4px 9px; min-height: 20px; font-size: 11px; }
QLineEdit, QComboBox { background: #1b222c; border: 1px solid #303b49; border-radius: 6px; padding: 6px 9px; selection-background-color: #375b72; }
QComboBox QAbstractItemView { background: #1b222c; selection-background-color: #375b72; color: #e6edf5; }
QListWidget { background: transparent; border: 1px solid transparent; outline: none; }
QListWidget::item { background: transparent; }
QScrollArea { border: none; background: transparent; }
QScrollBar:vertical { background: #171d25; width: 9px; margin: 0; }
QScrollBar::handle:vertical { background: #465566; border-radius: 4px; min-height: 24px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""


def label(text="", role=None, wrap=False):
    result = QLabel(text)
    if role:
        result.setObjectName(role)
    result.setTextFormat(Qt.TextFormat.PlainText)
    result.setWordWrap(wrap)
    return result


def divider():
    frame = QFrame()
    frame.setObjectName("divider")
    return frame


def flag_icon(host):
    """Small, local painted country icons; no emoji font or downloaded assets."""
    pix = QPixmap(48, 32)
    pix.fill(QColor("#ffffff"))
    painter = QPainter(pix)
    def rect(x, y, w, h, color):
        painter.fillRect(x, y, w, h, QColor(color))
    def line(x1, y1, x2, y2, color, width):
        painter.setPen(QPen(QColor(color), width))
        painter.drawLine(x1, y1, x2, y2)
    if host == "free-fi":
        rect(13, 0, 7, 32, "#15468f")
        rect(0, 12, 48, 7, "#15468f")
    elif host == "free-fr":
        rect(0, 0, 16, 32, "#244b9e")
        rect(32, 0, 16, 32, "#e74749")
    elif host == "free-de":
        rect(0, 0, 48, 11, "#171717")
        rect(0, 11, 48, 10, "#d42e2e")
        rect(0, 21, 48, 11, "#f4c747")
    elif host == "free-nl":
        rect(0, 0, 48, 11, "#cb3d4b")
        rect(0, 21, 48, 11, "#254b95")
    elif host == "free-ch":
        rect(0, 0, 48, 32, "#dd373b")
        rect(20, 7, 8, 18, "#ffffff")
        rect(15, 12, 18, 8, "#ffffff")
    elif host == "free-uk":
        rect(0, 0, 48, 32, "#233e79")
        line(0, 0, 48, 32, "#ffffff", 7)
        line(0, 32, 48, 0, "#ffffff", 7)
        line(0, 0, 48, 32, "#ce3847", 3)
        line(0, 32, 48, 0, "#ce3847", 3)
        rect(19, 0, 10, 32, "#ffffff")
        rect(0, 11, 48, 10, "#ffffff")
        rect(21, 0, 6, 32, "#ce3847")
        rect(0, 13, 48, 6, "#ce3847")
    elif host == "free-us":
        for i in range(0, 13, 2):
            rect(0, round(i * 32 / 13), 48, round((i+1) * 32 / 13) - round(i * 32 / 13), "#bb3f4b")
        rect(0, 0, 21, 17, "#2c477c")
        for y in (2, 7, 12):
            for x in (2, 7, 12, 17):
                rect(x, y, 2, 2, "#ffffff")
    painter.end()
    return QIcon(pix)


ACTIVE_ROLE = int(Qt.ItemDataRole.UserRole) + 1


def small_icon(kind):
    pix = QPixmap(24, 24)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor("#74b7f4" if kind == "shield" else "#a9b5c4"), 1.7,
                       Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                       Qt.PenJoinStyle.RoundJoin))
    if kind == "shield":
        path = QPainterPath(QPointF(12, 2.5))
        path.lineTo(20, 6)
        path.lineTo(20, 12)
        path.cubicTo(20, 16, 16, 20, 12, 22)
        path.cubicTo(8, 20, 4, 16, 4, 12)
        path.lineTo(4, 6)
        path.closeSubpath()
        painter.drawPath(path)
    else:
        painter.drawEllipse(QRectF(4, 4, 12, 12))
        painter.drawLine(QPointF(14, 14), QPointF(21, 21))
    painter.end()
    return QIcon(pix)


class LocationDelegate(QStyledItemDelegate):
    """Paint status independently of Qt's disabled palette.

    The view remains disabled during operations; only its appearance is
    customised. No events or selection logic are overridden here.
    """
    def paint(self, painter, option, index):
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        active = bool(index.data(ACTIVE_ROLE))
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        focused = bool(option.state & QStyle.StateFlag.State_HasFocus)
        enabled = bool(option.state & QStyle.StateFlag.State_Enabled)
        fill = "#203d38" if active else "#293c50" if selected else "#293645" if hovered and enabled else "#1c2430"
        border = "#54d6ad" if active and focused else "#3e7a69" if active else "#74b7f4" if focused else "#4b6885" if selected else "#252e3a"
        rect = QRectF(option.rect).adjusted(1, 1, -1, -1)
        painter.setBrush(QColor(fill))
        painter.setPen(QPen(QColor(border), 1))
        painter.drawRoundedRect(rect, 6, 6)
        icon = index.data(Qt.ItemDataRole.DecorationRole)
        if isinstance(icon, QIcon):
            # Explicit Normal mode retains flag colours even when locked.
            flag = icon.pixmap(QSize(23, 16), QIcon.Mode.Normal)
            painter.drawPixmap(round(rect.left() + 10), round(rect.center().y() - 8), flag)
        painter.setFont(option.font)
        painter.setPen(QColor("#dce8e4" if active else "#e6edf5" if enabled else "#b2bdc9"))
        text = index.data(Qt.ItemDataRole.DisplayRole) or ""
        text_rect = rect.adjusted(42, 0, -32, 0)
        painter.drawText(text_rect, int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
                         option.fontMetrics.elidedText(text, Qt.TextElideMode.ElideRight, max(0, int(text_rect.width()))))
        x, y = rect.right() - 15, rect.center().y()
        if active:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#54d6ad"))
            painter.drawEllipse(QRectF(x-6, y-6, 12, 12))
            painter.setPen(QPen(QColor("#17372e"), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(QPointF(x-3, y), QPointF(x-1, y+2))
            painter.drawLine(QPointF(x-1, y+2), QPointF(x+3, y-2))
        elif enabled:
            painter.setPen(QPen(QColor("#8d9aab"), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(QPointF(x-2, y-4), QPointF(x+2, y))
            painter.drawLine(QPointF(x+2, y), QPointF(x-2, y+4))
        painter.restore()


class PowerMark(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(80, 80)
        self.tone = "idle"

    def set_tone(self, tone):
        self.tone = tone
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(80 / 90, 80 / 90)
        color = QColor(COLORS.get(self.tone, COLORS["warning"]))
        halo = QColor(color)
        halo.setAlpha(23)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(halo)
        painter.drawEllipse(QRectF(4, 4, 82, 82))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(color, 1.5))
        painter.drawEllipse(QRectF(13, 13, 64, 64))
        painter.setPen(QPen(color, 3.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(QRectF(29, 29, 32, 32), 128 * 16, 284 * 16)
        painter.drawLine(QPointF(45, 25), QPointF(45, 43))
        painter.end()


class ServerPicker(QWidget):
    """Fixed allowlisted rows with a QComboBox-like controller interface."""
    currentIndexChanged = Signal(int)

    def __init__(self, servers, default_index=0, *, live=True):
        super().__init__()
        self.entries = tuple(servers)
        self.active = None
        self.live = live
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search locations")
        self.search.setAccessibleName("Search free locations")
        self.search.addAction(small_icon("search"), QLineEdit.ActionPosition.LeadingPosition)
        layout.addWidget(self.search)
        self.list = QListWidget()
        self.list.setAccessibleName("Free VPN locations")
        self.list.setIconSize(QSize(23, 16))
        self.list.setSpacing(2)
        self.list.setItemDelegate(LocationDelegate(self.list))
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setFixedHeight(len(self.entries) * 34 + 6)
        self.list.setUniformItemSizes(True)
        layout.addWidget(self.list)
        self.items = []
        for name, host in self.entries:
            item = QListWidgetItem(flag_icon(host), name)
            item.setData(Qt.ItemDataRole.UserRole, host)
            item.setData(ACTIVE_ROLE, False)
            item.setSizeHint(QSize(0, 30))
            self.list.addItem(item)
            self.items.append(item)
        self.selection = label("", "muted", True)
        layout.addWidget(self.selection)
        self.list.currentRowChanged.connect(self._changed)
        self.search.textChanged.connect(self._filter)
        self.list.setCurrentRow(default_index)
        self._describe()

    def _changed(self, index):
        self._describe()
        self.currentIndexChanged.emit(index)

    def currentData(self):
        row = self.list.currentRow()
        return self.entries[row][1] if 0 <= row < len(self.entries) and not self.items[row].isHidden() else None

    def currentText(self):
        row = self.list.currentRow()
        return self.entries[row][0] if 0 <= row < len(self.entries) else ""

    def _describe(self):
        row = self.list.currentRow()
        hidden = 0 <= row < len(self.items) and self.items[row].isHidden()
        selected = self.currentText() or "—"
        selected += " (hidden by search)" if hidden else ""
        if self.active:
            prefix = "Requested: " if self.live else "Simulated: "
            detail = prefix + self.active + (" (exit unverified)" if self.live else "")
            if self.currentText() != self.active or hidden:
                detail += "  ·  Selected: " + selected
        else:
            detail = "Selected: " + selected
            if self.live:
                detail += "  ·  Requested: — (exit unverified)"
        self.selection.setText(detail)

    def _filter(self, query):
        query = query.strip().casefold()
        # Filtering must not silently choose a new connection target.
        previous = self.list.currentRow()
        with QSignalBlocker(self.list):
            for item, (name, host) in zip(self.items, self.entries):
                item.setHidden(query not in name.casefold() and query not in host.casefold())
            self.list.setCurrentRow(previous)
        self._describe()
        self.currentIndexChanged.emit(self.list.currentRow())

    def set_active(self, name):
        # Only supplied by the controller after its own identity checks.
        if name == self.active:
            return
        self.active = name
        for item, (country, _host) in zip(self.items, self.entries):
            active = country == name
            item.setData(ACTIVE_ROLE, active)
            item.setText(country)
            item.setData(Qt.ItemDataRole.AccessibleTextRole,
                         country + (" — requested location" if self.live else " — simulated location") if active else country)
        self._describe()
        self.list.viewport().update()


def alpha_warning():
    notice = label(
        "WARNING • Tested only on the developer’s machine.\n"
        "No independent testing for VPN leaks or connection interruptions. "
        "Do not rely on this build for sensitive traffic.",
        "alphaWarning", True)
    notice.setStyleSheet(
        "QLabel#alphaWarning { background: #402a0c; color: #ffe3a1; "
        "border: 2px solid #ffbc47; border-radius: 6px; padding: 7px; "
        "font-size: 13px; font-weight: 700; }")
    return notice


class Dashboard:
    def __init__(self, window, servers, *, live, default_index=0):
        window.setObjectName("vpnWindow")
        window.setStyleSheet(STYLE)
        window.resize(520, 860 if live else 780)
        window.setMinimumSize(360, 480)
        window.setMaximumWidth(580)
        outer = QVBoxLayout(window)
        outer.setContentsMargins(0, 0, 0, 0)
        if live:
            # Stay visible even when Details or the server list scrolls.
            self.alpha_notice = alpha_warning()
            outer.addWidget(self.alpha_notice)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(scroll)
        body = QWidget()
        body.setObjectName("dashboardBody")
        scroll.setWidget(body)
        self.layout = layout = QVBoxLayout(body)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(7)
        header = QHBoxLayout()
        shield = QLabel()
        shield.setPixmap(small_icon("shield").pixmap(QSize(20, 20)))
        header.addWidget(shield)
        header.addWidget(label("hide.me", "brand"))
        header.addWidget(label("Community client", "community"))
        header.addStretch()
        self.details_toggle = QPushButton("Details ▾")
        self.details_toggle.setObjectName("detailsToggle")
        self.details_toggle.setCheckable(True)
        header.addWidget(self.details_toggle)
        if live:
            self.settings_button = QPushButton("⚙")
            self.settings_button.setObjectName("settingsButton")
            self.settings_button.setAccessibleName("Settings")
            self.settings_button.setToolTip("Settings")
            header.addWidget(self.settings_button)
        layout.addLayout(header)
        layout.addWidget(divider())
        # Keep the simulation banner; live mode uses the pinned footer.
        self.mode_banner = None
        if not live:
            self.mode_banner = label("SIMULATION  •  No real VPN protection", "muted", True)
            self.mode_banner.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(self.mode_banner)
        self.tray = None
        self.power = PowerMark()
        layout.addWidget(self.power, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.title = label("Status unknown" if live else "Disconnected", "heroTitle")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.title)
        self.status = label("", "muted", True)
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status)
        self.actions = QHBoxLayout()
        self.actions.setSpacing(7)
        layout.addLayout(self.actions)
        self.action = label("", "muted", True)
        layout.addWidget(self.action)
        speeds = QHBoxLayout()
        self.values = {}
        for key, title in (("down", "Download"), ("up", "Upload")):
            card = QFrame()
            card.setObjectName("statCard")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(11, 7, 11, 7)
            card_layout.setSpacing(2)
            card_layout.addWidget(label(title, "muted"))
            value = label("—", "statValue")
            self.values[key] = value
            card_layout.addWidget(value)
            speeds.addWidget(card, 1)
        layout.addLayout(speeds)
        mini = QHBoxLayout()
        for key, title in (("duration", "Duration"), ("received", "Received"), ("sent", "Sent")):
            column = QVBoxLayout()
            column.setSpacing(2)
            column.addWidget(label(title, "muted"))
            value = label("—", "miniValue")
            self.values[key] = value
            column.addWidget(value)
            mini.addLayout(column, 1)
        layout.addLayout(mini)
        layout.addWidget(label("Free locations", "sectionTitle"))
        self.servers = ServerPicker(servers, default_index, live=live)
        layout.addWidget(self.servers)
        self.server_status = self.servers.selection
        self.details = QFrame()
        self.details.setObjectName("detailsPanel")
        self.details_layout = QVBoxLayout(self.details)
        self.details_layout.setContentsMargins(12, 10, 12, 10)
        self.details_layout.addWidget(label("Connection details" if live else "Simulation controls", "sectionTitle"))
        self.live = live
        self.preview = label("", "muted", True)
        self.details_layout.addWidget(self.preview)
        self.copy_button = QPushButton("Copy diagnostics")
        self.copy_button.setToolTip("Copy only the summary above to the clipboard")
        self.copy_button.clicked.connect(self._copy_diagnostics)
        self.details_layout.addWidget(self.copy_button)
        self.set_diagnostics()
        layout.addWidget(self.details)
        self.details.hide()
        self.details_toggle.toggled.connect(self._toggle_details)
        layout.addStretch(1)
        # Outside the scrolling area: caveats remain visible even when
        # Details is expanded or the window is short.
        footer_panel = QWidget()
        footer_panel.setObjectName("dashboardBody")
        footer_layout = QVBoxLayout(footer_panel)
        footer_layout.setContentsMargins(16, 0, 16, 12)
        footer_layout.setSpacing(7)
        footer_layout.addWidget(divider())
        footer = QHBoxLayout()
        self.footer_warning = label("Experimental · Protection unverified" if live else
                                    "Offline simulation · No VPN protection", "muted", True)
        self.footer_warning.setToolTip("Leak testing remains incomplete; do not rely on this for privacy."
                                       if live else "Simulation does not send VPN traffic.")
        footer.addWidget(self.footer_warning, 1)
        footer.addWidget(label("WireGuard" if live else "WireGuard (mock)", "muted"))
        footer_layout.addLayout(footer)
        outer.addWidget(footer_panel)
        self.set_reading(Reading())

    def set_diagnostics(self, **fields):
        summary = diagnostics(live=self.live, **fields)
        if summary != self.preview.text():
            self.preview.setText(summary)
            self.copy_button.setText("Copy diagnostics")

    def _copy_diagnostics(self):
        QApplication.clipboard().setText(self.preview.text())
        self.copy_button.setText("Copied · Copy again")

    def _toggle_details(self, checked):
        self.details.setVisible(checked)
        self.details_toggle.setText("Details ▴" if checked else "Details ▾")

    def enable_tray(self, window):
        from .tray import WindowTray
        self.tray = WindowTray(window, self.live, COLORS)

    def set_hero(self, title, tone):
        self.title.setText(title)
        self.title.setStyleSheet("color: " + COLORS.get(tone, COLORS["warning"]) + ";")
        self.power.set_tone(tone)
        if self.tray is not None:
            self.tray.update_status(title, tone)

    def set_reading(self, reading):
        for key, value in (
            ("down", format_rate(reading.down_bps)), ("up", format_rate(reading.up_bps)),
            ("duration", format_duration(reading.seconds)),
            ("received", format_bytes(reading.received)), ("sent", format_bytes(reading.sent)),
        ):
            self.values[key].setText(value)

    def set_requested(self, name):
        self.servers.set_active(name)


    def add_action(self, button, *, primary=False):
        button.setMinimumHeight(36)
        self.actions.addWidget(button, 1)
        self.primary(button, primary)

    @staticmethod
    def primary(button, primary):
        if button.property("primary") == primary:
            return
        button.setProperty("primary", primary)
        button.style().unpolish(button)
        button.style().polish(button)
        button.update()
