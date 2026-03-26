"""应用生命周期与 Qt 入口。"""


def run() -> None:
    from PySide6.QtWidgets import QApplication

    from rdmpickture.ui.main_window import MainWindow
    from rdmpickture.ui.theme import cache_default_style

    app = QApplication([])
    cache_default_style(app)
    win = MainWindow()
    win.show()
    app.exec()
