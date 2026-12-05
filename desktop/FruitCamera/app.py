import argparse
from collections import Counter
import queue
import threading
import time
import tkinter as tk
from tkinter import filedialog, ttk
import traceback

import cv2
from PIL import Image, ImageOps, ImageTk

from detector import CLASSES, GREEN, FruitPipeline, almost_monochrome, annotate
from tracking import StableDetections


class FruitApp:
    def __init__(self, root: tk.Tk, camera_index: int):
        self.root = root
        self.camera_index = camera_index
        self.detector = None
        self.stop = threading.Event()
        self.events = queue.SimpleQueue()
        self.preview = None
        self.preview_tk = None
        self.live_frames = ()
        self.preview_timestamp = None
        self.live_overlay = None
        self.overlay_layout = None

        root.title("Распознавание фруктов")
        root.geometry("860x650")
        root.minsize(470, 370)
        root.protocol("WM_DELETE_WINDOW", self.close)

        content = ttk.Frame(root, padding=16)
        content.pack(fill="both", expand=True)
        toolbar = ttk.Frame(content)
        toolbar.pack(fill="x", pady=(0, 12))

        self.camera_button = ttk.Button(toolbar, text="Включить камеру", command=self.start_job)
        self.camera_button.pack(side="left")
        self.photo_button = ttk.Button(toolbar, text="Открыть фото", command=self.open_photo)
        self.photo_button.pack(side="left", padx=8)
        self.stop_button = ttk.Button(toolbar, text="Остановить", command=self.stop_camera, state="disabled")
        self.stop_button.pack(side="left")

        self.canvas = tk.Canvas(content, background="#17241d", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.image_item = self.canvas.create_image(0, 0)
        self.hint_item = self.canvas.create_text(
            0, 0, text="Включите камеру или откройте фото",
            fill="#d0e7d8", font=("Segoe UI", 13),
        )
        self.canvas.bind("<Configure>", self.draw_preview)

        self.status = tk.StringVar(value=", ".join(name.lower() for name in CLASSES.values()).capitalize())
        ttk.Label(content, textvariable=self.status).pack(anchor="w", pady=(12, 0))
        root.after(30, self.poll)

    @property
    def live_frame(self):
        history = self.live_frames
        return history[-1] if history else None

    def open_photo(self):
        path = filedialog.askopenfilename(
            title="Открыть фотографию",
            filetypes=[("Фотографии JPEG и PNG", "*.jpg *.jpeg *.png")],
        )
        if path:
            self.start_job(path)

    def start_job(self, path=None):
        self.stop.clear()
        self.live_frames = ()
        self.preview_timestamp = None
        self.live_overlay = None
        self.preview = None
        self.draw_preview()
        self.camera_button.state(["disabled"])
        self.photo_button.state(["disabled"])
        if path is None:
            self.stop_button.state(["!disabled"])
        if self.detector is None:
            self.status.set("Загружаю модель. При первом запуске нужен интернет.")
        else:
            self.status.set("Открываю фото…" if path else "Подключаю камеру…")
        threading.Thread(target=self.process, args=(path,), daemon=True).start()

    def stop_camera(self):
        self.stop.set()
        self.stop_button.state(["disabled"])
        self.status.set("Останавливаю камеру…")

    def process(self, path):
        try:
            if self.stop.is_set():
                return
            if path:
                with Image.open(path) as source:
                    image = ImageOps.exif_transpose(source).convert("RGB")
                image.thumbnail((1280, 1280))
                self.publish_photo(image, self.get_detector().predict(image))
                return

            self.process_camera()
        except Exception as error:
            traceback.print_exc()
            self.events.put(("error", str(error)))
        finally:
            self.events.put(("done", None))

    def get_detector(self):
        if self.detector is None:
            self.detector = FruitPipeline()
        return self.detector

    def capture_frames(self, reader_stop, finished, errors):
        camera = None
        try:
            for backend in (cv2.CAP_DSHOW, cv2.CAP_MSMF):
                if reader_stop.is_set() or self.stop.is_set():
                    return
                camera = cv2.VideoCapture(self.camera_index, backend)
                if camera.isOpened():
                    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
                    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
                    camera.set(cv2.CAP_PROP_CONVERT_RGB, 1)
                    ok, frame = camera.read()
                    if ok:
                        camera.set(cv2.CAP_PROP_AUTO_EXPOSURE, 1)
                        break
                camera.release()
                camera = None
            if camera is None:
                raise RuntimeError("Камера недоступна. Проверьте подключение и разрешения Windows.")

            while not reader_stop.is_set() and not self.stop.is_set():
                if frame.ndim == 2 or frame.shape[2] == 1:
                    frame = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
                elif frame.shape[2] == 4:
                    frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                self.live_frames = (*self.live_frames[-4:], (time.monotonic(), frame))
                ok, frame = camera.read()
                if not ok:
                    raise RuntimeError("Камера перестала передавать изображение.")
        except Exception as error:
            errors.append(error)
        finally:
            if camera is not None:
                camera.release()
            finished.set()

    def process_camera(self):
        finished = threading.Event()
        errors = []
        reader_stop = threading.Event()
        reader = threading.Thread(
            target=self.capture_frames, args=(reader_stop, finished, errors), daemon=True
        )
        reader.start()
        tracking = StableDetections()
        last_timestamp = None
        try:
            while not self.stop.is_set() and not finished.is_set():
                history = self.live_frames
                latest = history[-1] if history else None
                if latest is None or latest[0] == last_timestamp:
                    finished.wait(0.01)
                    continue
                last_timestamp, frame = latest
                earlier = tuple(sample for timestamp, sample in history[:-1] if last_timestamp - timestamp <= 0.25)
                detections, too_dark = self.get_detector().predict_camera(frame, earlier)
                if too_dark:
                    tracking = StableDetections()
                else:
                    detections = tracking.update(detections, last_timestamp)
                height, width = frame.shape[:2]
                monochrome = not too_dark and almost_monochrome(frame)
                self.events.put(("detections", (time.monotonic(), width, height, detections, too_dark, monochrome)))
            if errors:
                raise errors[0]
        finally:
            reader_stop.set()
            reader.join()

    def publish_photo(self, image, detections):
        self.events.put(("photo", (annotate(image, detections) if detections else image, detections)))

    def update_status(self, detections, monochrome=False):
        counts = Counter(detection.name for detection in detections)
        summary = "   ·   ".join(
            f"{name} {counts[name]}" for name in CLASSES.values() if counts[name]
        )
        message = summary or "Продукты не обнаружены"
        if monochrome:
            message += " · Кадр почти без цвета"
        self.status.set(message)

    def poll(self):
        started = time.monotonic()
        redraw = False
        while not self.events.empty():
            kind, payload = self.events.get_nowait()
            if kind == "photo" and not self.stop.is_set():
                self.preview, detections = payload
                self.update_status(detections)
                redraw = True
            elif kind == "detections" and not self.stop.is_set():
                self.live_overlay = payload
                if payload[4]:
                    self.status.set("Кадр почти чёрный. Камере нужен свет.")
                else:
                    self.update_status(payload[3], payload[5])
                redraw = True
            elif kind == "error":
                self.status.set(payload)
            elif kind == "done":
                self.live_frames = ()
                self.live_overlay = None
                self.camera_button.state(["!disabled"])
                self.photo_button.state(["!disabled"])
                self.stop_button.state(["disabled"])
                if self.stop.is_set():
                    self.preview = None
                    self.status.set("Камера остановлена")
                redraw = True

        latest = self.live_frame if not self.stop.is_set() else None
        if latest and latest[0] != self.preview_timestamp:
            redraw = True
        if latest and self.live_overlay and time.monotonic() - self.live_overlay[0] > 1.4:
            self.live_overlay = None
            self.status.set("Анализирую кадр…")
            redraw = True
        if redraw:
            self.draw_preview()
        elapsed_ms = round((time.monotonic() - started) * 1000)
        self.root.after(max(8, 33 - elapsed_ms), self.poll)

    def draw_preview(self, _event=None):
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        if min(width, height) <= 1:
            return

        center = (width // 2, height // 2)
        self.canvas.coords(self.hint_item, *center)
        self.canvas.coords(self.image_item, *center)
        latest = self.live_frame if not self.stop.is_set() else None
        if latest:
            self.preview_timestamp, frame = latest
            source_height, source_width = frame.shape[:2]
            scale = min(width / source_width, height / source_height)
            size = max(1, round(source_width * scale)), max(1, round(source_height * scale))
            interpolation = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR
            resized = cv2.resize(frame, size, interpolation=interpolation) if size != (source_width, source_height) else frame
            fitted = Image.fromarray(cv2.cvtColor(resized, cv2.COLOR_BGR2RGB))
        else:
            fitted = ImageOps.contain(self.preview, (width, height), Image.Resampling.BILINEAR) if self.preview else None

        self.canvas.itemconfigure(self.hint_item, state="normal" if fitted is None else "hidden")
        if fitted is None:
            self.canvas.itemconfigure(self.image_item, image="")
            self.preview_tk = None
        elif self.preview_tk is not None and fitted.size == (self.preview_tk.width(), self.preview_tk.height()):
            self.preview_tk.paste(fitted)
        else:
            self.preview_tk = ImageTk.PhotoImage(fitted)
            self.canvas.itemconfigure(self.image_item, image=self.preview_tk)

        overlay = self.live_overlay if latest else None
        self.draw_live_overlay(overlay, center, fitted.size if fitted is not None else (0, 0))

    def draw_live_overlay(self, overlay, center, size):
        layout = (overlay, center, size) if overlay and overlay[3] else None
        if layout == self.overlay_layout:
            return
        self.overlay_layout = layout
        self.canvas.delete("live-detection")
        if layout is None:
            return

        _, source_width, source_height, detections = overlay[:4]
        width, height = size
        left, top = center[0] - width // 2, center[1] - height // 2
        scale_x, scale_y = width / source_width, height / source_height
        for detection in detections:
            x1, y1, x2, y2 = detection.box
            x1, x2 = left + x1 * scale_x, left + x2 * scale_x
            y1, y2 = top + y1 * scale_y, top + y2 * scale_y
            self.canvas.create_rectangle(x1, y1, x2, y2, outline=GREEN, width=2, tags="live-detection")
            label = self.canvas.create_text(
                x1 + 4, max(top, y1 - 20) + 2, anchor="nw", font=("Segoe UI", 10),
                text=f"{detection.name} {detection.confidence:.0%}", fill="#11231a",
                tags="live-detection",
            )
            lx1, ly1, lx2, ly2 = self.canvas.bbox(label)
            if lx2 + 3 > left + width:
                self.canvas.move(label, left + width - lx2 - 3, 0)
                lx1, ly1, lx2, ly2 = self.canvas.bbox(label)
            background = self.canvas.create_rectangle(
                lx1 - 3, ly1 - 1, lx2 + 3, ly2 + 1, fill=GREEN, outline="", tags="live-detection"
            )
            self.canvas.tag_lower(background, label)

    def close(self):
        self.stop.set()
        self.root.destroy()


def main():
    parser = argparse.ArgumentParser(description="Распознавание фруктов на Windows")
    parser.add_argument("--camera", type=int, default=0, help="Номер камеры")
    args = parser.parse_args()
    cv2.setNumThreads(1)
    root = tk.Tk()
    from account_login import sign_in
    login = sign_in(root)
    if not login:
        root.destroy()
        return
    FruitApp(root, args.camera)
    root.title(f"FruitCamera · @{login}")
    root.mainloop()


if __name__ == "__main__":
    main()
