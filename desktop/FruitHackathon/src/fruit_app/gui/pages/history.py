from PySide6.QtCore import Qt
from pathlib import Path
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem, QSplitter, QMessageBox
from ..common import label, button, error, export_dialog
from ..image_view import ImageCanvas
from ...models import RUSSIAN_CLASSES


class HistoryPage(QWidget):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.scene = None
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)
        root.addWidget(label("02 / СОХРАНЁННЫЕ СЦЕНЫ", "eyebrow"))
        root.addWidget(label("История", "h1"))
        self.summary = label("", "muted")
        root.addWidget(self.summary)
        row = QHBoxLayout()
        row.addWidget(button("Обновить", self.refresh))
        self.export_btn = button("Экспорт выбранной", self.export_selected)
        row.addWidget(self.export_btn)
        self.delete_btn = button("Удалить запись", self.delete_selected)
        self.delete_btn.setEnabled(False)
        row.addWidget(self.delete_btn)
        self.all_btn = button("Экспорт всей истории", self.export_all)
        row.addWidget(self.all_btn)
        row.addStretch()
        root.addLayout(row)
        split = QSplitter(Qt.Horizontal)
        self.list = QListWidget()
        self.list.setMinimumWidth(270)
        self.list.setAccessibleName("Сохранённые сцены")
        self.list.currentItemChanged.connect(self.selected)
        split.addWidget(self.list)
        self.canvas = ImageCanvas()
        self.canvas.setAcceptDrops(False)
        split.addWidget(self.canvas)
        split.setStretchFactor(1, 2)
        split.setSizes([300, 700])
        root.addWidget(split, 1)
        self.details = label("Выберите запись, чтобы посмотреть результат.", "muted")
        root.addWidget(self.details)
        self.refresh()

    def refresh(self):
        selected_id = self.scene.id if self.scene else None
        try:
            scenes = self.db.list_scenes()
        except Exception as exc:
            error(self, str(exc))
            return
        self.list.clear()
        for s in scenes:
            item = QListWidgetItem(f"№{s.id:03}   {'ДЕМО' if s.is_demo else 'МОДЕЛЬ'}  ·  объектов: {len(s.detections)}\n{s.created_at.replace('T', ' ')}")
            item.setData(Qt.UserRole, s.id)
            self.list.addItem(item)
            if s.id == selected_id:
                self.list.setCurrentItem(item)
        self.summary.setText(f"Записей: {len(scenes)}. Копии изображений хранятся вместе с базой." if scenes else "История пока пуста. Сохраните первый результат на экране распознавания.")
        self.all_btn.setEnabled(bool(scenes))
        if scenes and self.list.currentItem() is None:
            self.list.setCurrentRow(0)

    def selected(self, current, previous=None):
        self.scene = None
        self.canvas.clear_all()
        self.export_btn.setEnabled(False)
        self.delete_btn.setEnabled(False)
        self.details.setText("Выберите запись, чтобы посмотреть результат.")
        if current is None:
            return
        try:
            s = self.db.get_scene(current.data(Qt.UserRole))
            if s is None:
                return
            self.scene = s
            image_ok = self.canvas.set_image(s.image_path)
            if image_ok:
                self.canvas.set_detections(s.detections)
            counts = "  ·  ".join(f"{name}: {sum(d.class_id == cid for d in s.detections)}" for cid, name in RUSSIAN_CLASSES.items())
            state = "ДЕМО — условные результаты" if s.is_demo else "Результат модели"
            self.details.setText(f"{state}\n{counts}\nАдаптер: {s.model_identifier}  ·  порог {s.confidence_threshold:.0%}  ·  {s.image_width} × {s.image_height} px" +
                                 ("\nКопия изображения не найдена. Числовые результаты доступны." if not image_ok else ""))
            self.export_btn.setEnabled(True)
            self.delete_btn.setEnabled(True)
        except Exception as exc:
            error(self, str(exc))

    def export_selected(self):
        if self.scene:
            export_dialog(self, [self.scene])

    def delete_selected(self):
        if self.scene is None:
            return
        scene = self.scene
        answer = QMessageBox.question(
            self,
            "Удалить запись истории?",
            f"Запись №{scene.id:03} и её копия изображения будут удалены без возможности восстановления.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        try:
            if not self.db.delete_scene(scene.id):
                raise RuntimeError("Запись уже удалена или не найдена.")
            image_path = Path(scene.image_path)
            from ...paths import images_dir
            if image_path.parent.resolve() == images_dir().resolve():
                image_path.unlink(missing_ok=True)
            self.scene = None
            self.refresh()
        except Exception as exc:
            error(self, str(exc))

    def export_all(self):
        try:
            export_dialog(self, self.db.list_scenes())
        except Exception as exc:
            error(self, str(exc))
