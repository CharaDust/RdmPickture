"""拣选模块：任务列表、创建向导、主界面、复核（design §2.1.1b～e）。"""

from __future__ import annotations

import uuid
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, Qt, Signal
from PySide6.QtGui import (
    QDrag,
    QDragEnterEvent,
    QDragMoveEvent,
    QDropEvent,
    QMouseEvent,
    QPixmap,
    QResizeEvent,
    QShowEvent,
)
from PySide6.QtCore import QMimeData
from PySide6.QtWidgets import (
    QApplication,
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
    QWizard,
    QWizardPage,
)

from rdmpickture.models.pick import (
    PLACEMENT_KEEP,
    PLACEMENT_LATER,
    PLACEMENT_RECYCLE,
    CustomPickGroup,
    PickTask,
    custom_placement,
)
from rdmpickture.core.settings import load_settings
from rdmpickture.services import pick_engine
from rdmpickture.services.pick_scan import collect_image_paths
from rdmpickture.services.pick_fileops import apply_completed_task
from rdmpickture.services.pick_workspace_layout import (
    MAX_THUMB_PX,
    MIN_THUMB_PX,
    ensure_positions_for_workspace,
    rel_center_to_top_left,
    thumb_piece_size,
)
from rdmpickture.storage.pick_store import (
    delete_task_file,
    list_incomplete_tasks,
    load_task,
    new_task_id,
    save_task,
)
from rdmpickture.ui.theme import (
    current_theme_id,
    pick_side_collapsed_strip_width_px,
    pick_workspace_dim_qss,
)

MIME_PICK_PATH = "application/x-rdmpickture-pick-path"

# 浮动栏半透明背景（与主题无关的中性灰）。
# 必须用 #objectName 限定：无选择器的 QSS 会作用于子控件，导致 Metro10 下按钮/输入框被误套圆角与背景。
_PICK_OVERLAY_QSS = """
QWidget#pick_overlay_top,
QWidget#pick_overlay_bottom,
QWidget#pick_overlay_side {
  background-color: rgba(245, 245, 245, 0.78);
  border-radius: 4px;
}
"""
_PICK_SIDEBAR_GROUP_QSS = """
QGroupBox {
  background-color: rgba(252, 252, 252, 0.72);
  border: 1px solid rgba(0, 0, 0, 0.1);
  border-radius: 4px;
  margin-top: 10px;
}
QGroupBox::title {
  subcontrol-origin: margin;
  left: 8px;
  padding: 0 4px;
}
"""
# 覆盖 Metro/Minecraft 等主题对 QPushButton 的固定高度，使收起条竖向铺满侧轨。
# 勿使用 16777215px：QSS 会映射到 setMaximumSize，Qt 会对等于 QWIDGETSIZE_MAX 的值打警告。
_PICK_SIDE_COLLAPSED_BTN_QSS = """
QPushButton#pick_side_collapsed_strip_btn {
  min-height: 0;
  max-height: 9999px;
  min-width: 0;
}
"""


class _PickDimOverlay(QWidget):
    """展开侧栏时覆盖工作区（上下栏之间）；点击收起。"""

    request_collapse = Signal()

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self.request_collapse.emit()
        super().mousePressEvent(event)


def _scroll_area_from_canvas(canvas: QWidget | None) -> QScrollArea | None:
    if canvas is None:
        return None
    vp = canvas.parentWidget()
    if vp is None:
        return None
    s = vp.parentWidget()
    return s if isinstance(s, QScrollArea) else None


def _visible_rect_in_canvas(scroll: QScrollArea) -> QRect:
    canvas = scroll.widget()
    if canvas is None:
        return QRect()
    vp = scroll.viewport()
    if vp is None:
        return QRect()
    w = max(1, vp.width())
    h = max(1, vp.height())
    tl = canvas.mapFrom(vp, QPoint(0, 0))
    br = canvas.mapFrom(vp, QPoint(w - 1, h - 1))
    return QRect(tl, br).normalized()


def _clamp_top_left_to_bounds(tl: QPoint, piece_w: int, piece_h: int, bounds: QRect) -> QPoint:
    if bounds.width() <= 0 or bounds.height() <= 0:
        return tl
    x, y = tl.x(), tl.y()
    if piece_w <= bounds.width():
        x = max(bounds.left(), min(x, bounds.right() - piece_w + 1))
    else:
        x = bounds.center().x() - piece_w // 2
    if piece_h <= bounds.height():
        y = max(bounds.top(), min(y, bounds.bottom() - piece_h + 1))
    else:
        y = bounds.center().y() - piece_h // 2
    return QPoint(x, y)


def clamp_thumb_piece_to_viewport(piece: QWidget) -> bool:
    """将缩略图限制在滚动区当前可视矩形内；若发生修正返回 True。"""
    canvas = piece.parentWidget()
    scroll = _scroll_area_from_canvas(canvas)
    if scroll is None:
        return False
    b = _visible_rect_in_canvas(scroll)
    if not b.isValid():
        return False
    old = piece.pos()
    new = _clamp_top_left_to_bounds(old, piece.width(), piece.height(), b)
    if new != old:
        piece.move(new)
        return True
    return False


def _drop_bucket_from_global_pos(global_pos: QPoint, context: QWidget | None = None) -> _DropBucket | None:
    # 置顶拖拽时图片会盖住分类桶，不能用 widgetAt 命中；改为遍历可见分类桶做几何命中。
    root = _picking_view_from_widget(context) if context is not None else None
    if root is not None:
        for b in root.findChildren(_DropBucket):
            if not b.isVisible():
                continue
            local = b.mapFromGlobal(global_pos)
            if b.rect().contains(local):
                return b
    w = QApplication.widgetAt(global_pos)
    while w is not None:
        if isinstance(w, _DropBucket):
            return w
        w = w.parentWidget()
    return None


def _picking_view_from_widget(w: QWidget) -> _PickingView | None:
    cur: QWidget | None = w
    while cur is not None:
        if isinstance(cur, _PickingView):
            return cur
        cur = cur.parentWidget()
    return None


class _WorkspaceThumbPiece(QWidget):
    """工作区单张图：可自由拖动，悬停到底栏分类区时缩略到 32px。"""

    positionChanged = Signal(str, int, int)
    classifyRequested = Signal(str, str)

    def __init__(self, image_path: str, thumb_px: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._path = image_path
        self._thumb_px = thumb_px
        self._base_thumb_px = thumb_px
        self._drag_bucket: _DropBucket | None = None
        self._moving = False
        self._drag_grab_offset = QPoint()
        self._floating = False
        self._orig_parent: QWidget | None = None
        self._orig_pos = QPoint()
        self._pm = QPixmap(image_path)
        self._img = QLabel(self)
        self._img.setScaledContents(False)
        self._img.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._img.setFrameShape(QFrame.Shape.StyledPanel)
        self._img.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._apply_thumb_size()
        self.setToolTip(image_path)

    @property
    def image_path(self) -> str:
        return self._path

    def preview_pixmap(self) -> QPixmap:
        return self._pm

    def _apply_thumb_size(self) -> None:
        px = self._thumb_px
        self._img.setGeometry(0, 0, px, px)
        if not self._pm.isNull():
            self._img.setPixmap(
                self._pm.scaled(
                    px - 4,
                    px - 4,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        else:
            self._img.setText(Path(self._path).name[:16] + "…")
        self.setFixedSize(px, px)

    def set_thumb_px(self, px: int) -> None:
        self._thumb_px = px
        self._apply_thumb_size()

    def _set_drag_bucket(self, bucket: _DropBucket | None, global_pos: QPoint | None = None) -> None:
        if bucket is self._drag_bucket:
            return
        self._drag_bucket = bucket
        target_px = 32 if bucket is not None else self._base_thumb_px
        if self._thumb_px != target_px:
            self.set_thumb_px(target_px)
            if global_pos is not None and self.parentWidget() is not None:
                # 进入/离开分类栏时都改为“鼠标居中吸附”，避免回到左上角锚点。
                self._drag_grab_offset = QPoint(self.width() // 2, self.height() // 2)
                local = self.parentWidget().mapFromGlobal(global_pos)
                self.move(local - self._drag_grab_offset)
            clamp_thumb_piece_to_viewport(self)

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        self.raise_()
        if event.button() == Qt.MouseButton.LeftButton:
            self._moving = True
            self._drag_grab_offset = event.position().toPoint()
            self._begin_floating()
            self.grabMouse()
            event.accept()
            return
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # type: ignore[override]
        if self._moving and event.buttons() & Qt.MouseButton.LeftButton:
            gp = event.globalPosition().toPoint()
            if self.parentWidget() is not None:
                local = self.parentWidget().mapFromGlobal(gp)
                self.move(local - self._drag_grab_offset)
            clamp_thumb_piece_to_viewport(self)
            self._set_drag_bucket(_drop_bucket_from_global_pos(gp, self), gp)
            event.accept()
            return
        if self._moving and not (event.buttons() & Qt.MouseButton.LeftButton):
            # 某些平台重设父级后会先丢 release；这里兜底收尾，避免后续拖拽卡死。
            self._moving = False
            self._set_drag_bucket(None)
            self._end_floating()
            self.releaseMouse()
            self.positionChanged.emit(self._path, self.x(), self.y())
            event.accept()
            return
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        if self._moving and event.button() == Qt.MouseButton.LeftButton:
            self._moving = False
            target = _drop_bucket_from_global_pos(event.globalPosition().toPoint(), self)
            self._set_drag_bucket(None, event.globalPosition().toPoint())
            self._end_floating()
            self.releaseMouse()
            if target is not None:
                self.classifyRequested.emit(self._path, target.placement)
                event.accept()
                return
            clamp_thumb_piece_to_viewport(self)
            self.positionChanged.emit(self._path, self.x(), self.y())
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _begin_floating(self) -> None:
        if self._floating:
            return
        picking = _picking_view_from_widget(self)
        if picking is None:
            return
        self._orig_parent = self.parentWidget()
        if self._orig_parent is None:
            return
        self._orig_pos = self.pos()
        g = self.mapToGlobal(QPoint(0, 0))
        p = picking.mapFromGlobal(g)
        self.setParent(picking)
        self.move(p)
        self.show()
        self.raise_()
        self._floating = True

    def _end_floating(self) -> None:
        if not self._floating:
            return
        if self._orig_parent is None:
            self._floating = False
            return
        g = self.mapToGlobal(QPoint(0, 0))
        p = self._orig_parent.mapFromGlobal(g)
        self.setParent(self._orig_parent)
        self.move(p)
        self.show()
        self._floating = False
        self._orig_parent = None


class _FreeWorkspaceCanvas(QWidget):
    """无网格的自由摆放画布（坐标持久化在任务中）。"""

    classified_drop_path = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(480, 360)
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # type: ignore[override]
        if event.mimeData().hasFormat(MIME_PICK_PATH):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:  # type: ignore[override]
        if event.mimeData().hasFormat(MIME_PICK_PATH):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:  # type: ignore[override]
        if not event.mimeData().hasFormat(MIME_PICK_PATH):
            event.ignore()
            return
        raw = event.mimeData().data(MIME_PICK_PATH).data()
        try:
            path = raw.decode("utf-8")
        except UnicodeDecodeError:
            event.ignore()
            return
        self.classified_drop_path.emit(path)
        event.acceptProposedAction()

    def rebuild(self, picking: _PickingView) -> None:
        for w in list(self.findChildren(_WorkspaceThumbPiece)):
            w.deleteLater()
        t = picking._task
        if not t:
            return
        px = max(MIN_THUMB_PX, min(MAX_THUMB_PX, int(t.workspace_thumb_px)))
        pw, ph = thumb_piece_size(px)
        vp = picking._scroll.viewport()
        vw, vh = max(vp.width(), 1), max(vp.height(), 1)
        for path in t.workspace:
            cx, cy = t.workspace_rel_positions.get(path, (0.5, 0.5))
            tx, ty = rel_center_to_top_left(cx, cy, vw, vh, pw, ph)
            piece = _WorkspaceThumbPiece(path, px, self)
            piece.move(tx, ty)
            clamp_thumb_piece_to_viewport(piece)
            piece.positionChanged.connect(picking._on_thumb_position_changed)
            piece.classifyRequested.connect(picking._on_drop)
            piece.show()
        self.expand_to_fit(vw, vh)

    def expand_to_fit(self, viewport_w: int = 0, viewport_h: int = 0) -> None:
        pad = 8
        max_r, max_b = pad, pad
        for c in self.findChildren(_WorkspaceThumbPiece):
            max_r = max(max_r, c.x() + c.width())
            max_b = max(max_b, c.y() + c.height())
        mw = max(max_r + pad, 480)
        mh = max(max_b + pad, 360)
        if viewport_w > 0 and viewport_h > 0 and max_r + pad <= viewport_w and max_b + pad <= viewport_h:
            mw = viewport_w
            mh = viewport_h
        self.setMinimumSize(mw, mh)


class _DropBucket(QFrame):
    """底栏拖放目标；单击展开上拉菜单（design §2.1.1d）。"""

    dropped_path = Signal(str, str)
    clicked = Signal()

    def __init__(self, title: str, placement: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._placement = placement
        self._press_global: QPoint | None = None
        self.setAcceptDrops(True)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setMinimumWidth(100)
        self.setMinimumHeight(56)
        lay = QVBoxLayout(self)
        self._lbl = QLabel(title)
        self._lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl.setWordWrap(True)
        self._lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        lay.addWidget(self._lbl)

    @property
    def placement(self) -> str:
        return self._placement

    def mousePressEvent(self, event: QMouseEvent) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_global = event.globalPosition().toPoint()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton and self._press_global is not None:
            dist = (event.globalPosition().toPoint() - self._press_global).manhattanLength()
            self._press_global = None
            if dist < QApplication.startDragDistance():
                self.clicked.emit()
                event.accept()
                return
        super().mouseReleaseEvent(event)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasFormat(MIME_PICK_PATH):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:  # type: ignore[override]
        if event.mimeData().hasFormat(MIME_PICK_PATH):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:
        raw = event.mimeData().data(MIME_PICK_PATH).data()
        try:
            path = raw.decode("utf-8")
        except UnicodeDecodeError:
            event.ignore()
            return
        self.dropped_path.emit(path, self._placement)
        event.acceptProposedAction()


class _MenuThumbDragLabel(QLabel):
    """上拉菜单内缩略图：拖出以移回工作区或落入其他分类组。"""

    drag_began = Signal()

    def __init__(self, image_path: str, thumb_px: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._path = image_path
        self._press_local: QPoint | None = None
        self._thumb_px = max(32, int(thumb_px))
        self._pm = QPixmap(image_path)
        self._apply_pixmap()
        self.setFixedSize(self._thumb_px, self._thumb_px)
        self.setToolTip(image_path)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)

    def _apply_pixmap(self) -> None:
        px = self._thumb_px
        if not self._pm.isNull():
            self.setPixmap(
                self._pm.scaled(
                    px - 4,
                    px - 4,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        else:
            self.setText("…")

    @property
    def image_path(self) -> str:
        return self._path

    def mousePressEvent(self, event: QMouseEvent) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_local = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # type: ignore[override]
        if (
            self._press_local is None
            or not (event.buttons() & Qt.MouseButton.LeftButton)
            or (event.position().toPoint() - self._press_local).manhattanLength()
            < QApplication.startDragDistance()
        ):
            super().mouseMoveEvent(event)
            return
        self.drag_began.emit()
        drag = QDrag(self)
        mime = QMimeData()
        mime.setData(MIME_PICK_PATH, self._path.encode("utf-8"))
        drag.setMimeData(mime)
        pm = self.pixmap()
        hs = 16
        if pm is not None and not pm.isNull():
            dpm = pm.scaled(32, 32, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            drag.setPixmap(dpm)
            hs = min(16, max(dpm.width(), dpm.height()) // 2)
        drag.setHotSpot(QPoint(hs, hs))
        drag.exec(Qt.DropAction.MoveAction)
        self._press_local = None


class _BucketPullUpMenu(QFrame):
    """与分类组同宽、自下而上展开，仅缩略图；自上而下为入栈从旧到新（最近在最下）。"""

    def __init__(
        self,
        placement: str,
        paths: list[str],
        *,
        bucket_width: int,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.placement = placement
        bw = max(1, int(bucket_width))
        self.setFixedWidth(bw)
        # 内边距后缩略图为正方形，宽度与按钮内容区对齐
        thumb_px = max(32, bw - 8)
        self.setObjectName("pick_bucket_pullup")
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setStyleSheet(
            "#pick_bucket_pullup { background-color: rgba(252, 252, 252, 0.96); "
            "border: 1px solid rgba(0,0,0,0.12); border-radius: 4px; }"
        )
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(4)
        if not paths:
            empty = QLabel("（无）")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lay.addWidget(empty)
        else:
            for p in paths:
                thumb = _MenuThumbDragLabel(p, thumb_px, inner)
                lay.addWidget(thumb, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addStretch()
        scroll.setWidget(inner)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)


class _PickWizardPagePool(QWizardPage):
    class _PoolDropFrame(QFrame):
        """向导步骤 1 的拖放区（文件夹或图片）。"""

        def __init__(self, page: _PickWizardPagePool, parent: QWidget | None = None) -> None:
            super().__init__(parent)
            self._page = page
            self.setAcceptDrops(True)
            self.setMinimumHeight(80)
            self.setFrameShape(QFrame.Shape.Box)
            dl = QVBoxLayout(self)
            dl.addWidget(QLabel("将文件夹或图片拖放到此处"), alignment=Qt.AlignmentFlag.AlignCenter)

        def dragEnterEvent(self, event: QDragEnterEvent) -> None:
            if event.mimeData().hasUrls():
                event.acceptProposedAction()
            else:
                event.ignore()

        def dropEvent(self, event: QDropEvent) -> None:
            urls = event.mimeData().urls()
            if not urls:
                return
            local = urls[0].toLocalFile()
            p = Path(local)
            if p.is_dir():
                self._page._path.setText(str(p.resolve()))
                self._page._path_restrict = None
                event.acceptProposedAction()
                return
            suf = p.suffix.lower()
            if p.is_file() and suf in {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff"}:
                folder = str(p.parent.resolve())
                r = QMessageBox.question(
                    self,
                    "图片池范围",
                    "检测到拖入的是图片文件。\n"
                    "「是」：将同文件夹下全部支持的图片加入图片池。\n"
                    "「否」：仅将当前拖入的图片加入图片池。",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.Yes,
                )
                self._page._path.setText(folder)
                if r == QMessageBox.StandardButton.Yes:
                    self._page._path_restrict = None
                else:
                    self._page._path_restrict = [str(p.resolve())]
                event.acceptProposedAction()
                return
            event.ignore()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setTitle("步骤 1：创建图片池")
        self.setSubTitle("指定文件夹路径；可勾选是否包含子文件夹。")
        self._path_restrict: list[str] | None = None
        self._path = QLineEdit()
        self._path.setPlaceholderText("图片所在文件夹路径…")
        browse = QPushButton("浏览…")
        browse.clicked.connect(self._on_browse)
        self._sub = QCheckBox("包含子文件夹内的图片")
        self._sub.setChecked(True)
        row = QHBoxLayout()
        row.addWidget(self._path, 1)
        row.addWidget(browse)
        lay = QVBoxLayout(self)
        lay.addLayout(row)
        lay.addWidget(self._sub)
        hint = QLabel("也可将文件夹或图片拖入下方区域。")
        hint.setStyleSheet("color: palette(mid);")
        lay.addWidget(hint)
        self._drop = _PickWizardPagePool._PoolDropFrame(self)
        lay.addWidget(self._drop)
        self.registerField("poolPath*", self._path)
        self.registerField("subfolders", self._sub)

    def _on_browse(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "选择图片文件夹")
        if d:
            self._path.setText(d)
            self._path_restrict = None


class _PickWizardPageCategories(QWizardPage):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setTitle("步骤 2：创建分类组")
        self.setSubTitle("底栏固定「保持原位」「移入回收站」；中间为自定义分组。「稍后分类」仅逻辑分组，无底栏入口。")
        self._groups: list[CustomPickGroup] = []
        self._common_groups = load_settings().pick_common_groups
        self._list = QListWidget()
        self._list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        add_btn = QPushButton("新增分类组…")
        add_btn.clicked.connect(self._add_group)
        rm_btn = QPushButton("删除所选")
        rm_btn.clicked.connect(self._rm_group)
        self._default = QComboBox()
        self._sync_default_combo()
        row = QHBoxLayout()
        row.addWidget(add_btn)
        row.addWidget(rm_btn)
        lay = QVBoxLayout(self)
        lay.addWidget(self._list, 1)
        lay.addLayout(row)
        form = QFormLayout()
        form.addRow("默认分类组（用于「稍后分类」在完成时落点）", self._default)
        lay.addLayout(form)

    def _sync_default_combo(self) -> None:
        cur = self._default.currentData()
        self._default.blockSignals(True)
        self._default.clear()
        self._default.addItem("保持原位", None)
        for g in self._groups:
            self._default.addItem(g.name, g.id)
        idx = self._default.findData(cur)
        self._default.setCurrentIndex(0 if idx is None or idx < 0 else idx)
        self._default.blockSignals(False)

    def _add_group(self) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("新增分类组")
        name = QComboBox()
        name.setEditable(True)
        name.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        for item in self._common_groups:
            group_name = item.get("name", "").strip()
            group_path = item.get("path", "").strip()
            if group_name and group_path:
                name.addItem(group_name, group_path)
        name.setCurrentIndex(-1)
        name.setEditText("")
        if name.lineEdit() is not None:
            name.lineEdit().setPlaceholderText("输入或选择名称")
        path = QLineEdit()
        browse = QPushButton("浏览…")

        def on_name_changed() -> None:
            target = name.currentData()
            if isinstance(target, str) and target.strip():
                path.setText(target)

        def on_name_text_changed(text: str) -> None:
            for i in range(name.count()):
                if name.itemText(i).strip() == text.strip():
                    target = name.itemData(i)
                    if isinstance(target, str) and target.strip():
                        path.setText(target)
                    return

        def browse_p() -> None:
            d = QFileDialog.getExistingDirectory(dlg, "目标文件夹")
            if d:
                path.setText(d)

        browse.clicked.connect(browse_p)
        name.currentIndexChanged.connect(lambda _: on_name_changed())
        name.editTextChanged.connect(on_name_text_changed)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        fl = QFormLayout(dlg)
        fl.addRow("显示名称", name)
        row = QHBoxLayout()
        row.addWidget(path, 1)
        row.addWidget(browse)
        fl.addRow("目标路径（可相对图片池根目录）", row)
        fl.addRow(bb)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        group_name = name.currentText().strip()
        if not group_name or not path.text().strip():
            QMessageBox.warning(self, "分类组", "请填写名称与目标路径。")
            return
        gid = uuid.uuid4().hex[:12]
        g = CustomPickGroup(id=gid, name=group_name, target_path=path.text().strip())
        self._groups.append(g)
        self._list.addItem(f"{g.name}  →  {g.target_path}")
        self._sync_default_combo()

    def _rm_group(self) -> None:
        row = self._list.currentRow()
        if row < 0 or row >= len(self._groups):
            return
        g = self._groups.pop(row)
        self._list.takeItem(row)
        if self._default.currentData() == g.id:
            self._default.setCurrentIndex(0)
        self._sync_default_combo()


class _PickWizardPageMode(QWizardPage):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setTitle("步骤 3：选图模式与其它")
        self._extract = QRadioButton("抽取模式（按批随机/顺序抽取，支持「下一批」）")
        self._bulk = QRadioButton("大分类模式（一次性展示全部，无「下一批」）")
        self._extract.setChecked(True)
        self._order = QComboBox()
        for val, text in [
            ("random", "随机"),
            ("name_asc", "按文件名升序"),
            ("name_desc", "按文件名降序"),
            ("size_asc", "按大小升序"),
            ("size_desc", "按大小降序"),
        ]:
            self._order.addItem(text, val)
        self._batch = QSpinBox()
        self._batch.setRange(1, 99)
        self._batch.setValue(5)
        form = QFormLayout()
        form.addRow(self._extract)
        form.addRow(self._bulk)
        form.addRow("抽取顺序", self._order)
        form.addRow("每批数量", self._batch)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        self.registerField("extractMode", self._extract)
        self.registerField("bulkMode", self._bulk)

    def validatePage(self) -> bool:  # type: ignore[override]
        return True


class PickCreateWizard(QWizard):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("开始拣选")
        self._created_task: PickTask | None = None
        self._p0 = _PickWizardPagePool()
        self._p1 = _PickWizardPageCategories()
        self._p2 = _PickWizardPageMode()
        self.addPage(self._p0)
        self.addPage(self._p1)
        self.addPage(self._p2)

    def accept(self) -> None:  # type: ignore[override]
        task = self.build_task()
        if task is None:
            return
        self._created_task = task
        super().accept()

    def build_task(self) -> PickTask | None:
        pool = Path(self._p0._path.text().strip())
        if not pool.is_dir():
            QMessageBox.warning(self, "图片池", "请选择有效的文件夹路径。")
            return None
        if self._p0._path_restrict:
            paths = sorted({str(Path(p).resolve()) for p in self._p0._path_restrict if Path(p).is_file()})
        else:
            paths = collect_image_paths(pool, include_subfolders=self._p0._sub.isChecked())
        if not paths:
            QMessageBox.warning(self, "图片池", "该路径下未发现支持的图片文件。")
            return None
        mode = "extract" if self._p2._extract.isChecked() else "bulk"
        order = self._p2._order.currentData()
        assert isinstance(order, str)
        tid = new_task_id()
        task = pick_engine.new_task_shell(
            task_id=tid,
            display_name=pool.name or str(pool),
            pool_root=str(pool.resolve()),
            include_subfolders=self._p0._sub.isChecked(),
            mode=mode,
            extract_order=order,  # type: ignore[arg-type]
            batch_size=self._p2._batch.value(),
            custom_groups=list(self._p1._groups),
            default_group_id=self._p1._default.currentData(),
        )
        pick_engine.init_photos_after_scan(task, paths)
        return task


class _PickingView(QWidget):
    """拣选主界面（Step4）。"""

    go_review = Signal()
    task_finished = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._task: PickTask | None = None
        self._top_collapsed = True
        self._side_collapsed = True

        self._top_toggle = QToolButton()
        self._top_toggle.setText("▶ 图片池与批次")
        self._top_toggle.setCheckable(False)
        self._top_toggle.clicked.connect(self._toggle_top)
        self._top_panel = QWidget()
        top_l = QVBoxLayout(self._top_panel)
        self._remain_lbl = QLabel("")
        self._btn_next = QPushButton("下一批")
        self._btn_next.clicked.connect(self._on_next_batch)
        self._btn_review = QPushButton("前往复核")
        self._btn_review.clicked.connect(self._on_go_review)
        row = QHBoxLayout()
        row.addWidget(self._remain_lbl, 1)
        row.addWidget(self._btn_next)
        row.addWidget(self._btn_review)
        top_l.addLayout(row)
        self._top_panel.setVisible(False)

        self._btn_save_leave = QPushButton("保存并暂离")
        self._btn_save_leave.clicked.connect(self._save_leave)
        self._btn_save = QPushButton("保存")
        self._btn_save.clicked.connect(self._save_only)
        self._btn_del_group = QPushButton("删除分类组…")
        self._btn_del_group.clicked.connect(self._del_custom_group)

        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._free_canvas = _FreeWorkspaceCanvas(self)
        self._free_canvas.classified_drop_path.connect(self._on_return_classified_to_workspace)
        self._scroll.setWidget(self._free_canvas)

        self._bucket_popup: _BucketPullUpMenu | None = None
        self._popup_filter_installed = False

        self._bucket_row = QHBoxLayout()
        self._bucket_host = QWidget(self)
        self._bucket_host.setObjectName("pick_overlay_bottom")
        self._bucket_host.setLayout(self._bucket_row)
        self._bucket_host.setAutoFillBackground(True)
        self._bucket_host.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._bucket_host.setStyleSheet(_PICK_OVERLAY_QSS)

        self._top_bar = QWidget(self)
        self._top_bar.setObjectName("pick_overlay_top")
        self._top_bar.setAutoFillBackground(True)
        self._top_bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._top_bar.setStyleSheet(_PICK_OVERLAY_QSS)
        top_outer = QVBoxLayout(self._top_bar)
        top_outer.setContentsMargins(6, 4, 6, 4)
        top_outer.setSpacing(4)
        top_row = QHBoxLayout()
        top_row.addWidget(self._top_toggle)
        top_row.addStretch()
        top_row.addWidget(self._btn_save_leave)
        top_row.addWidget(self._btn_save)
        top_row.addWidget(self._btn_del_group)
        top_outer.addLayout(top_row)
        top_outer.addWidget(self._top_panel)

        self._dim_overlay = _PickDimOverlay(self)
        self._dim_overlay.setObjectName("pick_dim_overlay")
        self._dim_overlay.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._dim_overlay.setVisible(False)
        self._dim_overlay.request_collapse.connect(self._collapse_side)

        self._side_collapsed_btn = QPushButton("<\n<")
        self._side_collapsed_btn.setObjectName("pick_side_collapsed_strip_btn")
        self._side_collapsed_btn.setStyleSheet(_PICK_SIDE_COLLAPSED_BTN_QSS)
        self._side_collapsed_btn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self._side_collapsed_btn.setToolTip("展开配置")
        self._side_collapsed_btn.clicked.connect(self._expand_side)

        self._side_panel = QGroupBox("侧栏配置")
        self._side_panel.setStyleSheet(_PICK_SIDEBAR_GROUP_QSS)
        self._side_panel.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        side_form = QFormLayout(self._side_panel)
        self._side_order = QComboBox()
        for val, text in [
            ("random", "随机"),
            ("name_asc", "按文件名升序"),
            ("name_desc", "按文件名降序"),
            ("size_asc", "按大小升序"),
            ("size_desc", "按大小降序"),
        ]:
            self._side_order.addItem(text, val)
        self._side_batch = QSpinBox()
        self._side_batch.setRange(1, 99)
        self._thumb_slider = QSlider(Qt.Orientation.Horizontal)
        self._thumb_slider.setRange(MIN_THUMB_PX, MAX_THUMB_PX)
        self._thumb_slider.setSingleStep(10)
        self._thumb_slider.setPageStep(20)
        self._thumb_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self._thumb_slider.setTickInterval(40)
        self._thumb_lbl = QLabel("")
        side_form.addRow("抽取顺序", self._side_order)
        side_form.addRow("每批数量", self._side_batch)
        thumb_row = QHBoxLayout()
        thumb_row.addWidget(self._thumb_slider, 1)
        thumb_row.addWidget(self._thumb_lbl)
        side_form.addRow("展示图片大小", thumb_row)
        self._side_order.currentIndexChanged.connect(self._on_side_changed)
        self._side_batch.valueChanged.connect(self._on_side_changed)
        self._thumb_slider.valueChanged.connect(self._on_thumb_slider_changed)

        self._side_expanded_wrap = QWidget()
        ew = QVBoxLayout(self._side_expanded_wrap)
        ew.setContentsMargins(0, 0, 0, 0)
        ew.setSpacing(4)
        hdr = QHBoxLayout()
        self._side_collapse_btn = QPushButton(">>")
        self._side_collapse_btn.setToolTip("收起配置")
        hdr.addStretch()
        hdr.addWidget(self._side_collapse_btn)
        ew.addLayout(hdr)
        ew.addWidget(self._side_panel, 1)
        self._side_collapse_btn.clicked.connect(self._collapse_side)
        self._side_expanded_wrap.setVisible(False)

        self._side_rail = QWidget(self)
        self._side_rail.setObjectName("pick_overlay_side")
        self._side_rail.setAutoFillBackground(True)
        self._side_rail.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._side_rail.setStyleSheet(_PICK_OVERLAY_QSS)
        sr_l = QVBoxLayout(self._side_rail)
        sr_l.setContentsMargins(0, 4, 0, 4)
        sr_l.setSpacing(4)
        sr_l.addWidget(self._side_collapsed_btn, 1)
        sr_l.addWidget(self._side_expanded_wrap, 1)

        self._layout_overlays()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # type: ignore[override]
        if (
            event.type() == QEvent.Type.MouseButtonPress
            and self._bucket_popup
            and self._bucket_popup.isVisible()
        ):
            me = event
            if isinstance(me, QMouseEvent) and me.button() == Qt.MouseButton.LeftButton:
                g = me.globalPosition().toPoint()
                gr = QRect(self._bucket_popup.mapToGlobal(QPoint(0, 0)), self._bucket_popup.size())
                if gr.contains(g):
                    return False
                w_at = QApplication.widgetAt(g)
                cur: QWidget | None = w_at if isinstance(w_at, QWidget) else None
                while cur is not None:
                    if isinstance(cur, _DropBucket):
                        return False
                    cur = cur.parentWidget()
                self._close_bucket_popup()
        return False

    def _close_bucket_popup(self) -> None:
        app = QApplication.instance()
        if app and self._popup_filter_installed:
            app.removeEventFilter(self)
            self._popup_filter_installed = False
        if self._bucket_popup is not None:
            self._bucket_popup.hide()
            self._bucket_popup.deleteLater()
            self._bucket_popup = None

    def _on_bucket_clicked(self, bucket: _DropBucket) -> None:
        if not self._task:
            return
        if self._bucket_popup is not None and self._bucket_popup.placement == bucket.placement:
            self._close_bucket_popup()
            return
        self._close_bucket_popup()
        paths = pick_engine.paths_in_placement(self._task, bucket.placement)
        w = bucket.width()
        if w <= 0:
            w = max(1, bucket.sizeHint().width())
        self._bucket_popup = _BucketPullUpMenu(bucket.placement, paths, bucket_width=w, parent=self)
        for t in self._bucket_popup.findChildren(_MenuThumbDragLabel):
            t.drag_began.connect(self._close_bucket_popup)
        thumb_px = max(32, w - 8)
        row_h = thumb_px + 4
        if not paths:
            h = min(400, 72)
        else:
            h = min(400, max(72, 8 + len(paths) * row_h + 16))
        self._bucket_popup.setFixedHeight(h)
        tl = bucket.mapTo(self, QPoint(0, 0))
        br = bucket.mapTo(self, QPoint(bucket.width(), bucket.height()))
        x = tl.x()
        y_above = tl.y() - h - 4
        y = y_above if y_above >= 0 else br.y() + 4
        self._bucket_popup.setGeometry(x, y, w, h)
        self._bucket_popup.show()
        self._bucket_popup.raise_()
        app = QApplication.instance()
        if app:
            app.installEventFilter(self)
            self._popup_filter_installed = True

    def _on_return_classified_to_workspace(self, path: str) -> None:
        if not self._task:
            return
        if pick_engine.return_to_workspace(self._task, path):
            save_task(self._task)
            self._refresh_all()

    def showEvent(self, event: QShowEvent) -> None:  # type: ignore[override]
        super().showEvent(event)
        self._layout_overlays()

    def _apply_dim_overlay_theme(self) -> None:
        tid = current_theme_id(QApplication.instance())
        q = pick_workspace_dim_qss(tid)
        self._dim_overlay.setStyleSheet(f"#pick_dim_overlay {{ {q} }}")

    def _layout_overlays(self) -> None:
        """底层全幅滚动区；顶栏、底栏、右侧配置叠在上层，不占用布局高度/宽度。"""
        w, h = self.width(), self.height()
        if w <= 0 or h <= 0:
            return
        self._apply_dim_overlay_theme()
        self._scroll.setGeometry(0, 0, w, h)
        self._scroll.lower()
        self._top_bar.adjustSize()
        th = max(self._top_bar.sizeHint().height(), self._top_bar.minimumSizeHint().height(), 1)
        self._top_bar.setGeometry(0, 0, w, th)
        self._bucket_host.adjustSize()
        bh = max(72, self._bucket_host.sizeHint().height())
        self._bucket_host.setGeometry(0, h - bh, w, bh)
        mid_y = th
        mid_h = max(0, h - th - bh)
        tid = current_theme_id(QApplication.instance())
        strip_w = pick_side_collapsed_strip_width_px(tid)
        self._side_collapsed_btn.setFixedWidth(max(1, min(strip_w, w)))
        if self._side_collapsed:
            side_w = min(strip_w, w)
        else:
            side_w = min(280, w)
        self._side_rail.setGeometry(w - side_w, mid_y, side_w, mid_h)
        self._dim_overlay.setGeometry(0, mid_y, w, mid_h)
        self._dim_overlay.setVisible(not self._side_collapsed)
        self._dim_overlay.raise_()
        self._top_bar.raise_()
        self._bucket_host.raise_()
        self._side_rail.raise_()
        if self._bucket_popup is not None and self._bucket_popup.isVisible():
            self._bucket_popup.raise_()

    def resizeEvent(self, event: QResizeEvent) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        self._layout_overlays()
        self._relayout_workspace_thumbs()

    def _sync_thumb_rel_positions_from_canvas(self) -> None:
        """将当前缩略图像素位置写回任务中的比例坐标（含钳制后的位置）。"""
        if not self._task:
            return
        pieces = self._free_canvas.findChildren(_WorkspaceThumbPiece)
        if not pieces:
            return
        vp = self._scroll.viewport()
        vw, vh = max(vp.width(), 1), max(vp.height(), 1)
        for piece in pieces:
            pick_engine.set_workspace_item_from_pixels(
                self._task,
                piece.image_path,
                piece.x(),
                piece.y(),
                vw,
                vh,
                piece.width(),
                piece.height(),
            )
        save_task(self._task)

    def _relayout_workspace_thumbs(self) -> None:
        if not self._task:
            return
        pieces = self._free_canvas.findChildren(_WorkspaceThumbPiece)
        if not pieces:
            return
        vp = self._scroll.viewport()
        vw, vh = max(vp.width(), 1), max(vp.height(), 1)
        for piece in pieces:
            cx, cy = self._task.workspace_rel_positions.get(piece.image_path, (0.5, 0.5))
            tx, ty = rel_center_to_top_left(cx, cy, vw, vh, piece.width(), piece.height())
            piece.move(tx, ty)
            clamp_thumb_piece_to_viewport(piece)
        self._free_canvas.expand_to_fit(vp.width(), vp.height())
        self._sync_thumb_rel_positions_from_canvas()

    def _toggle_top(self) -> None:
        self._top_collapsed = not self._top_collapsed
        self._top_panel.setVisible(not self._top_collapsed)
        self._top_toggle.setText("▶ 图片池与批次" if self._top_collapsed else "▼ 图片池与批次")
        self._layout_overlays()
        self._relayout_workspace_thumbs()

    def _expand_side(self) -> None:
        if not self._side_collapsed:
            return
        self._side_collapsed = False
        self._side_collapsed_btn.setVisible(False)
        self._side_expanded_wrap.setVisible(True)
        self._layout_overlays()
        self._relayout_workspace_thumbs()

    def _collapse_side(self) -> None:
        if self._side_collapsed:
            return
        self._side_collapsed = True
        self._side_collapsed_btn.setVisible(True)
        self._side_expanded_wrap.setVisible(False)
        self._layout_overlays()
        self._relayout_workspace_thumbs()

    def _on_side_changed(self) -> None:
        if not self._task:
            return
        order = self._side_order.currentData()
        if isinstance(order, str):
            self._task.extract_order = order  # type: ignore[assignment]
        self._task.batch_size = self._side_batch.value()
        pick_engine.touch_updated(self._task)
        save_task(self._task)

    def _on_thumb_slider_changed(self, value: int) -> None:
        if not self._task:
            return
        self._task.workspace_thumb_px = int(value)
        self._thumb_lbl.setText(f"{value}px")
        pick_engine.touch_updated(self._task)
        save_task(self._task)
        self._refresh_all()

    def _on_thumb_position_changed(self, path: str, x: int, y: int) -> None:
        if not self._task:
            return
        vp = self._scroll.viewport()
        vw, vh = max(vp.width(), 1), max(vp.height(), 1)
        piece = next((p for p in self._free_canvas.findChildren(_WorkspaceThumbPiece) if p.image_path == path), None)
        pw = piece.width() if piece is not None else 1
        ph = piece.height() if piece is not None else 1
        pick_engine.set_workspace_item_from_pixels(self._task, path, x, y, vw, vh, pw, ph)
        save_task(self._task)
        self._free_canvas.expand_to_fit(vp.width(), vp.height())

    def set_task(self, task: PickTask) -> None:
        self._task = task
        self._side_order.blockSignals(True)
        self._side_batch.blockSignals(True)
        self._thumb_slider.blockSignals(True)
        idx = self._side_order.findData(task.extract_order)
        self._side_order.setCurrentIndex(max(0, idx))
        self._side_batch.setValue(task.batch_size)
        tp = max(MIN_THUMB_PX, min(MAX_THUMB_PX, int(task.workspace_thumb_px)))
        self._thumb_slider.setValue(tp)
        self._thumb_lbl.setText(f"{tp}px")
        self._side_order.blockSignals(False)
        self._side_batch.blockSignals(False)
        self._thumb_slider.blockSignals(False)
        self._rebuild_buckets()
        self._refresh_all()

    def _save_only(self) -> None:
        if self._task:
            save_task(self._task)

    def _save_leave(self) -> None:
        self._save_only()
        self.task_finished.emit()

    def _del_custom_group(self) -> None:
        if not self._task or not self._task.custom_groups:
            QMessageBox.information(self, "删除分类组", "没有可删除的自定义分类组。")
            return
        names = [g.name for g in self._task.custom_groups]
        name, ok = QInputDialog.getItem(self, "删除分类组", "选择要删除的分组", names, 0, False)
        if not ok:
            return
        g = next(x for x in self._task.custom_groups if x.name == name)
        pick_engine.delete_custom_group(self._task, g.id)
        save_task(self._task)
        self._rebuild_buckets()
        self._refresh_all()

    def _rebuild_buckets(self) -> None:
        self._close_bucket_popup()
        while self._bucket_row.count():
            item = self._bucket_row.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        if not self._task:
            return
        keep = _DropBucket("保持原位", PLACEMENT_KEEP)
        keep.dropped_path.connect(self._on_drop)
        keep.clicked.connect(lambda *, b=keep: self._on_bucket_clicked(b))
        self._bucket_row.addWidget(keep)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setMaximumHeight(72)
        mid = QWidget()
        mid_l = QHBoxLayout(mid)
        mid_l.setContentsMargins(0, 0, 0, 0)
        for g in self._task.custom_groups:
            b = _DropBucket(g.name, custom_placement(g.id))
            b.dropped_path.connect(self._on_drop)
            b.clicked.connect(lambda *, bb=b: self._on_bucket_clicked(bb))
            mid_l.addWidget(b)
        mid_l.addStretch()
        scroll.setWidget(mid)
        self._bucket_row.addWidget(scroll, 1)
        rec = _DropBucket("移入回收站", PLACEMENT_RECYCLE)
        rec.dropped_path.connect(self._on_drop)
        rec.clicked.connect(lambda *, b=rec: self._on_bucket_clicked(b))
        self._bucket_row.addWidget(rec)

    def _on_drop(self, path: str, placement: str) -> None:
        if not self._task:
            return
        idx = {p.path: p for p in self._task.photos}
        ph = idx.get(path)
        if ph is not None and ph.placement is not None:
            if ph.placement == placement:
                return
            if pick_engine.move_classified_to_placement(self._task, path, placement):
                save_task(self._task)
                self._refresh_all()
            return
        if pick_engine.assign_to_target(self._task, path, placement):
            save_task(self._task)
            self._refresh_all()

    def _on_next_batch(self) -> None:
        if not self._task:
            return
        pick_engine.next_batch(self._task)
        save_task(self._task)
        self._refresh_all()

    def _on_go_review(self) -> None:
        if not self._task:
            return
        if not pick_engine.should_offer_review(self._task):
            QMessageBox.information(self, "前往复核", "仍有未处理图片，请先归类或执行「下一批」。")
            return
        pick_engine.enter_review(self._task)
        save_task(self._task)
        self.go_review.emit()

    def _refresh_all(self) -> None:
        self._close_bucket_popup()
        if not self._task:
            return
        t = self._task
        if t.mode == "extract":
            n = sum(1 for p in t.photos if p.not_shown)
            self._remain_lbl.setText(f"剩余（未展示）：{n} 张")
        else:
            n = sum(1 for p in t.photos if p.placement is None)
            self._remain_lbl.setText(f"待归类：{n} 张")
        self._btn_next.setVisible(t.mode == "extract")
        self._btn_next.setEnabled(pick_engine.can_use_next_batch(t))
        self._btn_review.setEnabled(pick_engine.should_offer_review(t))

        self._thumb_lbl.setText(f"{max(MIN_THUMB_PX, min(MAX_THUMB_PX, int(t.workspace_thumb_px)))}px")
        vp = self._scroll.viewport()
        vw, vh = vp.width(), vp.height()
        if vw < 48 or vh < 48:
            vw, vh = 800, 600
        ensure_positions_for_workspace(t, viewport_w=vw, viewport_h=vh)
        self._free_canvas.rebuild(self)
        self._sync_thumb_rel_positions_from_canvas()
        ex = t.mode == "extract"
        self._side_order.setEnabled(ex)
        self._side_batch.setEnabled(ex)

        if t.mode == "bulk":
            self._side_panel.setToolTip("大分类模式：可调整展示大小；抽取顺序/每批数量不适用。")
        else:
            self._side_panel.setToolTip("")
        self._layout_overlays()


class _ReviewView(QWidget):
    """复核（Step5）。"""

    resume_picking = Signal()
    back_list = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._task: PickTask | None = None
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("复核阶段"))
        self._btn_cont = QPushButton("继续未完成的分类")
        self._btn_cont.clicked.connect(self._on_continue)
        self._btn_review = QPushButton("回顾分类（WIP：摘要）")
        self._btn_review.clicked.connect(self._on_review_summary)
        self._btn_done = QPushButton("完成分类…")
        self._btn_done.clicked.connect(self._on_complete)
        back = QPushButton("返回任务列表")
        back.clicked.connect(self.back_list.emit)
        for b in (self._btn_cont, self._btn_review, self._btn_done, back):
            lay.addWidget(b)
        lay.addStretch()

    def set_task(self, task: PickTask) -> None:
        self._task = task

    def _on_continue(self) -> None:
        if not self._task:
            return
        pick_engine.continue_unfinished_classification(self._task)
        save_task(self._task)
        self.resume_picking.emit()

    def _on_review_summary(self) -> None:
        if not self._task:
            return
        lines = []

        def count(pl: str | None) -> int:
            return sum(1 for p in self._task.photos if p.placement == pl)  # type: ignore[union-attr]

        lines.append(f"保持原位: {count(PLACEMENT_KEEP)}")
        lines.append(f"移入回收站: {count(PLACEMENT_RECYCLE)}")
        lines.append(f"稍后分类: {count(PLACEMENT_LATER)}")
        for g in self._task.custom_groups:
            lines.append(f"{g.name}: {count(custom_placement(g.id))}")
        QMessageBox.information(self, "回顾分类", "\n".join(lines))

    def _on_complete(self) -> None:
        if not self._task:
            return
        later_n = sum(1 for p in self._task.photos if p.placement == PLACEMENT_LATER)
        default_hint = (
            "默认分类组为「保持原位」：不移动文件。"
            if self._task.default_group_id is None
            else "将按所选默认分类组的目标路径移动「稍后分类」中的图片。"
        )
        msg = (
            "即将根据当前归类意图执行物理操作（移动、移入回收站等），且可能无法撤销。\n"
            f"其中「稍后分类」共 {later_n} 张。{default_hint}\n\n是否继续？"
        )
        if QMessageBox.question(self, "完成分类", msg) != QMessageBox.StandardButton.Yes:
            return
        errs = apply_completed_task(self._task)
        if errs:
            QMessageBox.warning(self, "完成分类", "部分操作失败：\n" + "\n".join(errs[:20]))
            save_task(self._task)
            return
        self._task.phase = "completed"
        delete_task_file(self._task.id)
        QMessageBox.information(self, "完成分类", "已全部应用并结束本任务。")
        self.back_list.emit()


class PickPage(QWidget):
    """侧栏「拣选」主内容：任务列表 ↔ 拣选主界面 ↔ 复核。"""

    def __init__(self) -> None:
        super().__init__()
        self._stack = QStackedWidget()
        self._list_host = QWidget()
        ll = QVBoxLayout(self._list_host)
        self._btn_start = QPushButton("开始拣选（Start Picking）")
        self._btn_start.clicked.connect(self._start_wizard)
        self._task_list = QListWidget()
        self._task_list.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        ll.addWidget(self._btn_start)
        ll.addWidget(self._task_list, 1)

        self._picking = _PickingView()
        self._picking.go_review.connect(self._to_review)
        self._picking.task_finished.connect(self._show_list)

        self._review = _ReviewView()
        self._review.resume_picking.connect(self._resume_from_review)
        self._review.back_list.connect(self._show_list)

        self._stack.addWidget(self._list_host)
        self._stack.addWidget(self._picking)
        self._stack.addWidget(self._review)

        root = QVBoxLayout(self)
        root.addWidget(self._stack)
        self._refresh_task_list()

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        self._refresh_task_list()

    def _refresh_task_list(self) -> None:
        self._task_list.clear()
        for t in list_incomplete_tasks():
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(4, 4, 4, 4)
            title = QLabel(t.display_name)
            title.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            ds = t.updated_at[:10] if len(t.updated_at) >= 10 else t.updated_at
            dt = QLabel(ds)
            btn_open = QPushButton("进入")
            btn_open.clicked.connect(lambda _=False, tid=t.id: self._open_task(tid))
            btn_del = QPushButton("删除")
            btn_del.clicked.connect(lambda _=False, tid=t.id: self._delete_task(tid))
            h.addWidget(title, 1)
            h.addWidget(dt)
            h.addWidget(btn_open)
            h.addWidget(btn_del)
            item = QListWidgetItem()
            item.setSizeHint(row.sizeHint())
            self._task_list.addItem(item)
            self._task_list.setItemWidget(item, row)

    def _start_wizard(self) -> None:
        w = PickCreateWizard(self)
        if w.exec() != QWizard.DialogCode.Accepted:
            return
        task = w._created_task  # noqa: SLF001
        if task is None:
            return
        save_task(task)
        self._open_task(task.id)

    def _open_task(self, task_id: str) -> None:
        t = load_task(task_id)
        if t is None:
            QMessageBox.warning(self, "拣选", "任务不存在或已损坏。")
            self._refresh_task_list()
            return
        if t.phase == "review":
            self._review.set_task(t)
            self._stack.setCurrentWidget(self._review)
            return
        self._picking.set_task(t)
        self._stack.setCurrentWidget(self._picking)

    def _to_review(self) -> None:
        t = load_task(self._picking._task.id) if self._picking._task else None  # noqa: SLF001
        if t is None:
            return
        self._review.set_task(t)
        self._stack.setCurrentWidget(self._review)

    def _resume_from_review(self) -> None:
        tid = self._review._task.id if self._review._task else None  # noqa: SLF001
        if tid is None:
            self._show_list()
            return
        t = load_task(tid)
        if t is None:
            self._show_list()
            return
        self._picking.set_task(t)
        self._stack.setCurrentWidget(self._picking)
        self._refresh_task_list()

    def _delete_task(self, task_id: str) -> None:
        if QMessageBox.question(self, "删除任务", "确定删除该未完成任务？") != QMessageBox.StandardButton.Yes:
            return
        delete_task_file(task_id)
        self._refresh_task_list()

    def _show_list(self) -> None:
        self._stack.setCurrentWidget(self._list_host)
        self._refresh_task_list()
