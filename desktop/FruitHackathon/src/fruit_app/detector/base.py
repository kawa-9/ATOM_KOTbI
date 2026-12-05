from abc import ABC, abstractmethod
from ..models import DetectionResult


class DetectorError(RuntimeError):
    """Ошибка адаптера."""


class DetectorNotConnectedError(DetectorError):
    """Реальная модель ещё не подключена."""


class Detector(ABC):
    @property
    @abstractmethod
    def identifier(self) -> str: ...

    @abstractmethod
    def predict(self, image_path: str, confidence_threshold: float) -> DetectionResult: ...
