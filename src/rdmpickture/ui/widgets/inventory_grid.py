from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QMouseEvent, QPaintEvent, QPainter, QPen
from PySide6.QtWidgets import QWidget

from rdmpickture.ui.widgets.tile import TileWidget


@dataclass(frozen=True, slots=True)
class GridPos:
    col: int
    row: int


class InventoryTile(TileWidget):
    def __init__(
        self,
        *,
        span_cols: int,
        span_rows: int,
        cell_px: int,
        gap_px: int,
        bg_color: str,
        label: str,
        parent: QWidget | None,
    ) -> None:
        w = span_cols * cell_px + (span_cols - 1) * gap_px
        h = span_rows * cell_px + (span_rows - 1) * gap_px
        super().__init__(w, h, bg_color, label, parent=parent)
        self.span_cols = span_cols
        self.span_rows = span_rows
        self._dragging = False
        self._press_offset = QPoint()
        self._last_valid_pos = QPoint()

        # 更像“物品”：拖动时放到最上层
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def set_last_valid_pos(self, p: QPoint) -> None:
        self._last_valid_pos = QPoint(p)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._press_offset = event.position().toPoint()
            self.raise_()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            parent = self.parentWidget()
            if parent is None:
                return
            new_top_left = parent.mapFromGlobal(event.globalPosition().toPoint() - self._press_offset)
            self.move(new_top_left)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._dragging and event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            parent = self.parentWidget()
            if isinstance(parent, InventoryGridWidget):
                parent.snap_or_revert(self)
            event.accept()
            return
        super().mouseReleaseEvent(event)


class InventoryGridWidget(QWidget):
    """
    简易“网格背包”控件：
    - 小磁贴：1×1
    - 中磁贴：2×2
    - 大磁贴：4×4
    支持拖拽、吸附、碰撞/越界回弹。
    """

    def __init__(
        self,
        *,
        cols: int,
        rows: int,
        cell_px: int = 48,
        gap_px: int = 4,
        draw_grid: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.cols = cols
        self.rows = rows
        self.cell_px = cell_px
        self.gap_px = gap_px
        self.draw_grid = draw_grid
        w = cols * cell_px + (cols - 1) * gap_px
        h = rows * cell_px + (rows - 1) * gap_px
        self.setFixedSize(w, h)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self._tiles: list[InventoryTile] = []
        self._occ: list[list[InventoryTile | None]] = [[None for _ in range(cols)] for _ in range(rows)]

    def set_draw_grid(self, draw: bool) -> None:
        """是否绘制提示网格（由选项「显示磁贴网格」控制）。"""
        if self.draw_grid == draw:
            return
        self.draw_grid = draw
        self.update()

    def tiles(self) -> Iterable[InventoryTile]:
        return tuple(self._tiles)

    def _cell_top_left(self, pos: GridPos) -> QPoint:
        step = self.cell_px + self.gap_px
        return QPoint(pos.col * step, pos.row * step)

    def _rect_for(self, pos: GridPos, span_cols: int, span_rows: int) -> QRect:
        step = self.cell_px + self.gap_px
        return QRect(
            pos.col * step,
            pos.row * step,
            span_cols * self.cell_px + (span_cols - 1) * self.gap_px,
            span_rows * self.cell_px + (span_rows - 1) * self.gap_px,
        )

    def _pos_from_pixel(self, p: QPoint) -> GridPos:
        # 最近格吸附：步长 = 单元 + 间隔
        step = self.cell_px + self.gap_px
        col = int(round(p.x() / step))
        row = int(round(p.y() / step))
        return GridPos(col=col, row=row)

    def _fits(self, pos: GridPos, span_cols: int, span_rows: int) -> bool:
        return (
            0 <= pos.col
            and 0 <= pos.row
            and pos.col + span_cols <= self.cols
            and pos.row + span_rows <= self.rows
        )

    def _can_place(self, tile: InventoryTile, pos: GridPos) -> bool:
        if not self._fits(pos, tile.span_cols, tile.span_rows):
            return False
        for r in range(pos.row, pos.row + tile.span_rows):
            for c in range(pos.col, pos.col + tile.span_cols):
                other = self._occ[r][c]
                if other is not None and other is not tile:
                    return False
        return True

    def _clear_occ(self, tile: InventoryTile) -> None:
        for r in range(self.rows):
            for c in range(self.cols):
                if self._occ[r][c] is tile:
                    self._occ[r][c] = None

    def _fill_occ(self, tile: InventoryTile, pos: GridPos) -> None:
        for r in range(pos.row, pos.row + tile.span_rows):
            for c in range(pos.col, pos.col + tile.span_cols):
                self._occ[r][c] = tile

    def add_tile(
        self,
        *,
        span_cols: int,
        span_rows: int,
        pos: GridPos,
        bg_color: str,
        label: str,
    ) -> InventoryTile:
        tile = InventoryTile(
            span_cols=span_cols,
            span_rows=span_rows,
            cell_px=self.cell_px,
            gap_px=self.gap_px,
            bg_color=bg_color,
            label=label,
            parent=self,
        )
        if not self._can_place(tile, pos):
            raise ValueError("tile overlap or out of bounds")
        self._tiles.append(tile)
        self._fill_occ(tile, pos)
        p = self._cell_top_left(pos)
        tile.move(p)
        tile.set_last_valid_pos(p)
        tile.show()
        return tile

    def snap_or_revert(self, tile: InventoryTile) -> None:
        # 清掉原占用后再试放置（允许移动到原位置）
        self._clear_occ(tile)
        target = self._pos_from_pixel(tile.pos())
        if self._can_place(tile, target):
            p = self._cell_top_left(target)
            tile.move(p)
            tile.set_last_valid_pos(p)
            self._fill_occ(tile, target)
            return

        # 不合法：回弹到上次合法位置
        tile.move(tile._last_valid_pos)
        self._fill_occ(tile, self._pos_from_pixel(tile._last_valid_pos))

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        if not self.draw_grid:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        pen = QPen(QColor(0, 0, 0, 25))
        pen.setWidth(1)
        p.setPen(pen)
        # 网格：画每个单元的边框（间隔是空白区域）
        step = self.cell_px + self.gap_px
        for r in range(self.rows):
            for c in range(self.cols):
                x = c * step
                y = r * step
                p.drawRect(x, y, self.cell_px, self.cell_px)

