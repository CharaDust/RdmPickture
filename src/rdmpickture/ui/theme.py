"""全局主题：QSS 或 Qt 标准样式绘制（见 design §2.0.5）。"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication, QStyle, QStyleFactory

from rdmpickture.core.settings import DEFAULT_THEME, VALID_THEMES
from rdmpickture.ui.themes.base import ui_dir
from rdmpickture.ui.themes import THEMES

THEME_PROP = "_rdm_theme_id"

# 启动时缓存：在首次 setStyleSheet 之前记录的平台 QStyle，供 QTDefault 恢复标准绘制。
_cached_base_style: QStyle | None = None


def cache_default_style(app: QApplication) -> None:
    """在首次对应用设置任何 ``setStyleSheet`` 之前调用，缓存 Qt 默认/平台样式。"""
    _ensure_base_style(app)


def _ensure_base_style(app: QApplication) -> None:
    global _cached_base_style
    if _cached_base_style is not None:
        return
    keys = QStyleFactory.keys()
    name = app.style().objectName()
    if name and name in keys:
        _cached_base_style = QStyleFactory.create(name)
        if _cached_base_style is not None:
            return
    for preferred in ("windowsvista", "windows11", "windows", "macos", "fusion"):
        if preferred in keys:
            _cached_base_style = QStyleFactory.create(preferred)
            if _cached_base_style is not None:
                return
    if keys:
        _cached_base_style = QStyleFactory.create(keys[0])

_THEME_BUILDERS = {t.theme_id: t.build_qss for t in THEMES}

_THEME_WIDGET_STYLE_SUPPORT = {
    "QTDefault": set(),
    **{t.theme_id: t.widget_support for t in THEMES},
}
_loaded_font_files: set[str] = set()


def _try_load_theme_font(path: Path) -> None:
    s = str(path.resolve())
    if s in _loaded_font_files:
        return
    if not path.is_file():
        return
    fid = QFontDatabase.addApplicationFont(s)
    if fid != -1:
        _loaded_font_files.add(s)


def _ensure_theme_fonts(theme_id: str) -> None:
    if theme_id != "Minecraft":
        return
    font_dir = ui_dir() / "resources" / "font" / "minecraft"
    for name in ("unifont.ttf", "unifont.otf", "unifont-*.ttf", "unifont-*.otf"):
        for fp in font_dir.glob(name):
            _try_load_theme_font(fp)


def normalize_theme_id(theme_id: str) -> str:
    tid = theme_id if theme_id in VALID_THEMES else DEFAULT_THEME
    return tid if tid in _THEME_BUILDERS or tid == "QTDefault" else "QTDefault"


def theme_supports_widget(theme_id: str, widget_key: str) -> bool:
    tid = normalize_theme_id(theme_id)
    return widget_key in _THEME_WIDGET_STYLE_SUPPORT.get(tid, set())


def current_theme_id(app: QApplication | None) -> str:
    if app is None:
        return DEFAULT_THEME
    v = app.property(THEME_PROP)
    if isinstance(v, str):
        return normalize_theme_id(v)
    return DEFAULT_THEME


def theme_stylesheet(theme_id: str) -> str:
    tid = normalize_theme_id(theme_id)
    if tid == "QTDefault":
        return ""
    builder = _THEME_BUILDERS.get(tid)
    if builder is None:
        return ""
    return builder()


def apply_theme(app: QApplication | None, theme_id: str) -> None:
    if app is None:
        return
    tid = normalize_theme_id(theme_id)
    _ensure_theme_fonts(tid)
    app.setProperty(THEME_PROP, tid)
    qss = theme_stylesheet(tid)
    if tid == "QTDefault" or not qss:
        app.setStyleSheet("")
        _ensure_base_style(app)
        if _cached_base_style is not None:
            app.setStyle(_cached_base_style)
        return
    app.setStyleSheet(qss)
