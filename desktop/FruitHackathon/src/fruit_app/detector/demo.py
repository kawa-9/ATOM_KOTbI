import time
from PIL import Image
from ..models import Detection, DetectionResult, validate_result, validate_threshold
from .base import Detector, DetectorError


class DemoScenarioError(DetectorError):
    pass


class DemoDetector(Detector):
    """Не анализирует содержимое изображения. Только демонстрация интерфейса."""
    IDENTIFIER = "demo-v1"

    def __init__(self, scenario: str = "few"):
        if scenario not in ("few", "none", "error"):
            raise ValueError(f"Неизвестный сценарий: {scenario}")
        self.scenario = scenario

    @property
    def identifier(self):
        return self.IDENTIFIER

    def predict(self, image_path, confidence_threshold):
        validate_threshold(confidence_threshold)
        t0 = time.perf_counter()
        if self.scenario == "error":
            raise DemoScenarioError("Демонстрационная ошибка обработки. Выберите другой сценарий и повторите.")
        try:
            with Image.open(image_path) as im:
                w, h = im.size
                im.verify()
        except Exception as exc:
            raise DetectorError(f"Не удалось открыть изображение: {exc}") from exc
        detections = self._few(w, h, confidence_threshold) if self.scenario == "few" else []
        result = DetectionResult(w, h, detections, (time.perf_counter() - t0) * 1000, self.identifier, True)
        validate_result(result)
        return result

    @staticmethod
    def _few(w, h, thr):
        specs = [(1, "apple", .10, .15, .32, .42, .91),
                 (2, "banana", .40, .20, .70, .38, .84),
                 (3, "pear", .66, .55, .82, .78, .77),
                 (4, "orange", .18, .60, .36, .80, .88),
                 (1, "apple", .55, .62, .72, .85, .72)]
        return [Detection(cid, name, conf, (x1*w, y1*h, x2*w, y2*h))
                for cid, name, x1, y1, x2, y2, conf in specs if conf >= thr]
