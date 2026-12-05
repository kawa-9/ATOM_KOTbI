"""Classify detected regions with the local CLIP checkpoint."""

import numpy as np
from PIL import ImageOps

from .detector import MODEL_DIR


def crop_with_margin(image, box):
    left, top, right, bottom = box
    margin = round(.15 * max(right - left, bottom - top))
    return image.crop((max(0, left - margin), max(0, top - margin),
                       min(image.width, right + margin), min(image.height, bottom + margin)))


CLIP_WEIGHTS = MODEL_DIR / "fruit-photo-clip.pt"
CLIP_MEAN = np.array([.48145466, .4578275, .40821073], dtype=np.float32)
CLIP_STD = np.array([.26862954, .26130258, .27577711], dtype=np.float32)


class ClipPhotoFocus:
    def __init__(self):
        import torch

        self.torch = torch
        torch.set_num_threads(min(torch.get_num_threads(), 4))
        with CLIP_WEIGHTS.open("rb") as stream:
            self.model = torch.jit.load(stream, map_location="cpu").eval()

    def region_scores(self, image, box):
        crop = crop_with_margin(image, box)
        padded = ImageOps.pad(crop, (224, 224), color=(114, 114, 114))
        pixels = np.asarray(padded, dtype=np.float32) / 255.
        pixels = (pixels - CLIP_MEAN) / CLIP_STD
        tensor = self.torch.from_numpy(pixels).permute(2, 0, 1).unsqueeze(0)
        with self.torch.inference_mode():
            return self.model(tensor)[0].tolist()
