from functools import lru_cache
from threading import Lock
from time import perf_counter

from PIL import Image, ImageOps

from .base import Detector, DetectorNotConnectedError
from ..models import (
    COMPETITION_CLASSES, RUSSIAN_CLASSES, Detection, DetectionResult,
    validate_result, validate_threshold,
)

MODEL_ID = "fruit-yolo-clip-v2"
DEFAULT_THRESHOLD = 0.25
MAX_PHOTO_SIDE = 1280
CLASS_IDS = {name: class_id for class_id, name in RUSSIAN_CLASSES.items()}
_inference_lock = Lock()


@lru_cache(maxsize=1)
def _load_pipeline():
    from .pipeline.detector import FruitPipeline

    return FruitPipeline()


class RealModelDetector(Detector):
    @property
    def identifier(self):
        return MODEL_ID

    def predict(self, image_path, confidence_threshold):
        validate_threshold(confidence_threshold)
        started = perf_counter()
        from .pipeline.detector import BASE_WEIGHTS, EXTRA_WEIGHTS, PEAR_WEIGHTS, PHOTO_WEIGHTS, TUNED_WEIGHTS

        from .pipeline.photo_focus import CLIP_WEIGHTS

        missing = [path for path in (BASE_WEIGHTS, TUNED_WEIGHTS, PEAR_WEIGHTS, EXTRA_WEIGHTS, PHOTO_WEIGHTS, CLIP_WEIGHTS)
                   if not path.is_file()]
        if missing:
            raise DetectorNotConnectedError("Не найдены веса в models: " + ", ".join(path.name for path in missing))

        with Image.open(image_path) as source:
            if source.format not in {"JPEG", "PNG"}:
                raise ValueError("Поддерживаются только JPEG и PNG.")
            if source.width * source.height > 40_000_000:
                raise ValueError("Изображение слишком большое (максимум 40 мегапикселей).")
            image = ImageOps.exif_transpose(source).convert("RGB")
        width, height = image.size
        image.thumbnail((MAX_PHOTO_SIDE, MAX_PHOTO_SIDE))

        with _inference_lock:
            candidates = _load_pipeline().predict(image)

        scale_x, scale_y = width / image.width, height / image.height
        detections = []
        for candidate in candidates:
            if candidate.confidence < confidence_threshold:
                continue
            x1, y1, x2, y2 = candidate.box
            x1, x2 = (min(width, max(0, x * scale_x)) for x in (x1, x2))
            y1, y2 = (min(height, max(0, y * scale_y)) for y in (y1, y2))
            if x1 >= x2 or y1 >= y2:
                continue
            class_id = CLASS_IDS[candidate.name]
            detections.append(Detection(class_id, COMPETITION_CLASSES[class_id],
                                        candidate.confidence, (x1, y1, x2, y2)))

        result = DetectionResult(width, height, detections, (perf_counter() - started) * 1000,
                                 MODEL_ID, False)
        validate_result(result)
        return result
