import uuid
from pathlib import Path
from PIL import Image, ImageOps
from ..paths import images_dir


def normalize_image(src: str, dst: Path) -> None:
    """Orient phone photos once, so preview, adapter and stored coordinates agree."""
    with Image.open(src) as im:
        if im.format not in ("JPEG", "PNG"):
            raise ValueError("Поддерживаются только JPEG и PNG.")
        if im.width * im.height > 40_000_000:
            raise ValueError("Изображение слишком большое (максимум 40 мегапикселей).")
        ImageOps.exif_transpose(im).convert("RGB").save(dst, "PNG")


def save_image_copy(src: str) -> str:
    dst = images_dir() / f"{uuid.uuid4().hex}.png"
    try:
        normalize_image(src, dst)
    except Exception:
        dst.unlink(missing_ok=True)
        raise
    return str(dst)
