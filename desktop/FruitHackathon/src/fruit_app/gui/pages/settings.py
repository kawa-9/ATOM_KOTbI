from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import QWidget, QVBoxLayout, QFormLayout, QFrame, QComboBox, QDoubleSpinBox
from ...settings import Settings
from ...paths import app_data_dir
from ..common import label, button, error


class SettingsPage(QWidget):
    changed = Signal(object)

    def __init__(self, store, settings, parent=None):
        super().__init__(parent)
        self.store = store
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(18)
        root.addWidget(label("03 / ПАРАМЕТРЫ ПРИЛОЖЕНИЯ", "eyebrow"))
        root.addWidget(label("Настройки", "h1"))
        card = QFrame()
        card.setObjectName("card")
        card.setMaximumWidth(750)
        form = QFormLayout(card)
        form.setContentsMargins(24, 24, 24, 24)
        form.setSpacing(20)
        self.theme = QComboBox()
        self.theme.addItem("Системная", "system")
        self.theme.addItem("Светлая", "light")
        self.theme.addItem("Тёмная", "dark")
        self.theme.setCurrentIndex(max(0, self.theme.findData(settings.theme)))
        form.addRow("Тема оформления", self.theme)
        self.mode = QComboBox()
        self.mode.addItem("Демонстрационный адаптер", "demo")
        self.mode.addItem("Локальная модель YOLO", "real")
        self.mode.setCurrentIndex(max(0, self.mode.findData(settings.detector_mode)))
        form.addRow("Адаптер", self.mode)
        self.threshold = QDoubleSpinBox()
        self.threshold.setRange(0, 1)
        self.threshold.setSingleStep(.05)
        self.threshold.setDecimals(2)
        self.threshold.setValue(settings.confidence_threshold)
        form.addRow("Порог уверенности", self.threshold)
        self.scenario = QComboBox()
        for text, key in [("Несколько фруктов", "few"), ("Объекты не обнаружены", "none"), ("Ошибка обработки", "error")]:
            self.scenario.addItem(text, key)
        self.scenario.setCurrentIndex(max(0, self.scenario.findData(settings.demo_scenario)))
        form.addRow("Сценарий по умолчанию", self.scenario)
        form.addRow(button("Сохранить настройки", self.save, True))
        root.addWidget(card)
        self.status = label("Изменения применяются к следующим запускам. История остаётся неизменной.", "muted")
        root.addWidget(self.status)
        root.addWidget(label("Данные приложения", "h2"))
        path_label = label(str(app_data_dir()), "muted")
        path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        root.addWidget(path_label)
        root.addStretch()

    def save(self):
        s = Settings(self.threshold.value(), self.mode.currentData(), self.scenario.currentData(), self.theme.currentData())
        try:
            self.store.save(s)
        except Exception as exc:
            error(self, str(exc))
            return
        self.changed.emit(s)
        self.status.setText("Настройки сохранены. Они будут применены к следующей обработке.")
