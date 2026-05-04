from __future__ import annotations

from datetime import datetime, timedelta
import time
from typing import Any, Callable

from PyQt6.QtCore import QDate, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QAction, QIcon, QKeySequence
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QPlainTextEdit,
    QMenu,
    QHeaderView,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QStyle,
    QSystemTrayIcon,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .logic import SessionEngine, event_due
from .models import (
    ActivityLog,
    CustomEvent,
    PrayerTimeEntry,
    SessionLog,
    UserProfile,
    iso_now,
)
from .prayer import PrayerTimesService, prayer_due
from .resources import load_app_icon
from .storage import ProfileStore


def format_seconds(value: int) -> str:
    minutes, seconds = divmod(value, 60)
    return f"{minutes:02d}:{seconds:02d}"


def build_main_stylesheet(theme: str) -> str:
    dark = theme == "Dark"
    colors = {
        "window_bg": "#172127" if dark else "#f5f1e8",
        "panel_bg": "#22313a" if dark else "#fffaf2",
        "text": "#f0ede4" if dark else "#172127",
        "muted_text": "#bcc8cc" if dark else "#52636b",
        "accent": "#2c9c86" if dark else "#0f6c7a",
        "border": "#3d5560" if dark else "#d5c7ae",
        "input_bg": "#10171b" if dark else "#ffffff",
        "input_border": "#4f6872" if dark else "#d9d9d9",
        "tab_bg": "#22313a" if dark else "#efe5d5",
        "tab_selected_bg": "#2c9c86" if dark else "#0f6c7a",
        "tab_selected_text": "#102126" if dark else "#ffffff",
        "button_text": "#102126" if dark else "#ffffff",
    }
    return f"""
    QMainWindow, QWidget {{
        background: {colors["window_bg"]};
        color: {colors["text"]};
        font-family: "DejaVu Sans";
    }}
    QGroupBox {{
        border: 1px solid {colors["border"]};
        border-radius: 14px;
        margin-top: 12px;
        padding-top: 12px;
        background: {colors["panel_bg"]};
        font-weight: 600;
    }}
    QPushButton {{
        background: {colors["accent"]};
        color: {colors["button_text"]};
        border-radius: 10px;
        padding: 10px 14px;
    }}
    QListWidget, QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QDateEdit, QTableWidget {{
        background: {colors["input_bg"]};
        color: {colors["text"]};
        border: 1px solid {colors["input_border"]};
        border-radius: 8px;
        padding: 6px;
    }}
    QHeaderView::section {{
        background: {colors["panel_bg"]};
        color: {colors["text"]};
        border: 1px solid {colors["border"]};
        padding: 6px;
    }}
    QTabWidget::pane {{
        border: 1px solid {colors["border"]};
        border-radius: 14px;
        background: {colors["panel_bg"]};
    }}
    QTabBar::tab {{
        background: {colors["tab_bg"]};
        color: {colors["text"]};
        border: 1px solid {colors["border"]};
        border-bottom: none;
        padding: 10px 16px;
        border-top-left-radius: 10px;
        border-top-right-radius: 10px;
        margin-right: 4px;
    }}
    QTabBar::tab:selected {{
        background: {colors["tab_selected_bg"]};
        color: {colors["tab_selected_text"]};
    }}
    QLabel#HeroTitle, QLabel#SectionTitle {{
        color: {colors["text"]};
    }}
    QLabel#HeroSubtitle, QLabel#MutedLabel {{
        color: {colors["muted_text"]};
    }}
    QLabel#TimelineLabel {{
        color: {colors["accent"]};
    }}
    """


class CollapsibleCard(QWidget):
    def __init__(
        self,
        title: str,
        summary: str,
        details: list[str],
        index: int | None = None,
        selectable: bool = False,
        theme: str = "Light",
        action_icon: QIcon | None = None,
        action_tooltip: str = "",
        action_callback: Callable[[], None] | None = None,
    ) -> None:
        super().__init__()
        self.index = index
        self.selectable = selectable
        self.selected = False
        self.current_theme = theme
        self.apply_theme(theme)
        layout = QVBoxLayout(self)
        header = QHBoxLayout()
        title_label = QLabel(title)
        title_label.setObjectName("CardTitle")
        summary_label = QLabel(summary)
        summary_label.setObjectName("CardSummary")
        summary_label.setWordWrap(True)
        title_block = QVBoxLayout()
        title_block.addWidget(title_label)
        title_block.addWidget(summary_label)
        header.addLayout(title_block)
        header.addStretch()
        if action_icon is not None and action_callback is not None:
            self.action_button = QToolButton()
            self.action_button.setIcon(action_icon)
            self.action_button.setToolTip(action_tooltip)
            self.action_button.setAutoRaise(True)
            self.action_button.setFixedSize(26, 26)
            self.action_button.clicked.connect(action_callback)
            header.addWidget(self.action_button)
        else:
            self.action_button = None
        self.toggle_button = QToolButton()
        self.toggle_button.setText("More")
        self.toggle_button.clicked.connect(self.toggle_details)
        header.addWidget(self.toggle_button)
        if selectable:
            self.select_button = QPushButton("Select")
            header.addWidget(self.select_button)
        else:
            self.select_button = None
        layout.addLayout(header)
        self.details_label = QLabel("\n".join(details))
        self.details_label.setObjectName("CardDetails")
        self.details_label.setWordWrap(True)
        self.details_label.hide()
        layout.addWidget(self.details_label)

    def toggle_details(self) -> None:
        expanded = not self.details_label.isVisible()
        self.details_label.setVisible(expanded)
        self.toggle_button.setText("Less" if expanded else "More")

    def set_selected(self, selected: bool) -> None:
        self.selected = selected
        self.apply_theme(self.current_theme)

    def apply_theme(self, theme: str) -> None:
        self.current_theme = theme
        dark = theme == "Dark"
        background = "#22313a" if dark else "#fffaf2"
        border = "#2c9c86" if self.selected else ("#3d5560" if dark else "#d5c7ae")
        border_width = "2px" if self.selected else "1px"
        title = "#f0ede4" if dark else "#103c4a"
        text = "#d1dadc" if dark else "#34454d"
        accent = "#2c9c86" if dark else "#0f6c7a"
        button_text = "#102126" if dark else "#ffffff"
        self.setStyleSheet(
            f"""
            QWidget {{
                background: {background};
                border: {border_width} solid {border};
                border-radius: 12px;
            }}
            QLabel#CardTitle {{
                font-size: 17px;
                font-weight: 700;
                color: {title};
                border: none;
            }}
            QLabel#CardSummary, QLabel#CardDetails {{
                color: {text};
                border: none;
            }}
            QToolButton, QPushButton {{
                background: {accent};
                color: {button_text};
                border-radius: 8px;
                padding: 6px 10px;
            }}
            """
        )


class BreakOverlay(QWidget):
    break_completed = pyqtSignal()
    break_skipped = pyqtSignal(str)

    def __init__(self, stretch_suggestions: list[str]) -> None:
        super().__init__()
        self.skip_dialog_open = False
        self.allow_close = False
        self.setWindowTitle("Active Break")
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.setWindowFlag(Qt.WindowType.Tool, True)
        self.setWindowState(Qt.WindowState.WindowFullScreen)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setStyleSheet(
            """
            QWidget {
                background-color: rgba(10, 16, 25, 245);
                color: #f2f5f7;
                font-family: "DejaVu Sans";
            }
            QLabel#TimerLabel {
                font-size: 56px;
                font-weight: 700;
            }
            QLabel#HintLabel {
                font-size: 18px;
                color: #cad6db;
            }
            QPushButton {
                background: #1c7c54;
                color: white;
                border-radius: 10px;
                padding: 12px 18px;
                font-size: 16px;
            }
            QPushButton#SkipButton {
                background: #9f2a2a;
            }
            """
        )
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title = QLabel("Move now. Your body needs the break.")
        title.setStyleSheet("font-size: 28px; font-weight: 600;")
        self.timer_label = QLabel("10:00")
        self.timer_label.setObjectName("TimerLabel")
        self.hint_label = QLabel(
            "\n".join(f"• {item}" for item in stretch_suggestions[:4])
        )
        self.hint_label.setObjectName("HintLabel")
        self.hint_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        complete_button = QPushButton("End Break")
        complete_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        complete_button.clicked.connect(self.break_completed.emit)
        skip_button = QPushButton("Emergency Skip")
        skip_button.setObjectName("SkipButton")
        skip_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        skip_button.clicked.connect(self._request_skip)
        layout.addWidget(title)
        layout.addWidget(self.timer_label)
        layout.addWidget(self.hint_label)
        layout.addSpacing(16)
        layout.addWidget(complete_button)
        layout.addWidget(skip_button)

    def update_remaining(self, seconds: int) -> None:
        self.timer_label.setText(format_seconds(seconds))

    def _request_skip(self) -> None:
        if self.skip_dialog_open:
            return
        self.skip_dialog_open = True
        dialog = QDialog(self)
        dialog.setWindowTitle("Emergency Skip")
        dialog.setModal(True)
        dialog.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        dialog.setWindowFlag(Qt.WindowType.CustomizeWindowHint, True)
        dialog.setWindowFlag(Qt.WindowType.WindowTitleHint, True)
        layout = QVBoxLayout(dialog)
        label = QLabel("Reason for skipping the enforced break:")
        reason_input = QPlainTextEdit()
        reason_input.setPlaceholderText("Explain why you need to skip this break.")
        error_label = QLabel("")
        error_label.setStyleSheet("color: #ffb8b8;")
        confirm_button = QPushButton("Confirm Skip")
        cancel_button = QPushButton("Return to Break")
        buttons = QHBoxLayout()
        buttons.addWidget(confirm_button)
        buttons.addWidget(cancel_button)
        layout.addWidget(label)
        layout.addWidget(reason_input)
        layout.addWidget(error_label)
        layout.addLayout(buttons)

        def confirm_skip() -> None:
            reason = reason_input.toPlainText().strip()
            if not reason:
                error_label.setText("A reason is required to skip the break.")
                return
            dialog.accept()
            self.break_skipped.emit(reason)

        confirm_button.clicked.connect(confirm_skip)
        cancel_button.clicked.connect(dialog.reject)
        dialog.exec()
        self.skip_dialog_open = False
        self.raise_()
        self.activateWindow()

    def show_break(self) -> None:
        self.allow_close = False
        self.showFullScreen()
        self.raise_()
        self.activateWindow()
        self.setFocus(Qt.FocusReason.ActiveWindowFocusReason)

    def close_break(self) -> None:
        self.allow_close = True
        self.hide()

    def keyPressEvent(self, event) -> None:  # type: ignore[override]
        event.ignore()

    def keyReleaseEvent(self, event) -> None:  # type: ignore[override]
        event.ignore()

    def closeEvent(self, event) -> None:  # type: ignore[override]
        if self.allow_close:
            super().closeEvent(event)
            return
        event.ignore()


class AlertOverlay(QWidget):
    primary_clicked = pyqtSignal()
    secondary_clicked = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self.allow_close = False
        self.dismiss_mode = "buttons_only"
        self.dismiss_key = ""
        self.setWindowTitle("FocusFlow Alert")
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.setWindowFlag(Qt.WindowType.Tool, True)
        self.setWindowState(Qt.WindowState.WindowFullScreen)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setStyleSheet(
            """
            QWidget {
                background-color: rgba(26, 18, 12, 246);
                color: #fff7ef;
                font-family: "DejaVu Sans";
            }
            QLabel#AlertTitle {
                font-size: 42px;
                font-weight: 700;
            }
            QLabel#AlertMessage {
                font-size: 24px;
                color: #f6d6ad;
            }
            QLabel#AlertDetails {
                font-size: 18px;
                color: #e7e0d7;
            }
            QPushButton {
                background: #b85c38;
                color: white;
                border-radius: 10px;
                padding: 14px 22px;
                font-size: 18px;
                min-width: 220px;
            }
            """
        )
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(18)
        self.title_label = QLabel("")
        self.title_label.setObjectName("AlertTitle")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.message_label = QLabel("")
        self.message_label.setObjectName("AlertMessage")
        self.message_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.details_label = QLabel("")
        self.details_label.setObjectName("AlertDetails")
        self.details_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.details_label.setWordWrap(True)
        button_row = QHBoxLayout()
        self.primary_button = QPushButton("Acknowledge")
        self.primary_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.primary_button.clicked.connect(self.primary_clicked.emit)
        self.secondary_button = QPushButton("Dismiss")
        self.secondary_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.secondary_button.clicked.connect(self.secondary_clicked.emit)
        button_row.addWidget(self.primary_button)
        button_row.addWidget(self.secondary_button)
        layout.addWidget(self.title_label)
        layout.addWidget(self.message_label)
        layout.addWidget(self.details_label)
        layout.addSpacing(16)
        layout.addLayout(button_row)

    def show_alert(
        self,
        title: str,
        message: str,
        details: str = "",
        primary_button_text: str = "Acknowledge",
        secondary_button_text: str | None = None,
    ) -> None:
        self.title_label.setText(title)
        self.message_label.setText(message)
        self.details_label.setText(details)
        self.details_label.setVisible(bool(details))
        self.primary_button.setText(primary_button_text)
        self.secondary_button.setVisible(secondary_button_text is not None)
        if secondary_button_text is not None:
            self.secondary_button.setText(secondary_button_text)
        self.allow_close = False
        self.showFullScreen()
        self.raise_()
        self.activateWindow()
        self.setFocus(Qt.FocusReason.ActiveWindowFocusReason)

    def close_alert(self) -> None:
        self.allow_close = True
        self.hide()

    def set_dismiss_config(self, mode: str, key: str) -> None:
        self.dismiss_mode = mode
        self.dismiss_key = key.strip()

    def _matches_specific_key(self, event) -> bool:
        if not self.dismiss_key:
            return False
        pressed = event.text().strip()
        if pressed and pressed.casefold() == self.dismiss_key.casefold():
            return True
        if hasattr(event, "keyCombination"):
            sequence_text = QKeySequence(event.keyCombination()).toString()
            if sequence_text and sequence_text.casefold() == self.dismiss_key.casefold():
                return True
        return False

    def _trigger_keyboard_dismiss(self) -> None:
        if self.secondary_button.isVisible():
            self.secondary_clicked.emit()
            return
        self.primary_clicked.emit()

    def keyPressEvent(self, event) -> None:  # type: ignore[override]
        if self.dismiss_mode == "any_key":
            self._trigger_keyboard_dismiss()
            event.accept()
            return
        if self.dismiss_mode == "specific_key" and self._matches_specific_key(event):
            self._trigger_keyboard_dismiss()
            event.accept()
            return
        event.ignore()

    def keyReleaseEvent(self, event) -> None:  # type: ignore[override]
        event.ignore()

    def closeEvent(self, event) -> None:  # type: ignore[override]
        if self.allow_close:
            super().closeEvent(event)
            return
        event.ignore()


class EventDialog(QDialog):
    def __init__(
        self, parent: QWidget | None = None, event: CustomEvent | None = None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Custom Event")
        self.title_input = QLineEdit(event.title if event else "")
        self.date_input = QDateEdit()
        self.date_input.setCalendarPopup(True)
        self.date_input.setDisplayFormat("yyyy-MM-dd")
        self.date_input.setDate(
            QDate.fromString(event.event_date, "yyyy-MM-dd") if event and event.event_date else QDate.currentDate()
        )
        self.time_input = QLineEdit(event.time if event else "09:00")
        self.repeat_combo = QComboBox()
        self.repeat_combo.addItems(["none", "hourly", "daily", "weekly", "monthly", "yearly"])
        if event:
            self.repeat_combo.setCurrentText(event.repeat)
        self.description_input = QPlainTextEdit(event.description if event else "")
        self.sound_checkbox = QCheckBox("Enable sound")
        self.sound_checkbox.setChecked(event.sound_enabled if event else True)
        form = QFormLayout(self)
        form.addRow("Title", self.title_input)
        form.addRow("Date", self.date_input)
        form.addRow("Time (HH:MM)", self.time_input)
        form.addRow("Repeat", self.repeat_combo)
        form.addRow("Description", self.description_input)
        form.addRow("", self.sound_checkbox)
        save_button = QPushButton("Save")
        save_button.clicked.connect(self.accept)
        form.addRow("", save_button)

    def to_event(self) -> CustomEvent:
        return CustomEvent(
            title=self.title_input.text().strip() or "Untitled",
            time=self.time_input.text().strip() or "09:00",
            event_date=self.date_input.date().toString("yyyy-MM-dd"),
            repeat=self.repeat_combo.currentText(),
            description=self.description_input.toPlainText().strip(),
            sound_enabled=self.sound_checkbox.isChecked(),
            )


class SessionStartDialog(QDialog):
    def __init__(self, default_duration_minutes: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Start Session")
        self.session_type_input = QComboBox()
        self.session_type_input.setEditable(True)
        self.session_type_input.addItems(["General", "Deep Work", "Meetings", "Study", "Planning"])
        self.duration_input = QSpinBox()
        self.duration_input.setRange(15, 960)
        self.duration_input.setValue(default_duration_minutes)
        self.note_input = QPlainTextEdit()
        self.note_input.setPlaceholderText("Optional notes for this session.")
        form = QFormLayout(self)
        form.addRow("Session type", self.session_type_input)
        form.addRow("Session duration (minutes)", self.duration_input)
        form.addRow("Session note", self.note_input)
        button_row = QHBoxLayout()
        cancel_button = QPushButton("Cancel")
        cancel_button.clicked.connect(self.reject)
        start_button = QPushButton("Start")
        start_button.clicked.connect(self.accept)
        button_row.addWidget(cancel_button)
        button_row.addWidget(start_button)
        form.addRow("", button_row)

    def session_payload(self) -> dict[str, str | int]:
        return {
            "session_type": self.session_type_input.currentText().strip() or "General",
            "duration_minutes": self.duration_input.value(),
            "session_note": self.note_input.toPlainText().strip(),
        }


class SessionEndDialog(QDialog):
    def __init__(self, session_type: str, finished_automatically: bool, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("End Session Summary")
        heading = "Session finished automatically." if finished_automatically else "End the current session."
        self.summary_input = QPlainTextEdit()
        self.summary_input.setPlaceholderText("Add an optional summary, outcome, or handoff note for this session.")
        form = QFormLayout(self)
        form.addRow("Session type", QLabel(session_type or "General"))
        form.addRow("", QLabel(heading))
        form.addRow("Summary", self.summary_input)
        button_row = QHBoxLayout()
        cancel_button = QPushButton("Cancel" if not finished_automatically else "Skip")
        cancel_button.clicked.connect(self.reject)
        save_button = QPushButton("Save and Close")
        save_button.clicked.connect(self.accept)
        button_row.addWidget(cancel_button)
        button_row.addWidget(save_button)
        form.addRow("", button_row)

    def summary_text(self) -> str:
        return self.summary_input.toPlainText().strip()


class SessionDetailsDialog(QDialog):
    def __init__(self, session: SessionLog, details: list[str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Session Details")
        self.resize(520, 420)
        layout = QVBoxLayout(self)
        title = QLabel(f"{session.session_type} Session")
        title.setObjectName("SectionTitle")
        title.setStyleSheet("font-size: 22px; font-weight: 700;")
        layout.addWidget(title)
        for detail in details:
            label = QLabel(detail)
            label.setWordWrap(True)
            layout.addWidget(label)
        layout.addStretch()
        close_button = QPushButton("Close")
        close_button.clicked.connect(self.accept)
        layout.addWidget(close_button)


class DashboardMetricCard(QWidget):
    def __init__(self, title: str, accent: str) -> None:
        super().__init__()
        self.accent = accent
        self.apply_theme("Light")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(6)
        eyebrow = QLabel("TODAY")
        eyebrow.setObjectName("DashEyebrow")
        self.title_label = QLabel(title)
        self.title_label.setObjectName("DashTitle")
        self.value_label = QLabel("0")
        self.value_label.setObjectName("DashValue")
        self.helper_label = QLabel("")
        self.helper_label.setObjectName("DashBody")
        self.helper_label.setWordWrap(True)
        layout.addWidget(eyebrow)
        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)
        layout.addWidget(self.helper_label)

    def set_metric(self, value: str, helper_text: str = "") -> None:
        self.value_label.setText(value)
        self.helper_label.setText(helper_text)

    def apply_theme(self, theme: str) -> None:
        dark = theme == "Dark"
        start = "#102629" if dark else "#fffaf2"
        end = "#0f2022" if dark else "#f4ead7"
        border = "#16393c" if dark else "#d8c6a8"
        title = "#8cb6b8" if dark else "#103c4a"
        body = "#5f8b8d" if dark else "#34454d"
        self.setStyleSheet(
            f"""
            QWidget {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 {start}, stop:1 {end});
                border: 1px solid {border};
                border-radius: 14px;
            }}
            QLabel#DashEyebrow {{
                color: {self.accent};
                font-size: 11px;
                font-weight: 700;
                letter-spacing: 1px;
                border: none;
            }}
            QLabel#DashTitle {{
                color: {title};
                font-size: 12px;
                font-weight: 500;
                border: none;
            }}
            QLabel#DashValue {{
                color: {self.accent};
                font-size: 34px;
                font-weight: 700;
                border: none;
            }}
            QLabel#DashBody {{
                color: {body};
                font-size: 12px;
                border: none;
            }}
            """
        )


class DashboardInsightCard(QWidget):
    def __init__(self, title: str, accent: str) -> None:
        super().__init__()
        self.accent = accent
        self.apply_theme("Light")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(8)
        kicker = QLabel("INSIGHT")
        kicker.setObjectName("InsightKicker")
        title = QLabel(title)
        title.setObjectName("InsightTitle")
        self.body_label = QLabel("")
        self.body_label.setObjectName("InsightBody")
        self.body_label.setWordWrap(True)
        layout.addWidget(kicker)
        layout.addWidget(title)
        layout.addWidget(self.body_label)

    def set_body(self, text: str) -> None:
        self.body_label.setText(text)

    def apply_theme(self, theme: str) -> None:
        dark = theme == "Dark"
        start = "#0f2022" if dark else "#fffaf2"
        end = "#102629" if dark else "#f2e6d2"
        border = "#15363a" if dark else "#d8c6a8"
        title = "#eef8f6" if dark else "#103c4a"
        body = "#79a3a5" if dark else "#34454d"
        self.setStyleSheet(
            f"""
            QWidget {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 {start}, stop:1 {end});
                border: 1px solid {border};
                border-radius: 14px;
            }}
            QLabel#InsightKicker {{
                color: {self.accent};
                font-size: 11px;
                font-weight: 700;
                letter-spacing: 1px;
                border: none;
            }}
            QLabel#InsightTitle {{
                color: {title};
                font-size: 15px;
                font-weight: 700;
                border: none;
            }}
            QLabel#InsightBody {{
                color: {body};
                font-size: 12px;
                border: none;
            }}
            """
        )


class MainWindow(QMainWindow):
    def __init__(self, store: ProfileStore, prayer_service: PrayerTimesService) -> None:
        super().__init__()
        self.store = store
        self.profile = store.load()
        self.prayer_service = prayer_service
        self.engine = SessionEngine(self.profile)
        self.break_overlay = BreakOverlay(self.profile.preferences.stretch_suggestions)
        self.alert_overlay = AlertOverlay()
        self.pending_alerts: list[dict[str, Any]] = []
        self.current_alert: dict[str, Any] | None = None
        self.dashboard_dirty = True
        self.history_dirty = True
        self.selected_event_index: int | None = None
        self.selected_session_index: int | None = None
        self.selected_activity_index: int | None = None
        self.event_cards: list[CollapsibleCard] = []
        self.session_cards: list[CollapsibleCard] = []
        self.activity_cards: list[CollapsibleCard] = []
        self.break_overlay.break_completed.connect(lambda: self.on_break_completed(manual=True))
        self.break_overlay.break_skipped.connect(self.on_break_skipped)
        self.alert_overlay.primary_clicked.connect(self.on_alert_primary)
        self.alert_overlay.secondary_clicked.connect(self.on_alert_secondary)
        self.setWindowTitle("FocusFlow")
        self.resize(980, 720)
        self.setWindowIcon(load_app_icon())
        self._build_ui()
        self._build_tray()
        self._start_timer()
        self.refresh_prayer_times()
        self.sync_ui_from_profile()

    def _build_ui(self) -> None:
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setSpacing(18)

        self.hero_label = QLabel("FocusFlow")
        self.hero_label.setObjectName("HeroTitle")
        self.hero_label.setStyleSheet("font-size: 34px; font-weight: 700;")
        self.subtitle_label = QLabel(
            "Deep work, movement, hydration, and prayer reminders in one desktop companion."
        )
        self.subtitle_label.setObjectName("HeroSubtitle")
        self.subtitle_label.setStyleSheet("font-size: 15px;")
        top_row = QHBoxLayout()
        title_block = QVBoxLayout()
        title_block.addWidget(self.hero_label)
        title_block.addWidget(self.subtitle_label)
        top_row.addLayout(title_block)
        top_row.addStretch()
        self.fullscreen_button = QPushButton("Fullscreen")
        self.fullscreen_button.clicked.connect(self.enter_fullscreen)
        self.windowed_button = QPushButton("Windowed")
        self.windowed_button.clicked.connect(self.exit_fullscreen_mode)
        top_row.addWidget(self.fullscreen_button)
        top_row.addWidget(self.windowed_button)
        layout.addLayout(top_row)

        self.status_label = QLabel("Idle")
        self.status_label.setObjectName("SectionTitle")
        self.timeline_label = QLabel("00:00")
        self.timeline_label.setObjectName("TimelineLabel")
        self.timeline_label.setStyleSheet("font-size: 26px; font-weight: 600;")
        layout.addWidget(self.status_label)
        layout.addWidget(self.timeline_label)
        self.tabs = QTabWidget()
        self.dashboard_tab = self._build_dashboard_tab()
        self.work_tab = self._build_work_tab()
        self.settings_tab = self._build_settings_tab()
        self.history_tab = self._build_history_tab()
        self.tabs.addTab(self.dashboard_tab, "Dashboard")
        self.tabs.addTab(self.work_tab, "Work")
        self.tabs.addTab(self.settings_tab, "Settings")
        self.tabs.addTab(self.history_tab, "History")
        self.tabs.currentChanged.connect(self.on_tab_changed)
        self.tabs.setCurrentWidget(self.work_tab)
        layout.addWidget(self.tabs)
        self.setCentralWidget(root)
        self.apply_theme(self.profile.preferences.theme)

    def _build_dashboard_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(14)
        hero_group = QGroupBox("Focus Dashboard")
        hero_layout = QVBoxLayout(hero_group)
        hero_layout.setSpacing(4)
        hero_title = QLabel("See your work rhythm at a glance.")
        hero_title.setObjectName("SectionTitle")
        hero_title.setStyleSheet("font-size: 24px; font-weight: 700;")
        hero_subtitle = QLabel(
            "A calmer snapshot of focus, breaks, hydration, and prayer rhythm across your day."
        )
        hero_subtitle.setWordWrap(True)
        hero_subtitle.setObjectName("MutedLabel")
        hero_subtitle.setStyleSheet("font-size: 13px;")
        hero_layout.addWidget(hero_title)
        hero_layout.addWidget(hero_subtitle)
        layout.addWidget(hero_group)

        cards_grid = QGridLayout()
        cards_grid.setHorizontalSpacing(12)
        cards_grid.setVerticalSpacing(12)
        self.focus_metric_card = DashboardMetricCard("Focus Time", "#23c9a9")
        self.sessions_metric_card = DashboardMetricCard("Sessions", "#29c7a8")
        self.breaks_metric_card = DashboardMetricCard("Breaks", "#e1904a")
        self.water_metric_card = DashboardMetricCard("Water Doses", "#4ea2ff")
        cards_grid.addWidget(self.focus_metric_card, 0, 0)
        cards_grid.addWidget(self.sessions_metric_card, 0, 1)
        cards_grid.addWidget(self.breaks_metric_card, 0, 2)
        cards_grid.addWidget(self.water_metric_card, 0, 3)
        layout.addLayout(cards_grid)

        insights_grid = QGridLayout()
        insights_grid.setHorizontalSpacing(12)
        insights_grid.setVerticalSpacing(12)
        self.focus_insight_card = DashboardInsightCard("Focus Pattern", "#23c9a9")
        self.hydration_insight_card = DashboardInsightCard("Hydration Pattern", "#4ea2ff")
        self.break_insight_card = DashboardInsightCard("Recovery Pattern", "#e1904a")
        insights_grid.addWidget(self.focus_insight_card, 0, 0, 1, 2)
        insights_grid.addWidget(self.hydration_insight_card, 0, 2, 1, 2)
        insights_grid.addWidget(self.break_insight_card, 1, 0, 1, 4)
        layout.addLayout(insights_grid)
        layout.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(page)
        return scroll

    def _build_work_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        grid = QGridLayout()
        grid.addWidget(self._build_session_group(), 0, 0)
        grid.addWidget(self._build_events_group(), 0, 1)
        layout.addLayout(grid)
        self.prayer_list = QListWidget()
        layout.addWidget(QLabel("Today’s Prayer Times"))
        layout.addWidget(self.prayer_list)
        return page

    def _build_settings_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        grid = QGridLayout()
        grid.addWidget(self._build_profile_group(), 0, 0)
        grid.addWidget(self._build_preferences_group(), 0, 1)
        layout.addLayout(grid)
        layout.addStretch()
        return page

    def _build_history_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(12)
        session_header = QHBoxLayout()
        session_title = QLabel("Session History")
        session_title.setObjectName("SectionTitle")
        self.session_view_mode = QComboBox()
        self.session_view_mode.addItems(["Table View", "Card View"])
        self.session_view_mode.currentIndexChanged.connect(self._sync_history_view_modes)
        session_header.addWidget(session_title)
        session_header.addStretch()
        session_header.addWidget(self.session_view_mode)
        session_refresh_button = self._build_icon_button(
            self.style().standardIcon(QStyle.StandardPixmap.SP_BrowserReload),
            "Refresh session history",
            lambda: self.refresh_history_views(force=True),
        )
        session_header.addWidget(session_refresh_button)
        layout.addLayout(session_header)
        self.session_history_stack = QStackedWidget()
        self.session_history_table = QTableWidget(0, 8)
        self.session_history_table.setHorizontalHeaderLabels(
            [
                "Start",
                "End",
                "Session Duration",
                "Break Duration",
                "Active Duration",
                "Water Doses",
                "",
                "",
            ]
        )
        self.session_history_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.session_history_table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        self.session_history_table.horizontalHeader().setSectionResizeMode(7, QHeaderView.ResizeMode.ResizeToContents)
        self.session_history_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.session_history_table.itemSelectionChanged.connect(self._on_session_table_selection_changed)
        self.session_history_stack.addWidget(self.session_history_table)
        self.session_cards_container = QWidget()
        self.session_cards_layout = QVBoxLayout(self.session_cards_container)
        self.session_cards_layout.setSpacing(10)
        self.session_cards_layout.addStretch()
        session_scroll = QScrollArea()
        session_scroll.setWidgetResizable(True)
        session_scroll.setWidget(self.session_cards_container)
        self.session_history_stack.addWidget(session_scroll)
        layout.addWidget(self.session_history_stack)
        activity_header = QHBoxLayout()
        activity_title = QLabel("Activity History")
        activity_title.setObjectName("SectionTitle")
        self.activity_view_mode = QComboBox()
        self.activity_view_mode.addItems(["Table View", "Card View"])
        self.activity_view_mode.currentIndexChanged.connect(self._sync_history_view_modes)
        activity_header.addWidget(activity_title)
        activity_header.addStretch()
        activity_header.addWidget(self.activity_view_mode)
        clear_activity_button = self._build_icon_button(
            self.style().standardIcon(QStyle.StandardPixmap.SP_TrashIcon),
            "Clear all activity history",
            self.clear_activity_history,
        )
        activity_refresh_button = self._build_icon_button(
            self.style().standardIcon(QStyle.StandardPixmap.SP_BrowserReload),
            "Refresh activity history",
            lambda: self.refresh_history_views(force=True),
        )
        activity_header.addWidget(clear_activity_button)
        activity_header.addWidget(activity_refresh_button)
        layout.addLayout(activity_header)
        self.activity_history_stack = QStackedWidget()
        self.activity_history_table = QTableWidget(0, 5)
        self.activity_history_table.setHorizontalHeaderLabels(["Timestamp", "Category", "Title", "Details", ""])
        self.activity_history_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.activity_history_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.activity_history_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.activity_history_table.itemSelectionChanged.connect(self._on_activity_table_selection_changed)
        self.activity_history_stack.addWidget(self.activity_history_table)
        self.activity_cards_container = QWidget()
        self.activity_cards_layout = QVBoxLayout(self.activity_cards_container)
        self.activity_cards_layout.setSpacing(10)
        self.activity_cards_layout.addStretch()
        activity_scroll = QScrollArea()
        activity_scroll.setWidgetResizable(True)
        activity_scroll.setWidget(self.activity_cards_container)
        self.activity_history_stack.addWidget(activity_scroll)
        layout.addWidget(self.activity_history_stack)
        return page

    def _build_session_group(self) -> QGroupBox:
        group = QGroupBox("Session Control")
        layout = QVBoxLayout(group)
        self.start_button = QPushButton("Start Session")
        self.start_button.clicked.connect(self.start_session)
        self.manual_rest_button = QPushButton("Take Rest Now")
        self.manual_rest_button.clicked.connect(self.start_manual_rest)
        self.end_button = QPushButton("End Session")
        self.end_button.clicked.connect(self.end_session)
        self.log_water_button = QPushButton("Log Water")
        self.log_water_button.clicked.connect(lambda: self.record_water())
        self.refresh_prayer_button = QPushButton("Refresh Prayer Times")
        self.refresh_prayer_button.clicked.connect(self.refresh_prayer_times)
        layout.addWidget(self.start_button)
        layout.addWidget(self.manual_rest_button)
        layout.addWidget(self.end_button)
        layout.addWidget(self.log_water_button)
        layout.addWidget(self.refresh_prayer_button)
        return group

    def _build_profile_group(self) -> QGroupBox:
        group = QGroupBox("Profile")
        form = QFormLayout(group)
        self.username_input = QLineEdit()
        self.avatar_input = QLineEdit()
        self.bio_input = QPlainTextEdit()
        self.city_input = QLineEdit()
        self.country_input = QLineEdit()
        self.latitude_input = QLineEdit()
        self.longitude_input = QLineEdit()
        form.addRow("Username", self.username_input)
        form.addRow("Avatar path", self.avatar_input)
        form.addRow("Bio", self.bio_input)
        form.addRow("City", self.city_input)
        form.addRow("Country", self.country_input)
        form.addRow("Latitude", self.latitude_input)
        form.addRow("Longitude", self.longitude_input)
        save_button = QPushButton("Save Profile")
        save_button.clicked.connect(self.save_profile)
        form.addRow("", save_button)
        return group

    def _build_preferences_group(self) -> QGroupBox:
        group = QGroupBox("Settings")
        form = QFormLayout(group)
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Dark", "Light"])
        self.prayer_priority_combo = QComboBox()
        self.prayer_priority_combo.addItems(
            ["notify", "mute_during_work", "prioritize"]
        )
        self.reminder_delivery_combo = QComboBox()
        self.reminder_delivery_combo.addItems(["forced_popup", "notification"])
        self.reminder_delivery_combo.currentTextChanged.connect(self._update_popup_dismiss_controls)
        self.popup_dismiss_mode_combo = QComboBox()
        self.popup_dismiss_mode_combo.addItems(["buttons_only", "any_key", "specific_key"])
        self.popup_dismiss_mode_combo.currentTextChanged.connect(self._update_popup_dismiss_controls)
        self.popup_dismiss_key_input = QLineEdit()
        self.popup_dismiss_key_input.setPlaceholderText("Example: Esc or Enter")
        self.method_input = QLineEdit()
        self.session_duration_spin = QSpinBox()
        self.session_duration_spin.setRange(15, 720)
        self.work_spin = QSpinBox()
        self.work_spin.setRange(1, 240)
        self.break_spin = QSpinBox()
        self.break_spin.setRange(1, 60)
        self.hydration_interval_spin = QSpinBox()
        self.hydration_interval_spin.setRange(5, 240)
        self.hydration_volume_spin = QSpinBox()
        self.hydration_volume_spin.setRange(50, 1500)
        form.addRow("Theme", self.theme_combo)
        form.addRow("Prayer priority", self.prayer_priority_combo)
        form.addRow("Reminder delivery", self.reminder_delivery_combo)
        form.addRow("Popup dismiss mode", self.popup_dismiss_mode_combo)
        form.addRow("Popup dismiss key", self.popup_dismiss_key_input)
        form.addRow("Calculation method", self.method_input)
        form.addRow("Session duration (minutes)", self.session_duration_spin)
        form.addRow("Active time (minutes)", self.work_spin)
        form.addRow("Rest time (minutes)", self.break_spin)
        form.addRow("Hydration interval (minutes)", self.hydration_interval_spin)
        form.addRow("Hydration volume (ml)", self.hydration_volume_spin)
        button_row = QHBoxLayout()
        reset_button = QPushButton("Reset Durations")
        reset_button.clicked.connect(self.reset_duration_defaults)
        save_button = QPushButton("Save Settings")
        save_button.clicked.connect(self.save_preferences)
        button_row.addWidget(reset_button)
        button_row.addWidget(save_button)
        form.addRow("", button_row)
        return group

    def _build_events_group(self) -> QGroupBox:
        group = QGroupBox("Custom Events")
        layout = QVBoxLayout(group)
        self.event_view_mode = QComboBox()
        self.event_view_mode.addItems(["Table View", "Card View"])
        self.event_view_mode.currentIndexChanged.connect(self._sync_event_view_mode)
        layout.addWidget(self.event_view_mode)
        self.events_stack = QStackedWidget()
        self.events_table = QTableWidget(0, 5)
        self.events_table.setHorizontalHeaderLabels(["Title", "Date", "Time", "Repeat", "Description"])
        self.events_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.events_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.events_table.itemSelectionChanged.connect(self._on_event_table_selection_changed)
        self.events_stack.addWidget(self.events_table)
        self.event_cards_container = QWidget()
        self.event_cards_layout = QVBoxLayout(self.event_cards_container)
        self.event_cards_layout.setSpacing(10)
        self.event_cards_layout.addStretch()
        event_scroll = QScrollArea()
        event_scroll.setWidgetResizable(True)
        event_scroll.setWidget(self.event_cards_container)
        self.events_stack.addWidget(event_scroll)
        layout.addWidget(self.events_stack)
        button_row = QHBoxLayout()
        add_button = QPushButton("Add Event")
        add_button.clicked.connect(self.add_event)
        edit_button = QPushButton("Edit Selected")
        edit_button.clicked.connect(self.edit_selected_event)
        remove_button = QPushButton("Remove Selected")
        remove_button.clicked.connect(self.remove_selected_event)
        button_row.addWidget(add_button)
        button_row.addWidget(edit_button)
        button_row.addWidget(remove_button)
        layout.addLayout(button_row)
        return group

    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(self)
        icon = load_app_icon()
        self.tray.setIcon(icon)
        menu = QMenu(self)
        show_action = QAction("Show", self)
        show_action.triggered.connect(self.showNormal)
        start_action = QAction("Start Session", self)
        start_action.triggered.connect(self.start_session)
        manual_rest_action = QAction("Take Rest Now", self)
        manual_rest_action.triggered.connect(self.start_manual_rest)
        end_action = QAction("End Session", self)
        end_action.triggered.connect(self.end_session)
        exit_tray_action = QAction("Exit Tray", self)
        exit_tray_action.triggered.connect(self.exit_tray_mode)
        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(QApplication.instance().quit)
        menu.addAction(show_action)
        menu.addAction(start_action)
        menu.addAction(manual_rest_action)
        menu.addAction(end_action)
        menu.addAction(exit_tray_action)
        menu.addAction(quit_action)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _start_timer(self) -> None:
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.on_tick)
        self.timer.start(1000)

    def sync_ui_from_profile(self) -> None:
        self.username_input.setText(self.profile.identity.username)
        self.avatar_input.setText(self.profile.identity.avatar_path)
        self.bio_input.setPlainText(self.profile.identity.bio)
        self.city_input.setText(self.profile.location.city)
        self.country_input.setText(self.profile.location.country)
        self.latitude_input.setText(
            ""
            if self.profile.location.latitude is None
            else str(self.profile.location.latitude)
        )
        self.longitude_input.setText(
            ""
            if self.profile.location.longitude is None
            else str(self.profile.location.longitude)
        )
        self.theme_combo.setCurrentText(self.profile.preferences.theme)
        self.prayer_priority_combo.setCurrentText(
            self.profile.preferences.prayer_priority
        )
        self.reminder_delivery_combo.setCurrentText(
            self.profile.preferences.reminder_delivery
        )
        self.popup_dismiss_mode_combo.setCurrentText(
            self.profile.preferences.popup_dismiss_mode
        )
        self.popup_dismiss_key_input.setText(
            self.profile.preferences.popup_dismiss_key
        )
        self._update_popup_dismiss_controls()
        self.method_input.setText(self.profile.preferences.prayer_calculation_method)
        self.session_duration_spin.setValue(
            self.profile.preferences.session_duration_minutes
        )
        self.work_spin.setValue(self.profile.preferences.work_duration_minutes)
        self.break_spin.setValue(self.profile.preferences.break_duration_minutes)
        self.hydration_interval_spin.setValue(
            self.profile.preferences.hydration_interval_minutes
        )
        self.hydration_volume_spin.setValue(
            self.profile.preferences.hydration_volume_ml
        )
        self.alert_overlay.set_dismiss_config(
            self.profile.preferences.popup_dismiss_mode,
            self.profile.preferences.popup_dismiss_key,
        )
        self.apply_theme(self.profile.preferences.theme)
        self.refresh_event_views()
        self.history_dirty = True
        self.refresh_history_views(force=True)
        self.update_session_controls()

    def _event_text(self, event: CustomEvent) -> str:
        repeat_suffix = "" if event.repeat == "none" else f" ({event.repeat})"
        return f"{event.event_date} {event.time} - {event.title}{repeat_suffix}"

    def save_profile(self) -> None:
        self.profile.identity.username = (
            self.username_input.text().strip() or "Freelancer"
        )
        self.profile.identity.avatar_path = self.avatar_input.text().strip()
        self.profile.identity.bio = self.bio_input.toPlainText().strip()
        self.profile.location.city = self.city_input.text().strip() or "Cairo"
        self.profile.location.country = self.country_input.text().strip() or "Egypt"
        self.profile.location.latitude = self._parse_optional_float(
            self.latitude_input.text()
        )
        self.profile.location.longitude = self._parse_optional_float(
            self.longitude_input.text()
        )
        self.persist("Profile saved.")

    def save_preferences(self) -> None:
        prefs = self.profile.preferences
        hydration_interval_changed = (
            prefs.hydration_interval_minutes != self.hydration_interval_spin.value()
        )
        prefs.theme = self.theme_combo.currentText()
        prefs.prayer_priority = self.prayer_priority_combo.currentText()
        prefs.reminder_delivery = self.reminder_delivery_combo.currentText()
        prefs.popup_dismiss_mode = self.popup_dismiss_mode_combo.currentText()
        prefs.popup_dismiss_key = self.popup_dismiss_key_input.text().strip()
        prefs.prayer_calculation_method = self.method_input.text().strip() or "5"
        prefs.session_duration_minutes = self.session_duration_spin.value()
        prefs.work_duration_minutes = self.work_spin.value()
        prefs.break_duration_minutes = self.break_spin.value()
        prefs.hydration_interval_minutes = self.hydration_interval_spin.value()
        prefs.hydration_volume_ml = self.hydration_volume_spin.value()
        self.apply_theme(prefs.theme)
        self.alert_overlay.set_dismiss_config(
            prefs.popup_dismiss_mode,
            prefs.popup_dismiss_key,
        )
        if hydration_interval_changed:
            self.engine.reset_hydration_timer()
        self.persist("Settings saved.")

    def apply_theme(self, theme: str) -> None:
        self.setStyleSheet(build_main_stylesheet(theme))
        self.focus_metric_card.apply_theme(theme)
        self.sessions_metric_card.apply_theme(theme)
        self.breaks_metric_card.apply_theme(theme)
        self.water_metric_card.apply_theme(theme)
        self.focus_insight_card.apply_theme(theme)
        self.break_insight_card.apply_theme(theme)
        self.hydration_insight_card.apply_theme(theme)
        self.refresh_event_views()
        self.refresh_history_views(force=True)

    def _update_popup_dismiss_controls(self, _value: str = "") -> None:
        popup_enabled = self.reminder_delivery_combo.currentText() == "forced_popup"
        self.popup_dismiss_mode_combo.setEnabled(popup_enabled)
        key_enabled = popup_enabled and self.popup_dismiss_mode_combo.currentText() == "specific_key"
        self.popup_dismiss_key_input.setEnabled(key_enabled)

    def _build_icon_button(
        self,
        icon: QIcon,
        tooltip: str,
        callback: Callable[[], None],
    ) -> QToolButton:
        button = QToolButton()
        button.setIcon(icon)
        button.setToolTip(tooltip)
        button.setAutoRaise(True)
        button.setFixedSize(28, 28)
        button.clicked.connect(callback)
        return button

    def use_forced_popup_reminders(self) -> bool:
        return self.profile.preferences.reminder_delivery == "forced_popup"

    def notify_tray(self, title: str, message: str) -> None:
        if hasattr(self, "tray") and self.tray.isVisible():
            self.tray.showMessage(title, message)

    def reset_duration_defaults(self) -> None:
        self.session_duration_spin.setValue(480)
        self.work_spin.setValue(52)
        self.break_spin.setValue(10)
        self.hydration_interval_spin.setValue(45)
        self.status_label.setText("Duration defaults restored. Save to apply.")

    def add_event(self) -> None:
        dialog = EventDialog(self)
        if dialog.exec():
            event = dialog.to_event()
            self.profile.custom_events.append(event)
            self.persist("Event added.")

    def remove_selected_event(self) -> None:
        current_row = self.selected_event_index
        if current_row is None or current_row < 0 or current_row >= len(self.profile.custom_events):
            return
        self.profile.custom_events.pop(current_row)
        self.selected_event_index = None
        self.persist("Event removed.")

    def edit_selected_event(self) -> None:
        current_row = self.selected_event_index
        if current_row is None or current_row < 0 or current_row >= len(self.profile.custom_events):
            self.status_label.setText("Select an event to edit.")
            return
        current_event = self.profile.custom_events[current_row]
        dialog = EventDialog(self, current_event)
        if dialog.exec():
            self.profile.custom_events[current_row] = dialog.to_event()
            self.persist("Event updated.")

    def delete_selected_session(self) -> None:
        self.delete_session_at_index(self.selected_session_index)

    def delete_session_at_index(self, current_index: int | None) -> None:
        if current_index is None or current_index < 0 or current_index >= len(self.profile.session_history):
            self.status_label.setText("Select a session to delete.")
            return
        session = self.profile.session_history[current_index]
        if session.status == "in_progress":
            self.status_label.setText("End the active session before deleting it.")
            return
        answer = QMessageBox.question(
            self,
            "Delete Session",
            "Delete the selected session from history?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.profile.session_history.pop(current_index)
        self.selected_session_index = None
        self.persist("Session deleted.")

    def delete_selected_activity(self) -> None:
        self.delete_activity_at_index(self.selected_activity_index)

    def delete_activity_at_index(self, current_index: int | None) -> None:
        if current_index is None or current_index < 0 or current_index >= len(self.profile.activity_history):
            self.status_label.setText("Select an activity log to delete.")
            return
        answer = QMessageBox.question(
            self,
            "Delete Activity Log",
            "Delete the selected activity log?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.profile.activity_history.pop(current_index)
        self.selected_activity_index = None
        self.persist("Activity log deleted.")

    def clear_activity_history(self) -> None:
        if not self.profile.activity_history:
            self.status_label.setText("Activity history is already empty.")
            return
        answer = QMessageBox.question(
            self,
            "Clear Activity History",
            "Clear all activity history entries?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.profile.activity_history.clear()
        self.selected_activity_index = None
        self.persist("Activity history cleared.")

    def show_session_details(self, session_index: int) -> None:
        if session_index < 0 or session_index >= len(self.profile.session_history):
            self.status_label.setText("Session details are not available.")
            return
        session = self.profile.session_history[session_index]
        dialog = SessionDetailsDialog(session, self._session_details_lines(session), self)
        dialog.exec()

    def start_session(self) -> None:
        dialog = SessionStartDialog(
            self.profile.preferences.session_duration_minutes,
            self,
        )
        if not dialog.exec():
            return
        payload = dialog.session_payload()
        try:
            self.engine.start_session(
                duration_minutes=int(payload["duration_minutes"]),
                session_type=str(payload["session_type"]),
                session_note=str(payload["session_note"]),
            )
        except RuntimeError as exc:
            self.status_label.setText(str(exc))
            return
        details = (
            f"Type: {payload['session_type']} | "
            f"Duration: {payload['duration_minutes']} minutes"
        )
        note = str(payload["session_note"])
        if note:
            details = f"{details} | Note: {note}"
        self.record_activity(
            "session",
            "Session started",
            details,
        )
        self.persist("Session started.")
        self.status_label.setText("Work session running")
        self.update_session_controls()

    def end_session(self) -> None:
        current_session = self.engine.current_session()
        if current_session is None:
            self.status_label.setText("No active session to end.")
            return
        dialog = SessionEndDialog(current_session.session_type, finished_automatically=False, parent=self)
        if not dialog.exec():
            return
        summary = dialog.summary_text()
        try:
            self.engine.end_session(summary=summary)
        except RuntimeError as exc:
            self.status_label.setText(str(exc))
            return
        self.break_overlay.close_break()
        details = "The active session was ended manually."
        if summary:
            details = f"{details} Summary: {summary}"
        self.record_activity("session", "Session ended", details)
        self.persist("Session ended.")
        self.update_session_controls()

    def start_manual_rest(self) -> None:
        try:
            self.engine.start_break()
        except RuntimeError as exc:
            self.status_label.setText(str(exc))
            return
        break_countdown = self.engine.countdown()
        self.break_overlay.update_remaining(break_countdown.remaining_seconds)
        if self.use_forced_popup_reminders():
            self.break_overlay.show_break()
        else:
            self.notify_tray("FocusFlow Break", "Manual break started. The timer is running in the background.")
        self.record_activity(
            "break",
            "Manual rest started",
            "The user manually started a rest period and the active timer was reset for the next work block.",
        )
        self.persist("Manual rest started.")
        self.status_label.setText("Manual rest started")
        self.update_session_controls()

    def on_break_completed(self, manual: bool = False) -> None:
        self.break_overlay.close_break()
        self.engine.complete_break()
        self.record_activity(
            "break",
            "Break completed manually" if manual else "Break completed automatically",
            "The active break was ended by the user."
            if manual
            else "The active break countdown reached zero.",
        )
        self.record_activity(
            "session",
            "Active period restarted",
            "The current session continued with a new active period after the break.",
        )
        self.persist("Break completed. Active period restarted.")
        self.status_label.setText("Break completed. Session continues.")
        self.update_session_controls()
        self.show_next_alert()

    def on_break_skipped(self, reason: str) -> None:
        self.break_overlay.close_break()
        self.engine.skip_break(reason)
        self.record_activity("break", "Break skipped", reason)
        self.record_activity(
            "session",
            "Active period restarted",
            "The current session continued after the break was skipped.",
        )
        self.persist("Break skipped and logged. Session continues.")
        self.status_label.setText("Break skipped. Session continues.")
        self.update_session_controls()
        self.show_next_alert()

    def record_water(self, volume: int | None = None) -> None:
        self.engine.mark_hydration(volume)
        latest = self.profile.hydration_history[-1]
        self.record_activity(
            "hydration", "Water intake logged", f"{latest.volume_ml} ml"
        )
        self.persist("Water intake logged.")

    def refresh_prayer_times(self) -> None:
        try:
            prayers = self.prayer_service.fetch_for_today(self.profile)
        except Exception as exc:
            self.status_label.setText(f"Prayer refresh failed: {exc}")
            return
        self.prayer_list.clear()
        for prayer in prayers:
            self.prayer_list.addItem(f"{prayer.name}: {prayer.time}")
        self.record_activity(
            "prayer", "Prayer times refreshed", f"Loaded {len(prayers)} prayer times."
        )
        self.persist("Prayer times refreshed.")

    def on_tick(self) -> None:
        action = self.engine.tick()
        countdown = self.engine.countdown()
        session_remaining = self.engine.session_time_remaining()
        self.timeline_label.setText(
            f"{countdown.label}: {format_seconds(countdown.remaining_seconds)} | Session left: {format_seconds(session_remaining)}"
            if self.engine.session_active()
            else f"{countdown.label}: {format_seconds(countdown.remaining_seconds)}"
        )
        if self.engine.mode == "break":
            self.break_overlay.update_remaining(countdown.remaining_seconds)
        if self.engine.hydration_due():
            self.engine.last_hydration_prompt = time.monotonic()
            self.engine.register_hydration_reminder()
            self.enqueue_alert(
                "hydration",
                "Hydration Reminder",
                f"Drink {self.profile.preferences.hydration_volume_ml} ml of water now.",
                "Hydration keeps your focus stable during deep work.",
            )
        if action == "session_complete":
            self.on_session_completed()
        elif action == "start_break":
            self.engine.start_break()
            break_countdown = self.engine.countdown()
            self.break_overlay.update_remaining(break_countdown.remaining_seconds)
            break_details = "Movement break overlay opened."
            if self.use_forced_popup_reminders():
                self.break_overlay.show_break()
            else:
                self.notify_tray("FocusFlow Break", "Break started. The timer is running in the background.")
                break_details = "Break notification sent and the timer is running in the background."
            self.record_activity(
                "break", "Break started", break_details
            )
            self.update_session_controls()
        elif action == "break_complete":
            self.on_break_completed(manual=False)
        self._check_custom_events()
        self._check_prayers()
        self.show_next_alert()

    def _check_custom_events(self) -> None:
        now = datetime.now()
        for event in self.profile.custom_events:
            if event_due(event, now):
                self.enqueue_alert(
                    "event",
                    event.title,
                    f"Scheduled for {event.event_date} {event.time}",
                    event.description or "Custom event reminder.",
                )
                event.last_triggered_at = now.replace(second=0, microsecond=0).isoformat(timespec="minutes")
                self.record_activity(
                    "event", f"Event triggered: {event.title}", event.description
                )
                self.persist()

    def _check_prayers(self) -> None:
        now = datetime.now()
        prayers = self.profile.prayer_cache.get(now.date().isoformat(), [])
        for prayer in prayers:
            if prayer_due(prayer, now):
                priority = self.profile.preferences.prayer_priority
                if self.engine.mode == "working" and priority == "mute_during_work":
                    continue
                self.enqueue_alert(
                    "prayer",
                    "Prayer Reminder",
                    f"{prayer.name} is due now.",
                    f"Scheduled prayer time: {prayer.time}",
                )
                prayer.notified = True
                self.record_activity(
                    "prayer", f"Prayer due: {prayer.name}", prayer.time
                )
                self.persist()

    def persist(self, status: str | None = None) -> None:
        self.store.save(self.profile)
        self.dashboard_dirty = True
        self.history_dirty = True
        self.refresh_event_views()
        if self.tabs.currentWidget() is self.history_tab:
            self.refresh_history_views(force=True)
        if self.tabs.currentWidget() is self.dashboard_tab:
            self.refresh_dashboard(force=True)
        if status:
            self.status_label.setText(status)

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.showNormal()
            self.raise_()
            self.activateWindow()

    def exit_tray_mode(self) -> None:
        self.tray.hide()
        self.showNormal()

    def enter_fullscreen(self) -> None:
        self.showFullScreen()

    def exit_fullscreen_mode(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def enqueue_alert(
        self, category: str, title: str, message: str, details: str = ""
    ) -> None:
        if not self.use_forced_popup_reminders():
            notification_message = message if not details else f"{message} {details}"
            self.notify_tray(title, notification_message)
            return
        self.pending_alerts.append(
            {
                "category": category,
                "title": title,
                "message": message,
                "details": details,
            }
        )

    def show_next_alert(self) -> None:
        if not self.use_forced_popup_reminders():
            return
        if self.current_alert is not None or self.break_overlay.isVisible():
            return
        if not self.pending_alerts:
            return
        self.current_alert = self.pending_alerts.pop(0)
        category = self.current_alert["category"]
        if category == "hydration":
            self.alert_overlay.show_alert(
                self.current_alert["title"],
                self.current_alert["message"],
                self.current_alert["details"],
                primary_button_text="Drank Water",
                secondary_button_text="Did Not Drink",
            )
        else:
            self.alert_overlay.show_alert(
                self.current_alert["title"],
                self.current_alert["message"],
                self.current_alert["details"],
                primary_button_text="Acknowledge",
                secondary_button_text=None,
            )

    def on_alert_primary(self) -> None:
        if self.current_alert and self.current_alert["category"] == "hydration":
            self.record_water()
            self.record_activity(
                "hydration",
                "Hydration reminder confirmed",
                f"User drank {self.profile.preferences.hydration_volume_ml} ml.",
            )
            self.persist("Hydration confirmed.")
        self.alert_overlay.close_alert()
        self.current_alert = None
        self.show_next_alert()

    def on_alert_secondary(self) -> None:
        if self.current_alert and self.current_alert["category"] == "hydration":
            self.record_activity(
                "hydration",
                "Hydration reminder declined",
                "User indicated they did not drink water.",
            )
            self.persist("Hydration skipped.")
        self.alert_overlay.close_alert()
        self.current_alert = None
        self.show_next_alert()

    def record_activity(self, category: str, title: str, details: str = "") -> None:
        self.profile.activity_history.append(
            ActivityLog(
                timestamp=iso_now(),
                category=category,
                title=title,
                details=details,
            )
        )

    def refresh_history_views(self, force: bool = False) -> None:
        if not force and not self.history_dirty:
            return
        self._populate_session_history_table()
        self._populate_activity_history_table()
        self._populate_session_cards()
        self._populate_activity_cards()
        self.history_dirty = False

    def on_tab_changed(self, index: int) -> None:
        if self.tabs.widget(index) is self.history_tab:
            self.refresh_history_views(force=True)
        if self.tabs.widget(index) is self.dashboard_tab:
            self.refresh_dashboard(force=True)

    def _format_session_history(self, session: SessionLog) -> str:
        ended_at = session.ended_at or "In progress"
        return (
            f"start: {session.started_at} | end: {ended_at} | "
            f"type: {session.session_type} | "
            f"actual duration: {format_seconds(self._session_actual_duration_seconds(session))} | "
            f"active periods: {session.number_of_active_periods} | "
            f"breaks: {session.number_of_breaks} | "
            f"total break: {format_seconds(session.total_break_period_seconds)} | "
            f"active duration: {format_seconds(self._session_active_duration_seconds(session))} | "
            f"hydration reminders: {session.number_of_hydration_reminders} | "
            f"water doses: {session.number_of_water_doses_taken} | "
            f"status: {session.status} | "
            f"start note: {session.session_note or 'None'} | "
            f"end summary: {session.session_end_summary or 'None'}"
        )

    def _session_actual_duration_seconds(self, session: SessionLog) -> int:
        end_marker = session.ended_at or iso_now()
        ended = datetime.fromisoformat(end_marker)
        started = datetime.fromisoformat(session.started_at)
        return max(0, int((ended - started).total_seconds()))

    def _session_active_duration_seconds(self, session: SessionLog) -> int:
        return max(0, self._session_actual_duration_seconds(session) - session.total_break_period_seconds)

    def _session_details_lines(self, session: SessionLog) -> list[str]:
        return [
            f"Start: {session.started_at}",
            f"End: {session.ended_at or 'In progress'}",
            f"Session type: {session.session_type}",
            f"Status: {session.status}",
            f"Actual duration: {format_seconds(self._session_actual_duration_seconds(session))}",
            f"Break duration: {format_seconds(session.total_break_period_seconds)}",
            f"Active duration: {format_seconds(self._session_active_duration_seconds(session))}",
            f"Planned duration: {session.planned_duration_minutes} minutes",
            f"Active periods: {session.number_of_active_periods}",
            f"Break count: {session.number_of_breaks}",
            f"Hydration reminders: {session.number_of_hydration_reminders}",
            f"Water doses taken: {session.number_of_water_doses_taken}",
            f"Start note: {session.session_note or 'None'}",
            f"End summary: {session.session_end_summary or 'None'}",
        ]

    def update_session_controls(self) -> None:
        session_active = self.engine.session_active()
        working = self.engine.mode == "working"
        self.start_button.setVisible(not session_active)
        self.start_button.setEnabled(not session_active)
        self.manual_rest_button.setVisible(working)
        self.manual_rest_button.setEnabled(working)
        self.end_button.setVisible(session_active)
        self.end_button.setEnabled(session_active)

    def on_session_completed(self) -> None:
        if self.break_overlay.isVisible():
            self.break_overlay.close_break()
        summary = ""
        current_session = self.engine.current_session()
        if current_session is not None and self.use_forced_popup_reminders():
            dialog = SessionEndDialog(current_session.session_type, finished_automatically=True, parent=self)
            if dialog.exec():
                summary = dialog.summary_text()
        try:
            self.engine.end_session(status="completed_duration", summary=summary)
        except RuntimeError:
            return
        details = "The configured session duration elapsed and the session ended automatically."
        if summary:
            details = f"{details} Summary: {summary}"
        self.record_activity(
            "session",
            "Session duration completed",
            details,
        )
        self.enqueue_alert(
            "session_complete",
            "Session Finished",
            "The time you set for this session has finished.",
            "Review your progress, take a longer reset, or start a new session when ready.",
        )
        self.persist("Session completed.")
        self.status_label.setText("Session completed.")
        self.update_session_controls()
        self.show_next_alert()

    def refresh_dashboard(self, force: bool = False) -> None:
        if not force and not self.dashboard_dirty:
            return
        daily = self._period_metrics(1)
        weekly = self._period_metrics(7)
        monthly = self._period_metrics(30)
        self.focus_metric_card.set_metric(
            format_seconds(daily["focus_seconds"]),
            f"Month total {format_seconds(monthly['focus_seconds'])}",
        )
        self.sessions_metric_card.set_metric(
            str(daily["sessions"]),
            f"{weekly['sessions']} sessions this week",
        )
        self.breaks_metric_card.set_metric(
            str(daily["breaks"]),
            f"{format_seconds(daily['break_seconds'])} of breaks today",
        )
        self.water_metric_card.set_metric(
            str(daily["water_doses"]),
            f"{weekly['water_doses']} doses this week",
        )
        insights = self._build_insights()
        self.focus_insight_card.set_body(insights["focus"])
        self.break_insight_card.set_body(insights["breaks"])
        self.hydration_insight_card.set_body(insights["hydration"])
        self.dashboard_dirty = False

    def _format_period_summary(self, days: int) -> str:
        metrics = self._period_metrics(days)
        return (
            f"Sessions: {metrics['sessions']}\n"
            f"Completed on time: {metrics['completed']}\n"
            f"Focus time: {format_seconds(metrics['focus_seconds'])}\n"
            f"Breaks: {metrics['breaks']} totaling {format_seconds(metrics['break_seconds'])}\n"
            f"Hydration reminders: {metrics['hydration_reminders']}\n"
            f"Water doses taken: {metrics['water_doses']}"
        )

    def _build_insights(self) -> dict[str, str]:
        daily = self._period_metrics(1)
        weekly = self._period_metrics(7)
        monthly = self._period_metrics(30)
        weekly_hydration_rate = (
            (weekly["water_doses"] / weekly["hydration_reminders"]) * 100
            if weekly["hydration_reminders"]
            else 0
        )
        return {
            "focus": (
                f"Today: {daily['sessions']} session(s) and {format_seconds(daily['focus_seconds'])} focused. "
                f"Month total: {format_seconds(monthly['focus_seconds'])}."
            ),
            "breaks": (
                f"This week: {weekly['breaks']} breaks across {weekly['completed']} completed sessions. "
                f"Recovery this month: {format_seconds(monthly['break_seconds'])}."
            ),
            "hydration": (
                f"Hydration response this week: {weekly_hydration_rate:.0f}%. "
                f"Water doses logged today: {daily['water_doses']}."
            ),
        }

    def _period_metrics(self, days: int) -> dict[str, int]:
        cutoff = datetime.now() - timedelta(days=days)
        sessions = [
            session for session in self.profile.session_history
            if datetime.fromisoformat(session.started_at) >= cutoff
        ]
        focus_seconds = 0
        for session in sessions:
            if session.ended_at:
                ended = datetime.fromisoformat(session.ended_at)
                started = datetime.fromisoformat(session.started_at)
                focus_seconds += max(0, int((ended - started).total_seconds()) - session.total_break_period_seconds)
        return {
            "sessions": len(sessions),
            "completed": sum(1 for session in sessions if session.status == "completed_duration"),
            "focus_seconds": focus_seconds,
            "breaks": sum(session.number_of_breaks for session in sessions),
            "break_seconds": sum(session.total_break_period_seconds for session in sessions),
            "hydration_reminders": sum(session.number_of_hydration_reminders for session in sessions),
            "water_doses": sum(session.number_of_water_doses_taken for session in sessions),
        }

    def _parse_optional_float(self, value: str) -> float | None:
        if not value.strip():
            return None
        try:
            return float(value)
        except ValueError:
            self.status_label.setText("Latitude/Longitude must be numeric.")
            return None

    def closeEvent(self, event) -> None:  # type: ignore[override]
        if self.tray.isVisible():
            self.hide()
            self.tray.showMessage("FocusFlow", "Still running in the system tray.")
            event.ignore()
            return
        super().closeEvent(event)

    def refresh_event_views(self) -> None:
        self._populate_events_table()
        self._populate_event_cards()

    def _populate_events_table(self) -> None:
        self.events_table.setRowCount(len(self.profile.custom_events))
        for row, event in enumerate(self.profile.custom_events):
            values = [
                event.title,
                event.event_date,
                event.time,
                event.repeat,
                event.description,
            ]
            for column, value in enumerate(values):
                self.events_table.setItem(row, column, QTableWidgetItem(value))
        if self.selected_event_index is not None and self.selected_event_index < len(self.profile.custom_events):
            self.events_table.selectRow(self.selected_event_index)

    def _populate_event_cards(self) -> None:
        self._clear_layout(self.event_cards_layout)
        self.event_cards = []
        for index, event in enumerate(self.profile.custom_events):
            card = CollapsibleCard(
                title=event.title,
                summary=f"{event.event_date} at {event.time} | repeat: {event.repeat}",
                details=[
                    f"Description: {event.description or 'No description'}",
                    f"Sound: {'On' if event.sound_enabled else 'Off'}",
                    f"Active: {'Yes' if event.active else 'No'}",
                ],
                index=index,
                selectable=True,
                theme=self.profile.preferences.theme,
            )
            if card.select_button is not None:
                card.select_button.clicked.connect(lambda _=False, idx=index: self._select_event_card(idx))
            card.set_selected(index == self.selected_event_index)
            self.event_cards.append(card)
            self.event_cards_layout.addWidget(card)
        self.event_cards_layout.addStretch()

    def _populate_session_history_table(self) -> None:
        sessions = list(reversed(self.profile.session_history))
        self.session_history_table.setRowCount(len(sessions))
        for row, (actual_index, session) in enumerate(reversed(list(enumerate(self.profile.session_history)))):
            values = [
                session.started_at,
                session.ended_at or "In progress",
                format_seconds(self._session_actual_duration_seconds(session)),
                format_seconds(session.total_break_period_seconds),
                format_seconds(self._session_active_duration_seconds(session)),
                str(session.number_of_water_doses_taken),
            ]
            for column, value in enumerate(values):
                self.session_history_table.setItem(row, column, QTableWidgetItem(value))
            self.session_history_table.setCellWidget(
                row,
                6,
                self._build_icon_button(
                    self.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogDetailedView),
                    "See details for this session",
                    lambda checked=False, idx=actual_index: self.show_session_details(idx),
                ),
            )
            self.session_history_table.setCellWidget(
                row,
                7,
                self._build_icon_button(
                    self.style().standardIcon(QStyle.StandardPixmap.SP_TrashIcon),
                    "Delete this session",
                    lambda checked=False, idx=actual_index: self.delete_session_at_index(idx),
                ),
            )
        if self.selected_session_index is not None:
            selected_row = len(self.profile.session_history) - 1 - self.selected_session_index
            if 0 <= selected_row < self.session_history_table.rowCount():
                self.session_history_table.selectRow(selected_row)

    def _populate_activity_history_table(self) -> None:
        activities = list(reversed(self.profile.activity_history))
        self.activity_history_table.setRowCount(len(activities))
        for row, (actual_index, activity) in enumerate(reversed(list(enumerate(self.profile.activity_history)))):
            values = [
                activity.timestamp,
                activity.category.upper(),
                activity.title,
                activity.details,
            ]
            for column, value in enumerate(values):
                self.activity_history_table.setItem(row, column, QTableWidgetItem(value))
            self.activity_history_table.setCellWidget(
                row,
                4,
                self._build_icon_button(
                    self.style().standardIcon(QStyle.StandardPixmap.SP_TrashIcon),
                    "Delete this activity log",
                    lambda checked=False, idx=actual_index: self.delete_activity_at_index(idx),
                ),
            )
        if self.selected_activity_index is not None:
            selected_row = len(self.profile.activity_history) - 1 - self.selected_activity_index
            if 0 <= selected_row < self.activity_history_table.rowCount():
                self.activity_history_table.selectRow(selected_row)

    def _populate_session_cards(self) -> None:
        self._clear_layout(self.session_cards_layout)
        self.session_cards = []
        for actual_index, session in reversed(list(enumerate(self.profile.session_history))):
            card = CollapsibleCard(
                title=f"{session.session_type} Session",
                summary=(
                    f"{session.started_at} | Status: {session.status} | "
                    f"Planned: {session.planned_duration_minutes}m"
                ),
                details=[
                    f"Ended at: {session.ended_at or 'In progress'}",
                    f"Active periods: {session.number_of_active_periods}",
                    f"Break count: {session.number_of_breaks}",
                    f"Total break period: {format_seconds(session.total_break_period_seconds)}",
                    f"Hydration reminders: {session.number_of_hydration_reminders}",
                    f"Water doses taken: {session.number_of_water_doses_taken}",
                    f"Session note: {session.session_note or 'No note'}",
                    f"End summary: {session.session_end_summary or 'No summary'}",
                ],
                index=actual_index,
                theme=self.profile.preferences.theme,
                action_icon=self.style().standardIcon(QStyle.StandardPixmap.SP_TrashIcon),
                action_tooltip="Delete this session",
                action_callback=lambda idx=actual_index: self.delete_session_at_index(idx),
            )
            self.session_cards.append(card)
            self.session_cards_layout.addWidget(card)
        self.session_cards_layout.addStretch()

    def _populate_activity_cards(self) -> None:
        self._clear_layout(self.activity_cards_layout)
        self.activity_cards = []
        for actual_index, activity in reversed(list(enumerate(self.profile.activity_history))):
            card = CollapsibleCard(
                title=activity.title,
                summary=f"{activity.timestamp} | {activity.category.upper()}",
                details=[activity.details or "No additional details"],
                index=actual_index,
                theme=self.profile.preferences.theme,
                action_icon=self.style().standardIcon(QStyle.StandardPixmap.SP_TrashIcon),
                action_tooltip="Delete this activity log",
                action_callback=lambda idx=actual_index: self.delete_activity_at_index(idx),
            )
            self.activity_cards.append(card)
            self.activity_cards_layout.addWidget(card)
        self.activity_cards_layout.addStretch()

    def _clear_layout(self, layout: QVBoxLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            child_layout = item.layout()
            if widget is not None:
                widget.deleteLater()
            elif child_layout is not None:
                self._clear_layout(child_layout)  # type: ignore[arg-type]

    def _select_event_card(self, index: int) -> None:
        self.selected_event_index = index
        for card_index, card in enumerate(self.event_cards):
            card.set_selected(card_index == index)
        self.events_table.clearSelection()
        if index < self.events_table.rowCount():
            self.events_table.selectRow(index)

    def _on_event_table_selection_changed(self) -> None:
        current_row = self.events_table.currentRow()
        self.selected_event_index = current_row if current_row >= 0 else None
        for card_index, card in enumerate(self.event_cards):
            card.set_selected(card_index == self.selected_event_index)

    def _select_session_card(self, index: int) -> None:
        self.selected_session_index = index
        for card in self.session_cards:
            card.set_selected(card.index == index)
        self.session_history_table.clearSelection()
        selected_row = len(self.profile.session_history) - 1 - index
        if 0 <= selected_row < self.session_history_table.rowCount():
            self.session_history_table.selectRow(selected_row)

    def _on_session_table_selection_changed(self) -> None:
        current_row = self.session_history_table.currentRow()
        if current_row < 0:
            self.selected_session_index = None
        else:
            self.selected_session_index = len(self.profile.session_history) - 1 - current_row
        for card in self.session_cards:
            card.set_selected(card.index == self.selected_session_index)

    def _select_activity_card(self, index: int) -> None:
        self.selected_activity_index = index
        for card in self.activity_cards:
            card.set_selected(card.index == index)
        self.activity_history_table.clearSelection()
        selected_row = len(self.profile.activity_history) - 1 - index
        if 0 <= selected_row < self.activity_history_table.rowCount():
            self.activity_history_table.selectRow(selected_row)

    def _on_activity_table_selection_changed(self) -> None:
        current_row = self.activity_history_table.currentRow()
        if current_row < 0:
            self.selected_activity_index = None
        else:
            self.selected_activity_index = len(self.profile.activity_history) - 1 - current_row
        for card in self.activity_cards:
            card.set_selected(card.index == self.selected_activity_index)

    def _sync_event_view_mode(self) -> None:
        self.events_stack.setCurrentIndex(self.event_view_mode.currentIndex())

    def _sync_history_view_modes(self) -> None:
        self.session_history_stack.setCurrentIndex(self.session_view_mode.currentIndex())
        self.activity_history_stack.setCurrentIndex(self.activity_view_mode.currentIndex())
