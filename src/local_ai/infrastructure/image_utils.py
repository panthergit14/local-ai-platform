from __future__ import annotations

from pathlib import Path
import shutil

import imagehash
from PIL import Image

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}


def verify_image(path: Path) -> tuple[int, int]:
    """Decode an image and return its dimensions."""
    with Image.open(path) as image:
        width, height = image.size
        image.verify()
    return width, height


def perceptual_hash(path: Path) -> imagehash.ImageHash:
    """Compute a pHash for duplicate detection."""
    with Image.open(path) as image:
        return imagehash.phash(image.convert("RGB"))


def move_unique(source: Path, destination_dir: Path) -> Path:
    """Move a file without overwriting an existing rejected file."""
    destination_dir.mkdir(parents=True, exist_ok=True)
    target = destination_dir / source.name
    index = 1
    while target.exists():
        target = destination_dir / f"{source.stem}_{index}{source.suffix}"
        index += 1
    shutil.move(str(source), str(target))
    return target
