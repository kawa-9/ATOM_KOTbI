from PySide6.QtCore import Qt, QRectF, Signal
from PySide6.QtGui import QPixmap, QPainter, QPen, QColor, QFont
from PySide6.QtWidgets import QWidget
from ..models import RUSSIAN_CLASSES


class ImageCanvas(QWidget):
    file_dropped = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pixmap = QPixmap()
        self._detections = []
        self.setMinimumSize(300, 240)
        self.setAcceptDrops(True)
        self.setAccessibleName("Фотография и рамки объектов")

    def set_image(self, path):
        pix = QPixmap(path)
        if pix.isNull():
            return False
        self._pixmap = pix
        self._detections = []
        self.update()
        return True

    def set_detections(self, detections):
        self._detections = list(detections)
        self.update()

    def clear_all(self):
        self._pixmap = QPixmap()
        self._detections = []
        self.update()

    def image_rect(self):
        if self._pixmap.isNull():
            return QRectF()
        available = self.rect().adjusted(16, 16, -16, -16)
        scale = min(available.width()/self._pixmap.width(), available.height()/self._pixmap.height())
        w, h = self._pixmap.width()*scale, self._pixmap.height()*scale
        return QRectF((self.width()-w)/2, (self.height()-h)/2, w, h)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor("#f1f1ed"))
        p.setPen(QPen(QColor("#e4e4de"), 1))
        p.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 8, 8)
        if self._pixmap.isNull():
            box = QRectF(self.width()/2-28, self.height()/2-74, 56, 48)
            p.setPen(QPen(QColor("#898982"), 2))
            p.drawRoundedRect(box, 6, 6)
            p.drawLine(int(box.left()+10), int(box.bottom()-10), int(box.center().x()), int(box.top()+18))
            p.drawLine(int(box.center().x()), int(box.top()+18), int(box.right()-8), int(box.bottom()-10))
            p.setFont(QFont("Segoe UI", 14))
            p.setPen(QColor("#30302d"))
            p.drawText(QRectF(10, self.height()/2-10, self.width()-20, 32), Qt.AlignCenter, "Добавьте фотографию")
            p.setFont(QFont("Segoe UI", 10))
            p.setPen(QColor("#777770"))
            p.drawText(QRectF(10, self.height()/2+28, self.width()-20, 45), Qt.AlignCenter,
                       "Перетащите файл сюда или нажмите «Открыть фото»\nJPEG / PNG  ·  до 40 Мп")
            return
        target = self.image_rect()
        p.drawPixmap(target, self._pixmap, QRectF(self._pixmap.rect()))
        scale = target.width()/self._pixmap.width()
        p.setFont(QFont("Segoe UI", 10))
        fm = p.fontMetrics()
        for idx, d in enumerate(self._detections, 1):
            x1, y1, x2, y2 = d.bbox_xyxy
            r = QRectF(target.left()+x1*scale, target.top()+y1*scale, (x2-x1)*scale, (y2-y1)*scale)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor("black"), 4))
            p.drawRect(r)
            p.setPen(QPen(QColor("white"), 2))
            p.drawRect(r)
            label = f"{RUSSIAN_CLASSES[d.class_id]} #{idx}   {d.confidence:.0%}"
            tw, th = min(fm.horizontalAdvance(label)+16, target.width()), fm.height()+8
            bx = max(target.left(), min(r.left(), target.right()-tw))
            by = max(target.top(), min(r.top()-th, target.bottom()-th))
            bg = QRectF(bx, by, tw, th)
            p.fillRect(bg, QColor("#252525"))
            p.setPen(QPen(QColor("white"), 1))
            p.drawRect(bg)
            p.drawText(bg.adjusted(8, 0, -4, 0), Qt.AlignVCenter, label)

    def dragEnterEvent(self, event):
        if self.isEnabled() and event.mimeData().hasUrls() and any(u.isLocalFile() for u in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event):
        if self.isEnabled():
            urls = event.mimeData().urls()
            if urls and urls[0].isLocalFile():
                self.file_dropped.emit(urls[0].toLocalFile())
                event.acceptProposedAction()
