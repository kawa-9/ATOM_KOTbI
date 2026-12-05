"""Soft monochrome themes inspired by FoodPhoto's calm diary cards."""
LIGHT_STYLE = """
QWidget { background: #f7f7f5; color: #242424; font-family: 'Segoe UI'; font-size: 13px; }
QLabel { background: transparent; }
QLabel#h1 { font-size: 28px; font-weight: 650; color: #171717; }
QLabel#h2 { font-size: 17px; font-weight: 600; color: #202020; }
QLabel#brand { font-size: 21px; font-weight: 750; letter-spacing: 2px; color: #202020; }
QLabel#muted { color: #74746f; }
QLabel#eyebrow { color: #8a8a84; font-size: 10px; font-weight: 650; letter-spacing: 1.8px; }
QLabel#demoBanner { background: #eeeee9; border: 1px solid #d8d8d1; border-radius: 12px; padding: 12px 15px; color: #343430; font-weight: 550; }
QFrame#card { background: #fff; border: 1px solid #e8e8e3; border-radius: 16px; }
QFrame#sidebar { background: #fff; border-right: 1px solid #e9e9e4; }
QPushButton { background: #f0f0ec; color: #292929; border: 1px solid #e4e4de; padding: 10px 15px; border-radius: 10px; }
QPushButton:hover { background: #e8e8e2; border-color: #d3d3cc; }
QPushButton:pressed { background: #dcdcd5; }
QPushButton:focus { border: 1px solid #77776f; }
QPushButton:disabled { color: #aaa9a1; border-color: #efefeb; background: #f7f7f5; }
QPushButton#primary { background: #252525; color: #fff; border-color: #252525; font-weight: 600; }
QPushButton#primary:hover { background: #41413d; }
QPushButton#primary:pressed { background: #111; }
QPushButton#primary:disabled { background: #c9c9c3; color: #f7f7f5; border-color: #c9c9c3; }
QPushButton#nav { text-align: left; border: 1px solid transparent; background: transparent; padding: 12px 14px; color: #777771; }
QPushButton#nav:hover { background: #f5f5f1; color: #252525; }
QPushButton#nav:checked { background: #efefea; color: #191919; font-weight: 650; border-color: #e9e9e2; }
QPushButton#nav:focus { border-color: #aaa99f; }
QListWidget { background: #fff; border: 1px solid #e7e7e1; border-radius: 12px; outline: 0; }
QListWidget::item { padding: 12px; border-bottom: 1px solid #f0f0ec; }
QListWidget::item:selected { background: #eeeeea; color: #171717; }
QListWidget::item:hover:!selected { background: #f7f7f4; }
QComboBox, QDoubleSpinBox, QLineEdit { background: #fff; color: #242424; border: 1px solid #e2e2dc; padding: 9px; border-radius: 9px; min-height: 20px; selection-background-color: #292929; selection-color: #fff; }
QComboBox:focus, QDoubleSpinBox:focus { border-color: #909089; }
QComboBox QAbstractItemView { background: #fff; color: #242424; selection-background-color: #eeeeea; selection-color: #171717; border: 1px solid #e2e2dc; }
QProgressBar { background: #e7e7e1; border: none; border-radius: 2px; max-height: 4px; }
QProgressBar::chunk { background: #30302d; }
QScrollBar:vertical { background: #f7f7f5; width: 10px; }
QScrollBar::handle:vertical { background: #d0d0c9; min-height: 30px; border-radius: 4px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QSplitter::handle { background: #e7e7e1; }
QWidget#appRoot, QStackedWidget#pages, QWidget#appPage { background: transparent; }
QToolTip { color: #fff; background: #292929; border: 1px solid #555; padding: 5px; }
"""

DARK_STYLE = """
QWidget { background: #111110; color: #f2f2ef; font-family: 'Segoe UI'; font-size: 13px; }
QLabel { background: transparent; }
QLabel#h1 { font-size: 28px; font-weight: 650; color: #fff; }
QLabel#h2 { font-size: 17px; font-weight: 600; color: #f5f5f1; }
QLabel#brand { font-size: 21px; font-weight: 750; letter-spacing: 2px; color: #fff; }
QLabel#muted { color: #aaa9a1; }
QLabel#eyebrow { color: #8d8c85; font-size: 10px; font-weight: 650; letter-spacing: 1.8px; }
QLabel#demoBanner { background: #252522; border: 1px solid #44443e; border-radius: 12px; padding: 12px 15px; color: #eee; font-weight: 550; }
QFrame#card { background: #1b1b19; border: 1px solid #343430; border-radius: 16px; }
QFrame#sidebar { background: #181817; border-right: 1px solid #33332f; }
QPushButton { background: #282825; color: #eee; border: 1px solid #41413b; padding: 10px 15px; border-radius: 10px; }
QPushButton:hover { background: #343430; border-color: #67675e; }
QPushButton:pressed { background: #41413b; }
QPushButton:focus { border: 1px solid #aaa99f; }
QPushButton:disabled { color: #696962; border-color: #30302c; background: #1c1c1a; }
QPushButton#primary { background: #eee; color: #20201e; border-color: #eee; font-weight: 600; }
QPushButton#primary:hover { background: #d7d7d0; }
QPushButton#primary:pressed { background: #bbb; }
QPushButton#primary:disabled { background: #55554f; color: #999; border-color: #55554f; }
QPushButton#nav { text-align: left; border: 1px solid transparent; background: transparent; padding: 12px 14px; color: #aaa99f; }
QPushButton#nav:hover { background: #242421; color: #fff; }
QPushButton#nav:checked { background: #33332f; color: #fff; font-weight: 650; border-color: #41413b; }
QPushButton#nav:focus { border-color: #aaa99f; }
QListWidget { background: #1b1b19; border: 1px solid #383833; border-radius: 12px; outline: 0; }
QListWidget::item { padding: 12px; border-bottom: 1px solid #2b2b27; }
QListWidget::item:selected { background: #383833; color: #fff; }
QListWidget::item:hover:!selected { background: #252522; }
QComboBox, QDoubleSpinBox, QLineEdit { background: #20201e; color: #f2f2ef; border: 1px solid #45453f; padding: 9px; border-radius: 9px; min-height: 20px; selection-background-color: #eee; selection-color: #222; }
QComboBox:focus, QDoubleSpinBox:focus { border-color: #aaa99f; }
QComboBox QAbstractItemView { background: #20201e; color: #eee; selection-background-color: #383833; selection-color: #fff; border: 1px solid #45453f; }
QProgressBar { background: #30302b; border: none; border-radius: 2px; max-height: 4px; }
QProgressBar::chunk { background: #eee; }
QScrollBar:vertical { background: #181817; width: 10px; }
QScrollBar::handle:vertical { background: #55554f; min-height: 30px; border-radius: 4px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QSplitter::handle { background: #33332f; }
QWidget#appRoot, QStackedWidget#pages, QWidget#appPage { background: transparent; }
QToolTip { color: #fff; background: #292929; border: 1px solid #555; padding: 5px; }
"""


def style_for(theme: str) -> str:
    if theme == "system":
        from PySide6.QtWidgets import QApplication
        from PySide6.QtGui import QPalette
        app = QApplication.instance()
        if app and app.palette().color(QPalette.Window).lightness() < 128:
            return DARK_STYLE
        return LIGHT_STYLE
    return DARK_STYLE if theme == "dark" else LIGHT_STYLE


STYLE_SHEET = LIGHT_STYLE
