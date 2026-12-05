from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from PySide6.QtWidgets import QApplication, QMessageBox
from fruit_app.logging_setup import setup_logging
from fruit_app.gui.main_window import MainWindow
from fruit_app.gui.style import STYLE_SHEET


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Fruit Hackathon")
    app.setOrganizationName("FruitHackathon")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE_SHEET)
    try:
        setup_logging()
        win = MainWindow()
    except Exception as exc:
        QMessageBox.critical(None, "Ошибка запуска", str(exc))
        return 1
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
