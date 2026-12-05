from dataclasses import dataclass, replace

from detector import Detection, intersection_over_union


@dataclass
class Track:
    detection: Detection
    seen_at: float
    confirmed: bool
    missed: bool = False


class StableDetections:
    """Smooth matching boxes and keep confirmed objects through one brief miss."""

    def __init__(self):
        self.tracks = []

    def update(self, detections: list[Detection], timestamp: float) -> list[Detection]:
        previous = [track for track in self.tracks if timestamp - track.seen_at <= 1.5]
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
                current.append(Track(replace(detection, box=box), timestamp, confirmed=True))
            else:
                current.append(Track(detection, timestamp, confirmed=detection.confidence >= 0.65))

        reliable = [track.detection for track in current if track.confirmed]
        for track in previous:
            recently_seen = timestamp - track.seen_at <= 0.9
            if track.confirmed and recently_seen and not track.missed and all(
                intersection_over_union(track.detection.box, confirmed.box) < 0.50
                for confirmed in reliable
            ):
                current.append(replace(track, missed=True))

        self.tracks = current
        return [track.detection for track in current if track.confirmed]
