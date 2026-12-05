from enum import Enum
from .base import DetectorError
from .demo import DemoDetector


class DetectorMode(str, Enum):
    DEMO = "demo"
    REAL = "real"


def create_detector(mode, demo_scenario="few"):
    if mode == DetectorMode.DEMO:
        return DemoDetector(demo_scenario)
    if mode == DetectorMode.REAL:
        from .real import RealModelDetector
        return RealModelDetector()
    raise DetectorError(f"Неизвестный режим: {mode}")
