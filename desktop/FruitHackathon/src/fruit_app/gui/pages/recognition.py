from __future__ import annotations
import logging
import tempfile
from pathlib import Path
from datetime import datetime
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QFrame, QListWidget, QFileDialog, QComboBox, QProgressBar, QSplitter, QSizePolicy
from PySide6.QtCore import Qt
from ...detector.factory import create_detector
from ...models import COMPETITION_CLASSES, RUSSIAN_CLASSES
from ...storage.images import normalize_image, save_image_copy
from ...storage.db import SavedScene
from ...paths import app_data_dir
from ..common import label, button, error, export_dialog
from ..image_view import ImageCanvas
from ..worker import PredictController


class RecognitionPage(QWidget):
    saved = Signal()
    fruits_collected = Signal(object)

    def __init__(self, db, get_settings, parent=None):
        super().__init__(parent)
        self.db, self.get_settings = db, get_settings
        self.controller = PredictController(self)
        self.controller.finished.connect(self._finished)
        self.controller.failed.connect(self._failed)
        self._temporary = tempfile.TemporaryDirectory(prefix="session-", dir=app_data_dir())
        self._image_path = None
        self._result = None
        self._saved_id = None
        self._threshold = .25
        self._created_at = ""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        layout.addWidget(label("01 / РАБОЧАЯ ОБЛАСТЬ", "eyebrow"))
        layout.addWidget(label("Распознавание", "h1"))
        layout.addWidget(label("Фотография → объекты → сохранённый результат", "muted"))
        self.banner = label("", "demoBanner")
        layout.addWidget(self.banner)
        tools = QHBoxLayout()
        self.open_btn = button("+  Открыть фото", self.open_file)
        tools.addWidget(self.open_btn)
        tools.addStretch()
        tools.addWidget(label("Сценарий", "muted"))
        self.scenario = QComboBox()
        self.scenario.setAccessibleName("Демонстрационный сценарий")
        for text, value in [("Несколько фруктов", "few"), ("Объекты не обнаружены", "none"), ("Ошибка обработки", "error")]:
            self.scenario.addItem(text, value)
        tools.addWidget(self.scenario)
        layout.addLayout(tools)
        split = QSplitter(Qt.Horizontal)
        self.canvas = ImageCanvas()
        self.canvas.file_dropped.connect(self.load_image)
        split.addWidget(self.canvas)
        panel = QFrame()
        panel.setObjectName("card")
        panel.setMinimumWidth(270)
        right = QVBoxLayout(panel)
        right.setContentsMargins(18, 18, 18, 18)
        right.setSpacing(12)
        right.addWidget(label("Результат сцены", "h2"))
        self.total = label("—", "h1")
        right.addWidget(self.total)
        right.addWidget(label("объектов всего", "muted"))
        grid = QGridLayout()
        self.count_labels = {}
        for idx, (cid, name) in enumerate(RUSSIAN_CLASSES.items()):
            item = label(f"{name}   —")
            grid.addWidget(item, idx//2, idx%2)
            self.count_labels[cid] = item
        right.addLayout(grid)
        self.objects = QListWidget()
        self.objects.setAccessibleName("Список объектов")
        self.objects.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.objects.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.objects.setMinimumHeight(44)
        self.objects.setMaximumHeight(220)
        right.addWidget(self.objects, 1)
        self.details = label("Результатов пока нет", "muted")
        right.addWidget(self.details)
        split.addWidget(panel)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 1)
        split.setSizes([720, 300])
        layout.addWidget(split, 1)
        self.filename = label("Изображение не выбрано", "muted")
        layout.addWidget(self.filename)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.hide()
        layout.addWidget(self.progress)
        actions = QHBoxLayout()
        self.run_btn = button("Обработать фото", self.run_prediction, True)
        self.save_btn = button("Сохранить в историю", self.save_result)
        self.export_btn = button("Экспорт результата", self.export_result)
        actions.addWidget(self.run_btn)
        actions.addWidget(self.save_btn)
        actions.addWidget(self.export_btn)
        actions.addStretch()
        layout.addLayout(actions)
        self.status = label("Готово к работе. Добавьте JPEG или PNG.", "muted")
        layout.addWidget(self.status)
        self.settings_changed()
        self._buttons()

    def settings_changed(self):
        s = self.get_settings()
        self.scenario.setCurrentIndex(max(0, self.scenario.findData(s.demo_scenario)))
        demo = s.detector_mode == "demo"
        self.scenario.setVisible(demo)
        self.banner.setText("ДЕМО  /  Условные результаты для знакомства с интерфейсом."
                            if demo else "ЛОКАЛЬНАЯ МОДЕЛЬ  /  Яблоко, банан, груша, апельсин.")

    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Открыть фотографию", "", "Фотографии (*.jpg *.jpeg *.png)")
        if path:
            self.load_image(path)

    def load_image(self, path):
        if self.controller.busy:
            return
        import uuid
        target = Path(self._temporary.name) / f"{uuid.uuid4().hex}.png"
        try:
            normalize_image(path, target)
            if not self.canvas.set_image(str(target)):
                raise ValueError("Не удалось показать изображение.")
        except Exception as exc:
            target.unlink(missing_ok=True)
            error(self, str(exc))
            return
        old_path = self._image_path
        self._image_path = str(target)
        if old_path:
            Path(old_path).unlink(missing_ok=True)
        self.filename.setText(Path(path).name)
        self._clear_result()
        self.status.setText("Фотография загружена. Можно начать обработку.")

    def _clear_result(self):
        self._result, self._saved_id = None, None
        self.canvas.set_detections([])
        self.objects.clear()
        self.total.setText("—")
        self.details.setText("Результатов пока нет")
        for cid, item in self.count_labels.items():
            item.setText(f"{RUSSIAN_CLASSES[cid]}   —")
        self._buttons()

    def _buttons(self):
        busy = self.controller.busy
        self.open_btn.setEnabled(not busy)
        self.canvas.setEnabled(not busy)
        self.scenario.setEnabled(not busy)
        self.run_btn.setEnabled(bool(self._image_path) and not busy)
        self.save_btn.setEnabled(self._result is not None and self._saved_id is None and not busy)
        self.export_btn.setEnabled(self._result is not None and not busy)
        self.progress.setVisible(busy)

    def run_prediction(self):
        if not self._image_path or self.controller.busy:
            return
        self._clear_result()
        s = self.get_settings()
        self._threshold = s.confidence_threshold
        self._created_at = datetime.now().astimezone().isoformat(timespec="seconds")
        try:
            detector = create_detector(s.detector_mode, self.scenario.currentData())
            self.controller.start(detector, self._image_path, self._threshold)
        except Exception as exc:
            error(self, str(exc))
            return
        self.status.setText("Обработка фотографии…")
        self._buttons()

    def _finished(self, path, result):
        if path != self._image_path:
            self._buttons()
            return
        if (result.image_width, result.image_height) != (self.canvas._pixmap.width(), self.canvas._pixmap.height()):
            self._failed(path, "Размеры результата модели не совпадают с изображением.")
            return
        self._result = result
        self.fruits_collected.emit(result)
        self.canvas.set_detections(result.detections)
        self.total.setText(str(len(result.detections)))
        for cid, item in self.count_labels.items():
            item.setText(f"{RUSSIAN_CLASSES[cid]}   {sum(d.class_id == cid for d in result.detections)}")
        self.objects.clear()
        for i, d in enumerate(result.detections, 1):
            self.objects.addItem(f"{i:02}   {RUSSIAN_CLASSES[d.class_id]}\n       {d.class_name}  ·  {d.confidence:.0%}")
        if not result.detections:
            self.objects.addItem("Объекты не обнаружены")
        # Keep short results compact; longer lists remain scrollable.
        visible_rows = min(self.objects.count(), 5)
        row_height = max(self.objects.sizeHintForRow(0), self.fontMetrics().height() * 2 + 12)
        self.objects.setFixedHeight(min(220, visible_rows * row_height + 2 * self.objects.frameWidth()))
        self.details.setText(f"{'Демо' if result.is_demo else 'Модель'}: {result.model_identifier}\n"
                             f"{result.image_width} × {result.image_height} px  ·  порог {self._threshold:.0%}")
        self.status.setText("Условный результат готов. Его можно сохранить или экспортировать." if result.is_demo else "Результат готов.")
        self._buttons()

    def _failed(self, path, message):
        self._clear_result()
        self.status.setText("Обработка завершилась ошибкой. Можно повторить запуск.")
        self._buttons()
        error(self, message)

    def save_result(self):
        if self._result is None or self._saved_id is not None or self.controller.busy:
            return
        copied = None
        try:
            copied = save_image_copy(self._image_path)
            self._saved_id = self.db.save_scene(self._created_at, copied, self._result, self._threshold)
        except Exception as exc:
            if copied:
                Path(copied).unlink(missing_ok=True)
            logging.exception("Save failed")
            error(self, str(exc))
            return
        self.status.setText(f"Сохранено в историю · запись №{self._saved_id}")
        self._buttons()
        self.saved.emit()

    def export_result(self):
        if self._result is None:
            return
        # Save first so exported image_path remains valid after application exit.
        if self._saved_id is None:
            self.save_result()
        if self._saved_id is not None:
            export_dialog(self, [self.db.get_scene(self._saved_id)])

    def cleanup(self):
        self._temporary.cleanup()
