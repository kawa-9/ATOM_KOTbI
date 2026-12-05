"""Score detector outputs at IoU 0.50 on the public, held-out scenes."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

import cv2
import numpy as np
import torch
from PIL import Image

from .detector import FRUITS, EXTRA_WEIGHTS, FruitDetector, FruitPipeline, correct_exposure
from .prepare_fruit_data import DATA, NAMES, ROOT
from .tracking import intersection_over_union


def decode_targets(file, width, height):
    targets = []
    for line in file.read_text(encoding="utf-8").splitlines():
        label, x, y, w, h = map(float, line.split())
        box = ((x-w/2)*width, (y-h/2)*height, (x+w/2)*width, (y+h/2)*height)
        targets.append((NAMES[int(label)], box))
    return targets


def count_matches(detections, targets):
    counts = defaultdict(Counter)
    labels = {russian: english for english, russian in FRUITS.items()}
    unclaimed = list(targets)
    for result in sorted(detections, key=lambda item: -item.confidence):
        label = labels[result.name]
        nearest = None
        highest = 0.50
        for index, (candidate, box) in enumerate(unclaimed):
            if candidate != label:
                continue
            overlap = intersection_over_union(result.box, box)
            if overlap >= highest:
                nearest, highest = index, overlap
        if nearest is None:
            counts[label]["fp"] += 1
        else:
            unclaimed.pop(nearest)
            counts[label]["tp"] += 1
    for label, _ in unclaimed:
        counts[label]["fn"] += 1
    return counts


def summarize(classes):
    rows = {}
    totals = Counter()
    for name in NAMES:
        counts = classes[name]
        tp, fp, fn = (counts[key] for key in ("tp", "fp", "fn"))
        rows[name] = dict(
            tp=tp, fp=fp, fn=fn,
            precision=tp / max(1, tp + fp),
            recall=tp / max(1, tp + fn),
            f1=2 * tp / max(1, 2 * tp + fp + fn),
        )
        totals.update(tp=tp, fp=fp, fn=fn)
    return {
        "macro_f1": sum(row["f1"] for row in rows.values()) / len(NAMES),
        "tp": totals["tp"], "fp": totals["fp"], "fn": totals["fn"],
        "classes": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("val", "test", "both"), required=True)
    parser.add_argument("--weights", type=Path, default=ROOT / "yolov8m-oiv7.pt")
    parser.add_argument("--mode", choices=("raw", "light", "both"), default="both")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--combined", action="store_true", help="Score the deployed original-then-tuned pipeline.")
    parser.add_argument("--no-extra", action="store_true", help="Skip the supplemental checkpoint in combined evaluation.")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--conf", type=float, nargs="+", default=[0.25])
    args = parser.parse_args()
    cv2.setNumThreads(1)
    torch.set_num_threads(args.threads)
    extra = None if args.no_extra else EXTRA_WEIGHTS
    detector = FruitPipeline(extra_weights=extra) if args.combined else FruitDetector(args.weights)
    totals = defaultdict(lambda: defaultdict(lambda: defaultdict(Counter)))
    sample_count = Counter()
    manifest = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
    difficult = {row["id"] for row in manifest if row["hard"] and row["boxes"]}
    selected = ("val", "test") if args.split == "both" else (args.split,)
    for split in (group for name in selected for group in (name, f"{name}_hard")):
        paths = sorted((DATA / "images" / split).glob("*.jpg"))
        if not paths:
            raise SystemExit(f"No evaluation images in {split}")
        for path in paths:
            with Image.open(path) as source:
                image = source.convert("RGB")
            targets = decode_targets(DATA / "labels" / split / (path.stem + ".txt"), *image.size)
            frame = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)
            needs_light = correct_exposure(frame) is not frame
            conditions = [split]
            if needs_light:
                conditions.append(split + "_low_light")
            if path.stem.split("_", maxsplit=1)[0] in difficult:
                conditions.append(split + "_occluded_or_hand")
            if split.endswith("_hard"):
                conditions.append(split + "_" + path.stem.split("_", maxsplit=1)[1])

            if args.combined:
                predictions = {"combined": {0.25: detector.predict(image)}}
            else:
                predictions = {}
                if args.mode in ("raw", "both") or not needs_light:
                    detector.brighten = False
                    predictions["raw"] = detector.predict_thresholds(image, args.conf)
                if args.mode in ("light", "both"):
                    if needs_light:
                        detector.brighten = True
                        predictions["light"] = detector.predict_thresholds(image, args.conf)
                    else:
                        predictions["light"] = predictions["raw"]
                if args.mode == "light":
                    predictions.pop("raw", None)
            for mode, thresholds in predictions.items():
                for threshold, output in thresholds.items():
                    key = f"{mode}@{threshold:.2f}" if len(args.conf) > 1 else mode
                    matches = count_matches(output, targets)
                    for condition in conditions:
                        for label in NAMES:
                            totals[key][condition][label].update(matches[label])
            sample_count.update(conditions)
        print(f"{split}: {len(paths)} processed", flush=True)

    scores = {
        mode: {group: {"images": sample_count[group], **summarize(results)}
               for group, results in sections.items()}
        for mode, sections in totals.items()
    }
    for mode, groups in scores.items():
        for group, result in groups.items():
            print(f"{mode} {group}: macro F1 {result['macro_f1']:.3f}, "
                  f"TP {result['tp']}, FP {result['fp']}, FN {result['fn']}", flush=True)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(scores, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
