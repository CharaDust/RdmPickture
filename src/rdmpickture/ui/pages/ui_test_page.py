"""UI 测试页（design §2.0.11）：主题与控件样本。"""

from __future__ import annotations

from PySide6.QtGui import QFontMetrics
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from rdmpickture.core.settings import AppSettings
from rdmpickture.ui.content_display.list_table.view import ContentListTableWidget
from rdmpickture.ui.content_display.public.factory import generate_content_rows
from rdmpickture.ui.content_display.tiles.inventory_grid import InventoryGridWidget, GridPos

# 内容物：显示方式与排序联动（磁贴 ↔ 自由排序；杂志/瀑布 ↔ 非自由排序）
_VIEW_MODE_LIST = "列表"
_VIEW_MODES_WHEN_FREE_SORT = (
    "磁贴（仅自由排序可用）",
    "网格图标（大）",
    "网格图标（中）",
    "网格图标（小）",
    _VIEW_MODE_LIST,
)
_VIEW_MODES_WHEN_NOT_FREE_SORT = (
    "网格图标（大）",
    "网格图标（中）",
    "网格图标（小）",
    _VIEW_MODE_LIST,
    "杂志",
    "瀑布",
)

# 「排序」首项固定；其余项由内容物列表的表头动态生成（见 design §2.0.11b）
_SORT_FREE_LABEL = "自由排序"
_DEFAULT_SORT_BY_HEADER = "名称"


def sort_combo_labels_from_column_headers(headers: tuple[str, ...]) -> list[str]:
    """由列表表头生成「排序」下拉框条目：自由排序 + 按<表头>（内容物数据库约定，见 design §2.0.11b）。"""
    return [_SORT_FREE_LABEL] + [f"按{h}" for h in headers]


class UiTestPage(QWidget):
    def __init__(self, *, show_tile_grid: bool = False, theme_id: str = "QTDefault") -> None:
        super().__init__()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        inner = QWidget()
        v = QVBoxLayout(inner)
        v.setSpacing(16)
        v.setContentsMargins(16, 16, 16, 24)

        title = QLabel("UI 测试页（title）")
        # 主题 QSS 可能通过 QWidget 统一设置 font-size，需在控件级别显式覆盖
        title.setStyleSheet("font-size: 22pt; background: transparent;")
        v.addWidget(title)

        subtitle = QLabel("主题与排版自检（subtitle）")
        subtitle.setStyleSheet("font-size: 18pt; background: transparent;")
        v.addWidget(subtitle)

        tag = QLabel("切换主题后对照本页（tag）")
        tag.setStyleSheet("font-size: 9pt; background: transparent; color: #999999;")
        v.addWidget(tag)

        body = QLabel(
            "本页集中展示与全应用共用的排版与控件样式，便于切换主题后回归检视。"
            "正文区用于观察<strong>行距</strong>与次要文字色；各模块应复用同一套 token，而非单独硬编码。（body）"
        )
        body.setWordWrap(True)
        body.setStyleSheet("background: transparent;")
        v.addWidget(body)

        tiles_subtitle = QLabel("磁贴")
        tiles_subtitle.setStyleSheet("font-size: 18pt; background: transparent;")
        v.addWidget(tiles_subtitle)

        self._inventory_grid = InventoryGridWidget(
            cols=10, rows=6, cell_px=48, gap_px=4, draw_grid=show_tile_grid
        )
        self._inventory_grid.add_tile(
            span_cols=4, span_rows=4, pos=GridPos(0, 0), bg_color="#5c9fd6", label="大 4×4"
        )
        self._inventory_grid.add_tile(
            span_cols=2, span_rows=2, pos=GridPos(4, 0), bg_color="#7eb87e", label="中 2×2"
        )
        self._inventory_grid.add_tile(
            span_cols=1, span_rows=1, pos=GridPos(6, 0), bg_color="#d4a84b", label="小 1×1"
        )
        v.addWidget(self._inventory_grid, alignment=Qt.AlignmentFlag.AlignLeft)

        form = QWidget()
        fg = QGridLayout(form)
        fg.setHorizontalSpacing(12)
        fg.setVerticalSpacing(10)

        r1 = QRadioButton("单选项 A")
        r2 = QRadioButton("单选项 B")
        r1.setChecked(True)
        fg.addWidget(QLabel("单选："), 0, 0, Qt.AlignmentFlag.AlignTop)
        rb = QVBoxLayout()
        rb.addWidget(r1)
        rb.addWidget(r2)
        rbw = QWidget()
        rbw.setLayout(rb)
        fg.addWidget(rbw, 0, 1)

        fg.addWidget(QLabel("复选："), 1, 0, Qt.AlignmentFlag.AlignTop)
        fg.addWidget(QCheckBox("示例复选框"), 1, 1)

        fg.addWidget(QLabel("单行输入："), 2, 0)
        fg.addWidget(QLineEdit("占位文本"), 2, 1)

        fg.addWidget(QLabel("下拉框："), 3, 0)
        cb = QComboBox()
        cb.addItems(["选项一", "选项二", "选项三"])
        fg.addWidget(cb, 3, 1)

        slider_row = QHBoxLayout()
        sl = QSlider(Qt.Orientation.Horizontal)
        sl.setRange(0, 100)
        sl.setValue(40)
        val = QLabel("40")
        val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        # 固定宽度，避免数值位数变化导致布局抖动（0~100 => 3 位）
        fm = QFontMetrics(val.font())
        val.setFixedWidth(fm.horizontalAdvance("000") + 8)
        sl.valueChanged.connect(lambda x: val.setText(str(x)))
        slider_row.addWidget(sl, 1)
        slider_row.addWidget(val)
        sw = QWidget()
        sw.setLayout(slider_row)
        fg.addWidget(QLabel("滑动条："), 4, 0)
        fg.addWidget(sw, 4, 1)

        fg.addWidget(QLabel("按钮："), 5, 0, Qt.AlignmentFlag.AlignTop)
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.setContentsMargins(0, 0, 0, 0)

        b1 = QPushButton("普通按钮")
        b2 = QPushButton("可勾选")
        b2.setCheckable(True)
        b2.setChecked(True)
        b3 = QPushButton("禁用")
        b3.setEnabled(False)
        b4 = QPushButton("强调/默认")
        b4.setDefault(True)

        btn_row.addWidget(b1)
        btn_row.addWidget(b2)
        btn_row.addWidget(b3)
        btn_row.addWidget(b4)
        btn_row.addStretch()

        bw = QWidget()
        bw.setLayout(btn_row)
        fg.addWidget(bw, 5, 1)

        sp = QSpinBox()
        sp.setRange(-999, 999)
        sp.setValue(12)
        fg.addWidget(QLabel("数字调节："), 6, 0)
        fg.addWidget(sp, 6, 1)

        form_subtitle = QLabel("表单")
        form_subtitle.setStyleSheet("font-size: 18pt; background: transparent;")
        v.addWidget(form_subtitle)

        v.addWidget(form)

        content_subtitle = QLabel("内容物")
        content_subtitle.setStyleSheet("font-size: 18pt; background: transparent;")
        v.addWidget(content_subtitle)

        content_ctrl = QWidget()
        content_row = QHBoxLayout(content_ctrl)
        content_row.setContentsMargins(0, 0, 0, 0)
        content_row.setSpacing(16)

        content_row.addWidget(QLabel("显示方式："), 0, Qt.AlignmentFlag.AlignVCenter)
        self._view_mode_combo = QComboBox()
        content_row.addWidget(self._view_mode_combo, 1)

        content_row.addWidget(QLabel("排序："), 0, Qt.AlignmentFlag.AlignVCenter)
        self._sort_combo = QComboBox()
        content_row.addWidget(self._sort_combo, 1)

        # 参与「排序」下拉的表头（不含半隐藏列「缩略图」；含「大小」）
        self._content_column_headers: tuple[str, ...] = (
            "名称",
            "时间",
            "大小",
            "额外表头1",
            "额外表头2",
        )
        self._populate_sort_options_from_headers(self._content_column_headers)

        self._sort_combo.currentIndexChanged.connect(self._apply_view_modes_for_current_sort)
        self._apply_view_modes_for_current_sort()

        v.addWidget(content_ctrl)

        self._content_list = ContentListTableWidget(
            generate_content_rows(20), theme_id=theme_id
        )
        self._sort_combo.currentTextChanged.connect(self._on_content_sort_changed)
        self._on_content_sort_changed(self._sort_combo.currentText())

        self._content_view_stack = QStackedWidget()
        self._content_view_stack.addWidget(self._content_list)
        self._content_view_other = QLabel("当前显示方式尚未实现样式样本。")
        self._content_view_other.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._content_view_other.setStyleSheet("color: palette(mid);")
        self._content_view_stack.addWidget(self._content_view_other)
        v.addWidget(self._content_view_stack, 1)

        self._view_mode_combo.currentTextChanged.connect(self._on_content_view_mode_changed)
        self._on_content_view_mode_changed(self._view_mode_combo.currentText())

        scroll.setWidget(inner)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

    def _populate_sort_options_from_headers(
        self,
        headers: tuple[str, ...],
        *,
        default_sort_label: str | None = None,
    ) -> None:
        """根据列表表头填充「排序」下拉框；默认选中「按名称」（若存在）。"""
        self._content_column_headers = headers
        labels = sort_combo_labels_from_column_headers(headers)
        prev = self._sort_combo.currentText()
        self._sort_combo.blockSignals(True)
        self._sort_combo.clear()
        self._sort_combo.addItems(labels)
        default_label = default_sort_label or f"按{_DEFAULT_SORT_BY_HEADER}"
        if default_label in labels:
            self._sort_combo.setCurrentText(default_label)
        elif prev in labels:
            self._sort_combo.setCurrentText(prev)
        else:
            self._sort_combo.setCurrentIndex(0)
        self._sort_combo.blockSignals(False)

    def set_content_column_headers(
        self,
        headers: tuple[str, ...],
        *,
        default_sort_label: str | None = None,
    ) -> None:
        """由内容物组的列表表头更新「排序」下拉框（业务层应保证含「名称」「时间」等约定列）。"""
        self._populate_sort_options_from_headers(headers, default_sort_label=default_sort_label)
        self._apply_view_modes_for_current_sort()

    def _apply_view_modes_for_current_sort(self) -> None:
        """按排序方式约束「显示方式」可选项；非法时回退为「列表」（默认按名称，见 design §2.0.11b）。"""
        free = self._sort_combo.currentText() == _SORT_FREE_LABEL
        modes = _VIEW_MODES_WHEN_FREE_SORT if free else _VIEW_MODES_WHEN_NOT_FREE_SORT
        prev = self._view_mode_combo.currentText()
        self._view_mode_combo.blockSignals(True)
        self._view_mode_combo.clear()
        self._view_mode_combo.addItems(modes)
        self._view_mode_combo.blockSignals(False)
        if prev in modes:
            self._view_mode_combo.setCurrentText(prev)
        else:
            self._view_mode_combo.setCurrentText(_VIEW_MODE_LIST)
        if hasattr(self, "_content_view_stack"):
            self._on_content_view_mode_changed(self._view_mode_combo.currentText())

    def _on_content_view_mode_changed(self, text: str) -> None:
        if text == _VIEW_MODE_LIST:
            self._content_view_stack.setCurrentWidget(self._content_list)
        else:
            self._content_view_stack.setCurrentWidget(self._content_view_other)

    def _on_content_sort_changed(self, text: str) -> None:
        self._content_list.apply_sort(text)

    def apply_settings(self, s: AppSettings) -> None:
        """同步选项中的「显示磁贴网格」到可拖拽磁贴区域。"""
        self._inventory_grid.set_draw_grid(s.show_tile_grid)
        self._content_list.apply_list_theme(s.theme_id)
