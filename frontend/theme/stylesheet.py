"""Obsidian Charcoal & Emerald/Teal QSS stylesheet for FORENSIC."""

PALETTE = {
    "bg_deep": "#0A0D12",
    "bg_main": "#0E1117",
    "bg_sidebar": "#0D1117",
    "bg_card": "#161B22",
    "bg_card_alt": "#1C2128",
    "bg_input": "#0D1117",
    "border": "#2A313C",
    "border_bright": "#3D4756",
    "accent": "#10B981",
    "accent_hover": "#34D399",
    "accent_dark": "#059669",
    "text_primary": "#E6EDF3",
    "text_secondary": "#9BA7B4",
    "text_muted": "#6E7B8B",
    "success": "#10B981",
    "warning": "#F59E0B",
    "danger": "#EF4444",
}

DARK_STYLESHEET = """
QMainWindow, QWidget#MainCanvas {
    background-color: #0E1117;
    color: #E6EDF3;
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}

QWidget {
    color: #E6EDF3;
    font-family: "Segoe UI", "Inter", sans-serif;
}

QFrame#Sidebar {
    background-color: #0D1117;
    border-right: 1px solid #2A313C;
}

QFrame#TopBar {
    background-color: #0D1117;
    border-bottom: 1px solid #2A313C;
}

QFrame#Card {
    background-color: #161B22;
    border: 1px solid #2A313C;
    border-radius: 10px;
}

QFrame#HeroCard {
    background-color: #161B22;
    border: 1px solid #2E3947;
    border-radius: 12px;
}

QFrame#HeroCard:hover {
    border: 1px solid #10B981;
    background-color: #1A222C;
}

QFrame#DemoBanner {
    background-color: rgba(245, 158, 11, 0.10);
    border: 1px solid rgba(245, 158, 11, 0.40);
    border-radius: 8px;
}

QFrame#SafetyBanner {
    background-color: rgba(16, 185, 129, 0.09);
    border: 1px solid rgba(16, 185, 129, 0.40);
    border-radius: 8px;
}

QFrame#WarningBanner {
    background-color: rgba(239, 68, 68, 0.09);
    border: 1px solid rgba(239, 68, 68, 0.45);
    border-radius: 8px;
}

QLabel#PageTitle {
    font-size: 22px;
    font-weight: 700;
    color: #E6EDF3;
}

QLabel#PageSubtitle {
    font-size: 13px;
    color: #9BA7B4;
}

QLabel#SectionTitle {
    font-size: 15px;
    font-weight: 600;
    color: #E6EDF3;
}

QLabel#MutedLabel {
    color: #6E7B8B;
    font-size: 12px;
}

QLabel#FieldLabel {
    color: #9BA7B4;
    font-size: 12px;
    font-weight: 600;
}

QLabel#StatValue {
    font-size: 26px;
    font-weight: 700;
    color: #34D399;
}

QLabel#BrandTitle {
    font-size: 18px;
    font-weight: 800;
    letter-spacing: 2px;
    color: #34D399;
}

QLabel#BrandSubtitle {
    font-size: 10px;
    color: #6E7B8B;
    letter-spacing: 0.6px;
}

QPushButton#NavButton {
    background-color: transparent;
    color: #9BA7B4;
    border: 1px solid transparent;
    border-radius: 8px;
    text-align: left;
    padding: 9px 12px;
    font-size: 13px;
    font-weight: 500;
}

QPushButton#NavButton:hover {
    background-color: #1C2128;
    color: #E6EDF3;
}

QPushButton#NavButton:checked {
    background-color: rgba(16, 185, 129, 0.14);
    color: #34D399;
    border: 1px solid rgba(16, 185, 129, 0.38);
    font-weight: 600;
}

QPushButton#PrimaryButton {
    background-color: #10B981;
    color: #06130E;
    border: none;
    border-radius: 7px;
    padding: 9px 18px;
    font-size: 13px;
    font-weight: 700;
}

QPushButton#PrimaryButton:hover {
    background-color: #34D399;
}

QPushButton#PrimaryButton:pressed {
    background-color: #059669;
}

QPushButton#PrimaryButton:disabled {
    background-color: #212A35;
    color: #6E7B8B;
}

QPushButton#SecondaryButton {
    background-color: #1C2128;
    color: #E6EDF3;
    border: 1px solid #3D4756;
    border-radius: 7px;
    padding: 8px 16px;
    font-size: 13px;
    font-weight: 600;
}

QPushButton#SecondaryButton:hover {
    border-color: #10B981;
    color: #34D399;
}

QPushButton#DangerOutlineButton {
    background-color: transparent;
    color: #F87171;
    border: 1px solid rgba(239, 68, 68, 0.5);
    border-radius: 7px;
    padding: 8px 16px;
    font-size: 13px;
    font-weight: 600;
}

QPushButton#DangerOutlineButton:hover {
    background-color: rgba(239, 68, 68, 0.14);
}

QLineEdit, QComboBox, QSpinBox, QTextEdit, QPlainTextEdit {
    background-color: #0D1117;
    color: #E6EDF3;
    border: 1px solid #2A313C;
    border-radius: 6px;
    padding: 7px 10px;
    selection-background-color: #059669;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QTextEdit:focus, QPlainTextEdit:focus {
    border: 1px solid #10B981;
}

QComboBox::drop-down {
    border: none;
    width: 24px;
}

QComboBox QAbstractItemView {
    background-color: #161B22;
    color: #E6EDF3;
    border: 1px solid #3D4756;
    selection-background-color: rgba(16, 185, 129, 0.25);
}

QCheckBox, QRadioButton {
    spacing: 8px;
    color: #E6EDF3;
}

QCheckBox::indicator, QRadioButton::indicator {
    width: 16px;
    height: 16px;
    background-color: #0D1117;
    border: 1px solid #3D4756;
}

QCheckBox::indicator {
    border-radius: 4px;
}

QRadioButton::indicator {
    border-radius: 8px;
}

QCheckBox::indicator:checked, QRadioButton::indicator:checked {
    background-color: #10B981;
    border-color: #10B981;
}

QTableWidget, QTreeWidget {
    background-color: #0D1117;
    alternate-background-color: #141921;
    color: #E6EDF3;
    border: 1px solid #2A313C;
    border-radius: 8px;
    gridline-color: #1F2630;
    outline: none;
}

QTableWidget::item, QTreeWidget::item {
    padding: 6px 8px;
}

QTableWidget::item:selected, QTreeWidget::item:selected {
    background-color: rgba(16, 185, 129, 0.20);
    color: #E6EDF3;
}

QHeaderView::section {
    background-color: #161B22;
    color: #9BA7B4;
    padding: 8px 10px;
    border: none;
    border-bottom: 1px solid #2A313C;
    border-right: 1px solid #1F2630;
    font-size: 12px;
    font-weight: 600;
}

QProgressBar {
    background-color: #0D1117;
    border: 1px solid #2A313C;
    border-radius: 6px;
    height: 14px;
    text-align: center;
    color: #E6EDF3;
    font-size: 11px;
    font-weight: 600;
}

QProgressBar::chunk {
    background-color: #10B981;
    border-radius: 5px;
}

QScrollArea {
    border: none;
    background-color: transparent;
}

QScrollBar:vertical {
    background-color: #0E1117;
    width: 10px;
    margin: 0px;
}

QScrollBar::handle:vertical {
    background-color: #2A313C;
    border-radius: 5px;
    min-height: 24px;
}

QScrollBar::handle:vertical:hover {
    background-color: #3D4756;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    background-color: #0E1117;
    height: 10px;
    margin: 0px;
}

QScrollBar::handle:horizontal {
    background-color: #2A313C;
    border-radius: 5px;
    min-width: 24px;
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}

QTabWidget::pane {
    border: 1px solid #2A313C;
    border-radius: 8px;
    background-color: #161B22;
}

QTabBar::tab {
    background-color: #0D1117;
    color: #9BA7B4;
    padding: 8px 16px;
    border: 1px solid #2A313C;
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    margin-right: 4px;
}

QTabBar::tab:selected {
    background-color: #161B22;
    color: #34D399;
    font-weight: 600;
}

QStatusBar {
    background-color: #0A0D12;
    color: #6E7B8B;
    border-top: 1px solid #2A313C;
    font-size: 11px;
}
"""
