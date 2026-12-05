"""Split a photo's banana bunch only when two distinct bananas are found inside."""
from .detector import intersection_over_union

BANANA = "Банан"


def area(box):
    left, top, right, bottom = box
    return max(0, right - left) * max(0, bottom - top)


def intersection(a, b):
    return area((max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])))


def banana_children(frame, parent, detector):
    height, width = frame.shape[:2]
    left, top, right, bottom = parent.box
    object_width, object_height = right - left, bottom - top
    if min(object_width, object_height) < 24:
        return []
    pad_x = max(8, round(object_width * .22))
    pad_y = max(8, round(object_height * .22))
    x, y = max(0, left - pad_x), max(0, top - pad_y)
    region = frame[y:min(height, bottom + pad_y), x:min(width, right + pad_x)]
    if not region.size:
        return []
    result = detector.predict_frames(region, 896, .20, iou=.64)[0]
    parent_area = area(parent.box)
    children = []
    for item in sorted(detector.decode(result, (x, y)), key=lambda hit: -hit.confidence):
        size = area(item.box)
        if item.name != BANANA or not .07 * parent_area <= size <= .72 * parent_area:
            continue
        if intersection(parent.box, item.box) < .78 * size:
            continue
        if any(intersection_over_union(item.box, child.box) >= .53 or
               intersection(item.box, child.box) >= .80 * min(size, area(child.box))
               for child in children):
            continue
        children.append(item)
    coverage = sum(intersection(parent.box, child.box) for child in children)
    return children if len(children) >= 2 and coverage >= .35 * parent_area else []


def separate_bananas(frame, detections, detector):
    parents = [item for item in detections if item.name == BANANA]
    if not 1 <= len(parents) <= 7:
        return detections
    refined = list(detections)
    for parent in parents:
        remaining = [item for item in refined if item != parent]
        children = banana_children(frame, parent, detector)
        distinct = [child for child in children if all(
            item.name != BANANA or intersection_over_union(item.box, child.box) < .48
            for item in remaining
        )]
        if len(distinct) >= 2:
            refined = remaining + distinct
    return refined
