"""设置模型与持久化（不启动 GUI）。"""

from pathlib import Path

import pytest

from rdmpickture.core import settings as settings_mod
from rdmpickture.core.settings import AppSettings, load_settings, save_settings
from rdmpickture.ui import theme as theme_mod


def test_normalized_invalid_theme() -> None:
    s = AppSettings(theme_id="NotATheme").normalized()
    assert s.theme_id == settings_mod.DEFAULT_THEME
    assert settings_mod.DEFAULT_THEME == "QTDefault"


def test_qt_default_theme_has_no_qss() -> None:
    assert theme_mod.theme_stylesheet("QTDefault") == ""


def test_normalized_slogan_pt_clamped() -> None:
    assert AppSettings(slogan_pt=10).normalized().slogan_pt == 18
    assert AppSettings(slogan_pt=99).normalized().slogan_pt == 36


def test_roundtrip_json(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings_mod, "user_data_dir", lambda: tmp_path)
    s = AppSettings(
        display_name="测试用户",
        slogan_visible=False,
        slogan_text="自定义",
        slogan_pt=20,
        theme_id="Fluent11",
        show_ui_test_nav=False,
        show_widget_inspector=True,
        show_tile_grid=True,
        pick_common_groups=[
            {"name": "风景", "path": "D:/Pictures/Landscape"},
            {"name": "人像", "path": "./portraits"},
        ],
    )
    save_settings(s)
    loaded = load_settings()
    assert loaded.display_name == "测试用户"
    assert loaded.slogan_visible is False
    assert loaded.slogan_text == "自定义"
    assert loaded.slogan_pt == 20
    assert loaded.theme_id == "Fluent11"
    assert loaded.show_ui_test_nav is False
    assert loaded.show_widget_inspector is True
    assert loaded.show_tile_grid is True
    assert loaded.pick_common_groups == [
        {"name": "风景", "path": "D:/Pictures/Landscape"},
        {"name": "人像", "path": "./portraits"},
    ]
