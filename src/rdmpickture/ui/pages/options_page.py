"""选项页（design §2.0.10）。"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from rdmpickture.core.settings import VALID_THEMES, AppSettings, save_settings


class OptionsPage(QWidget):
    """主页个性化、主题与侧栏 UI 测试入口开关。"""

    settings_changed = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._loading = True

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)

        g_home = QGroupBox("主页与个性化")
        form_home = QFormLayout(g_home)
        self._name = QLineEdit()
        self._name.setPlaceholderText("User")
        form_home.addRow("用户名：", self._name)

        self._slogan_on = QCheckBox("显示欢迎区标语（第二行）")
        form_home.addRow(self._slogan_on)

        self._slogan_text = QLineEdit()
        form_home.addRow("标语内容：", self._slogan_text)

        self._slogan_pt = QSpinBox()
        self._slogan_pt.setRange(18, 36)
        self._slogan_pt.setSuffix(" pt")
        form_home.addRow("标语字号：", self._slogan_pt)

        g_theme = QGroupBox("界面")
        form_theme = QFormLayout(g_theme)
        self._theme = QComboBox()
        for t in VALID_THEMES:
            self._theme.addItem(t, t)
        form_theme.addRow("主题：", self._theme)

        g_dev = QGroupBox("侧栏与调试")
        form_dev = QFormLayout(g_dev)
        self._show_ui_test = QCheckBox("在侧栏显示「UI 测试」入口")
        form_dev.addRow(self._show_ui_test)
        hint = QLabel("关闭后若当前在 UI 测试页，将自动返回主页。")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: palette(mid);")
        form_dev.addRow(hint)
        self._show_tile_grid = QCheckBox("显示磁贴网格（仅影响可拖拽磁贴区域）")
        form_dev.addRow(self._show_tile_grid)
        self._tile_auto_place_preferred_cols = QSpinBox()
        self._tile_auto_place_preferred_cols.setRange(1, 64)
        form_dev.addRow("自动放置磁贴优先列数：", self._tile_auto_place_preferred_cols)
        self._tile_view_right_padding_px = QSpinBox()
        self._tile_view_right_padding_px.setRange(0, 300)
        self._tile_view_right_padding_px.setSuffix(" px")
        form_dev.addRow("磁贴视图右侧留白：", self._tile_view_right_padding_px)


        root.addWidget(g_home)
        root.addWidget(g_theme)
        root.addWidget(g_dev)
        root.addStretch()

        self._name.textChanged.connect(self._persist)
        self._slogan_on.toggled.connect(self._persist)
        self._slogan_text.textChanged.connect(self._persist)
        self._slogan_pt.valueChanged.connect(self._persist)
        self._theme.currentIndexChanged.connect(self._persist)
        self._show_ui_test.toggled.connect(self._persist)
        self._show_tile_grid.toggled.connect(self._persist)
        self._tile_auto_place_preferred_cols.valueChanged.connect(self._persist)
        self._tile_view_right_padding_px.valueChanged.connect(self._persist)

        self._loading = False

    def load(self, s: AppSettings) -> None:
        self._loading = True
        self._name.setText(s.display_name)
        self._slogan_on.setChecked(s.slogan_visible)
        self._slogan_text.setText(s.slogan_text)
        self._slogan_pt.setValue(s.slogan_pt)
        idx = self._theme.findData(s.theme_id)
        self._theme.setCurrentIndex(max(0, idx))
        self._show_ui_test.setChecked(s.show_ui_test_nav)
        self._show_tile_grid.setChecked(s.show_tile_grid)
        self._tile_auto_place_preferred_cols.setValue(s.tile_auto_place_preferred_cols)
        self._tile_view_right_padding_px.setValue(s.tile_view_right_padding_px)
        self._loading = False

    def current_settings(self) -> AppSettings:
        return AppSettings(
            display_name=self._name.text(),
            slogan_visible=self._slogan_on.isChecked(),
            slogan_text=self._slogan_text.text(),
            slogan_pt=self._slogan_pt.value(),
            theme_id=self._theme.currentData(),
            show_ui_test_nav=self._show_ui_test.isChecked(),
            show_tile_grid=self._show_tile_grid.isChecked(),
            tile_auto_place_preferred_cols=self._tile_auto_place_preferred_cols.value(),
            tile_view_right_padding_px=self._tile_view_right_padding_px.value(),
        ).normalized()

    def _persist(self) -> None:
        if self._loading:
            return
        s = self.current_settings()
        save_settings(s)
        self.settings_changed.emit(s)
