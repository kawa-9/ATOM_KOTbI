import time
from pathlib import Path
from PySide6.QtCore import QEventLoop
from PySide6.QtTest import QTest
from fruit_app.gui.main_window import MainWindow
from fruit_app.gui.style import STYLE_SHEET
from fruit_app.settings import Settings, SettingsStore
from fruit_app.detector.demo import DemoDetector


def wait_idle(qapp, controller):
    deadline = time.monotonic() + 5
    while controller.busy and time.monotonic() < deadline:
        qapp.processEvents(QEventLoop.AllEvents, 20)
        QTest.qWait(5)
    assert not controller.busy


def test_complete_workflow(qapp, app_data, photo):
    qapp.setStyleSheet(STYLE_SHEET)
    SettingsStore().save(Settings(detector_mode="demo"))
    win = MainWindow()
    win.show()
    qapp.processEvents()
    page = win.recognition
    assert not page.run_btn.isEnabled()
    page.load_image(str(photo))
    page.run_prediction()
    wait_idle(qapp, page.controller)
    assert page.total.text() == "5"
    assert page.save_btn.isEnabled()
    page.save_result()
    assert not page.save_btn.isEnabled()
    sid = page._saved_id
    win.resize(1050, 710)
    qapp.processEvents()
    rect = page.canvas.image_rect()
    assert rect.width() > 0 and rect.height() > 0
    assert abs(rect.width()/rect.height() - 640/480) < .001
    page.load_image(str(photo))
    assert page._result is None and not page.save_btn.isEnabled()
    page.scenario.setCurrentIndex(page.scenario.findData("none"))
    page.run_prediction()
    wait_idle(qapp, page.controller)
    assert page.total.text() == "0"
    page.save_result()
    win.close()
    photo.unlink()
    second = MainWindow()
    assert len(second.db.list_scenes()) == 2
    second.navigate(1)
    assert second.history.scene is not None
    assert second.db.get_scene(sid).is_demo
    assert Path(second.db.get_scene(sid).image_path).exists()
    second.close()


def test_failure_clears_previous_result(qapp, app_data, photo, monkeypatch):
    import fruit_app.gui.pages.recognition as module
    messages = []
    monkeypatch.setattr(module, "error", lambda parent, message: messages.append(message))
    SettingsStore().save(Settings(detector_mode="demo"))
    win = MainWindow()
    p = win.recognition
    p.load_image(str(photo))
    p.run_prediction()
    wait_idle(qapp, p.controller)
    assert p._result is not None
    p.scenario.setCurrentIndex(p.scenario.findData("error"))
    p.run_prediction()
    wait_idle(qapp, p.controller)
    assert messages and p._result is None
    assert not p.save_btn.isEnabled() and p.run_btn.isEnabled()
    win.close()


def test_close_waits_for_worker(qapp, app_data, photo, monkeypatch):
    import fruit_app.gui.pages.recognition as module

    class SlowDetector(DemoDetector):
        def predict(self, path, threshold):
            time.sleep(.15)
            return super().predict(path, threshold)

    monkeypatch.setattr(module, "create_detector", lambda *a: SlowDetector())
    SettingsStore().save(Settings(detector_mode="demo"))
    win = MainWindow()
    win.show()
    win.recognition.load_image(str(photo))
    win.recognition.run_prediction()
    win.close()
    assert win._closing and win.recognition.controller.busy
    wait_idle(qapp, win.recognition.controller)
    qapp.processEvents()
    assert not win.isVisible()
