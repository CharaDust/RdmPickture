"""主窗口占位；后续拆分为拾取视图、图库、设置等。"""

from PySide6.QtWidgets import QLabel, QMainWindow


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("RdmPickture")
        self.resize(854, 480)
        self.setCentralWidget(QLabel("RdmPickture"))
