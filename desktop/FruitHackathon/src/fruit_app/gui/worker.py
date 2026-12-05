import logging
from PySide6.QtCore import QObject, QThread, Signal
from ..models import validate_result


class PredictWorker(QThread):
    """The owner releases this object only after QThread.finished."""
    def __init__(self, detector, image_path, threshold, parent=None):
        super().__init__(parent)
        self.detector, self.image_path, self.threshold = detector, image_path, threshold
        self.result = None
        self.error = None

    def run(self):
        try:
            self.result = self.detector.predict(self.image_path, self.threshold)
            validate_result(self.result)
        except Exception as exc:
            logging.exception("Prediction failed")
            self.error = str(exc)


class PredictController(QObject):
    finished = Signal(str, object)
    failed = Signal(str, str)
    idle = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._thread = None

    @property
    def busy(self):
        return self._thread is not None

    def start(self, detector, image_path, threshold):
        if self.busy:
            return
        thread = PredictWorker(detector, image_path, threshold, self)
        self._thread = thread
        thread.finished.connect(self._completed)
        thread.start()

    def _completed(self):
        t = self._thread
        self._thread = None
        if t.error is None:
            self.finished.emit(t.image_path, t.result)
        else:
            self.failed.emit(t.image_path, t.error)
        t.deleteLater()
        self.idle.emit()

    def shutdown(self):
        # Do not destroy or forcibly terminate a running inference thread.
        return not self.busy
