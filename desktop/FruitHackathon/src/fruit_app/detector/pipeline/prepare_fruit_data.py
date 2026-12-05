"""Build a small reproducible four-fruit dataset from public Open Images photos."""
import csv
import json
import random
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlretrieve

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / "training_data" / "fruit4"
META = DATA.parent / "metadata"
ORIGINALS = DATA.parent / "originals"
NAMES = ("Apple", "Banana", "Pear", "Orange")
NEGATIVES = {"Bell pepper", "Tomato", "Lemon", "Pomegranate"}
SOURCE = "https://storage.googleapis.com/openimages/"
FILES = {
    "classes.csv": "v7/oidv7-class-descriptions-boxable.csv",
    "validation.csv": "v5/validation-annotations-bbox.csv",
    "test.csv": "v5/test-annotations-bbox.csv",
}
SEED = 81


def download(url, path):
    if not path.exists():
        temporary = path.with_suffix(".part")
        urlretrieve(url, temporary)
        temporary.replace(path)


def read_split(split, names):
    photos = defaultdict(lambda: {"boxes": [], "hard": False, "negative": False, "ignore": False})
    with (META / f"{split}.csv").open(encoding="utf-8", newline="") as stream:
        for record in csv.DictReader(stream):
            name = names.get(record["LabelName"])
            if name is None:
                continue
            photo = photos[record["ImageID"]]
            grouped = record["IsGroupOf"] == "1"
            depicted = record["IsDepiction"] == "1"
            if name in NAMES:
                if grouped or depicted:
                    photo["ignore"] = True
                    continue
                x1, x2, y1, y2 = (float(record[key]) for key in ("XMin", "XMax", "YMin", "YMax"))
                if x2 > x1 and y2 > y1:
                    photo["boxes"].append((NAMES.index(name), x1, y1, x2, y2))
                    photo["hard"] |= record["IsOccluded"] == "1" or record["IsTruncated"] == "1"
            elif name == "Human hand":
                photo["hard"] = True
            elif not depicted:
                photo["negative"] = True
    return {image: info for image, info in photos.items() if not info["ignore"]}


def choose(pool, per_class, negative_count, rng):
    selected = {}
    counts = Counter()

    def add(image, photo):
        selected[image] = photo
        counts.update({box[0] for box in photo["boxes"]})

    for label in sorted(range(len(NAMES)), key=lambda label: sum(
        any(box[0] == label for box in photo["boxes"]) for photo in pool.values()
    )):
        candidates = [
            (image, photo) for image, photo in pool.items()
            if any(box[0] == label for box in photo["boxes"])
        ]
        rng.shuffle(candidates)
        difficult = [item for item in candidates if item[1]["hard"]]
        for image, photo in difficult[:per_class // 3] + candidates:
            if counts[label] >= per_class:
                break
            if image not in selected:
                add(image, photo)
    negatives = [(image, photo) for image, photo in pool.items() if not photo["boxes"] and photo["negative"]]
    rng.shuffle(negatives)
    selected.update(negatives[:negative_count])
    return selected


def degraded(image, boxes, mode, rng):
    height, width = image.shape[:2]
    frame = image.astype(np.float32)
    if mode in {"dark", "combined"}:
        frame = np.power(frame / 255, rng.uniform(1.15, 1.65)) * rng.uniform(76, 158)
        shadow = np.linspace(rng.uniform(0.52, 0.88), 1.05, width, dtype=np.float32)
        if rng.random() < 0.5:
            shadow = shadow[::-1]
        frame *= shadow[None, :, None]
    if mode in {"film", "combined"}:
        film = np.zeros((height, width), dtype=np.uint8)
        for _ in range(7):
            x = int(rng.integers(0, width))
            points = np.array([(x, 0), (x + width // 14, height // 3),
                               (x - width // 20, height * 2 // 3), (x, height)])
            cv2.polylines(film, [points.astype(np.int32)], False, int(rng.integers(45, 154)),
                          int(rng.integers(1, 6)), cv2.LINE_AA)
        frame = frame * 0.83 + 20 + cv2.GaussianBlur(film, (5, 5), 0)[..., None] * 0.5
    if mode in {"occlusion", "combined"} and boxes:
        _, x1, y1, x2, y2 = boxes[int(rng.integers(0, len(boxes)))]
        center = (int((x1 + (x2-x1)*rng.uniform(.32,.68))*width), int((y1+y2)*height/2))
        radii = (max(1, int((x2-x1)*width*.22)), max(1, int((y2-y1)*height*.32)))
        color = tuple(int(value) for value in rng.integers(62, 165, size=3))
        cv2.ellipse(frame, center, radii, 25, 0, 360, color, -1, cv2.LINE_AA)
    frame += rng.normal(0, rng.uniform(1.5, 7.0), frame.shape).astype(np.float32)
    frame = np.clip(frame, 0, 255).astype(np.uint8)
    if mode in {"camera", "combined"}:
        scale = rng.uniform(.28, .58)
        frame = cv2.resize(frame, (max(2, int(width*scale)), max(2, int(height*scale))), interpolation=cv2.INTER_AREA)
        frame = cv2.GaussianBlur(frame, (3, 3), .6)
        _, encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, int(rng.integers(25, 60))])
        frame = cv2.resize(cv2.imdecode(encoded, cv2.IMREAD_COLOR), (width, height))
    return frame


def label_text(boxes):
    lines = []
    for label, x1, y1, x2, y2 in boxes:
        lines.append(f"{label} {(x1+x2)/2:.6f} {(y1+y2)/2:.6f} {x2-x1:.6f} {y2-y1:.6f}")
    return "\n".join(lines)


def save_image(split, stem, image, labels):
    destination = DATA / "images" / split / f"{stem}.jpg"
    ok, encoded = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 90])
    if not ok:
        raise RuntimeError(f"JPEG encoding failed: {stem}")
    encoded.tofile(destination)
    (DATA / "labels" / split / f"{stem}.txt").write_text(labels, encoding="utf-8")


def prepare(job):
    split, source, image_id, photo = job
    file = ORIGINALS / f"{source}-{image_id}.jpg"
    url = f"https://open-images-dataset.s3.amazonaws.com/{source}/{image_id}.jpg"
    try:
        download(url, file)
        image = cv2.imdecode(np.fromfile(file, dtype=np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError(f"Invalid image: {url}")
        factor = min(1.0, 960 / max(image.shape[:2]))
        if factor < 1:
            image = cv2.resize(image, None, fx=factor, fy=factor, interpolation=cv2.INTER_AREA)
        labels = label_text(photo["boxes"])
        save_image(split, image_id, image, labels)
        seed = int(image_id, 16) + SEED
        modes = ("dark", "camera", "film", "occlusion", "combined")
        mode = modes[seed % len(modes)]
        harder = degraded(image, photo["boxes"], mode, np.random.default_rng(seed))
        hard_split = split if split == "train" else f"{split}_hard"
        save_image(hard_split, f"{image_id}_{mode}", harder, labels)
        return {"split": split, "source": source, "id": image_id, "url": url, "hard": photo["hard"],
                "variant": mode, "boxes": photo["boxes"]}
    except (OSError, ValueError, cv2.error) as error:
        print(f"Skipped {image_id}: {error}", flush=True)
        return None


def main():
    META.mkdir(parents=True, exist_ok=True)
    ORIGINALS.mkdir(exist_ok=True)
    for split in ("train", "val", "val_hard", "test", "test_hard"):
        for kind in ("images", "labels"):
            (DATA / kind / split).mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as workers:
        list(workers.map(lambda item: download(SOURCE + item[1], META / item[0]), FILES.items()))
    with (META / "classes.csv").open(encoding="utf-8", newline="") as stream:
        aliases = {"Orange (fruit)": "Orange", "Lemon (plant)": "Lemon"}
        names = {code: aliases.get(name, name) for code, name in csv.reader(stream)
                 if aliases.get(name, name) in set(NAMES) | NEGATIVES | {"Human hand"}}
    validation = read_split("validation", names)
    test = read_split("test", names)
    rng = random.Random(SEED)
    val_rows = choose(test, 6, 8, rng)
    test_rows = choose({k: v for k, v in test.items() if k not in val_rows}, 9, 12, rng)
    train_rows = choose(validation, 28, 22, rng)
    trail = choose({k: v for k, v in test.items() if k not in val_rows and k not in test_rows and k not in train_rows},
                   20, 6, rng)
    jobs = [
        (split, source, image, photo)
        for split, source, rows in (("train", "validation", train_rows), ("train", "test", trail),
                                    ("val", "test", val_rows), ("test", "test", test_rows))
        for image, photo in rows.items()
    ]
    assert len({job[2] for job in jobs}) == len(jobs), "Source IDs overlap"
    cv2.setNumThreads(1)
    records = []
    with ThreadPoolExecutor(max_workers=12) as workers:
        for index, record in enumerate(workers.map(prepare, jobs), 1):
            if record:
                records.append(record)
            if index % 20 == 0:
                print(f"{index}/{len(jobs)} source photos processed", flush=True)
    for split in ("train", "val", "test"):
        images = [row for row in records if row["split"] == split]
        counts = Counter(NAMES[box[0]] for row in images for box in row["boxes"])
        print(split, len(images), "photos,", sum(row["hard"] for row in images), "occluded/hand scenes,", dict(counts), flush=True)
        if len(counts) != 4:
            raise RuntimeError(f"Missing target classes in {split}")
    (DATA / "manifest.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
    (DATA / "fruits.yaml").write_text(
        f'path: "{DATA.as_posix()}"\ntrain: images/train\nval: images/val_hard\ntest: images/test_hard\n'
        + "names:\n" + "".join(f"  {index}: {name}\n" for index, name in enumerate(NAMES)),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
