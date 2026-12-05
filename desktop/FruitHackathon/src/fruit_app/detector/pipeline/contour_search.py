"""Find small, closed outlines that are worth a closer look."""

import cv2


def contour_regions(frame, limit=2):
    height, width = frame.shape[:2]
    scale = min(1.0, 960 / max(height, width))
    analysis = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else frame
    gray = cv2.cvtColor(analysis, cv2.COLOR_BGR2GRAY)
    saturation = cv2.cvtColor(analysis, cv2.COLOR_BGR2HSV)[:, :, 1]
    edges = cv2.bitwise_or(
        cv2.Canny(cv2.GaussianBlur(gray, (3, 3), 0), 17, 44),
        cv2.Canny(cv2.GaussianBlur(saturation, (3, 3), 0), 25, 65),
    )
    edges = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    candidates = []
    max_side = max(gray.shape) * .23
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        short, long = min(w, h), max(w, h)
        if short < 12 or long < 20 or long > max_side or short / long < .22:
            continue
        extent = cv2.contourArea(contour) / (w * h)
        if extent < .32:
            continue
        candidates.append((extent * long, (x, y, w, h)))

    selected = []
    for _, (x, y, w, h) in sorted(candidates, reverse=True):
        box = tuple(round(v / scale) for v in (x, y, x + w, y + h))
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        if any(a <= cx <= c and b <= cy <= d for _, (a, b, c, d) in selected):
            continue
        padding = max(w, h) * .65 / scale
        left, top, right, bottom = box
        crop = (
            max(0, round(left - padding)),
            max(0, round(top - padding)),
            min(width, round(right + padding)),
            min(height, round(bottom + padding)),
        )
        selected.append((box, crop))
        if len(selected) == limit:
            break
    return selected
