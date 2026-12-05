import logging
from pathlib import Path
from PySide6.QtWidgets import QLabel, QPushButton, QFileDialog, QMessageBox
from ..export import export_scenes_json, export_scenes_csv


def label(text, name=None):
    obj = QLabel(text)
    if name:
        obj.setObjectName(name)
    obj.setWordWrap(True)
    return obj


def button(text, callback, primary=False):
    obj = QPushButton(text)
    if primary:
        obj.setObjectName("primary")
    obj.clicked.connect(callback)
    return obj


def error(parent, message):
    logging.error(message)
    QMessageBox.warning(parent, "Не удалось выполнить действие", message)


def export_dialog(parent, scenes):
    if not scenes:
        error(parent, "Нет записей для экспорта.")
        return
    path, selected = QFileDialog.getSaveFileName(parent, "Экспорт результатов", "fruit-results.json", "JSON (*.json);;CSV для Excel (*.csv)")
    if not path:
        return
    ext = ".csv" if selected.startswith("CSV") else ".json"
    path = str(Path(path).with_suffix(ext))
    try:
        (export_scenes_csv if ext == ".csv" else export_scenes_json)(scenes, path)
    except Exception as exc:
        logging.exception("Export failed")
        error(parent, f"Не удалось экспортировать файл: {exc}")
        return
    QMessageBox.information(parent, "Экспорт завершён", f"Записей: {len(scenes)}\nФайл: {path}")
