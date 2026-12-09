from __future__ import annotations

from pathlib import Path
import shutil

from local_ai.domain.ports import CaptionerPort, SemanticFilterPort, TaggerPort
from local_ai.infrastructure.image_utils import IMAGE_SUFFIXES, move_unique


class SemanticFilterService:
    """Filter a dataset using semantic image/text similarity."""

    def __init__(
        self,
        scorer: SemanticFilterPort,
        rejected_dir: Path,
        threshold: float,
    ) -> None:
        self.scorer = scorer
        self.rejected_dir = rejected_dir
        self.threshold = threshold

    def run(self, folder: Path, query: str) -> tuple[int, int]:
        kept = 0
        rejected = 0
        for path in sorted(folder.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in IMAGE_SUFFIXES:
                continue
            score = self.scorer.score(path, query)
            if score < self.threshold:
                sidecar = path.with_suffix(".txt")
                target = move_unique(path, self.rejected_dir)
                if sidecar.exists():
                    shutil.move(str(sidecar), str(target.with_suffix(".txt")))
                rejected += 1
            else:
                kept += 1
        return kept, rejected


class SidecarService:
    """Generate training sidecars from tags and/or captions."""

    def __init__(
        self,
        tagger: TaggerPort | None = None,
        captioner: CaptionerPort | None = None,
    ) -> None:
        self.tagger = tagger
        self.captioner = captioner

    def tag_folder(self, folder: Path) -> int:
        if self.tagger is None:
            raise RuntimeError("Tagger is not configured.")
        written = 0
        for image in self._images(folder):
            tags = self.tagger.tag(image)
            image.with_suffix(".txt").write_text(
                ", ".join(tags),
                encoding="utf-8",
            )
            written += 1
        return written

    def caption_folder(self, folder: Path, append: bool = False) -> int:
        if self.captioner is None:
            raise RuntimeError("Captioner is not configured.")
        written = 0
        for image in self._images(folder):
            caption = self.captioner.caption(image)
            sidecar = image.with_suffix(".txt")
            if append and sidecar.exists():
                current = sidecar.read_text(encoding="utf-8").strip()
                caption = f"{current}\n{caption}".strip()
            sidecar.write_text(caption, encoding="utf-8")
            written += 1
        return written

    @staticmethod
    def _images(folder: Path):
        for path in sorted(folder.rglob("*")):
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES:
                yield path


class ReviewService:
    """Move a prepared collection into the review dataset.

    This service never promotes data to gold.
    """

    def __init__(self, review_root: Path) -> None:
        self.review_root = review_root

    def promote(self, folder: Path) -> tuple[int, Path]:
        destination = self.review_root / folder.name
        destination.mkdir(parents=True, exist_ok=True)
        moved = 0

        for image in list(SidecarService._images(folder)):
            target = destination / image.name
            if target.exists():
                target = self._unique_target(destination, image)
            shutil.move(str(image), str(target))
            sidecar = image.with_suffix(".txt")
            if sidecar.exists():
                shutil.move(str(sidecar), str(target.with_suffix(".txt")))
            moved += 1

        return moved, destination

    @staticmethod
    def _unique_target(destination: Path, source: Path) -> Path:
        index = 1
        target = destination / source.name
        while target.exists():
            target = destination / f"{source.stem}_{index}{source.suffix}"
            index += 1
        return target
