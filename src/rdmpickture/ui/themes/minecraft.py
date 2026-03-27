"""Minecraft 主题。"""

from __future__ import annotations

from rdmpickture.ui.themes.base import ThemeDef


def build_qss() -> str:
    return """
    QWidget {
        background-color: #3c3c3c;
        color: #c6c6c6;
        font-size: 12pt;
        font-family: "Unifont", "GNU Unifont", "Courier New", monospace;
    }
    QMainWindow > QWidget { background-color: #3c3c3c; }
    QScrollArea { border: 2px solid #555555; background-color: #2b2b2b; }
    QGroupBox {
        font-weight: bold;
        border: 2px solid #555555;
        border-radius: 0;
        margin-top: 10px;
        padding-top: 8px;
        background-color: #2b2b2b;
    }
    QGroupBox::title { subcontrol-origin: margin; left: 8px; padding: 0 4px; }
    QPushButton {
        background-color: #737373;
        color: #ffffa0;
        border: 2px solid #000000;
        border-radius: 0;
        padding: 4px 10px;
        min-height: 22px;
    }
    QPushButton:hover { background-color: #8f8f00; color: #ffffff; }
    QPushButton:checked { background-color: #557f55; color: #ffffff; }
    QLineEdit, QComboBox {
        border: 2px solid #555555;
        border-radius: 0;
        padding: 4px 8px;
        background-color: #1e1e1e;
        color: #ffffff;
        min-height: 22px;
    }
    QSlider::groove:horizontal { height: 8px; background: #555555; border-radius: 0; }
    QSlider::handle:horizontal {
        width: 12px; height: 18px; margin: -5px 0;
        background: #737373; border: 2px solid #000000; border-radius: 0;
    }
    QFrame[frameShape="4"] { color: #555555; max-height: 2px; }
    """


THEME_MINECRAFT = ThemeDef(theme_id="Minecraft", build_qss=build_qss, widget_support={"tile"})

