from dataclasses import dataclass
from pathlib import Path

import logging
import os
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .contour_search import contour_regions
from .low_light import average_stable_pixels, lift_shadows, measure_light


FRUITS = {
    "Apple": "Яблоко",
    "Banana": "Банан",
    "Pear": "Груша",
    "Orange": "Апельсин",
}
CLASSES = FRUITS
LOOKALIKES = {"Bell pepper", "Tomato", "Lemon", "Pomegranate", "Peach", "Mango", "Cucumber", "Pumpkin", "Zucchini"}
MODEL_DIR = Path(os.environ.get("FRUIT_MODEL_DIR") or Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[4])) / "models").resolve()
BASE_WEIGHTS = MODEL_DIR.joinpath("yolov8m-oiv7.pt")
TUNED_WEIGHTS = MODEL_DIR.joinpath("fruit4-finetuned.pt")
TUNED_CONFIDENCE = 0.80
PEAR_WEIGHTS = MODEL_DIR.joinpath("pear-finetuned.pt")
EXTRA_WEIGHTS = MODEL_DIR.joinpath("fruit4-robust.pt")
PHOTO_WEIGHTS = MODEL_DIR.joinpath("fruit-photo-coco.pt")
PHOTO_THRESHOLDS = {"Банан": 0.25, "Яблоко": 0.80}
EXTRA_CONFIDENCE = 0.85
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
        self.class_ids = [index for index, name in self.model.names.items() if name.capitalize() in labels]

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
        return self.decode(self.predict_frames(frame, size, confidence)[0], offset)

    def predict_frames(self, frame, size, confidence, *, iou=.45):
        return self.model.predict(
            frame, imgsz=size, conf=confidence, iou=iou, agnostic_nms=True,
            classes=self.class_ids, device="cpu", verbose=False,
        )

    @staticmethod
    def decode(result, offset):
        left, top = offset
        detections = []
        for box, class_id, score in zip(
            result.boxes.xyxy.tolist(),
            result.boxes.cls.tolist(),
            result.boxes.conf.tolist(),
        ):
            name = CLASSES.get(result.names[int(class_id)].capitalize())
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
            pear.confidence < threshold + .05
            or any(item.name != "Яблоко" or item.confidence > pear.confidence for item in overlaps)
        ):
            continue
        result = [item for item in result if item not in overlaps]
        result.append(pear)
    return result


class FruitPipeline:
    """Keep the original detector's labels and retry missed scenes with the tuned head."""

    def __init__(self, *, pear_weights=PEAR_WEIGHTS, scan_contours=True,
                 extra_weights=EXTRA_WEIGHTS, photo_weights=PHOTO_WEIGHTS):
        self.scan_contours = scan_contours
        self.pear_weights = pear_weights
        self.pear = None
        self.extra_weights = extra_weights
        self.extra = None
        self.photo_weights = photo_weights
        self.photo = None
        self.apple_verifier = None
        self.apple_verification_enabled = True
        self.original = FruitDetector(BASE_WEIGHTS)
        self.tuned = None
        self.night_reference = None

    def predict(self, image: Image.Image) -> list[Detection]:
        frame = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)
        detections, too_dark = self.predict_camera(frame)
        if not too_dark and self.photo_weights is not None and self.photo_weights.is_file():
            if self.photo is None:
                self.photo = FruitDetector(self.photo_weights)
            proposals = self.photo.predict_region(frame, size=512, confidence=.15)
            for item in sorted(proposals, key=lambda detected: -detected.confidence):
                threshold = PHOTO_THRESHOLDS.get(item.name)
                if threshold is not None and item.confidence >= threshold and all(
                    intersection_over_union(item.box, previous.box) < .48 for previous in detections
                ):
                    detections.append(item)
        if not too_dark and self.photo is not None:
            from .banana_instances import separate_bananas

            detections = separate_bananas(frame, detections, self.photo)
        return self.verify_photo_apples(image, detections)

    def verify_photo_apples(self, image, detections):
        if not self.apple_verification_enabled or not any(item.name == "Груша" for item in detections):
            return detections
        from .photo_focus import CLIP_WEIGHTS, ClipPhotoFocus

        if not CLIP_WEIGHTS.is_file():
            self.apple_verification_enabled = False
            return detections

        try:
            if self.apple_verifier is None:
                self.apple_verifier = ClipPhotoFocus()
            verified = []
            for item in detections:
                left, top, right, bottom = item.box
                if item.name == "Груша" and left < right and top < bottom:
                    scores = self.apple_verifier.region_scores(image, item.box)
                    apple, pear = scores[0], scores[2]
                    if apple >= .50 and apple >= max(scores) and apple - pear >= .25:
                        item = Detection("Яблоко", apple, item.box)
                verified.append(item)
            return verified
        except (OSError, RuntimeError):
            self.apple_verification_enabled = False
            logging.exception("Дополнительная проверка яблок недоступна")
            return detections

    def predict_camera(self, frame, earlier=()):
        detections, too_dark = self.predict_without_pear(frame, earlier)
        if too_dark:
            return detections, True
        if self.pear_weights is not None and should_check_pear(detections):
            if self.pear is None and self.pear_weights.is_file():
                self.pear = FruitDetector(self.pear_weights, confidence=PEAR_CONFIDENCE)
            if self.pear is not None:
                candidates = self.pear.predict_region(frame, size=416, confidence=PEAR_CONFIDENCE)
                detections = merge_pear_candidates(detections, candidates, PEAR_CONFIDENCE)
        if not detections and self.scan_contours:
            detections = self.predict_contours(frame)
        if self.extra is None and self.extra_weights is not None and self.extra_weights.is_file():
            self.extra = FruitDetector(self.extra_weights, confidence=EXTRA_CONFIDENCE)
        if self.extra is not None:
            proposals = self.extra.predict_region(frame, size=384, confidence=EXTRA_CONFIDENCE)
            detections = detections + [
                item for item in proposals
                if all(intersection_over_union(item.box, previous.box) < .30 for previous in detections)
            ]
        return detections, False

    def predict_contours(self, frame):
        regions = contour_regions(frame)
        if not regions:
            return []

        crops = []
        for _, (left, top, right, bottom) in regions:
            crop = frame[top:bottom, left:right]
            blur = cv2.GaussianBlur(crop, (0, 0), .85)
            crops.append(cv2.addWeighted(crop, 1.35, blur, -.35, 0))
        model = self.tuned or self.original
        confidence = .90 if self.tuned is not None else .40
        detections = self.verify_contours(model, crops, regions, confidence)
        if not detections and self.pear is not None:
            detections = self.verify_contours(self.pear, crops, regions, .75)
        return detections

    @staticmethod
    def verify_contours(model, crops, regions, confidence):
        batch = model.predict_frames(crops, size=416, confidence=confidence)
        candidates = []
        for (outline, (left, top, _, _)), result in zip(regions, batch):
            for item in model.decode(result, (left, top)):
                if intersection_over_union(item.box, outline) >= .25:
                    candidates.append(item)
        detections = []
        for item in sorted(candidates, key=lambda detected: -detected.confidence):
            if all(intersection_over_union(item.box, other.box) < .45 for other in detections):
                detections.append(item)
        return detections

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
