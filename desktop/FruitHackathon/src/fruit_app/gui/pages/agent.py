from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QFrame, QLineEdit
from ..common import label, button


class AgentPage(QWidget):
    """Quiet placeholder for the LLM assistant planned for a later version."""

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)
        root.addWidget(label("04 / ПОМОЩНИК", "eyebrow"))
        root.addWidget(label("LLM-помощник", "h1"))
        root.addWidget(label("Отдельное пространство для будущего AI-ассистента FoodPhoto.", "muted"))

        card = QFrame()
        card.setObjectName("card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 22, 24, 22)
        card_layout.setSpacing(14)
        badge = label("СКОРО  /  LLM НЕ ПОДКЛЮЧЕНА", "eyebrow")
        card_layout.addWidget(badge)
        card_layout.addWidget(label("Ваш помощник по питанию", "h2"))
        card_layout.addWidget(label(
            "Здесь появится чат, который сможет отвечать на вопросы о дневнике и продуктах. "
            "Пока модель не подключена, сообщения не отправляются и не сохраняются.", "muted"))
        root.addWidget(card)

        sample = QFrame()
        sample.setObjectName("card")
        sample_layout = QVBoxLayout(sample)
        sample_layout.setContentsMargins(20, 18, 20, 18)
        sample_layout.setSpacing(10)
        sample_layout.addWidget(label("Чем сможет помочь", "h2"))
        for line in [
            "Подсказать, как добавить запись в дневник",
            "Кратко разобрать сохранённую историю",
            "Ответить на вопросы о составе продуктов",
        ]:
            sample_layout.addWidget(label("•  " + line, "muted"))
        root.addWidget(sample)
        root.addStretch(1)

        composer = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Чат станет доступен после подключения модели")
        self.input.setEnabled(False)
        composer.addWidget(self.input, 1)
        send = button("Отправить", lambda: None, True)
        send.setEnabled(False)
        composer.addWidget(send)
        root.addLayout(composer)
