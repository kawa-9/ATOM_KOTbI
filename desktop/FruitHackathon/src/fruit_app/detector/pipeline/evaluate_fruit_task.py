"""Score exported fruit detections with the task's localization and count metrics."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import platform

import cv2
import numpy as np
from ultralytics.utils.metrics import ap_per_class

from ..real import RealModelDetector, DEFAULT_THRESHOLD, MAX_PHOTO_SIDE
from ...models import RUSSIAN_CLASSES, validate_threshold
from .detector import (BASE_WEIGHTS, EXTRA_CONFIDENCE, EXTRA_WEIGHTS, FRUITS, PEAR_CONFIDENCE,
                      PEAR_WEIGHTS, PHOTO_THRESHOLDS, PHOTO_WEIGHTS, TUNED_CONFIDENCE,
                      TUNED_WEIGHTS, Detection, intersection_over_union)
from .evaluate_fruits import count_matches, decode_targets, summarize
from .prepare_fruit_data import NAMES
from .photo_focus import CLIP_WEIGHTS


IOU_THRESHOLDS = np.linspace(.50, .95, 10)
RUSSIAN = {name: english for english, name in FRUITS.items()}


def match_ap(detections, targets):
    matches = np.zeros((len(detections), len(IOU_THRESHOLDS)), dtype=bool)
    for column, threshold in enumerate(IOU_THRESHOLDS):
        unclaimed = list(targets)
        for index, detection in enumerate(detections):
            same_class = [(intersection_over_union(detection.box, box), pos)
                          for pos, (label, box) in enumerate(unclaimed)
                          if label == RUSSIAN[detection.name]]
            overlap, position = max(same_class, default=(0., -1))
            if overlap >= threshold:
                matches[index, column] = True
                unclaimed.pop(position)
    return matches


def task_metrics(rows):
    counts = defaultdict(Counter)
    count_error = Counter()
    targets_all = []
    matches_all = []
    confidences = []
    predicted_labels = []
    for targets, detections in rows:
        detections = sorted(detections, key=lambda item: -item.confidence)
        for label, values in count_matches(detections, targets).items():
            counts[label].update(values)
        target_counts = Counter(label for label, _ in targets)
        detected_counts = Counter(RUSSIAN[item.name] for item in detections)
        count_error.update({name: abs(target_counts[name] - detected_counts[name]) for name in NAMES})
        targets_all.extend(NAMES.index(name) for name, _ in targets)
        matches_all.append(match_ap(detections, targets))
        confidences.extend(item.confidence for item in detections)
        predicted_labels.extend(NAMES.index(RUSSIAN[item.name]) for item in detections)
    if not rows:
        raise ValueError("No photos to score")
    ap = np.empty((0, len(IOU_THRESHOLDS)))
    if targets_all and confidences:
        ap = ap_per_class(np.concatenate(matches_all), np.array(confidences),
                          np.array(predicted_labels), np.array(targets_all))[5]
    return {
        "images": len(rows),
        **summarize(counts),
        "map50_at_exported_scores": float(ap[:, 0].mean()) if ap.size else 0.,
        "map50_95_at_exported_scores": float(ap.mean()) if ap.size else 0.,
        "count_mae": {name: count_error[name] / len(rows) for name in NAMES},
        "mean_count_mae": sum(count_error.values()) / (len(rows) * len(NAMES)),
    }


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", type=Path, required=True)
    parser.add_argument("--labels", type=Path, help="YOLO labels with IDs 0=apple, 1=banana, 2=pear, 3=orange")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--confidence", type=float, default=DEFAULT_THRESHOLD)
    args = parser.parse_args()
    validate_threshold(args.confidence)
    cv2.setNumThreads(1)
    paths = sorted(path for path in args.images.iterdir()
                   if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg", ".png"})
    if not paths:
        parser.error(f"No JPEG or PNG images in {args.images}")
    if args.labels:
        missing = [path.name for path in paths if not (args.labels / f"{path.stem}.txt").is_file()]
        if missing:
            parser.error(f"Missing labels (negative photos need empty .txt files): {', '.join(missing)}")

    evaluator = RealModelDetector()
    ap_rows, operating_rows, timings, predictions = [], [], [], []
    for path in paths:
        result = evaluator.predict(path, 0)
        timings.append(result.inference_time_ms)
        accepted = [item for item in result.detections if item.confidence >= args.confidence]
        predictions.append({"file": path.name, "width": result.image_width, "height": result.image_height,
                            "detections": [item.to_dict() for item in accepted]})
        if args.labels:
            targets = decode_targets(args.labels / f"{path.stem}.txt", result.image_width, result.image_height)
            all_detections = [Detection(RUSSIAN_CLASSES[d.class_id], d.confidence, d.bbox_xyxy)
                              for d in result.detections]
            ap_rows.append((targets, all_detections))
            operating_rows.append((targets, [d for d in all_detections if d.confidence >= args.confidence]))

    settings = {
        "model": evaluator.identifier,
        "device": "cpu",
        "platform": platform.platform(),
        "cpu": platform.processor() or platform.machine(),
        "max_photo_side": MAX_PHOTO_SIDE,
        "iou_for_precision_recall_f1": .50,
        "confidence": args.confidence,
        "internal_thresholds": {"base": .25, "tuned": TUNED_CONFIDENCE, "pear": PEAR_CONFIDENCE,
                                "supplemental": EXTRA_CONFIDENCE, "photo": PHOTO_THRESHOLDS,
                                "banana_crop": .20, "apple_clip": .50, "apple_clip_margin": .25},
        "weights_sha256": {path.name: sha256(path) for path in
                           (BASE_WEIGHTS, TUNED_WEIGHTS, PEAR_WEIGHTS, EXTRA_WEIGHTS, PHOTO_WEIGHTS, CLIP_WEIGHTS)},
    }
    output = {"settings": settings, "images": len(paths), "median_ms": float(np.median(timings[1:] or timings)),
              "predictions": predictions}
    if args.labels:
        summary = task_metrics(operating_rows)
        ranking = task_metrics(ap_rows)
        summary["map50"] = ranking["map50_at_exported_scores"]
        summary["map50_95"] = ranking["map50_95_at_exported_scores"]
        del summary["map50_at_exported_scores"], summary["map50_95_at_exported_scores"]
        summary["total_count_mae"] = float(np.mean([abs(len(gold) - len(found)) for gold, found in operating_rows]))
        summary["negatives"] = sum(not gold for gold, _ in operating_rows)
        output["metrics"] = summary
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{len(paths)} photos → {args.out}")


if __name__ == "__main__":
    main()
