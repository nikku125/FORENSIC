"""Startup splash screen styled to match FORENSIC's dark emerald desktop theme."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QSplashScreen,
    QVBoxLayout,
    QWidget,
)

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
SPLASH_IMAGE_PATH = ASSETS_DIR / "forensic_splash_man.svg"

_STARTUP_STEPS = [
    (15, "Initializing core engine..."),
    (38, "Checking read-only safety policies..."),
    (62, "Loading SQLite case database..."),
    (84, "Turning on forensic modules..."),
    (100, "Ready"),
]


def _render_forensic_logo(size: int = 160) -> QPixmap:
    """Render a crisp vector-quality dark emerald shield + lens forensic emblem."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    cx, cy = size / 2.0, size / 2.0

    # Soft emerald glow backdrop
    glow = QRadialGradient(QPointF(cx, cy), size * 0.48)
    glow.setColorAt(0.0, QColor(16, 185, 129, 85))
    glow.setColorAt(0.55, QColor(16, 185, 129, 25))
    glow.setColorAt(1.0, QColor(16, 185, 129, 0))
    p.setBrush(glow)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QPointF(cx, cy), size * 0.48, size * 0.48)

    # Outer shield path
    s = size * 0.72
    ox = (size - s) / 2.0
    oy = (size - s) / 2.0
    shield = QPainterPath()
    shield.moveTo(cx, oy + s * 0.04)
    shield.lineTo(ox + s * 0.90, oy + s * 0.20)
    shield.lineTo(ox + s * 0.90, oy + s * 0.50)
    shield.cubicTo(
        ox + s * 0.90, oy + s * 0.74,
        ox + s * 0.70, oy + s * 0.90,
        cx, oy + s * 0.98,
    )
    shield.cubicTo(
        ox + s * 0.30, oy + s * 0.90,
        ox + s * 0.10, oy + s * 0.74,
        ox + s * 0.10, oy + s * 0.50,
    )
    shield.lineTo(ox + s * 0.10, oy + s * 0.20)
    shield.closeSubpath()

    fill_grad = QLinearGradient(0, oy, 0, oy + s)
    fill_grad.setColorAt(0.0, QColor("#132A24"))
    fill_grad.setColorAt(1.0, QColor("#0B1614"))
    p.setBrush(fill_grad)
    border_grad = QLinearGradient(ox, oy, ox + s, oy + s)
    border_grad.setColorAt(0.0, QColor("#34D399"))
    border_grad.setColorAt(1.0, QColor("#059669"))
    p.setPen(QPen(border_grad, 3.0))
    p.drawPath(shield)

    # Inner subtle grid lines / scan arcs
    p.setPen(QPen(QColor(52, 211, 153, 55), 1.4))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawArc(QRectF(cx - s * 0.26, cy - s * 0.28, s * 0.52, s * 0.52), 30 * 16, 120 * 16)

    # Magnifying lens circle
    r = s * 0.18
    lx, ly = cx - s * 0.03, cy - s * 0.05
    p.setPen(QPen(QColor("#34D399"), 4.0))
    p.setBrush(QColor(16, 185, 129, 32))
    p.drawEllipse(QPointF(lx, ly), r, r)

    # Lens glint
    p.setPen(QPen(QColor(255, 255, 255, 110), 2.0))
    p.drawArc(QRectF(lx - r * 0.65, ly - r * 0.65, r * 1.3, r * 1.3), 115 * 16, 55 * 16)

    # Handle
    p.setPen(QPen(QColor("#10B981"), 5.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(lx + r * 0.72, ly + r * 0.72), QPointF(lx + r * 1.55, ly + r * 1.55))

    p.end()
    return pm


class ForensicSplashScreen(QSplashScreen):
    """Dark emerald splash window with shield emblem, 'FORENSIC' branding, and progress bar."""

    def __init__(self, image_path: Path | None = None) -> None:
        base_pixmap = QPixmap(680, 350)
        base_pixmap.fill(QColor("#0D1117"))
        super().__init__(base_pixmap)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setFixedSize(680, 350)
        self.setStyleSheet(
            "QWidget#SplashRoot { background-color: #0D1117; border: 1px solid #1E3A34; border-radius: 10px; }"
        )

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        root_frame = QWidget()
        root_frame.setObjectName("SplashRoot")
        root = QVBoxLayout(root_frame)
        root.setContentsMargins(36, 30, 36, 24)
        root.setSpacing(0)

        # Main content row: vector emblem (left) + title/tagline (right)
        row = QHBoxLayout()
        row.setContentsMargins(0, 6, 0, 12)
        row.setSpacing(28)

        img_lbl = QLabel()
        img_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        img_lbl.setStyleSheet("background: transparent; border: none;")
        img_lbl.setPixmap(_render_forensic_logo(170))
        row.addWidget(img_lbl)

        text_col = QVBoxLayout()
        text_col.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
        text_col.setSpacing(6)

        badge_lbl = QLabel("READ-ONLY  •  VERIFIED ACQUISITION")
        badge_lbl.setStyleSheet(
            "color: #10B981; font-family: 'Segoe UI', sans-serif; "
            "font-size: 11px; font-weight: 700; letter-spacing: 1.5px; background: transparent; border: none;"
        )
        title_lbl = QLabel("FORENSIC")
        title_lbl.setStyleSheet(
            "color: #F0F6FC; font-family: 'Segoe UI', sans-serif; "
            "font-size: 52px; font-weight: 800; letter-spacing: 3px; background: transparent; border: none;"
        )
        subtitle_lbl = QLabel("DIGITAL FORENSICS  |  DATA RECOVERY  |  IMAGING")
        subtitle_lbl.setStyleSheet(
            "color: #8B949E; font-family: 'Segoe UI', sans-serif; "
            "font-size: 12px; font-weight: 500; letter-spacing: 1px; background: transparent; border: none;"
        )
        text_col.addWidget(badge_lbl)
        text_col.addWidget(title_lbl)
        text_col.addWidget(subtitle_lbl)
        row.addLayout(text_col, 1)

        root.addLayout(row, 1)

        # Bottom status text
        self.status_lbl = QLabel("Starting FORENSIC...")
        self.status_lbl.setStyleSheet(
            "color: #C9D1D9; font-family: 'Segoe UI', sans-serif; "
            "font-size: 12px; padding: 0px 2px 6px 2px; background: transparent; border: none;"
        )
        root.addWidget(self.status_lbl)

        # Bottom emerald progress bar
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        self.progress.setStyleSheet(
            """
            QProgressBar {
                background-color: #161B22;
                border: 1px solid #2A313C;
                border-radius: 3px;
            }
            QProgressBar::chunk {
                background-color: #10B981;
                border-radius: 2px;
            }
            """
        )
        root.addWidget(self.progress)

        dev_lbl = QLabel("Developed by Nikhil Nayak  •  © 2026")
        dev_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        dev_lbl.setStyleSheet(
            "color: #6E7681; font-family: 'Segoe UI', sans-serif; "
            "font-size: 10px; padding-top: 8px; background: transparent; border: none;"
        )
        root.addWidget(dev_lbl)
        outer.addWidget(root_frame)

    def set_progress(self, value: int, message: str) -> None:
        self.progress.setValue(value)
        self.status_lbl.setText(message)

    def run_startup_sequence(self, on_finished) -> None:
        """Animate the loading bar through startup steps, then invoke on_finished()."""
        self._step_index = 0
        self._timer = QTimer(self)
        self._timer.setInterval(450)

        def _advance() -> None:
            if self._step_index >= len(_STARTUP_STEPS):
                self._timer.stop()
                on_finished()
                return
            val, msg = _STARTUP_STEPS[self._step_index]
            self.set_progress(val, msg)
            self._step_index += 1

        _advance()
        self._timer.timeout.connect(_advance)
        self._timer.start()
