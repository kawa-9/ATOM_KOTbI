"""Train a small pear detector on a source-balanced subset of the full corpus."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import shutil

import cv2
import torch
from torch import nn
from ultralytics import YOLO

from prepare_pear_data import DATA, FRUIT_DATA, ROOT, SPLITS


RUNS = ROOT / "training_runs"
WEIGHTS = ROOT / "yolov8s-oiv7.pt"


def choose(records, limit):
    def ordering(row):
        return hashlib.sha256(row["id"].encode()).hexdigest()
    groups = defaultdict(list)
    for row in sorted(records,key=ordering):
        groups[row["group"]].append(row)
    result=[]
    depth=0
    while len(result)<limit:
        initial=len(result)
        for group in groups.values():
            if depth<len(group):
                result.append(group[depth])
                if len(result)==limit:
                    break
        if initial==len(result):
            break
        depth+=1
    return result


def make_pilot():
    source=json.loads((DATA/"manifest.json").read_text(encoding="utf-8"))
    old=json.loads((FRUIT_DATA/"manifest.json").read_text(encoding="utf-8"))
    limits={"Pear640":100,"Open Images":75,"PEAR":75,"PEAR + Open Images":100}
    for split in SPLITS:
        positives=[]
        for name,limit in limits.items():
            rows=[r for r in source if r["source"]==name and r["split"]==split and r["pear_boxes"]]
            positives.extend(choose(rows,limit if split=="train" else 14))
        entries=[f"./images/{split}/{row['id']}.jpg" for row in positives]
        neg_images=DATA/"images"/"negatives"/split
        neg_labels=DATA/"labels"/"negatives"/split
        neg_images.mkdir(parents=True,exist_ok=True)
        neg_labels.mkdir(parents=True,exist_ok=True)
        negatives=[row for row in old if row["split"]==split and all(box[0]!=2 for box in row["boxes"])]
        for row in negatives[:90 if split=="train" else 16]:
            stem=row["id"]
            original=FRUIT_DATA/"images"/split/(stem+".jpg")
            shutil.copyfile(original,neg_images/(stem+".jpg"))
            (neg_labels/(stem+".txt")).touch()
            entries.append(f"./images/negatives/{split}/{stem}.jpg")
        (DATA/f"pilot_{split}.txt").write_text("\n".join(entries)+"\n",encoding="utf-8")
        print(split,len(positives),"positive scenes and",len(entries)-len(positives),"scenes without a pear annotation",flush=True)
    file=DATA/"pilot.yaml"
    file.write_text(
        f'path: "{DATA.as_posix()}"\ntrain: pilot_train.txt\nval: pilot_val.txt\ntest: pilot_test.txt\nnames:\n  0: Pear\n',
        encoding="utf-8")
    return file


def initialized_pear_checkpoint(source, destination):
    base = YOLO(str(source)).model
    head = base.model[-1]
    class_id = next(i for i, label in base.names.items() if label=="Pear")
    with torch.no_grad():
        for branch in head.cv3:
            old=branch[-1]
            new=nn.Conv2d(old.in_channels,1,1,dtype=old.weight.dtype)
            new.weight.copy_(old.weight[class_id:class_id+1])
            new.bias.copy_(old.bias[class_id:class_id+1])
            branch[-1]=new
    head.nc = 1
    head.no = head.reg_max*4+head.nc
    base.yaml["nc"] = 1
    base.names = {0:"Pear"}
    torch.save({"model":base.half(),"train_args":{}},destination)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--epochs",type=int,default=1)
    args=parser.parse_args()
    torch.set_num_threads(4)
    cv2.setNumThreads(1)
    RUNS.mkdir(exist_ok=True)
    dataset=make_pilot()
    seed_weights=RUNS/"pear_initial.pt"
    initialized_pear_checkpoint(WEIGHTS,seed_weights)
    model=YOLO(str(seed_weights))
    model.train(data=str(dataset),project=str(RUNS),name="pear_pilot",device="cpu",workers=0,
                epochs=args.epochs,batch=8,imgsz=320,freeze=22,optimizer="AdamW",
                lr0=.00026,lrf=.2,warmup_epochs=.10,seed=631,plots=False,verbose=False,
                hsv_h=.008,hsv_s=.30,hsv_v=.25,translate=.10,scale=.28,degrees=22,
                mosaic=.15,close_mosaic=0)


if __name__=="__main__":
    main()
