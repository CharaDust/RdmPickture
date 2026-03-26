"""磁贴控件（多主题下几何一致；QTDefault 使用标准样式 + 向内 1px 边框）。"""

from __future__ import annotations

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QCursor, QEnterEvent, QShowEvent
from PySide6.QtGui import QColor, QPainter, QPalette, QPen
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

from rdmpickture.core.settings import load_settings
from rdmpickture.ui.theme import current_theme_id, theme_supports_widget

class TileWidget(QWidget):
    """固定尺寸磁贴。QTDefault 下无边框 QSS，背景与边框在 ``paintEvent`` 中绘制（边框向内 1px）。"""

    def __init__(
        self,
        w: int,
        h: int,
        bg_color: str,
        label: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setFixedSize(w, h)
        # 让 QWidget 按 QSS 绘制自己的背景/边框（否则可能只看到父级底色）
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._bg_color = bg_color
        self._label = QLabel(label)
        tf = self._label.font()
        tf.setPointSize(9)
        self._label.setFont(tf)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setAlignment(Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignLeft)
        lay.addWidget(self._label)

        self._use_qt_default_paint = False
        self._is_applying_style = False
        self._last_style_sig = ""
        self._hovered = False

        # 子控件可能吃掉 enter/leave，统一用事件过滤确保 hover 状态稳定
        self.installEventFilter(self)
        self._label.installEventFilter(self)
        self._apply_style()

    def _apply_style(self) -> None:
        if self._is_applying_style:
            return
        self._is_applying_style = True
        try:
            app = QApplication.instance()
            tid = current_theme_id(app) if app is not None else load_settings().normalized().theme_id
            has_tile_style = theme_supports_widget(tid, "tile")
            effective_tid = tid if has_tile_style else "QTDefault"
            self._use_qt_default_paint = effective_tid == "QTDefault"
            self._label.setStyleSheet(
                "background: transparent; border: none; color: palette(window-text);"
            )
            # Metro10 的边框由 hover 状态决定，必须把 hovered 纳入签名，否则样式不会刷新
            style_sig = (
                f"{effective_tid}|{self._bg_color}|hover={self._hovered}"
                if effective_tid == "Metro10"
                else f"{effective_tid}|{self._bg_color}"
            )
            if style_sig == self._last_style_sig:
                self.update()
                return
            self._last_style_sig = style_sig
            if self._use_qt_default_paint:
                self.setStyleSheet("")
            else:
                if effective_tid == "Metro10":
                    # Metro10：磁贴统一浅灰底；边框仅 hover 显示；无圆角
                    border = (
                        "border: 2px solid #999999;"
                        if self._hovered
                        else "border: 2px solid transparent;"
                    )
                    self.setStyleSheet(
                        "background-color: #efefef;"
                        + border
                        + " border-radius: 0px;"
                    )
                else:
                    self.setStyleSheet(
                        f"background-color: {self._bg_color};"
                        "border: 1px solid palette(mid); border-radius: 2px;"
                    )
            self.update()
        finally:
            self._is_applying_style = False

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self._apply_style()

    def changeEvent(self, event: QEvent) -> None:
        if event.type() in (QEvent.Type.StyleChange, QEvent.Type.PaletteChange):
            if not self._is_applying_style:
                self._apply_style()
        super().changeEvent(event)

    def enterEvent(self, event: QEnterEvent) -> None:
        self._hovered = True
        self._apply_style()
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        self._hovered = False
        self._apply_style()
        super().leaveEvent(event)

    def eventFilter(self, watched: object, event: QEvent) -> bool:
        if event.type() in (QEvent.Type.Enter, QEvent.Type.HoverEnter):
            if not self._hovered:
                self._hovered = True
                self._apply_style()
        elif event.type() in (QEvent.Type.Leave, QEvent.Type.HoverLeave):
            # 只在鼠标确实离开整块磁贴时才取消 hover（避免从父到子控件的切换误判）
            pos = self.mapFromGlobal(QCursor.pos())
            inside = self.rect().contains(pos)
            if self._hovered and not inside:
                self._hovered = False
                self._apply_style()
        return super().eventFilter(watched, event)

    def paintEvent(self, event) -> None:
        if not self._use_qt_default_paint:
            super().paintEvent(event)
            return
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(self._bg_color))
        pen = QPen(self.palette().color(QPalette.ColorRole.Mid))
        pen.setWidth(1)
        pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        # 外沿向内缩进 1px 的矩形上描边，使 1px 边框完全落在外框内侧
        r = self.rect().adjusted(1, 1, -1, -1)
        p.drawRect(r)
