from __future__ import annotations

import math
from pathlib import Path

from local_ai.domain.ports import ImageEmbeddingPort


class CharacterIdentityService:
    """Score candidate images against a character's reference-image centroid."""

    def __init__(
        self,
        embedder: ImageEmbeddingPort,
        reference_images: list[Path],
    ) -> None:
        self.embedder = embedder
        self.reference_images = [path for path in reference_images if path.exists()]
        self._centroid: list[float] | None = None

    @property
    def available(self) -> bool:
        return bool(self.reference_images)

    def score(self, image_path: Path) -> float:
        if not self.reference_images:
            return 0.5

        centroid = self._reference_centroid()
        candidate = self.embedder.image_embedding(image_path)
        cosine = sum(a * b for a, b in zip(candidate, centroid))
        return max(0.0, min(1.0, (cosine + 1.0) / 2.0))

    def _reference_centroid(self) -> list[float]:
        if self._centroid is not None:
            return self._centroid

        embeddings = [
            self.embedder.image_embedding(path)
            for path in self.reference_images
        ]
        dimensions = len(embeddings[0])
        centroid = [
            sum(vector[index] for vector in embeddings) / len(embeddings)
            for index in range(dimensions)
        ]
        norm = math.sqrt(sum(value * value for value in centroid))
        if norm == 0.0:
            raise RuntimeError("Reference image centroid has zero norm.")
        self._centroid = [value / norm for value in centroid]
        return self._centroid
