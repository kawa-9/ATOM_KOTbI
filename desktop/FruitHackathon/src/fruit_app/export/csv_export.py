import csv
from pathlib import Path

CSV_COLUMNS = ["scene_id", "created_at", "model_identifier", "is_demo", "confidence_threshold",
               "image_width", "image_height", "inference_time_ms", "object_index", "class_id",
               "class_name", "confidence", "x_min", "y_min", "x_max", "y_max", "image_path"]


def safe_cell(value):
    # Prevent spreadsheet formula interpretation of imported file paths/identifiers.
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def export_scenes_csv(scenes, out_path):
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(CSV_COLUMNS)
        for s in scenes:
            base = [s.id, s.created_at, s.model_identifier, "true" if s.is_demo else "false",
                    s.confidence_threshold, s.image_width, s.image_height, round(s.inference_time_ms, 3)]
            if not s.detections:
                writer.writerow([safe_cell(v) for v in base + [0, "", "", "", "", "", "", "", s.image_path]])
            for idx, d in enumerate(s.detections, 1):
                writer.writerow([safe_cell(v) for v in base + [idx, d.class_id, d.class_name,
                    round(d.confidence, 6), *[round(v, 3) for v in d.bbox_xyxy], s.image_path]])
