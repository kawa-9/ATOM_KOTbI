from __future__ import annotations
import os
import sys
from pathlib import Path

APP_NAME = "FruitHackathon"


def app_data_dir() -> Path:
    override = os.environ.get("FRUIT_APP_DATA_DIR")
    if override:
        root = Path(override)
    elif sys.platform.startswith("win"):
        root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local") / APP_NAME
    elif sys.platform == "darwin":
        root = Path.home() / "Library/Application Support" / APP_NAME
    else:
        root = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / APP_NAME
    root.mkdir(parents=True, exist_ok=True)
    return root


def db_path() -> Path:
    return app_data_dir() / "app.db"


def images_dir() -> Path:
    p = app_data_dir() / "images"
    p.mkdir(parents=True, exist_ok=True)
    return p


def settings_path() -> Path:
    return app_data_dir() / "settings.json"


def logs_dir() -> Path:
    p = app_data_dir() / "logs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def asset_path(name: str) -> Path:
    """Resolve a bundled UI asset in source runs and PyInstaller builds."""
    bundle_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return bundle_root / "assets" / name
