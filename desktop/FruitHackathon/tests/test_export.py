import csv
import json
from fruit_app.detector.demo import DemoDetector
from fruit_app.storage import Database
from fruit_app.export import export_scenes_json, export_scenes_csv
from fruit_app.export.csv_export import CSV_COLUMNS


def test_exports_include_empty_scenes_and_demo_provenance(photo, app_data, tmp_path):
    db = Database(app_data / "export.db")
    for mode in ["few", "none"]:
        db.save_scene("2026-12-04", str(photo), DemoDetector(mode).predict(str(photo), .25), .25)
    scenes = db.list_scenes()
    js, cs = tmp_path / "результат.json", tmp_path / "результат.csv"
    export_scenes_json(scenes, js)
    export_scenes_csv(scenes, cs)
    content = json.loads(js.read_text(encoding="utf-8"))["scenes"]
    assert len(content) == 2 and content[0]["total"] == 0
    assert all(s["is_demo"] is True for s in content)
    assert content[1]["counts"] == {"apple": 2, "banana": 1, "pear": 1, "orange": 1}
    assert cs.read_bytes().startswith(b"\xef\xbb\xbf")
    with cs.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f, delimiter=";"))
    assert len(rows) == 6 and rows[0]["object_index"] == "0"
    assert all(set(r) == set(CSV_COLUMNS) and r["is_demo"] == "true" for r in rows)
    db.close()
