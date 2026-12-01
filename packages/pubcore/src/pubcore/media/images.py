"""Image normalization for platforms with strict input formats."""
from pathlib import Path

from PIL import Image


def as_jpeg(src: Path, dst_dir: Path, quality: int = 92) -> Path:
    """Return a JPEG version of src (Instagram accepts JPEG only). JPEGs pass through."""
    if src.suffix.lower() in (".jpg", ".jpeg"):
        return src
    dst = dst_dir / f"{src.stem}.jpg"
    with Image.open(src) as im:
        im.convert("RGB").save(dst, "JPEG", quality=quality, optimize=True)
    return dst
