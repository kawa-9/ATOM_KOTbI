import pytest
from PIL import Image
from fruit_app.detector.demo import DemoDetector, DemoScenarioError
from fruit_app.models import validate_result


def test_deterministic_objects_and_threshold(photo):
    model = DemoDetector()
    a = model.predict(str(photo), .25)
    b = model.predict(str(photo), .25)
    assert a.detections == b.detections
    assert len(a.detections) == 5 and a.is_demo
    assert len(model.predict(str(photo), .9).detections) == 1
    assert model.predict(str(photo), 1).detections == []


def test_empty_and_error_scenarios(photo):
    assert DemoDetector("none").predict(str(photo), .25).detections == []
    with pytest.raises(DemoScenarioError):
        DemoDetector("error").predict(str(photo), .25)


def test_tiny_photo_has_valid_boxes(tmp_path):
    p = tmp_path / "tiny.png"
    Image.new("RGB", (1, 1)).save(p)
    validate_result(DemoDetector().predict(str(p), 0))
