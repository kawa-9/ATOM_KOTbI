from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from low_light import average_stable_pixels, lift_shadows, measure_light


FRUITS = {
    "Apple": "Яблоко",
    "Banana": "Банан",
    "Pear": "Груша",
    "Orange": "Апельсин",
}
CLASSES = FRUITS
LOOKALIKES = {"Bell pepper", "Tomato", "Lemon", "Pomegranate", "Peach", "Mango", "Cucumber", "Pumpkin", "Zucchini"}
BASE_WEIGHTS = Path(__file__).with_name("models") / "yolov8m-oiv7.pt"
TUNED_WEIGHTS = Path(__file__).with_name("models") / "fruit4-finetuned.pt"
TUNED_CONFIDENCE = 0.80
PEAR_WEIGHTS = Path(__file__).with_name("models") / "pear-finetuned.pt"
PEAR_CONFIDENCE = 0.35
GREEN = "#3dec7d"


@dataclass(frozen=True)
class Detection:
    name: str
    confidence: float
    box: tuple[int, int, int, int]


class FruitDetector:
    def __init__(self, weights=None, *, brighten=False, confidence=None):
        import torch
        from ultralytics import YOLO

        torch.set_num_threads(min(torch.get_num_threads(), 4))
        if weights is None:
            weights = TUNED_WEIGHTS if TUNED_WEIGHTS.is_file() else BASE_WEIGHTS
        tuned = Path(weights).resolve() == TUNED_WEIGHTS.resolve()
        self.model = YOLO(str(weights))
        self.brighten = brighten
        self.confidence = confidence if confidence is not None else (TUNED_CONFIDENCE if tuned else 0.25)
        labels = CLASSES.keys() | LOOKALIKES
        self.class_ids = [index for index, name in self.model.names.items() if name in labels]

    def predict(self, image: Image.Image) -> list[Detection]:
        return self.predict_thresholds(image, (self.confidence,))[self.confidence]

    def predict_thresholds(self, image: Image.Image, thresholds):
        return self.predict_bgr(cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR), thresholds)

    def predict_bgr(self, bgr, thresholds):
        if self.brighten:
            bgr = correct_exposure(bgr)

        full = self.predict_region(bgr, size=640, confidence=min(thresholds))
        results = {
            confidence: [item for item in full if item.confidence >= confidence]
            for confidence in thresholds
        }
        missing = [confidence for confidence, detections in results.items() if not detections]
        if missing:
            # Inspect the central half at higher effective magnification.
            height, width = bgr.shape[:2]
            left, top = width // 4, height // 4
            center = bgr[top:height - top, left:width - left]
            zoomed = self.predict_region(
                center, size=512, confidence=min(missing) + 0.05, offset=(left, top)
            )
            for confidence in missing:
                results[confidence] = [item for item in zoomed if item.confidence >= confidence + 0.05]
        return results

    def predict_region(self, frame, *, size, confidence, offset=(0, 0)) -> list[Detection]:
        result = self.model.predict(
            frame, imgsz=size, conf=confidence, iou=0.45, agnostic_nms=True,
            classes=self.class_ids, device="cpu", verbose=False,
        )[0]
        left, top = offset
        detections = []
        for box, class_id, score in zip(
            result.boxes.xyxy.tolist(),
            result.boxes.cls.tolist(),
            result.boxes.conf.tolist(),
        ):
            name = CLASSES.get(result.names[int(class_id)])
            if name:
                x1, y1, x2, y2 = (round(value) for value in box)
                detections.append(Detection(
                    name, score, (x1 + left, y1 + top, x2 + left, y2 + top)
                ))
        return detections


def intersection_over_union(first, second):
    ax1, ay1, ax2, ay2 = first
    bx1, by1, bx2, by2 = second
    overlap = max(0, min(ax2, bx2) - max(ax1, bx1)) * max(0, min(ay2, by2) - max(ay1, by1))
    union = (ax2 - ax1) * (ay2 - ay1) + (bx2 - bx1) * (by2 - by1) - overlap
    return overlap / union if union else 0.0


def should_check_pear(detections):
    return not detections or any(item.name == "Яблоко" for item in detections)


def merge_pear_candidates(detections, candidates, threshold):
    result = list(detections)
    for pear in candidates:
        if pear.confidence < threshold:
            continue
        overlaps = [item for item in result if intersection_over_union(item.box, pear.box) >= .45]
        if overlaps and (
            pear.confidence < threshold + .05 or any(item.name != "Яблоко" for item in overlaps)
        ):
            continue
        result = [item for item in result if item not in overlaps]
        result.append(pear)
    return result


class FruitPipeline:
    """Keep the original detector's labels and retry missed scenes with the tuned head."""

    def __init__(self, *, pear_weights=PEAR_WEIGHTS):
        self.pear_weights = pear_weights
        self.pear = None
        self.original = FruitDetector(BASE_WEIGHTS)
        self.tuned = None
        self.night_reference = None

    def predict(self, image: Image.Image) -> list[Detection]:
        frame = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)
        detections, _ = self.predict_camera(frame)
        return detections

    def predict_camera(self, frame, earlier=()):
        detections, too_dark = self.predict_without_pear(frame, earlier)
        if too_dark or self.pear_weights is None or not should_check_pear(detections):
            return detections, too_dark
        if self.pear is None:
            if not self.pear_weights.is_file():
                return detections, False
            self.pear = FruitDetector(self.pear_weights, confidence=PEAR_CONFIDENCE)
        candidates = self.pear.predict_region(frame, size=416, confidence=PEAR_CONFIDENCE)
        return merge_pear_candidates(detections, candidates, PEAR_CONFIDENCE), False

    def predict_without_pear(self, frame, earlier=()):
        shadow, highlight, almost_black = measure_light(frame)
        if almost_black:
            self.night_reference = None
            return [], True

        # A previous success can save two detector passes on the same dim scene.
        signature = (
            cv2.resize(frame, (48, 32), interpolation=cv2.INTER_AREA)
            if earlier and highlight < 95 else None
        )
        prefer_enhanced = False
        if signature is not None and self.night_reference is not None:
            difference = cv2.absdiff(signature, self.night_reference)
            prefer_enhanced = difference.mean() <= 4 and np.percentile(difference, 90) <= 9
        self.night_reference = None

        if prefer_enhanced:
            detections = self.predict_in_low_light(frame, earlier, shadow, highlight)
            if detections:
                self.night_reference = signature
                return detections, False

        confidence = self.original.confidence
        detections = self.original.predict_bgr(frame, (confidence,))[confidence]
        if detections:
            return detections, False

        if TUNED_WEIGHTS.is_file():
            if self.tuned is None:
                self.tuned = FruitDetector(TUNED_WEIGHTS)
            tuned_threshold = self.tuned.confidence
            detections = self.tuned.predict_bgr(frame, (tuned_threshold,))[tuned_threshold]
        if detections or highlight >= 95 or prefer_enhanced:
            return detections, False

        detections = self.predict_in_low_light(frame, earlier, shadow, highlight)
        if detections:
            self.night_reference = signature
        return detections, False

    def predict_in_low_light(self, frame, earlier, shadow, highlight):
        cleaner = average_stable_pixels(frame, earlier)
        adjusted = lift_shadows(cleaner, shadow, highlight)
        confidence = self.original.confidence
        return self.original.predict_bgr(adjusted, (confidence,))[confidence]


def correct_exposure(frame):
    # A monotone curve keeps colour ordering and leaves normally lit frames alone.
    light = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    sampled = light[::8, ::8]
    exposure = float(np.percentile(sampled, 60))
    if exposure >= 58:
        return frame
    gamma = np.clip(np.log(76 / 255) / np.log(max(exposure, 4) / 255), 0.53, 0.9)
    curve = np.rint(255 * (np.arange(256) / 255) ** gamma).astype(np.uint8)
    return cv2.LUT(frame, curve)


def almost_monochrome(frame):
    sampled = frame[::8, ::8]
    spread = sampled.max(axis=2) - sampled.min(axis=2)
    return np.count_nonzero(spread >= 7) < spread.size * 0.015


def annotate(image: Image.Image, detections: list[Detection]) -> Image.Image:
    marked = image.copy()
    draw = ImageDraw.Draw(marked)
    width, height = image.size
    font_size = max(15, round(min(width, height) * 0.045))
    try:
        font = ImageFont.truetype("arial.ttf", font_size)
    except OSError:
        font = ImageFont.load_default(size=font_size)
    padding = max(3, font_size // 4)
    for detection in detections:
        x1, y1, x2, y2 = detection.box
        x1, x2 = min(x1, width - 1), min(x2, width - 1)
        y1, y2 = min(y1, height - 1), min(y2, height - 1)
        draw.rectangle((x1, y1, x2, y2), outline=GREEN, width=max(2, font_size // 7))
        label = f"{detection.name} {detection.confidence:.0%}"
        label_width = round(draw.textlength(label, font=font)) + padding * 2
        label_height = font_size + padding * 2
        left = max(0, min(x1, width - label_width))
        top = max(0, y1 - label_height)
        draw.rectangle((left, top, left + label_width, top + label_height), fill=GREEN)
        draw.text((left + padding, top + label_height // 2), label,
                  fill="#11231a", font=font, anchor="lm")
    return marked
