"""主题模块公共工具。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable


@dataclass(frozen=True)
class ThemeDef:
    theme_id: str
    build_qss: Callable[[], str]
    widget_support: set[str]


def ui_dir() -> Path:
    # .../ui/themes/base.py -> parents[1] == .../ui
    return Path(__file__).resolve().parents[1]


def resource_dir(theme_id: str) -> Path:
    """主题专用 SVG 等：`ui/resources/theme/<theme_id>/`。"""
    return ui_dir() / "resources" / "theme" / theme_id


def icon_dir() -> Path:
    """应用通用图标（侧栏、工具栏等）：`ui/resources/icon/`。"""
    return ui_dir() / "resources" / "icon"


def qss_url(path: Path) -> str:
    # QSS url(...) 在 Windows 下更稳妥使用 / 分隔符
    return path.as_posix()

