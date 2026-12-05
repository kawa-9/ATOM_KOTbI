from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

root = Path(SPECPATH)
model_dir = root / "models"
manifest = model_dir / "SHA256SUMS.txt"
weights = [line.split(maxsplit=1)[1] for line in manifest.read_text(encoding="utf-8").splitlines()]
data = [
    (str(root / "assets"), "assets"),
    (str(root / "licenses"), "licenses"),
    (str(root / "THIRD_PARTY.md"), "."),
    (str(manifest), "models"),
    *((str(model_dir / name), "models") for name in weights),
]
data += collect_data_files("ultralytics")
data += copy_metadata("ultralytics")

analysis = Analysis(
    [str(root / "run_app.py")],
    pathex=[str(root / "src")],
    datas=data,
    hiddenimports=collect_submodules("ultralytics.nn") + ["torchvision.ops", "torchvision._meta_registrations"],
    excludes=["IPython", "pytest", "tkinter"],
    module_collection_mode={"ultralytics": "pyz+py"},
)
pyz = PYZ(analysis.pure)

exe = EXE(
    pyz, analysis.scripts, analysis.binaries, analysis.datas,
    [],
    name="FruitHackathon",
    upx=False,
    console=False,
    icon=str(root / "FruitHackathon.ico"),
)
