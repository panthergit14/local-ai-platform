from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


class CollectionStatus(StrEnum):
    RAW = "raw"
    REVIEW = "review"
    GOLD = "gold"
    REJECTED = "rejected"
    FAILED = "failed"


@dataclass(slots=True)
class ImageCandidate:
    id: str
    query: str
    image_url: str
    landing_page_url: str | None = None
    title: str | None = None
    creator: str | None = None
    source: str | None = None
    license: str | None = None
    license_version: str | None = None
    license_url: str | None = None
    reported_width: int | None = None
    reported_height: int | None = None
    local_path: Path | None = None
    actual_width: int | None = None
    actual_height: int | None = None
    status: CollectionStatus = CollectionStatus.RAW
    rejection_reason: str | None = None


@dataclass(slots=True)
class TrainingRequest:
    dataset_config: Path
    output_dir: Path
    output_name: str
    base_model: str | None = None
    mixed_precision: str = "bf16"
    extra_args: tuple[str, ...] = ()


@dataclass(slots=True)
class StoredChunk:
    source: str
    chunk_index: int
    content: str
    embedding: list[float]
    score: float | None = None
