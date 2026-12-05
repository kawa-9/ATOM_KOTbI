from __future__ import annotations
from dataclasses import dataclass, asdict
import math

COMPETITION_CLASSES = {1: "apple", 2: "banana", 3: "pear", 4: "orange"}
RUSSIAN_CLASSES = {1: "Яблоко", 2: "Банан", 3: "Груша", 4: "Апельсин"}


@dataclass
class Detection:
    class_id: int
    class_name: str
    confidence: float
    bbox_xyxy: tuple[float, float, float, float]

    def to_dict(self) -> dict:
        return {"class_id": self.class_id, "class_name": self.class_name,
                "confidence": self.confidence, "bbox_xyxy": list(self.bbox_xyxy)}


@dataclass
class DetectionResult:
    image_width: int
    image_height: int
    detections: list[Detection]
    inference_time_ms: float
    model_identifier: str
    is_demo: bool

    def to_dict(self) -> dict:
        return {**asdict(self), "detections": [d.to_dict() for d in self.detections]}


def validate_threshold(value: float) -> None:
    if not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError("Порог уверенности должен быть от 0 до 1.")


def validate_result(result: DetectionResult) -> None:
    if type(result.image_width) is not int or type(result.image_height) is not int or min(result.image_width, result.image_height) <= 0:
        raise ValueError("Некорректные размеры изображения.")
    if not math.isfinite(result.inference_time_ms) or result.inference_time_ms < 0:
        raise ValueError("Некорректное время обработки.")
    if not isinstance(result.model_identifier, str) or not result.model_identifier.strip():
        raise ValueError("Не указан идентификатор модели.")
    if type(result.is_demo) is not bool:
        raise ValueError("is_demo должен быть bool.")
    for d in result.detections:
        if type(d.class_id) is not int or d.class_id not in COMPETITION_CLASSES:
            raise ValueError(f"Недопустимый class_id: {d.class_id}")
        if COMPETITION_CLASSES[d.class_id] != d.class_name:
            raise ValueError("Название класса не соответствует ID.")
        validate_threshold(d.confidence)
        if len(d.bbox_xyxy) != 4 or not all(math.isfinite(v) for v in d.bbox_xyxy):
            raise ValueError("Некорректные координаты рамки.")
        x1, y1, x2, y2 = d.bbox_xyxy
        if not (0 <= x1 < x2 <= result.image_width and 0 <= y1 < y2 <= result.image_height):
            raise ValueError(f"Рамка выходит за границы изображения: {d.bbox_xyxy}")
