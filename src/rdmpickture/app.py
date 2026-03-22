"""应用生命周期与 Qt 入口。"""


def run() -> None:
    from PySide6.QtWidgets import QApplication

    from rdmpickture.ui.main_window import MainWindow

    app = QApplication([])
    win = MainWindow()
    win.show()
    app.exec()
