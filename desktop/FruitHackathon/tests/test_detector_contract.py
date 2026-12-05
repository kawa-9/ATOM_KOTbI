import pytest
from fruit_app.models import Detection, DetectionResult, validate_result
from fruit_app.detector import create_detector, DetectorNotConnectedError


@pytest.mark.parametrize("change", [
    {"class_id": 0}, {"class_name": "pear"}, {"confidence": float("nan")},
    {"confidence": 1.1}, {"bbox_xyxy": (-1, 0, 10, 10)},
    {"bbox_xyxy": (0, 0, float("inf"), 10)}, {"bbox_xyxy": (10, 0, 5, 10)}])
def test_rejects_bad_model_output(change):
    d = dict(class_id=1, class_name="apple", confidence=.8, bbox_xyxy=(0, 0, 10, 10))
    d.update(change)
    with pytest.raises(ValueError):
        validate_result(DetectionResult(100, 100, [Detection(**d)], 0, "test", False))


def test_real_model_never_falls_back_to_demo(photo, tmp_path, monkeypatch):
    from fruit_app.detector.pipeline import detector

    monkeypatch.setattr(detector, "BASE_WEIGHTS", tmp_path / "missing.pt")
    with pytest.raises(DetectorNotConnectedError):
        create_detector("real").predict(str(photo), .25)


def test_real_adapter_filters_and_scales_boxes(tmp_path, monkeypatch):
    from PIL import Image
    from types import SimpleNamespace
    from fruit_app.detector import real
    from fruit_app.detector.pipeline.detector import Detection as Candidate

    from fruit_app.detector.pipeline import detector
    weights = tmp_path / "weights.pt"
    weights.touch()
    from fruit_app.detector.pipeline import photo_focus
    monkeypatch.setattr(photo_focus, "CLIP_WEIGHTS", weights)
    for name in ("BASE_WEIGHTS", "TUNED_WEIGHTS", "EXTRA_WEIGHTS", "PEAR_WEIGHTS", "PHOTO_WEIGHTS"):
        monkeypatch.setattr(detector, name, weights)

    def predict(image):
        assert image.size == (1280, 640)
        return [
            Candidate("Груша", .9, (-10, 10, 100, 660)),
            Candidate("Яблоко", .2, (120, 0, 200, 30)),
            Candidate("Банан", .8, (50, 20, 50, 90)),
        ]

    monkeypatch.setattr(real, "_load_pipeline", lambda: SimpleNamespace(predict=predict))
    photo = tmp_path / "кадр.jpg"
    Image.new("RGB", (2560, 1280)).save(photo)

    result = create_detector("real").predict(photo, .25)
    assert not result.is_demo
    assert (result.image_width, result.image_height) == (2560, 1280)
    assert result.detections == [Detection(3, "pear", .9, (0, 20, 200, 1280))]
