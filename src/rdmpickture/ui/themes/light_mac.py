"""LightMac 主题。"""

from __future__ import annotations

from rdmpickture.ui.themes.base import ThemeDef


def build_qss() -> str:
    return """
    QWidget { background-color: #ececec; color: #222222; font-size: 10pt; }
    QMainWindow > QWidget { background-color: #ececec; }
    QScrollArea { border: none; background-color: transparent; }
    QGroupBox {
        font-weight: bold;
        border: 1px solid #c8c8c8;
        border-radius: 5px;
        margin-top: 10px;
        padding-top: 8px;
        background-color: #f8f8f8;
    }
    QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
    QPushButton {
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 #ffffff, stop:1 #e4e4e4);
        border: 1px solid #a8a8a8;
        border-radius: 5px;
        padding: 5px 12px;
        min-height: 22px;
    }
    QPushButton:hover {
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 #fafafa, stop:1 #dedede);
    }
    QPushButton:checked {
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 #6aabf5, stop:1 #3d8ce0);
        color: #ffffff;
        border-color: #2a6fc4;
    }
    QLineEdit, QComboBox {
        border: 1px solid #b4b4b4;
        border-radius: 4px;
        padding: 4px 8px;
        background-color: #ffffff;
        min-height: 22px;
    }
    QSlider::groove:horizontal { height: 4px; background: #d8d8d8; border-radius: 2px; }
    QSlider::handle:horizontal {
        width: 16px; height: 16px; margin: -6px 0;
        background: #ffffff; border: 1px solid #888888; border-radius: 8px;
    }
    QFrame[frameShape="4"] { color: #c8c8c8; max-height: 1px; }
    """


THEME_LIGHTMAC = ThemeDef(theme_id="LightMac", build_qss=build_qss, widget_support={"tile"})

