"""Dark theme for RiffFoundry GUI."""

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPalette, QColor
from PySide6.QtCore import Qt


# Color scheme
COLORS = {
    "background": "#1e1e1e",
    "background_alt": "#252526",
    "background_light": "#2d2d30",
    "foreground": "#d4d4d4",
    "foreground_dim": "#808080",
    "accent": "#007acc",
    "accent_hover": "#1c97ea",
    "accent_pressed": "#005a9e",
    "success": "#4ec9b0",
    "warning": "#dcdcaa",
    "error": "#f14c4c",
    "border": "#3c3c3c",
    "selection": "#264f78",
    "highlight": "#094771",
}


def apply_dark_theme(app: QApplication) -> None:
    """Apply dark theme to the application.

    Args:
        app: QApplication instance
    """
    palette = QPalette()

    # Window
    palette.setColor(QPalette.ColorRole.Window, QColor(COLORS["background"]))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(COLORS["foreground"]))

    # Base (input fields, lists)
    palette.setColor(QPalette.ColorRole.Base, QColor(COLORS["background_alt"]))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(COLORS["background_light"]))

    # Text
    palette.setColor(QPalette.ColorRole.Text, QColor(COLORS["foreground"]))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(COLORS["foreground_dim"]))

    # Buttons
    palette.setColor(QPalette.ColorRole.Button, QColor(COLORS["background_light"]))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(COLORS["foreground"]))

    # Highlights
    palette.setColor(QPalette.ColorRole.Highlight, QColor(COLORS["accent"]))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))

    # Links
    palette.setColor(QPalette.ColorRole.Link, QColor(COLORS["accent"]))
    palette.setColor(QPalette.ColorRole.LinkVisited, QColor(COLORS["accent_hover"]))

    # Tooltips
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(COLORS["background_light"]))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(COLORS["foreground"]))

    # Disabled
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, QColor(COLORS["foreground_dim"]))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor(COLORS["foreground_dim"]))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor(COLORS["foreground_dim"]))

    app.setPalette(palette)

    # Additional stylesheet for finer control
    stylesheet = f"""
        QMainWindow {{
            background-color: {COLORS["background"]};
        }}

        QWidget {{
            background-color: {COLORS["background"]};
            color: {COLORS["foreground"]};
        }}

        QGroupBox {{
            border: 1px solid {COLORS["border"]};
            border-radius: 4px;
            margin-top: 8px;
            padding-top: 8px;
            font-weight: bold;
        }}

        QGroupBox::title {{
            subcontrol-origin: margin;
            left: 10px;
            padding: 0 5px;
            color: {COLORS["accent"]};
        }}

        QPushButton {{
            background-color: {COLORS["background_light"]};
            border: 1px solid {COLORS["border"]};
            border-radius: 4px;
            padding: 6px 16px;
            min-width: 80px;
        }}

        QPushButton:hover {{
            background-color: {COLORS["accent"]};
            border-color: {COLORS["accent"]};
        }}

        QPushButton:pressed {{
            background-color: {COLORS["accent_pressed"]};
        }}

        QPushButton:disabled {{
            background-color: {COLORS["background_alt"]};
            color: {COLORS["foreground_dim"]};
        }}

        QPushButton#generateButton {{
            background-color: {COLORS["accent"]};
            font-size: 14px;
            font-weight: bold;
            padding: 12px 24px;
            min-height: 40px;
        }}

        QPushButton#generateButton:hover {{
            background-color: {COLORS["accent_hover"]};
        }}

        QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
            background-color: {COLORS["background_alt"]};
            border: 1px solid {COLORS["border"]};
            border-radius: 4px;
            padding: 4px 8px;
            min-height: 24px;
        }}

        QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
            border-color: {COLORS["accent"]};
        }}

        QComboBox::drop-down {{
            border: none;
            width: 20px;
        }}

        QComboBox::down-arrow {{
            image: none;
            border-left: 4px solid transparent;
            border-right: 4px solid transparent;
            border-top: 6px solid {COLORS["foreground"]};
            margin-right: 8px;
        }}

        QSlider::groove:horizontal {{
            height: 4px;
            background: {COLORS["border"]};
            border-radius: 2px;
        }}

        QSlider::handle:horizontal {{
            background: {COLORS["accent"]};
            width: 16px;
            margin: -6px 0;
            border-radius: 8px;
        }}

        QSlider::handle:horizontal:hover {{
            background: {COLORS["accent_hover"]};
        }}

        QTabWidget::pane {{
            border: 1px solid {COLORS["border"]};
            border-radius: 4px;
            padding: 4px;
        }}

        QTabBar::tab {{
            background-color: {COLORS["background_alt"]};
            border: 1px solid {COLORS["border"]};
            border-bottom: none;
            border-top-left-radius: 4px;
            border-top-right-radius: 4px;
            padding: 8px 16px;
            margin-right: 2px;
        }}

        QTabBar::tab:selected {{
            background-color: {COLORS["background"]};
            border-bottom: 2px solid {COLORS["accent"]};
        }}

        QTabBar::tab:hover:!selected {{
            background-color: {COLORS["background_light"]};
        }}

        QScrollBar:vertical {{
            background: {COLORS["background"]};
            width: 12px;
            margin: 0;
        }}

        QScrollBar::handle:vertical {{
            background: {COLORS["border"]};
            min-height: 20px;
            border-radius: 6px;
            margin: 2px;
        }}

        QScrollBar::handle:vertical:hover {{
            background: {COLORS["foreground_dim"]};
        }}

        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0;
        }}

        QScrollBar:horizontal {{
            background: {COLORS["background"]};
            height: 12px;
        }}

        QScrollBar::handle:horizontal {{
            background: {COLORS["border"]};
            min-width: 20px;
            border-radius: 6px;
            margin: 2px;
        }}

        QListWidget, QTableWidget, QTreeWidget {{
            background-color: {COLORS["background_alt"]};
            border: 1px solid {COLORS["border"]};
            border-radius: 4px;
        }}

        QListWidget::item:selected, QTableWidget::item:selected {{
            background-color: {COLORS["selection"]};
        }}

        QListWidget::item:hover, QTableWidget::item:hover {{
            background-color: {COLORS["highlight"]};
        }}

        QToolBar {{
            background-color: {COLORS["background_alt"]};
            border: none;
            spacing: 4px;
            padding: 4px;
        }}

        QStatusBar {{
            background-color: {COLORS["background_alt"]};
            border-top: 1px solid {COLORS["border"]};
        }}

        QMenuBar {{
            background-color: {COLORS["background_alt"]};
            border-bottom: 1px solid {COLORS["border"]};
        }}

        QMenuBar::item:selected {{
            background-color: {COLORS["accent"]};
        }}

        QMenu {{
            background-color: {COLORS["background_light"]};
            border: 1px solid {COLORS["border"]};
        }}

        QMenu::item:selected {{
            background-color: {COLORS["accent"]};
        }}

        QProgressBar {{
            background-color: {COLORS["background_alt"]};
            border: 1px solid {COLORS["border"]};
            border-radius: 4px;
            text-align: center;
        }}

        QProgressBar::chunk {{
            background-color: {COLORS["accent"]};
            border-radius: 3px;
        }}

        QLabel#sectionLabel {{
            color: {COLORS["accent"]};
            font-size: 12px;
            font-weight: bold;
        }}

        QLabel#titleLabel {{
            color: {COLORS["foreground"]};
            font-size: 18px;
            font-weight: bold;
        }}
    """

    app.setStyleSheet(stylesheet)
