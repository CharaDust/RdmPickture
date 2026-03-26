"""内容物列表视图（显示方式「列表」）：行高、缩略图列、文本对齐。"""

from __future__ import annotations

import random
import time
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QEvent, QModelIndex, QObject, QPoint, QPointF, QMimeData, Qt
from PySide6.QtGui import (
    QColor,
    QDrag,
    QDragEnterEvent,
    QDragMoveEvent,
    QDropEvent,
    QFontMetrics,
    QMouseEvent,
    QPainter,
    QPalette,
    QPixmap,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QSizePolicy,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from rdmpickture.ui.theme import normalize_theme_id
from rdmpickture.ui.themes.base import ui_dir

# Metro 系列等自定义 QSS 主题下的列表密度示例（design §2.0.11c）
_METRO_ROW_H = 60
_METRO_THUMB_PX = 40
_METRO_THUMB_COL_W = 56  # 40 + 左右留白

_SORT_FREE = "自由排序"

# 自由排序时左侧拖拽提示列（半隐藏表头，不参与「排序」下拉；语义名仅作文档）
_DRAG_SORT_HEADER_SEMANTIC = "拖拽以自由排序"
_DRAG_SORT_COL_WIDTH = 24
_DRAG_HINT_DRAW_W = 10
_DRAG_HINT_DRAW_H = 24
# 左侧拖拽列发起的行重排（自定义 MIME，避免 InternalMove 与 cell widget 错位）
_MIME_FREE_SORT_ROW_INDEX = "application/x-rdmpickture-free-sort-row"

# 内容物列表区域最小高度（各主题一致）
_CONTENT_LIST_MIN_HEIGHT_PX = 400

# Metro8 / Metro10：无网格线、透明底；悬停/选中整行底色与黑色文字在代码中绘制（避免 QSS 仅单格 :hover）
_METRO_HOVER_BG = QColor(0xE6, 0xE6, 0xE6)
_METRO_SEL_BG = QColor(0xCC, 0xCC, 0xCC)
_METRO_TEXT_FG = QColor(0, 0, 0)
_METRO_TABLE_QSS = """
QTableWidget {
    background-color: transparent;
    border: none;
    outline: none;
}
QTableWidget::item {
    background-color: transparent;
    border: none;
    outline: none;
}
QTableWidget::item:focus {
    outline: none;
    border: none;
}
QTableWidget:focus {
    outline: none;
}
QHeaderView::section {
    background-color: transparent;
}
"""


def _is_metro_list_theme(theme_id: str) -> bool:
    return theme_id in ("Metro8", "Metro10")


def _qt_list_thumb_px() -> int:
    """QTDefault：使用当前 QStyle 的列表/图标度量，贴近平台标准控件。"""
    app = QApplication.instance()
    if app is None:
        return 32
    st = app.style()
    pm = QStyle.PixelMetric
    for name in ("PM_ListViewIconSize", "PM_LargeIconSize", "PM_SmallIconSize"):
        if hasattr(pm, name):
            v = st.pixelMetric(getattr(pm, name))
            if v > 0:
                return int(v)
    return 32


def _exampic_paths() -> list[Path]:
    d = ui_dir() / "resources" / "exampic"
    if not d.is_dir():
        return []
    return sorted(d.glob("*.png"))


def format_size_bytes_display(bytes_value: int) -> str:
    """大小列展示：字节数为整型，千分位分隔，无单位后缀（单位由列语义约定）。"""
    return f"{int(bytes_value):,}"


# 文本列表头（与排序下拉中的「按<表头>」一致）；半隐藏列（缩略图、拖拽）单独占列
_TEXT_HEADERS = ("名称", "时间", "大小", "额外表头1", "额外表头2")


def _alignment_for_column_header(header_name: str) -> Qt.AlignmentFlag:
    """左右对齐由表头对应的列数据类型决定，而非单元格当前文本形态。"""
    if header_name == "大小":
        return Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
    return Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter


@dataclass(frozen=True)
class ContentRow:
    """一行内容物（列表 + 排序键）。"""

    thumb_path: Path
    name: str
    sort_ts: float
    time_display: str
    size_display: str
    size_sort_key: int
    extra1: str
    extra2: str


def generate_sample_content_rows(n: int = 20) -> list[ContentRow]:
    """生成测试用内容物行：缩略图轮询 exampic；名称 UUID；时间随机；大小为字节整数。"""
    rng = random.Random()
    pics = _exampic_paths()
    if not pics:
        pics = [Path()]

    now = time.time()
    start = now - 5 * 365 * 86400
    rows: list[ContentRow] = []
    for i in range(n):
        path = pics[i % len(pics)]
        ts = rng.uniform(start, now)
        t_disp = datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")

        sz_key = rng.randint(256, 9_999_999_999)
        size_disp = format_size_bytes_display(sz_key)

        extra1 = ""
        if rng.random() >= 0.25:
            extra1 = "".join(rng.choices("abcdefghijklmnopqrstuvwxyz", k=rng.randint(3, 14)))

        rows.append(
            ContentRow(
                thumb_path=path,
                name=str(uuid.uuid4()),
                sort_ts=ts,
                time_display=t_disp,
                size_display=size_disp,
                size_sort_key=sz_key,
                extra1=extra1,
                extra2="",
            )
        )
    return rows


class _DragSortHintWidget(QWidget):
    """三行×二列共六个圆点；从此列按下拖拽以调整行顺序。"""

    def __init__(self, table: "ContentListTableWidget", row_index: int) -> None:
        super().__init__(table)
        self._table = table
        self._row_index = row_index
        self._press_pos: QPointF | None = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setMouseTracking(True)

    def paintEvent(self, event):  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setBrush(QColor(0x66, 0x66, 0x66))
        painter.setPen(Qt.PenStyle.NoPen)
        w, h = self.width(), self.height()
        # 六点绘制区域固定为 10x24，并在单元格内居中。
        draw_w = min(_DRAG_HINT_DRAW_W, w)
        draw_h = min(_DRAG_HINT_DRAW_H, h)
        ox = (w - draw_w) / 2.0
        oy = (h - draw_h) / 2.0
        rows, cols = 3, 2
        margin = 1
        aw = max(1, draw_w - 2 * margin)
        ah = max(1, draw_h - 2 * margin)
        dot_r = max(1.0, min(aw, ah) / 8.0)
        for ri in range(rows):
            for ci in range(cols):
                cx = ox + margin + aw * (ci + 0.5) / cols
                cy = oy + margin + ah * (ri + 0.5) / rows
                painter.drawEllipse(QPointF(cx, cy), dot_r, dot_r)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_pos = event.position()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # type: ignore[override]
        if self._press_pos is None or not (event.buttons() & Qt.MouseButton.LeftButton):
            return super().mouseMoveEvent(event)
        if (event.position() - self._press_pos).manhattanLength() < QApplication.startDragDistance():
            return super().mouseMoveEvent(event)
        self._press_pos = None
        self._start_drag()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # type: ignore[override]
        self._press_pos = None
        super().mouseReleaseEvent(event)

    def _start_drag(self) -> None:
        if not self._table._sort_is_free():
            return
        self._table._start_free_drag(self._row_index, self)


class _MetroContentListDelegate(QStyledItemDelegate):
    """Metro：自绘背景+文字，不调用 QStyledItemDelegate.paint（其内部 PE_PanelItemViewItem 会画系统蓝底）。"""

    def __init__(self, table: "ContentListTableWidget", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._table = table

    def initStyleOption(self, option: QStyleOptionViewItem, index):  # type: ignore[override]
        super().initStyleOption(option, index)
        if not self._table._column_is_text_data(index.column()):
            return
        option.palette.setColor(QPalette.ColorRole.Text, _METRO_TEXT_FG)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index):  # type: ignore[override]
        if not self._table._column_is_text_data(index.column()):
            return
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)

        table = self._table
        row = index.row()
        sel = table.selectionModel().isRowSelected(row, QModelIndex())
        hr = table._hover_row

        painter.save()
        painter.setClipRect(opt.rect)
        if sel:
            painter.fillRect(opt.rect, _METRO_SEL_BG)
        elif hr is not None and row == hr:
            painter.fillRect(opt.rect, _METRO_HOVER_BG)

        painter.setPen(_METRO_TEXT_FG)
        painter.setFont(opt.font)
        margin = 4
        tr = opt.rect.adjusted(margin, 0, -margin, 0)
        text = opt.text
        fm = QFontMetrics(opt.font)
        elided = fm.elidedText(text, Qt.TextElideMode.ElideRight, max(1, tr.width()))
        painter.drawText(tr, int(opt.displayAlignment), elided)
        painter.restore()


class ContentListTableWidget(QTableWidget):
    """列表显示方式：QTDefault 用平台样式度量；其它主题用 Metro 系列示例尺寸（60px / 40×40）。"""

    def __init__(
        self,
        rows: list[ContentRow],
        parent: QWidget | None = None,
        *,
        theme_id: str = "QTDefault",
    ) -> None:
        super().__init__(parent)
        self._original_rows = list(rows)
        self._theme_id_normalized = normalize_theme_id(theme_id)
        self._last_sort_label = "按名称"
        self._use_metro_sample = False
        self._thumb_px = _METRO_THUMB_PX
        self._thumb_col_w = _METRO_THUMB_COL_W
        self._apply_list_metrics()

        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.verticalHeader().setVisible(False)
        self.setWordWrap(False)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.MinimumExpanding)
        self.setMinimumHeight(_CONTENT_LIST_MIN_HEIGHT_PX)

        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)

        self._hover_row: int | None = None
        self._drag_active = False
        self._drag_source_row: int | None = None
        self._drag_placeholder_row: int | None = None
        self.viewport().installEventFilter(self)
        self.selectionModel().selectionChanged.connect(self._on_metro_selection_changed)

        self._apply_metro_table_chrome()
        self.apply_sort(self._last_sort_label)

    def _clear_drag_preview_state(self, *, restore_view: bool) -> None:
        """清理拖拽过程状态；可选是否立即按自由排序重绘恢复视图。"""
        self._drag_active = False
        self._drag_source_row = None
        self._drag_placeholder_row = None
        if restore_view and self._sort_is_free():
            self.apply_sort(_SORT_FREE)

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # type: ignore[override]
        if obj is self.viewport() and _is_metro_list_theme(self._theme_id_normalized):
            et = event.type()
            if et == QEvent.Type.MouseMove and isinstance(event, QMouseEvent):
                y = int(event.position().y())
                row = self.rowAt(y)
                self._set_metro_hover_row(row if row >= 0 else None)
            elif et == QEvent.Type.Leave:
                self._set_metro_hover_row(None)
        return super().eventFilter(obj, event)

    def _set_metro_hover_row(self, row: int | None) -> None:
        if not _is_metro_list_theme(self._theme_id_normalized):
            return
        if row == self._hover_row:
            return
        self._hover_row = row
        self._metro_apply_row_appearance()

    def _on_metro_selection_changed(self) -> None:
        if _is_metro_list_theme(self._theme_id_normalized):
            self._metro_apply_row_appearance()

    def _metro_apply_row_appearance(self) -> None:
        """Metro：拖拽列、缩略图列与文本行底色一致；文本列由 _MetroContentListDelegate 绘制。"""
        if not _is_metro_list_theme(self._theme_id_normalized):
            return
        selected_rows = {idx.row() for idx in self.selectionModel().selectedRows()}
        hr = self._hover_row

        for r in range(self.rowCount()):
            is_sel = r in selected_rows
            is_hov = hr is not None and r == hr and not is_sel

            def _style_cell_widget(w: QWidget | None) -> None:
                if w is None:
                    return
                if is_sel:
                    w.setStyleSheet(f"background-color: {_METRO_SEL_BG.name()}; border: none;")
                elif is_hov:
                    w.setStyleSheet(f"background-color: {_METRO_HOVER_BG.name()}; border: none;")
                else:
                    w.setStyleSheet("background-color: transparent; border: none;")

            if self._sort_is_free():
                _style_cell_widget(self.cellWidget(r, 0))
                _style_cell_widget(self.cellWidget(r, 1))
            else:
                _style_cell_widget(self.cellWidget(r, 0))

        self.viewport().update()

    def _sort_is_free(self) -> bool:
        return self._last_sort_label == _SORT_FREE

    def _column_is_text_data(self, col: int) -> bool:
        """是否为文本数据列（可交委托绘制）。"""
        if self._sort_is_free():
            return col >= 2
        return col >= 1

    def _horizontal_header_labels(self) -> list[str]:
        if self._sort_is_free():
            return ["", "", "名称", "时间", "大小", "额外表头1", "额外表头2"]
        return ["", "名称", "时间", "大小", "额外表头1", "额外表头2"]

    def _setup_columns_for_current_sort(self) -> None:
        """根据当前排序模式切换列结构与列宽。"""
        free = self._sort_is_free()
        ncols = 7 if free else 6
        self.setColumnCount(ncols)
        self.setHorizontalHeaderLabels(self._horizontal_header_labels())
        _hdr_center = int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter)
        for c in range(ncols):
            hi = self.horizontalHeaderItem(c)
            if hi is not None:
                hi.setTextAlignment(_hdr_center)
        if free:
            hi0 = self.horizontalHeaderItem(0)
            if hi0 is not None:
                hi0.setToolTip(_DRAG_SORT_HEADER_SEMANTIC)
        h = self.horizontalHeader()
        if free:
            h.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
            self.setColumnWidth(0, _DRAG_SORT_COL_WIDTH)
            h.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
            self.setColumnWidth(1, self._thumb_col_w)
            for c in range(2, 7):
                h.setSectionResizeMode(c, QHeaderView.ResizeMode.Stretch)
        else:
            h.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
            self.setColumnWidth(0, self._thumb_col_w)
            for c in range(1, 6):
                h.setSectionResizeMode(c, QHeaderView.ResizeMode.Stretch)

        self._apply_drag_drop_config()

    def _apply_drag_drop_config(self) -> None:
        """自由排序：接受从左侧拖拽列发起的 MIME 行重排；其它模式关闭拖放。"""
        if self._sort_is_free():
            self.setAcceptDrops(True)
            self.viewport().setAcceptDrops(True)
        else:
            self.setAcceptDrops(False)
            self.viewport().setAcceptDrops(False)

    def _event_pos_in_viewport(self, event: QDropEvent) -> QPoint:
        """将 drop 事件坐标统一到 viewport 坐标系。"""
        return event.position().toPoint()

    def _dest_row_from_drop(self, event: QDropEvent) -> int | None:
        """拖放目标：插入到原列表中第 r 行之前；r == rowCount() 表示末尾。"""
        pos = self._event_pos_in_viewport(event)
        n = self.rowCount()
        if n <= 0:
            return None
        idx = self.indexAt(pos)
        if idx.isValid():
            # 落在单元格上半区：插到该行前；下半区：插到该行后（更符合直觉）
            row = idx.row()
            rect = self.visualRect(idx)
            if pos.y() >= rect.center().y():
                return min(n, row + 1)
            return row
        r = self.rowAt(pos.y())
        if r >= 0:
            return r
        if pos.y() >= self.viewport().rect().bottom() - 2:
            return n
        return None

    def _move_row_logical(self, src: int, r: int) -> None:
        """将 src 行移动到「插入到原第 r 行之前」的位置；r == n 表示移到末尾。"""
        if not self._sort_is_free():
            return
        rows = list(self._original_rows)
        n = len(rows)
        if src < 0 or src >= n or r < 0 or r > n:
            return
        if src == r:
            return
        item = rows.pop(src)
        if r >= n:
            rows.append(item)
        elif src < r:
            rows.insert(r - 1, item)
        else:
            rows.insert(r, item)
        self._original_rows = rows
        self.apply_sort(_SORT_FREE)

    def _row_visual_height(self, row: int) -> int:
        """获取用于占位行显示的行高（有值用当前行高，否则按主题默认值）。"""
        h = self.rowHeight(row)
        return h if h > 0 else (_METRO_ROW_H if self._use_metro_sample else 28)

    def _placeholder_row_from_dest(self, src: int, r: int, n: int) -> int:
        """将目标插入位 r（原序列语义）映射为预览空位行号。"""
        if n <= 0:
            return 0
        if r >= n:
            return n - 1
        if r <= src:
            return r
        return r - 1

    def _render_rows(self, rows: list[ContentRow], *, placeholder_row: int | None = None) -> None:
        """统一渲染当前表格；placeholder_row 非空时在该行绘制拖拽空位。"""
        self._hover_row = None
        self.clearContents()
        self.setRowCount(len(rows))
        for i, row in enumerate(rows):
            if self._use_metro_sample:
                self.setRowHeight(i, _METRO_ROW_H)
            if placeholder_row is not None and i == placeholder_row:
                self._fill_placeholder_row(i)
            else:
                self._fill_row(i, row)
        if not self._use_metro_sample:
            for r in range(self.rowCount()):
                self.resizeRowToContents(r)
        if placeholder_row is not None and 0 <= placeholder_row < self.rowCount():
            self.setRowHeight(placeholder_row, max(20, self._row_visual_height(placeholder_row)))
        if _is_metro_list_theme(self._theme_id_normalized):
            self._metro_apply_row_appearance()

    def _fill_placeholder_row(self, row_idx: int) -> None:
        # 拖拽预览空位：整行留空，仅显示淡色虚线边框。
        ncols = self.columnCount()
        for c in range(ncols):
            it = QTableWidgetItem("")
            it.setFlags(Qt.ItemFlag.NoItemFlags)
            it.setBackground(QColor(0xF2, 0xF2, 0xF2, 120))
            self.setItem(row_idx, c, it)
        ph = QWidget()
        ph.setStyleSheet("border: 1px dashed #8a8a8a; background: rgba(0,0,0,0);")
        col = 1 if self._sort_is_free() else 0
        self.setCellWidget(row_idx, col, ph)

    def _ordered_rows_for_preview(self) -> tuple[list[ContentRow], int] | None:
        """生成拖拽预览序列：移动中项插入当前空位索引，并返回新空位行号。"""
        if not self._drag_active or self._drag_source_row is None or self._drag_placeholder_row is None:
            return None
        src = self._drag_source_row
        p = self._drag_placeholder_row
        rows = list(self._original_rows)
        if src < 0 or src >= len(rows):
            return None
        moving = rows.pop(src)
        if p < 0:
            p = 0
        if p > len(rows):
            p = len(rows)
        rows.insert(p, moving)
        return rows, p

    def _start_free_drag(self, src_row: int, drag_source: QWidget) -> None:
        """自由排序入口：创建拖拽图像、初始化空位预览并发起 Qt 拖放。"""
        if not self._sort_is_free():
            return
        n = len(self._original_rows)
        if src_row < 0 or src_row >= n:
            return
        self._drag_active = True
        self._drag_source_row = src_row
        self._drag_placeholder_row = src_row

        row_rect = self.visualRect(self.model().index(src_row, 0))
        if row_rect.isValid():
            row_rect.setLeft(0)
            row_rect.setRight(self.viewport().width() - 1)
            drag_pm = self.viewport().grab(row_rect)
        else:
            drag_pm = QPixmap()

        preview = self._ordered_rows_for_preview()
        if preview is not None:
            rows, p = preview
            self._render_rows(rows, placeholder_row=p)

        mime = QMimeData()
        mime.setData(_MIME_FREE_SORT_ROW_INDEX, str(src_row).encode("ascii"))
        drag = QDrag(drag_source)
        drag.setMimeData(mime)
        if not drag_pm.isNull():
            drag.setPixmap(drag_pm)
            # 鼠标热点对齐到左侧 6 点拖拽位（而不是整行中部）
            drag.setHotSpot(QPoint(max(0, _DRAG_SORT_COL_WIDTH // 2), max(0, drag_pm.height() // 2)))
        drag.exec(Qt.DropAction.MoveAction)

        # 若未经过 dropEvent 成功收尾（例如取消、目标无效），统一恢复。
        if self._drag_active:
            self._clear_drag_preview_state(restore_view=True)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # type: ignore[override]
        """仅自由排序 + 指定 MIME 时接收拖入。"""
        if self._sort_is_free() and event.mimeData().hasFormat(_MIME_FREE_SORT_ROW_INDEX):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:  # type: ignore[override]
        """拖动中实时更新空位位置（仅视觉预览，不写入数据）。"""
        if self._sort_is_free() and event.mimeData().hasFormat(_MIME_FREE_SORT_ROW_INDEX):
            if self._drag_active and self._drag_source_row is not None:
                r = self._dest_row_from_drop(event)
                n = len(self._original_rows)
                if r is not None and 0 <= r <= n:
                    p = self._placeholder_row_from_dest(self._drag_source_row, r, n)
                    if p != self._drag_placeholder_row:
                        self._drag_placeholder_row = p
                        preview = self._ordered_rows_for_preview()
                        if preview is not None:
                            rows, pr = preview
                            self._render_rows(rows, placeholder_row=pr)
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:  # type: ignore[override]
        """落下时提交重排；非法或同位落下则恢复原视图。"""
        if not self._sort_is_free() or not event.mimeData().hasFormat(_MIME_FREE_SORT_ROW_INDEX):
            super().dropEvent(event)
            return
        try:
            src = int(bytes(event.mimeData().data(_MIME_FREE_SORT_ROW_INDEX)).decode("ascii"))
        except ValueError:
            event.ignore()
            return
        r = self._dest_row_from_drop(event)
        n = len(self._original_rows)
        if r is None or src < 0 or src >= n:
            self._clear_drag_preview_state(restore_view=True)
            event.ignore()
            return
        if src == r:
            self._clear_drag_preview_state(restore_view=True)
            event.acceptProposedAction()
            return
        self._move_row_logical(src, r)
        self._clear_drag_preview_state(restore_view=False)
        event.acceptProposedAction()

    def _apply_list_metrics(self) -> None:
        tid = self._theme_id_normalized
        if tid == "QTDefault":
            self._use_metro_sample = False
            self._thumb_px = _qt_list_thumb_px()
            self._thumb_col_w = max(self._thumb_px + 16, 48)
        else:
            self._use_metro_sample = True
            self._thumb_px = _METRO_THUMB_PX
            self._thumb_col_w = _METRO_THUMB_COL_W

    def apply_list_theme(self, theme_id: str) -> None:
        """切换全局主题时同步列表几何（QTDefault ↔ Metro 示例尺寸）。"""
        tid = normalize_theme_id(theme_id)
        if tid == self._theme_id_normalized:
            return
        self._theme_id_normalized = tid
        self._apply_list_metrics()
        self._apply_metro_table_chrome()
        self.apply_sort(self._last_sort_label)

    def _apply_metro_table_chrome(self) -> None:
        """Metro8/Metro10：去网格线、透明底、悬停/选中色；其它主题用 Qt 默认表格绘制。"""
        if _is_metro_list_theme(self._theme_id_normalized):
            self.setShowGrid(False)
            self.setAlternatingRowColors(False)
            self.setMouseTracking(True)
            self.viewport().setMouseTracking(True)
            self.setStyleSheet(_METRO_TABLE_QSS)
            self.setItemDelegate(_MetroContentListDelegate(self, self))
        else:
            self.setShowGrid(True)
            self.setMouseTracking(False)
            self.viewport().setMouseTracking(False)
            self.setStyleSheet("")
            self.setItemDelegate(QStyledItemDelegate(self))

    def apply_sort(self, sort_label: str) -> None:
        """按「排序」下拉框当前文案重排行（自由排序按用户当前顺序渲染）。"""
        self._last_sort_label = sort_label
        if sort_label == _SORT_FREE:
            ordered = list(self._original_rows)
        elif sort_label.startswith("按"):
            key_name = sort_label[1:]
            ordered = self._sorted_rows(key_name)
        else:
            ordered = list(self._original_rows)

        self._setup_columns_for_current_sort()
        self._render_rows(ordered)

    def _sorted_rows(self, key_name: str) -> list[ContentRow]:
        key_map = {
            "名称": lambda r: r.name.lower(),
            "时间": lambda r: r.sort_ts,
            "大小": lambda r: r.size_sort_key,
            "额外表头1": lambda r: r.extra1.lower(),
            "额外表头2": lambda r: r.extra2.lower(),
        }
        key_fn = key_map.get(key_name)
        if key_fn is None:
            return list(self._original_rows)
        return sorted(self._original_rows, key=key_fn)

    def _thumb_cell_margins(self) -> tuple[int, int, int, int]:
        """左、上、右、下。"""
        l, r = 8, 8
        if self._use_metro_sample:
            vm = (_METRO_ROW_H - self._thumb_px) // 2
            return (l, vm, r, vm)
        return (l, 4, r, 4)

    def _fill_row(self, row_idx: int, row: ContentRow) -> None:
        thumb_host = QWidget()
        lay = QHBoxLayout(thumb_host)
        l, t, r, b = self._thumb_cell_margins()
        lay.setContentsMargins(l, t, r, b)
        lay.setSpacing(0)
        lab = QLabel()
        lab.setFixedSize(self._thumb_px, self._thumb_px)
        lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if row.thumb_path and row.thumb_path.is_file():
            pm = QPixmap(str(row.thumb_path))
            if not pm.isNull():
                lab.setPixmap(
                    pm.scaled(
                        self._thumb_px,
                        self._thumb_px,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
        lay.addStretch(1)
        lay.addWidget(lab, 0, Qt.AlignmentFlag.AlignCenter)
        lay.addStretch(1)
        if _is_metro_list_theme(self._theme_id_normalized):
            thumb_host.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            thumb_host.setStyleSheet("background-color: transparent; border: none;")

        texts = (row.name, row.time_display, row.size_display, row.extra1, row.extra2)
        if self._sort_is_free():
            drag = _DragSortHintWidget(self, row_idx)
            drag.setFixedWidth(_DRAG_SORT_COL_WIDTH)
            if _is_metro_list_theme(self._theme_id_normalized):
                drag.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
                drag.setStyleSheet("background-color: transparent; border: none;")
            self.setCellWidget(row_idx, 0, drag)
            self.setCellWidget(row_idx, 1, thumb_host)
            start_col = 2
        else:
            self.setCellWidget(row_idx, 0, thumb_host)
            start_col = 1

        for j, txt in enumerate(texts):
            it = QTableWidgetItem(txt)
            it.setTextAlignment(int(_alignment_for_column_header(_TEXT_HEADERS[j])))
            it.setToolTip(txt)
            self.setItem(row_idx, start_col + j, it)
