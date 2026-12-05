"""Assemble a grouped YOLO pear dataset from licensed public sources."""
import csv
import hashlib
import json
import random
import subprocess
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZipFile

import cv2
import numpy as np

from prepare_fruit_data import DATA as FRUIT_DATA, ROOT, label_text


DATA = ROOT / "training_data" / "pear_dataset"
CACHE = ROOT / "training_data" / "pear_sources"
DOWNLOADS = {
    "pear640.zip": "https://www.kaggle.com/api/v1/datasets/download/projectlzp201910094/pear640",
    "pose-manifest.json": "https://huggingface.co/datasets/enci2/PEAR/resolve/main/dataset_manifest.json",
    "pose-frames.csv": "https://huggingface.co/datasets/enci2/PEAR/resolve/main/frames.csv",
}
PEAR_POSE = "https://huggingface.co/datasets/enci2/PEAR/resolve/main/scenes/"
SOURCE_LICENSES = {
    "Pear640": "https://github.com/ai-agriculture-circuits-and-systems/Pear640",
    "PEAR": "https://huggingface.co/datasets/enci2/PEAR",
    "Open Images": "https://storage.googleapis.com/openimages/web/download_v7.html",
}
SPLITS = ("train", "val", "test")
POSE_SPLIT = {"pear2": "train", "pear3": "val", "pear4": "train", "pear5": "test"}
PEAR = 0
# Visual review found a cut fruit and a printed pear in these two photos.
OPEN_IMAGES_EXCLUDED = ["6718bab57844b939","e647430f1dc2215c"]


def fetch(url, file):
    if file.exists():
        return file
    file.parent.mkdir(parents=True, exist_ok=True)
    temporary = file.with_suffix(".part")
    timeout = "45" if file.suffix.lower() in {".jpg", ".jpeg", ".png"} else "180"
    command = [
        "curl", "--fail", "--silent", "--show-error", "--location", "--retry", "1",
        "--connect-timeout", "18", "--max-time", timeout, "--output", str(temporary), url,
    ]
    completed = subprocess.run(
        command, capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
    )
    if completed.returncode:
        raise OSError(completed.stderr.decode(errors="replace").strip())
    temporary.replace(file)
    return file


def image_read(file, flags=cv2.IMREAD_COLOR):
    image = cv2.imdecode(np.fromfile(file, dtype=np.uint8), flags)
    if image is None:
        raise ValueError(f"Unable to decode {file}")
    return image


def fit(image, limit):
    height, width = image.shape[:2]
    factor = min(1.0, limit / max(width, height))
    return cv2.resize(image, None, fx=factor, fy=factor, interpolation=cv2.INTER_AREA) if factor < 1 else image


def group_split(group):
    bucket = int(hashlib.sha256(group.encode()).hexdigest()[:8], 16) % 100
    return "train" if bucket < 76 else "val" if bucket < 88 else "test"


def from_yolo(text):
    boxes = []
    for line in text.splitlines():
        if line.strip():
            _, cx, cy, width, height = map(float, line.split())
            left, top = max(0, cx-width/2), max(0, cy-height/2)
            right, bottom = min(1, cx+width/2), min(1, cy+height/2)
            if right > left and bottom > top:
                boxes.append((PEAR,left,top,right,bottom))
    return boxes


def absolute_box(x, y, width, height, image_width, image_height):
    return (PEAR, max(0, x/image_width), max(0, y/image_height),
            min(1, (x+width)/image_width), min(1, (y+height)/image_height))


def write_pair(stem, split, image, boxes, source, group, url, context, synthetic=False):
    height, width = image.shape[:2]
    jpeg_ok, jpeg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 90])
    if not jpeg_ok:
        raise RuntimeError(f"Unable to encode {stem}")
    jpeg.tofile(DATA / "images" / split / (stem + ".jpg"))
    (DATA / "labels" / split / (stem + ".txt")).write_text(label_text(boxes), encoding="utf-8")
    return {"id": stem, "split": split, "source": source, "group": group, "url": url,
            "context": context, "synthetic": synthetic, "width":width, "height":height,
            "pear_boxes":len(boxes)}


def orchard():
    with ZipFile(CACHE / "pear640.zip") as archive:
        members = set(archive.namelist())
        for name in sorted(members):
            if not name.startswith("images/") or not name.lower().endswith(".jpg"):
                continue
            stem = Path(name).stem
            label = f"labels/{stem}.txt"
            if label not in members:
                continue
            group = "orchard-" + "_".join(stem.split("_")[:2])
            image = cv2.imdecode(np.frombuffer(archive.read(name), dtype=np.uint8), cv2.IMREAD_COLOR)
            boxes = from_yolo(archive.read(label).decode("utf-8-sig"))
            yield write_pair("orchard_" + stem, group_split(group), image, boxes,
                             "Pear640", group, SOURCE_LICENSES["Pear640"], "orchard")


def pose_rows():
    info = json.loads((CACHE / "pose-manifest.json").read_text(encoding="utf-8"))
    scenes = {x["scene"]:x for x in info["scenes"] if x["category"] == "pear"}
    rows = defaultdict(list)
    with (CACHE / "pose-frames.csv").open(newline="", encoding="utf-8") as file:
        for record in csv.DictReader(file):
            if record["scene"] in scenes:
                rows[record["scene"]].append(record)
    for scene, records in sorted(rows.items()):
        records.sort(key=lambda t: int(t["frame_id"]))
        idx = np.linspace(0, len(records)-1, min(22,len(records))).round().astype(int)
        for index in idx:
            yield scenes[scene]["instance"], records[int(index)]


def pose_sample(task):
    instance, row = task
    paths = [row["rgb"],row["mask"]]
    try:
        rgb_file, mask_file = [fetch(PEAR_POSE + path, CACHE / "pose" / path) for path in paths]
        image = image_read(rgb_file)
        mask = image_read(mask_file, cv2.IMREAD_GRAYSCALE)
        if mask.shape != image.shape[:2] or cv2.countNonZero(mask) <= 16:
            raise ValueError("Invalid fruit mask or dimensions")
        x, y, w, h = cv2.boundingRect(mask)
        if min(w,h) <= 3:
            raise ValueError("Bounding box too small")
        img_h,img_w=image.shape[:2]
        stem = f"pose_{row['scene']}_{int(row['frame_id']):05d}"
        split = POSE_SPLIT[instance]
        context = "occluded" if row["occluded"].lower() == "true" else (
            "cluttered" if row["scene"].endswith("_1") else "multi-angle")
        record = write_pair(stem,split,fit(image,960),[absolute_box(x,y,w,h,img_w,img_h)],"PEAR",
                            "pose-" + instance,PEAR_POSE + row["rgb"],context)
        cutout = (image[y:y+h,x:x+w].copy(), mask[y:y+h,x:x+w].copy())
        return record, cutout
    except (OSError,ValueError,cv2.error) as error:
        print(f"Skipped PEAR {row['scene']} {row['frame_name']}: {error}",flush=True)
        return None


def open_images():
    manifest = json.loads((FRUIT_DATA / "manifest.json").read_text(encoding="utf-8"))
    for source in manifest:
        if source["id"] in OPEN_IMAGES_EXCLUDED:
            continue
        pears = [(PEAR, *box[1:]) for box in source["boxes"] if box[0] == 2]
        if not pears:
            continue
        split = source["split"]
        image = image_read(FRUIT_DATA / "images" / split / (source["id"] + ".jpg"))
        yield write_pair("oi_" + source["id"],split,image,pears,"Open Images","oi-"+source["id"],source["url"],
                         "occluded/hand/truncated" if source["hard"] else "photo")


def background_tasks():
    metadata=FRUIT_DATA.parent / "metadata"
    with (metadata/"classes.csv").open(newline="",encoding="utf-8") as source:
        ids = {code:name for code,name in csv.reader(source)
               if name in {"Human hand","Human foot","Pear","Fruit"}}
    chosen = defaultdict(list)
    for source in ("validation","test"):
        hands = defaultdict(list)
        excluded = set()
        with (metadata/(source+".csv")).open(newline="",encoding="utf-8") as annotations:
            for row in csv.DictReader(annotations):
                label=ids.get(row["LabelName"])
                if label in {"Pear","Fruit"}:
                    excluded.add(row["ImageID"])
                elif label and row["IsGroupOf"]=="0" and row["IsDepiction"]=="0":
                    x1,x2,y1,y2=[float(row[k]) for k in ("XMin","XMax","YMin","YMax")]
                    if .018 < (x2-x1)*(y2-y1) < .28:
                        hands[row["ImageID"]].append((label,(x1,y1,x2,y2)))
        for image, options in hands.items():
            if image not in excluded:
                kind,box=options[0]
                split=group_split("bg-"+image)
                chosen[split,kind].append((source,image,split,kind,box))
    rng=random.Random(631)
    for items in chosen.values():
        rng.shuffle(items)
        yield from items[:10]


def background_sample(task):
    source,image,split,kind,box=task
    url=f"https://open-images-dataset.s3.amazonaws.com/{source}/{image}.jpg"
    try:
        file=fetch(url,CACHE/"backgrounds"/(image+".jpg"))
        return split,kind,box,fit(image_read(file),768),image,url
    except (OSError,ValueError) as error:
        print(f"Skipped background {image}: {error}",flush=True)
        return None


def compose(cutout, background, rng):
    fruit,mask=cutout
    _,_,box,scene,_,_=background
    height,width=scene.shape[:2]
    scale=rng.uniform(.10,.43)*min(height,width)/max(mask.shape)
    M=cv2.getRotationMatrix2D((mask.shape[1]/2,mask.shape[0]/2),float(rng.uniform(-180,180)),scale)
    cx=(box[0]+box[2])/2+rng.uniform(-.12,.12)
    cy=(box[1]+box[3])/2+rng.uniform(-.12,.12)
    M[:,2]+=np.array([np.clip(cx,.17,.83)*width,np.clip(cy,.17,.83)*height])-np.array([mask.shape[1]/2,mask.shape[0]/2])
    fruit=cv2.warpAffine(fruit,M,(width,height))
    mask=cv2.warpAffine(mask,M,(width,height))
    visible=cv2.threshold(mask,100,255,cv2.THRESH_BINARY)[1]
    if rng.random()<.58:
        x,y,w,h=cv2.boundingRect(visible)
        occluder=np.zeros_like(mask)
        cv2.ellipse(occluder,(int(x+rng.uniform(.15,.83)*w),int(y+rng.uniform(.55,.95)*h)),
                    (max(1,int(.21*w)),max(1,int(.38*h))),float(rng.uniform(-80,80)),0,360,255,-1)
        remaining=cv2.bitwise_and(visible,cv2.bitwise_not(occluder))
        if cv2.countNonZero(remaining)>.40*cv2.countNonZero(visible):
            mask[occluder>0]=0
            visible=remaining

    alpha=cv2.GaussianBlur(mask,(3,3),0).astype(np.float32)[...,None]/255
    exposure=float(rng.uniform(.50,1.15))
    merged=np.clip(scene*(1-alpha)+fruit*exposure*alpha,0,255).astype(np.uint8)
    if rng.random()<.32:
        merged=cv2.GaussianBlur(merged,(5,5),float(rng.uniform(.6,1.6)))
    x,y,w,h=cv2.boundingRect(visible)
    if min(w,h)<8:
        raise ValueError("Synthetic fruit clipped out")
    return merged,[absolute_box(x,y,w,h,width,height)]


def augmented(cutouts, backgrounds):
    rng=np.random.default_rng(42)
    for record,cutout in cutouts:
        split=record["split"]
        sources=backgrounds[split]
        for index in range(8 if split=="train" else 3):
            bg=sources[int(rng.integers(len(sources)))]
            try:
                image,boxes=compose(cutout,bg,rng)
            except ValueError:
                continue
            item=write_pair(f"{record['id']}_synth{index}",split,image,boxes,"PEAR + Open Images",
                            record["group"],record["url"],bg[1],synthetic=True)
            item.update(background_id=bg[4],background_url=bg[5],parent=record["id"])
            yield item


def main():
    cv2.setNumThreads(1)
    for split in SPLITS:
        for section in ("images","labels"):
            (DATA / section / split).mkdir(parents=True,exist_ok=True)
    for name,url in DOWNLOADS.items():
        fetch(url,CACHE/name)
    photos=list(orchard())+list(open_images())
    print(f"Prepared {len(photos)} orchard/Open Images photos",flush=True)
    backgrounds=defaultdict(list)
    with ThreadPoolExecutor(max_workers=14) as pool:
        for result in pool.map(background_sample,background_tasks()):
            if result:
                backgrounds[result[0]].append(result)
        cutouts=[]
        for index,result in enumerate(pool.map(pose_sample,pose_rows()),1):
            if result:
                cutouts.append(result)
            if index%30==0:
                print(f"PEAR RGB/mask pairs processed: {index}",flush=True)
        photos.extend(record for record,_ in cutouts)
        photos.extend(augmented(cutouts,backgrounds))

    groups=defaultdict(set)
    for row in photos:
        groups[row["group"]].add(row["split"])
        if row.get("background_id"):
            groups["bg-"+row["background_id"]].add(row["split"])
    assert all(len(splits)==1 for splits in groups.values()), "A source group crossed the split"
    counts=Counter((row["source"],row["split"],row["synthetic"]) for row in photos)
    for key,count in sorted(counts.items()):
        print(key,count,flush=True)
    stats={"images":len(photos),"real_images":sum(not r["synthetic"] for r in photos),
           "synthetic_images":sum(r["synthetic"] for r in photos),
           "pear_boxes":sum(r["pear_boxes"] for r in photos),
           "real_boxes":sum(r["pear_boxes"] for r in photos if not r["synthetic"]),
           "splits":dict(Counter(r["split"] for r in photos)),
           "sources":dict(Counter(r["source"] for r in photos)),
           "synthetic_context":dict(Counter(r["context"] for r in photos if r["synthetic"])),
           "real_context":dict(Counter(r["context"] for r in photos if not r["synthetic"]))}
    (DATA/"manifest.json").write_text(json.dumps(photos,indent=2),encoding="utf-8")
    (DATA/"statistics.json").write_text(json.dumps(stats,indent=2),encoding="utf-8")
    for split in SPLITS:
        (DATA/f"{split}.txt").write_text(
            "\n".join(f"./images/{split}/{row['id']}.jpg" for row in photos if row["split"]==split)+"\n",
            encoding="utf-8",
        )
    (DATA/"dataset.yaml").write_text(
        f'path: "{DATA.as_posix()}"\ntrain: train.txt\nval: val.txt\ntest: test.txt\nnames:\n  0: Pear\n',
        encoding="utf-8")
    print(json.dumps(stats),flush=True)


if __name__=="__main__":
    main()
