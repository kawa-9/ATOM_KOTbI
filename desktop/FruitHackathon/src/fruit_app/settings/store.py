import json
import logging
from dataclasses import dataclass, asdict
from pathlib import Path
from ..paths import settings_path
from ..models import validate_threshold


@dataclass
class Settings:
    confidence_threshold: float = .25
    detector_mode: str = "real"
    demo_scenario: str = "few"
    theme: str = "system"

    def validate(self):
        validate_threshold(self.confidence_threshold)
        if self.detector_mode not in ("demo", "real") or self.demo_scenario not in ("few", "none", "error") or self.theme not in ("system", "light", "dark"):
            raise ValueError("Неизвестный режим или сценарий.")


class SettingsStore:
    def __init__(self, path=None):
        self.path = Path(path) if path else settings_path()
        self.load_warning = ""

    def load(self):
        if not self.path.exists():
            return Settings()
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            s = Settings(float(d.get("confidence_threshold", .25)), d.get("detector_mode", "real"), d.get("demo_scenario", "few"), d.get("theme", "system"))
            s.validate()
            return s
        except Exception:
            logging.exception("Invalid settings")
            self.load_warning = "Настройки повреждены. Загружены стандартные настройки."
            return Settings()

    def save(self, settings):
        settings.validate()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(settings), ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)
