"""Fine-tune a four-class YOLO head while retaining the source class weights."""
import argparse
from pathlib import Path

import cv2
import torch
from torch import nn
from ultralytics import YOLO

from prepare_fruit_data import DATA, NAMES, ROOT, SEED


RUNS = ROOT / "training_runs"


def initialize(source, destination):
    base = YOLO(str(source)).model
    head = base.model[-1]
    class_ids = [next(i for i, label in base.names.items() if label == name) for name in NAMES]

    with torch.no_grad():
        for branch in head.cv3:
            old = branch[-1]
            new = nn.Conv2d(old.in_channels, len(NAMES), 1, device=old.weight.device, dtype=old.weight.dtype)
            new.weight.copy_(old.weight[class_ids])
            new.bias.copy_(old.bias[class_ids])
            branch[-1] = new

    head.nc = len(NAMES)
    head.no = head.reg_max * 4 + head.nc
    base.yaml["nc"] = len(NAMES)
    base.names = dict(enumerate(NAMES))
    torch.save({"model": base.half(), "train_args": {}}, destination)


def main():
    parser = argparse.ArgumentParser(description="Fine-tune the four-fruit detector locally.")
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--imgsz", type=int, default=448)
    parser.add_argument("--batch", type=int, default=6)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--name", default="fruit4_augmented")
    parser.add_argument("--resume", type=Path)
    args = parser.parse_args()
    torch.set_num_threads(args.threads)
    cv2.setNumThreads(1)
    if args.resume:
        YOLO(str(args.resume)).train(resume=True, device="cpu", workers=0)
        return
    dataset = DATA / "fruits.yaml"
    if not dataset.is_file():
        raise SystemExit("Run prepare_fruit_data.py before training.")
    RUNS.mkdir(exist_ok=True)
    seed_weights = RUNS / "fruit4_initial.pt"
    initialize(ROOT / "yolov8m-oiv7.pt", seed_weights)
    model = YOLO(str(seed_weights))
    model.train(
        data=str(dataset), project=str(RUNS), name=args.name, device="cpu", workers=0,
        epochs=args.epochs, imgsz=args.imgsz, batch=args.batch, freeze=22,
        optimizer="AdamW", lr0=0.0004, lrf=0.15, warmup_epochs=0.25,
        hsv_h=0.012, hsv_s=0.40, hsv_v=0.24, degrees=16, translate=0.10,
        scale=0.30, fliplr=0.5, mosaic=0.25, close_mosaic=0,
        seed=SEED, deterministic=True, plots=False, verbose=False, save_period=1,
    )


if __name__ == "__main__":
    main()
