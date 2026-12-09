from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
import shutil

from local_ai.infrastructure.metadata_store import MetadataStore


class ManualReviewService:
    """Apply human review decisions. Only this service promotes data to gold."""

    def __init__(
        self,
        gold_root: Path,
        rejected_root: Path,
        metadata: MetadataStore,
    ) -> None:
        self.gold_root = gold_root
        self.rejected_root = rejected_root
        self.metadata = metadata

    def save_caption(self, image: Path, caption: str) -> None:
        image.with_suffix(".txt").write_text(caption.strip(), encoding="utf-8")

    def approve(self, image: Path, caption: str | None = None) -> Path:
        if caption is not None:
            self.save_caption(image, caption)
        target = self._move_with_sidecar(image, self.gold_root / image.parent.name)
        self.metadata.update(
            image,
            new_path=target,
            status="gold",
            rejection_reason=None,
            review_decision="approved",
            reviewed_at=datetime.now(UTC).isoformat(),
        )
        return target

    def reject(self, image: Path, caption: str | None = None) -> Path:
        if caption is not None:
            self.save_caption(image, caption)
        target = self._move_with_sidecar(
            image,
            self.rejected_root / "manual" / image.parent.name,
        )
        self.metadata.update(
            image,
            new_path=target,
            status="rejected",
            rejection_reason="manual_review",
            review_decision="rejected",
            reviewed_at=datetime.now(UTC).isoformat(),
        )
        return target

    @staticmethod
    def _move_with_sidecar(image: Path, destination: Path) -> Path:
        destination.mkdir(parents=True, exist_ok=True)
        target = destination / image.name
        index = 1
        while target.exists():
            target = destination / f"{image.stem}_{index}{image.suffix}"
            index += 1

        sidecar = image.with_suffix(".txt")
        shutil.move(str(image), str(target))
        if sidecar.exists():
            shutil.move(str(sidecar), str(target.with_suffix(".txt")))
        return target
