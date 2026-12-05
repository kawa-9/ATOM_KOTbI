from PySide6.QtCore import Qt, QTimer, QPointF
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QFrame, QStackedWidget, QButtonGroup
from ..paths import db_path, asset_path
from ..storage import Database
from ..settings import SettingsStore
from .common import label, button, error
from .pages.recognition import RecognitionPage
from .pages.history import HistoryPage
from .pages.settings import SettingsPage
from .pages.agent import AgentPage
from .style import style_for
from ..pet_tab import PetTab


class AppBackground(QWidget):
    """Paint a quiet monochrome ouroboros behind the application pages."""

    def __init__(self, theme: str, parent=None):
        super().__init__(parent)
        self.theme = theme
        self._backgrounds = {
            "dark": QPixmap(str(asset_path("ouroboros_dark.png"))),
            "light": QPixmap(str(asset_path("ouroboros_light.png"))),
        }
        self.setObjectName("appRoot")

    def set_theme(self, theme: str) -> None:
        self.theme = theme
        self.update()

    def paintEvent(self, event):  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        dark = self.theme == "dark"
        background = QColor("#111110" if dark else "#f7f7f5")
        painter.fillRect(self.rect(), background)
        image = self._backgrounds.get(self.theme)
        if image is None or image.isNull():
            return
        side = max(1, round(min(self.height() * 0.72, self.width() * 0.49)))
        image = image.scaled(side, side, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        x = max(0, self.width() - image.width() - round(self.width() * 0.035))
        y = max(0, round((self.height() - image.height()) / 2))
        painter.save()
        painter.setCompositionMode(
            QPainter.CompositionMode_Screen if dark else QPainter.CompositionMode_Multiply
        )
        painter.setOpacity(0.25 if dark else 0.13)
        painter.drawPixmap(QPointF(x, y), image)
        painter.restore()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Fruit Hackathon — распознавание фруктов")
        self.resize(1360, 900)
        self.setMinimumSize(1050, 720)
        self._closing = False
        self.store = SettingsStore()
        self.settings = self.store.load()
        self.apply_theme(self.settings.theme)
        self.db = Database(db_path())
        root = AppBackground(self._effective_theme)
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(236)
        nav = QVBoxLayout(side)
        nav.setContentsMargins(22, 30, 20, 24)
        nav.setSpacing(8)
        nav.addWidget(label("FOODPHOTO", "brand"))
        nav.addWidget(label("Дневник продуктов", "muted"))
        nav.addSpacing(36)
        self.pages = QStackedWidget()
        self.pages.setObjectName("pages")
        self.pages.setContentsMargins(28, 26, 28, 24)
        self.nav_group = QButtonGroup(self)
        for i, text in enumerate(["Распознавание", "История", "Настройки", "LLM-помощник", "Питомец"]):
            btn = button(text, lambda checked=False, idx=i: self.navigate(idx))
            btn.setObjectName("nav")
            btn.setCheckable(True)
            self.nav_group.addButton(btn, i)
            nav.addWidget(btn)
        nav.addStretch()
        nav.addWidget(label("4 КЛАССА", "eyebrow"))
        nav.addWidget(label("Яблоко · Банан\nГруша · Апельсин", "muted"))
        nav.addSpacing(20)
        nav.addWidget(label("DESKTOP  /  v0.1.0", "eyebrow"))
        layout.addWidget(side)
        layout.addWidget(self.pages, 1)
        self.recognition = RecognitionPage(self.db, lambda: self.settings)
        self.history = HistoryPage(self.db)
        self.settings_page = SettingsPage(self.store, self.settings)
        self.agent_page = AgentPage()
        self.pet_page = PetTab()
        self.recognition.fruits_collected.connect(self.pet_page.collect)
        for page in [self.recognition, self.history, self.settings_page, self.agent_page, self.pet_page]:
            page.setObjectName("appPage")
            self.pages.addWidget(page)
        self.settings_page.changed.connect(self.apply_settings)
        self.recognition.saved.connect(self.history.refresh)
        self.recognition.controller.idle.connect(self._after_idle)
        self.navigate(0)
        if self.store.load_warning:
            QTimer.singleShot(0, lambda: error(self, self.store.load_warning))

    def navigate(self, index):
        self.pages.setCurrentIndex(index)
        self.nav_group.button(index).setChecked(True)
        if index == 1:
            self.history.refresh()

    def apply_settings(self, settings):
        self.settings = settings
        self.apply_theme(settings.theme)
        self.recognition.settings_changed()

    def apply_theme(self, theme):
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance()
        if app:
            stylesheet = style_for(theme)
            app.setStyleSheet(stylesheet)
            self._effective_theme = "dark" if "background: #111110" in stylesheet else "light"
        root = self.centralWidget()
        if isinstance(root, AppBackground):
            root.set_theme(self._effective_theme)

    def _after_idle(self):
        if self._closing:
            QTimer.singleShot(0, self.close)

    def closeEvent(self, event):
        if self.recognition.controller.busy:
            self._closing = True
            self.setWindowTitle("Завершение обработки перед закрытием…")
            self.centralWidget().setEnabled(False)
            event.ignore()
            return
        self.recognition.cleanup()
        self.db.close()
        event.accept()
