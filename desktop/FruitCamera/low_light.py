"""Image correction for dim camera frames with visible detail."""

import cv2
import numpy as np


def measure_light(frame):
    sampled = cv2.cvtColor(frame[::6, ::6], cv2.COLOR_BGR2GRAY)
    height, width = sampled.shape
    middle = sampled[height // 8:height - height // 8, width // 8:width - width // 8]
    shadow, highlight = np.percentile(middle, (10, 90))
    almost_black = bool(highlight <= 5 and sampled.max() <= 12)
    return float(shadow), float(highlight), almost_black


def average_stable_pixels(latest, earlier):
    if not earlier:
        return latest

    luminance = cv2.cvtColor(latest, cv2.COLOR_BGR2GRAY)
    total = latest.astype(np.float32)
    count = np.ones(latest.shape[:2], dtype=np.float32)
    for frame in earlier:
        if frame.shape != latest.shape:
            continue
        luminance_difference = cv2.absdiff(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), luminance)
        if np.percentile(luminance_difference[::8, ::8], 90) > 14:
            continue
        # Reject the pixels that moved even when most of the view stayed still.
        brightness_mask = cv2.compare(luminance_difference, 12, cv2.CMP_LE)
        color_mask = cv2.inRange(cv2.absdiff(frame, latest), (0, 0, 0), (19, 19, 19))
        stable = cv2.bitwise_and(brightness_mask, color_mask)
        cv2.accumulate(frame, total, mask=stable)
        count += stable != 0

    return np.rint(total / count[..., None]).astype(np.uint8)


def lift_shadows(frame, shadow, highlight):
    black_level = min(6, shadow * 0.25)
    gain = min(8.0, 120 / max(highlight - black_level, 8))
    linear = np.maximum(0, np.arange(256, dtype=np.float32) - black_level) * gain
    shoulder = 150 + 105 * (1 - np.exp(-np.maximum(linear - 150, 0) / 105))
    table = np.minimum(linear, shoulder).astype(np.uint8)
    return cv2.LUT(frame, table)
