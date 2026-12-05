"""Run the same photo detector as the desktop app on a folder of JPEG/PNG files."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from fruit_app.detector.pipeline.evaluate_fruit_task import main

if __name__ == "__main__":
    main()
