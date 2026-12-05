import json
from pathlib import Path
from ..models import COMPETITION_CLASSES


def scene_to_dict(scene):
    counts = {name: 0 for name in COMPETITION_CLASSES.values()}
    for d in scene.detections:
        counts[d.class_name] += 1
    return {"id": scene.id, "created_at": scene.created_at, "image_path": scene.image_path,
            **scene.result().to_dict(), "confidence_threshold": scene.confidence_threshold,
            "counts": counts, "total": len(scene.detections)}


def export_scenes_json(scenes, out_path):
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"scenes": [scene_to_dict(s) for s in scenes]},
                              ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
