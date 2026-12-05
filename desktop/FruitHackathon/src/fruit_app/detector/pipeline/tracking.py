from dataclasses import dataclass, replace

import cv2
import numpy as np

from .detector import Detection, intersection_over_union


MAX_DETECTION_AGE = 4.0


def same_region(previous, current, box):
    if previous is None or current is None or previous.shape != current.shape:
        return False
    height, width = current.shape[:2]
    x1, y1, x2, y2 = box
    left, top = max(x1, 0), max(y1, 0)
    right, bottom = min(x2, width), min(y2, height)
    if right <= left or bottom <= top:
        return False
    reference, latest = (
        cv2.resize(frame[top:bottom, left:right], (20, 20), interpolation=cv2.INTER_AREA)
        for frame in (previous, current)
    )
    difference = cv2.absdiff(reference, latest)
    return difference.mean() <= 8 and np.mean(difference.max(axis=2) > 24) <= .12


@dataclass
class Track:
    detection: Detection
    seen_at: float
    confirmed: bool
    frame: np.ndarray | None = None
    missed: bool = False


class StableDetections:
    """Confirm and smooth matching boxes, even when a model pass is slow."""

    def __init__(self):
        self.tracks = []

    def update(self, detections: list[Detection], timestamp: float, frame=None) -> list[Detection]:
        previous = [
            track for track in self.tracks
            if timestamp - track.seen_at <= 1.5
            or (timestamp - track.seen_at <= MAX_DETECTION_AGE
                and same_region(track.frame, frame, track.detection.box))
        ]
        current = []
        for detection in detections:
            candidates = [
                track for track in previous if track.detection.name == detection.name
            ]
            match = max(
                candidates,
                key=lambda track: intersection_over_union(track.detection.box, detection.box),
                default=None,
            )
            if match and intersection_over_union(match.detection.box, detection.box) > 0.30:
                previous.remove(match)
                box = tuple(
                    round(0.25 * old + 0.75 * new)
                    for old, new in zip(match.detection.box, detection.box)
                )
                current.append(Track(replace(detection, box=box), timestamp, confirmed=True, frame=frame))
            else:
                current.append(Track(detection, timestamp, confirmed=detection.confidence >= 0.65, frame=frame))

        reliable = [track.detection for track in current if track.confirmed]
        for track in previous:
            brief_miss = not track.missed and timestamp - track.seen_at <= 0.9
            if track.confirmed and (brief_miss or same_region(track.frame, frame, track.detection.box)) and all(
                intersection_over_union(track.detection.box, confirmed.box) < 0.50
                for confirmed in reliable
            ):
                current.append(replace(track, missed=True))

        self.tracks = current
        return [track.detection for track in current if track.confirmed]
