"""Compare the optional pear specialist without changing app defaults."""
import argparse
from collections import Counter
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from detector import FruitDetector, FruitPipeline, merge_pear_candidates, should_check_pear
from evaluate_fruits import count_matches
from prepare_pear_data import DATA, FRUIT_DATA, ROOT
from train_pear import choose


THRESHOLDS = (0.18, 0.25, 0.35, 0.45)


def pear_targets(file, width, height):
    boxes=[]
    for line in file.read_text(encoding="utf-8").splitlines():
        _,x,y,w,h=map(float,line.split())
        boxes.append(("Pear",((x-w/2)*width,(y-h/2)*height,(x+w/2)*width,(y+h/2)*height)))
    return boxes


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weights",type=Path,required=True)
    parser.add_argument("--split",choices=("val","test"),required=True)
    parser.add_argument("--confidence",type=float)
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    cv2.setNumThreads(1)
    records=json.loads((DATA/"manifest.json").read_text(encoding="utf-8"))
    old=json.loads((FRUIT_DATA/"manifest.json").read_text(encoding="utf-8"))
    thresholds=(args.confidence,) if args.confidence else THRESHOLDS
    sources=("Open Images","PEAR","PEAR + Open Images","Pear640")
    samples=[]
    for source in sources:
        available=[r for r in records if r["split"]==args.split and r["source"]==source and r["pear_boxes"]]
        for row in choose(available, 7 if source!="Pear640" else 3):
            stem=row["id"]
            samples.append((DATA/"images"/args.split/(stem+".jpg"),DATA/"labels"/args.split/(stem+".txt"),source))
    for row in [r for r in old if r["split"]==args.split and all(b[0]!=2 for b in r["boxes"])][:12]:
        samples.append((FRUIT_DATA/"images"/args.split/(row["id"]+".jpg"),None,"negative"))
    original=FruitPipeline(pear_weights=None)
    specialist=FruitDetector(args.weights)
    totals={name:Counter() for name in ("app",*thresholds)}
    for number,(photo,label,source) in enumerate(samples,1):
        with Image.open(photo) as opened:
            image=opened.convert("RGB")
        image.thumbnail((832,832))
        truth=pear_targets(label,*image.size) if label else []
        original_results=original.predict(image)
        candidates = []
        if should_check_pear(original_results):
            candidates = specialist.predict_region(
                cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR), size=416, confidence=min(thresholds)
            )
        results = {
            confidence: merge_pear_candidates(original_results, candidates, confidence)
            for confidence in thresholds
        }
        for key,detections in [("app",original_results)]+list(results.items()):
            pears=[d for d in detections if d.name=="Груша"]
            totals[key].update(count_matches(pears,truth)["Pear"])
            if not truth and pears:
                totals[key]["negative_frames"]+=1
        print(number,len(samples),source,"labels",len(truth),"app",[d.name for d in original_results],
              "extra",{t:[d.name for d in v] for t,v in results.items()},flush=True)
    scores={}
    for key,count in totals.items():
        tp,fp,fn=(count[k] for k in ("tp","fp","fn"))
        scores[str(key)]={"f1":2*tp/max(1,2*tp+fp+fn),"tp":tp,"fp":fp,"fn":fn,
                          "negative_frames":count["negative_frames"],"images":len(samples)}
    print(json.dumps(scores),flush=True)
    if args.out:
        args.out.write_text(json.dumps(scores,indent=2),encoding="utf-8")


if __name__=="__main__":
    main()
