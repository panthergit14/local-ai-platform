from __future__ import annotations

import shutil
from pathlib import Path

from local_ai.domain.ports import CaptionerPort, SemanticFilterPort, TaggerPort
from local_ai.infrastructure.image_utils import IMAGE_SUFFIXES, move_unique
from local_ai.infrastructure.metadata_store import MetadataStore


class SemanticFilterService:
    """Filter a dataset using semantic image/text similarity."""

    def __init__(
        self,
        scorer: SemanticFilterPort,
        rejected_dir: Path,
        threshold: float,
        metadata: MetadataStore | None = None,
    ) -> None:
        self.scorer = scorer
        self.rejected_dir = rejected_dir
        self.threshold = threshold
        self.metadata = metadata

    def run(self, folder: Path, query: str) -> tuple[int, int]:
        paths = [
            path
            for path in sorted(folder.rglob("*"))
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
        ]

        score_many = getattr(self.scorer, "score_many", None)
        if callable(score_many):
            scores = score_many(paths, query)
        else:
            scores = [self.scorer.score(path, query) for path in paths]

        kept = 0
        rejected = 0
        for path, score in zip(paths, scores):
            if score < self.threshold:
                sidecar = path.with_suffix(".txt")
                target = move_unique(path, self.rejected_dir)
                if sidecar.exists():
                    shutil.move(str(sidecar), str(target.with_suffix(".txt")))
                if self.metadata:
                    self.metadata.update(
                        path,
                        new_path=target,
                        status="rejected",
                        rejection_reason="semantic_filter",
                        semantic_score=score,
                    )
                rejected += 1
            else:
                if self.metadata:
                    self.metadata.update(
                        path,
                        semantic_score=score,
                    )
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

        images = list(self._images(folder))
        tag_many = getattr(self.tagger, "tag_many", None)
        if callable(tag_many):
            tags_by_image = tag_many(images)
        else:
            tags_by_image = [self.tagger.tag(image) for image in images]

        for image, tags in zip(images, tags_by_image):
            image.with_suffix(".txt").write_text(
                ", ".join(tags),
                encoding="utf-8",
            )
        return len(images)

    def caption_folder(self, folder: Path, append: bool = False) -> int:
        if self.captioner is None:
            raise RuntimeError("Captioner is not configured.")

        images = list(self._images(folder))
        caption_many = getattr(self.captioner, "caption_many", None)
        if callable(caption_many):
            captions = caption_many(images)
        else:
            captions = [self.captioner.caption(image) for image in images]

        for image, caption in zip(images, captions):
            sidecar = image.with_suffix(".txt")
            if append and sidecar.exists():
                current = sidecar.read_text(encoding="utf-8").strip()
                caption = f"{current}\n{caption}".strip()
            sidecar.write_text(caption, encoding="utf-8")
        return len(images)

    @staticmethod
    def _images(folder: Path):
        for path in sorted(folder.rglob("*")):
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES:
                yield path


class ReviewService:
    """Move a prepared collection into the review dataset.

    This service never promotes data to gold.
    """

    def __init__(
        self,
        review_root: Path,
        metadata: MetadataStore | None = None,
    ) -> None:
        self.review_root = review_root
        self.metadata = metadata

    def promote(self, folder: Path) -> tuple[int, Path]:
        destination = self.review_root / folder.name
        destination.mkdir(parents=True, exist_ok=True)
        moved = 0

        for image in list(SidecarService._images(folder)):
            original = image
            target = destination / image.name
            if target.exists():
                target = self._unique_target(destination, image)
            shutil.move(str(image), str(target))
            sidecar = original.with_suffix(".txt")
            if sidecar.exists():
                shutil.move(str(sidecar), str(target.with_suffix(".txt")))
            if self.metadata:
                self.metadata.update(
                    original,
                    new_path=target,
                    status="review",
                    rejection_reason=None,
                )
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
