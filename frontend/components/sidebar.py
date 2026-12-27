"""Left navigation sidebar component."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from backend.core.config import APP_NAME, APP_VERSION
from frontend.components.icons import make_icon, make_pixmap

NAV_ITEMS = [
    ("dashboard", "Dashboard", "dashboard"),
    ("create_image", "Create Forensic Image", "image"),
    ("analyse_image", "Analyse Forensic Image", "analyse"),
    ("recovered_files", "Recovered Files", "recovered"),
    ("case_history", "Case History", "history"),
    ("reports", "Forensic Reports", "reports"),
    ("settings", "Settings", "settings"),
]


class Sidebar(QFrame):
    """Persistent left navigation rail with brand header and 9 page buttons."""

    page_selected = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setFixedWidth(250)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 18, 14, 14)
        layout.setSpacing(6)

        # Brand block
        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(make_pixmap("shield", "#00D4FF", 30))
        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        name_lbl = QLabel(APP_NAME)
        name_lbl.setObjectName("BrandTitle")
        sub_lbl = QLabel("FORENSICS & RECOVERY")
        sub_lbl.setObjectName("BrandSubtitle")
        brand_text.addWidget(name_lbl)
        brand_text.addWidget(sub_lbl)
        brand_row.addWidget(logo)
        brand_row.addLayout(brand_text)
        brand_row.addStretch()
        layout.addLayout(brand_row)

        divider = QFrame()
        divider.setFrameShape(QFrame.Shape.HLine)
        divider.setStyleSheet("color: #1E3050; margin: 10px 0 8px 0;")
        layout.addWidget(divider)

        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: dict[str, QPushButton] = {}

        for key, label, icon_name in NAV_ITEMS:
            btn = QPushButton(f"  {label}")
            btn.setObjectName("NavButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setIcon(make_icon(icon_name, "#94A9C9", 18))
            btn.setIconSize(QSize(18, 18))
            btn.clicked.connect(lambda checked, k=key: self.page_selected.emit(k))
            self._group.addButton(btn)
            self._buttons[key] = btn
            layout.addWidget(btn)

        layout.addStretch()

        # Footer read-only status panel
        footer = QFrame()
        footer.setStyleSheet(
            "background-color: #0E192D; border: 1px solid #1E3050; border-radius: 8px;"
        )
        f_layout = QVBoxLayout(footer)
        f_layout.setContentsMargins(12, 10, 12, 10)
        f_layout.setSpacing(4)
        status_row = QHBoxLayout()
        dot = QLabel()
        dot.setPixmap(make_pixmap("lock", "#10B981", 14))
        status_lbl = QLabel("Read-Only Policy Active")
        status_lbl.setStyleSheet("color: #34D399; font-size: 11px; font-weight: 600;")
        status_row.addWidget(dot)
        status_row.addWidget(status_lbl)
        status_row.addStretch()
        ver_lbl = QLabel(f"v{APP_VERSION} • Phase 1")
        ver_lbl.setStyleSheet("color: #647A9C; font-size: 10px;")
        f_layout.addLayout(status_row)
        f_layout.addWidget(ver_lbl)
        layout.addWidget(footer)

    def set_active(self, key: str) -> None:
        btn = self._buttons.get(key)
        if btn:
            btn.setChecked(True)
