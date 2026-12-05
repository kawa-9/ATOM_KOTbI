from __future__ import annotations
import json
import logging
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")
if sys.platform == "win32" and getattr(sys, "frozen", False):
    # Initialize the PyTorch runtime before Qt loads its Windows libraries.
    import torch

from PySide6.QtWidgets import QApplication, QMessageBox
from fruit_app.logging_setup import setup_logging
from fruit_app.paths import app_data_dir
from fruit_app.gui.main_window import MainWindow
from fruit_app.gui.style import STYLE_SHEET


def main() -> int:
    os.environ.setdefault("YOLO_OFFLINE", "true")
    os.environ.setdefault("YOLO_CONFIG_DIR", str(app_data_dir() / "yolo"))
    self_test = sys.argv[1:2] == ["--self-test"]
    app = QApplication([sys.argv[0]] if self_test else sys.argv)
    app.setApplicationName("Fruit Hackathon")
    app.setOrganizationName("FruitHackathon")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE_SHEET)
    try:
        setup_logging()
        win = MainWindow()
        if self_test:
            from fruit_app.detector.real import DEFAULT_THRESHOLD, RealModelDetector

            photo, output = map(Path, sys.argv[2:])
            win.show()
            app.processEvents()
            result = RealModelDetector().predict(photo, DEFAULT_THRESHOLD)
            output.write_text(json.dumps({
                "model": result.model_identifier,
                "total": len(result.detections),
            }), encoding="utf-8")
            win.close()
            return 0
    except Exception as exc:
        logging.exception("FruitHackathon startup failed")
        if not self_test:
            QMessageBox.critical(None, "Ошибка запуска", str(exc))
        return 1
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
