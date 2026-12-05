from __future__ import annotations
import sqlite3
import json
from dataclasses import dataclass
from pathlib import Path
from ..models import Detection, DetectionResult, validate_result, validate_threshold

SCHEMA = """
CREATE TABLE IF NOT EXISTS scenes (
 id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL,
 image_path TEXT NOT NULL, image_width INTEGER NOT NULL, image_height INTEGER NOT NULL,
 inference_time_ms REAL NOT NULL, model_identifier TEXT NOT NULL,
 is_demo INTEGER NOT NULL, confidence_threshold REAL NOT NULL, detections_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS detections (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 scene_id INTEGER NOT NULL REFERENCES scenes(id) ON DELETE CASCADE,
 class_id INTEGER NOT NULL, class_name TEXT NOT NULL, confidence REAL NOT NULL,
 x_min REAL NOT NULL, y_min REAL NOT NULL, x_max REAL NOT NULL, y_max REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_detections_scene ON detections(scene_id);
"""


@dataclass
class SavedScene:
    id: int
    created_at: str
    image_path: str
    image_width: int
    image_height: int
    inference_time_ms: float
    model_identifier: str
    is_demo: bool
    confidence_threshold: float
    detections: list[Detection]

    def result(self):
        return DetectionResult(self.image_width, self.image_height, self.detections,
                               self.inference_time_ms, self.model_identifier, self.is_demo)


class Database:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.path))
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._conn.executescript(SCHEMA)

    def close(self):
        self._conn.close()

    def save_scene(self, created_at, image_path, result, confidence_threshold):
        validate_result(result)
        validate_threshold(confidence_threshold)
        # A single transaction avoids partly saved scenes.
        with self._conn:
            cur = self._conn.execute("""INSERT INTO scenes
                (created_at,image_path,image_width,image_height,inference_time_ms,
                 model_identifier,is_demo,confidence_threshold,detections_json)
                VALUES (?,?,?,?,?,?,?,?,?)""",
                (created_at, image_path, result.image_width, result.image_height,
                 result.inference_time_ms, result.model_identifier, int(result.is_demo),
                 confidence_threshold, json.dumps([d.to_dict() for d in result.detections], ensure_ascii=False)))
            scene_id = int(cur.lastrowid)
            self._conn.executemany("""INSERT INTO detections
                (scene_id,class_id,class_name,confidence,x_min,y_min,x_max,y_max)
                VALUES (?,?,?,?,?,?,?,?)""",
                [(scene_id, d.class_id, d.class_name, d.confidence, *d.bbox_xyxy) for d in result.detections])
        return scene_id

    def list_scenes(self):
        return [self._row_to_scene(r) for r in self._conn.execute("SELECT * FROM scenes ORDER BY id DESC")]

    def get_scene(self, scene_id):
        r = self._conn.execute("SELECT * FROM scenes WHERE id=?", (scene_id,)).fetchone()
        return self._row_to_scene(r) if r else None

    def delete_scene(self, scene_id: int) -> bool:
        """Delete one scene and its detections; return whether it existed."""
        with self._conn:
            cur = self._conn.execute("DELETE FROM scenes WHERE id=?", (int(scene_id),))
        return cur.rowcount > 0

    def _row_to_scene(self, row):
        rows = self._conn.execute("SELECT * FROM detections WHERE scene_id=? ORDER BY id", (row["id"],))
        dets = [Detection(r["class_id"], r["class_name"], r["confidence"],
                          (r["x_min"], r["y_min"], r["x_max"], r["y_max"])) for r in rows]
        return SavedScene(row["id"], row["created_at"], row["image_path"], row["image_width"],
                          row["image_height"], row["inference_time_ms"], row["model_identifier"],
                          bool(row["is_demo"]), row["confidence_threshold"], dets)
