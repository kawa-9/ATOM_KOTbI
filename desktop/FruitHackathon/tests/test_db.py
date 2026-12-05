from pathlib import Path
import pytest
from PIL import Image
from fruit_app.detector.demo import DemoDetector
from fruit_app.storage import Database, save_image_copy
from fruit_app.storage.images import normalize_image


@pytest.mark.parametrize("scenario,count", [("few", 5), ("none", 0)])
def test_reopen_and_original_removal(photo, app_data, scenario, count):
    saved_image = save_image_copy(str(photo))
    result = DemoDetector(scenario).predict(saved_image, .25)
    db = Database(app_data / "test.db")
    sid = db.save_scene("2026-12-04T18:00:00+03:00", saved_image, result, .25)
    db.close()
    photo.unlink()
    db = Database(app_data / "test.db")
    scene = db.get_scene(sid)
    assert Path(scene.image_path).is_file()
    assert scene.detections == result.detections
    assert len(scene.detections) == count
    assert scene.is_demo and scene.confidence_threshold == .25
    assert db.list_scenes()[0].id == sid
    db.close()


def test_transaction_rolls_back_on_insert_failure(photo, app_data):
    db = Database(app_data / "rollback.db")
    result = DemoDetector().predict(str(photo), .25)
    db._conn.execute("CREATE TRIGGER reject_detection BEFORE INSERT ON detections BEGIN SELECT RAISE(ABORT, 'test failure'); END")
    with pytest.raises(Exception):
        db.save_scene("now", str(photo), result, .25)
    assert db.list_scenes() == []
    db.close()


def test_phone_orientation_normalized_once(tmp_path):
    source, dest = tmp_path / "phone.jpg", tmp_path / "normalized.png"
    im = Image.new("RGB", (80, 40))
    exif = im.getexif()
    exif[274] = 6
    im.save(source, exif=exif)
    normalize_image(str(source), dest)
    with Image.open(dest) as result:
        assert result.size == (40, 80)
        assert result.getexif().get(274, 1) == 1
