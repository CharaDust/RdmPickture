"""主页 / 图库 / 拣选占位页（后续替换为完整实现）。"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


def _empty_page(title: str, hint: str) -> QWidget:
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
    t = QLabel(title)
    t.setAlignment(Qt.AlignmentFlag.AlignCenter)
    f = t.font()
    f.setPointSize(16)
    f.setBold(True)
    t.setFont(f)
    h = QLabel(hint)
    h.setAlignment(Qt.AlignmentFlag.AlignCenter)
    h.setStyleSheet("color: palette(mid);")
    lay.addWidget(t)
    lay.addWidget(h)
    return w


class HomePage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        root = QVBoxLayout(self)
        root.addWidget(_empty_page("主页（Home）", "占位：磁贴与欢迎区将在后续实现。"))


class GalleryPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        root = QVBoxLayout(self)
        root.addWidget(_empty_page("图库（Gallery）", "占位：浏览与筛选将在后续实现。"))


class PickPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        root = QVBoxLayout(self)
        root.addWidget(_empty_page("拣选（Pick）", "占位：任务列表与拣选流程将在后续实现。"))
