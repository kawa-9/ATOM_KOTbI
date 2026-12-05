from types import SimpleNamespace

import numpy as np
from PIL import Image

from fruit_app.detector.pipeline.detector import FruitPipeline, Detection
from fruit_app.detector.pipeline.banana_instances import separate_bananas


def test_separate_bananas_requires_two_distinct_children():
    parent = Detection("Банан", .9, (20, 20, 120, 120))
    left = Detection("Банан", .8, (20, 30, 65, 110))
    right = Detection("Банан", .7, (70, 30, 120, 110))
    frame = np.zeros((150, 150, 3), dtype=np.uint8)
    model = SimpleNamespace(
        predict_frames=lambda *args, **kwargs: [None],
        decode=lambda *args: [left, right],
    )
    assert separate_bananas(frame, [parent], model) == [left, right]
    model.decode = lambda *args: [left, left]
    assert separate_bananas(frame, [parent], model) == [parent]


def test_clip_verification_changes_only_supported_pear():
    pipeline = FruitPipeline.__new__(FruitPipeline)
    scores = iter(([.8, .03, .15, .01, .01], [.6, .01, .38, .005, .005]))
    pipeline.apple_verifier = SimpleNamespace(region_scores=lambda *args: next(scores))
    pear1 = Detection("Груша", .9, (0, 0, 20, 20))
    pear2 = Detection("Груша", .9, (24, 0, 44, 20))
    assert pipeline.verify_photo_apples(Image.new("RGB", (50, 50)), [pear1, pear2]) == [
        Detection("Яблоко", .8, pear1.box), pear2,
    ]
