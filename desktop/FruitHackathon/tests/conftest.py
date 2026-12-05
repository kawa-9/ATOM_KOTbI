import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest
from PIL import Image


@pytest.fixture
def photo(tmp_path):
    p = tmp_path / "яблоки.png"
    Image.new("RGB", (640, 480), (190, 130, 80)).save(p)
    return p


@pytest.fixture
def app_data(tmp_path, monkeypatch):
    p = tmp_path / "данные"
    monkeypatch.setenv("FRUIT_APP_DATA_DIR", str(p))
    return p


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    return app
