"""Reusable UI widgets for the FORENSIC desktop application."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from frontend.components.icons import make_pixmap


def wrap_in_scroll_area(widget: QWidget) -> QScrollArea:
    """Wrap a page widget inside a responsive QScrollArea."""
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    scroll.setWidget(widget)
    return scroll


class CardFrame(QFrame):
    """Styled dark navy container card."""

    def __init__(self, padding: int = 18, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self.body_layout = QVBoxLayout(self)
        self.body_layout.setContentsMargins(padding, padding, padding, padding)
        self.body_layout.setSpacing(12)


class PageHeader(QWidget):
    """Standard page header with title, subtitle, and optional right-side badge."""

    def __init__(
        self,
        title: str,
        subtitle: str,
        badge_text: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 4)

        left = QVBoxLayout()
        left.setSpacing(2)
        title_lbl = QLabel(title)
        title_lbl.setObjectName("PageTitle")
        sub_lbl = QLabel(subtitle)
        sub_lbl.setObjectName("PageSubtitle")
        sub_lbl.setWordWrap(True)
        left.addWidget(title_lbl)
        left.addWidget(sub_lbl)
        row.addLayout(left, 1)

        if badge_text:
            badge = StatusBadge(badge_text, tone="warning")
            row.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)


class StatusBadge(QLabel):
    """Compact colored pill badge for statuses and labels."""

    _STYLES = {
        "cyan": ("rgba(0,212,255,0.14)", "#00D4FF", "rgba(0,212,255,0.4)"),
        "success": ("rgba(16,185,129,0.15)", "#34D399", "rgba(16,185,129,0.4)"),
        "warning": ("rgba(245,158,11,0.15)", "#FBBF24", "rgba(245,158,11,0.45)"),
        "danger": ("rgba(239,68,68,0.15)", "#F87171", "rgba(239,68,68,0.45)"),
        "muted": ("rgba(148,169,201,0.12)", "#94A9C9", "rgba(148,169,201,0.3)"),
    }

    def __init__(self, text: str, tone: str = "cyan", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        bg, fg, border = self._STYLES.get(tone, self._STYLES["cyan"])
        self.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border: 1px solid {border}; "
            "border-radius: 10px; padding: 3px 10px; font-size: 11px; font-weight: 600;"
        )
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)


class InfoBanner(QFrame):
    """Horizontal notice banner (demo disclaimer, read-only safety, warnings)."""

    def __init__(
        self,
        title: str,
        message: str,
        kind: str = "demo",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        object_map = {
            "demo": ("DemoBanner", "#FBBF24"),
            "safety": ("SafetyBanner", "#34D399"),
            "warning": ("WarningBanner", "#F87171"),
        }
        obj_name, color = object_map.get(kind, object_map["demo"])
        self.setObjectName(obj_name)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(10)

        lbl = QLabel(f"<b style='color:{color};'>{title}</b> — {message}")
        lbl.setTextFormat(Qt.TextFormat.RichText)
        lbl.setWordWrap(True)
        lbl.setStyleSheet("font-size: 12px; color: #D8E4F8;")
        layout.addWidget(lbl)


class StatCard(CardFrame):
    """KPI summary tile used on Dashboard and overview sections."""

    def __init__(
        self,
        label: str,
        value: str,
        hint: str,
        icon_name: str = "shield",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(padding=16, parent=parent)
        top = QHBoxLayout()
        lbl = QLabel(label)
        lbl.setObjectName("FieldLabel")
        icon_lbl = QLabel()
        icon_lbl.setPixmap(make_pixmap(icon_name, "#00D4FF", 20))
        top.addWidget(lbl)
        top.addStretch()
        top.addWidget(icon_lbl)
        self.body_layout.addLayout(top)

        val_lbl = QLabel(value)
        val_lbl.setObjectName("StatValue")
        hint_lbl = QLabel(hint)
        hint_lbl.setObjectName("MutedLabel")
        self.body_layout.addWidget(val_lbl)
        self.body_layout.addWidget(hint_lbl)


class ActionHeroCard(QFrame):
    """Prominent clickable workflow card for Dashboard primary actions."""

    def __init__(
        self,
        title: str,
        description: str,
        button_text: str,
        icon_name: str,
        on_click,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("HeroCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(12)

        top = QHBoxLayout()
        icon_lbl = QLabel()
        icon_lbl.setPixmap(make_pixmap(icon_name, "#00D4FF", 36))
        top.addWidget(icon_lbl)
        top.addStretch()
        top.addWidget(StatusBadge("READ-ONLY POLICY", "success"))
        layout.addLayout(top)

        title_lbl = QLabel(title)
        title_lbl.setStyleSheet("font-size: 20px; font-weight: 700; color: #E6F0FF;")
        layout.addWidget(title_lbl)

        desc_lbl = QLabel(description)
        desc_lbl.setWordWrap(True)
        desc_lbl.setStyleSheet("font-size: 13px; color: #94A9C9; line-height: 1.4;")
        layout.addWidget(desc_lbl, 1)

        btn = QPushButton(button_text)
        btn.setObjectName("PrimaryButton")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(on_click)
        layout.addWidget(btn, 0, Qt.AlignmentFlag.AlignLeft)


class ProgressCard(CardFrame):
    """Reusable progress indicator panel with status text and metrics."""

    def __init__(self, title: str, initial_status: str, parent: QWidget | None = None) -> None:
        super().__init__(padding=16, parent=parent)
        header = QHBoxLayout()
        t = QLabel(title)
        t.setObjectName("SectionTitle")
        self.status_label = QLabel(initial_status)
        self.status_label.setObjectName("MutedLabel")
        header.addWidget(t)
        header.addStretch()
        header.addWidget(self.status_label)
        self.body_layout.addLayout(header)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.body_layout.addWidget(self.progress_bar)

        self.detail_label = QLabel("Idle — Phase 1 UI preview (no disk operation running).")
        self.detail_label.setObjectName("MutedLabel")
        self.body_layout.addWidget(self.detail_label)

    def set_progress(self, value: int, status: str, detail: str) -> None:
        self.progress_bar.setValue(value)
        self.status_label.setText(status)
        self.detail_label.setText(detail)
