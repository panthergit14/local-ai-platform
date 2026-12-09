from __future__ import annotations

import hashlib
import json
import mimetypes
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse

import requests

from local_ai.domain.models import CollectionStatus, ImageCandidate
from local_ai.domain.ports import ImageSourcePort
from local_ai.infrastructure.image_utils import (
    IMAGE_SUFFIXES,
    move_unique,
    perceptual_hash,
    verify_image,
)
from local_ai.infrastructure.metadata_store import MetadataStore


def safe_slug(value: str, max_length: int = 80) -> str:
    text = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in value)
    text = text.strip("_-")
    return text[:max_length] or "collection"


def _extension(url: str, content_type: str | None) -> str:
    suffix = Path(urlparse(url).path).suffix.lower()
    if suffix in IMAGE_SUFFIXES:
        return suffix
    if content_type:
        guessed = mimetypes.guess_extension(content_type.split(";")[0].strip())
        if guessed in IMAGE_SUFFIXES:
            return guessed
    return ".jpg"


class CollectService:
    """Collect candidate images while preserving provenance metadata."""

    def __init__(
        self,
        source: ImageSourcePort,
        dataset_root: Path,
        metadata_root: Path,
        timeout_seconds: int,
        user_agent: str,
    ) -> None:
        self.source = source
        self.dataset_root = dataset_root
        self.metadata_root = metadata_root
        self.timeout_seconds = timeout_seconds
        self.user_agent = user_agent

    def collect(
        self,
        query: str,
        limit: int,
        min_width: int,
        min_height: int,
    ) -> tuple[int, int, Path]:
        candidates = self.source.search(query, limit)
        output_dir = self.dataset_root / "raw" / safe_slug(query)
        output_dir.mkdir(parents=True, exist_ok=True)
        self.metadata_root.mkdir(parents=True, exist_ok=True)

        manifest = self.metadata_root / (
            hashlib.sha1(query.encode("utf-8")).hexdigest()[:12] + ".jsonl"
        )

        accepted = 0
        failed = 0
        with manifest.open("a", encoding="utf-8") as handle:
            for index, candidate in enumerate(candidates):
                try:
                    self._download(candidate, output_dir, index)
                    width, height = verify_image(candidate.local_path)
                    candidate.actual_width = width
                    candidate.actual_height = height
                    if width < min_width or height < min_height:
                        candidate.status = CollectionStatus.REJECTED
                        candidate.rejection_reason = "minimum_resolution"
                        target = move_unique(
                            candidate.local_path,
                            self.dataset_root / "rejected" / "resolution",
                        )
                        candidate.local_path = target
                        failed += 1
                    else:
                        candidate.status = CollectionStatus.RAW
                        accepted += 1
                except (OSError, requests.RequestException, ValueError) as exc:
                    candidate.status = CollectionStatus.FAILED
                    candidate.rejection_reason = str(exc)
                    failed += 1
                    if candidate.local_path and candidate.local_path.exists():
                        target = move_unique(
                            candidate.local_path,
                            self.dataset_root / "rejected" / "failed",
                        )
                        candidate.local_path = target

                row = asdict(candidate)
                row["schema_version"] = 1
                row["collected_at"] = datetime.now(UTC).isoformat()
                if candidate.local_path:
                    row["local_path"] = str(candidate.local_path)
                row["status"] = str(candidate.status)
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")

        return accepted, failed, output_dir

    def _download(self, candidate: ImageCandidate, output_dir: Path, index: int) -> None:
        response = requests.get(
            candidate.image_url,
            headers={"User-Agent": self.user_agent},
            timeout=self.timeout_seconds,
            stream=True,
        )
        response.raise_for_status()
        extension = _extension(candidate.image_url, response.headers.get("content-type"))
        stable_id = candidate.id[:12] if candidate.id else "image"
        path = output_dir / f"{index:05d}_{stable_id}{extension}"

        with path.open("wb") as handle:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    handle.write(chunk)
        candidate.local_path = path


class DedupService:
    """Move perceptual duplicates to the rejected dataset and sync metadata."""

    def __init__(
        self,
        rejected_dir: Path,
        threshold: int,
        metadata: MetadataStore | None = None,
    ) -> None:
        self.rejected_dir = rejected_dir
        self.threshold = threshold
        self.metadata = metadata

    def run(self, folder: Path) -> tuple[int, int]:
        known: list[tuple[object, Path]] = []
        kept = 0
        rejected = 0

        for path in sorted(folder.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in IMAGE_SUFFIXES:
                continue
            try:
                current_hash = perceptual_hash(path)
                duplicate = next(
                    (
                        original
                        for old_hash, original in known
                        if current_hash - old_hash <= self.threshold
                    ),
                    None,
                )
                if duplicate is None:
                    known.append((current_hash, path))
                    kept += 1
                    continue

                target = move_unique(path, self.rejected_dir)
                if self.metadata:
                    self.metadata.update(
                        path,
                        new_path=target,
                        status="rejected",
                        rejection_reason="duplicate",
                        duplicate_of=str(duplicate),
                    )
                rejected += 1
            except (OSError, ValueError):
                target = move_unique(path, self.rejected_dir)
                if self.metadata:
                    self.metadata.update(
                        path,
                        new_path=target,
                        status="rejected",
                        rejection_reason="invalid_image",
                    )
                rejected += 1

        return kept, rejected
