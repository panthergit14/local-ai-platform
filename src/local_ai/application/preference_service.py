from __future__ import annotations

import math
from pathlib import Path

from local_ai.domain.ports import ImageEmbeddingPort
from local_ai.infrastructure.feedback_store import FeedbackStore


class PreferenceService:
    """Score images against approved/rejected review centroids."""

    def __init__(
        self,
        embedder: ImageEmbeddingPort,
        feedback: FeedbackStore,
        max_examples_per_class: int = 200,
    ) -> None:
        self.embedder = embedder
        self.feedback = feedback
        self.max_examples_per_class = max_examples_per_class

    def score(self, image_path: Path) -> float:
        approved = self._existing_paths("approved")
        rejected = self._existing_paths("rejected")

        if not approved and not rejected:
            return 0.5

        vector = self.embedder.image_embedding(image_path)
        approve_centroid = self._centroid(approved)
        reject_centroid = self._centroid(rejected)

        approve_score = _cosine(vector, approve_centroid) if approve_centroid else 0.0
        reject_score = _cosine(vector, reject_centroid) if reject_centroid else 0.0

        raw = approve_score - reject_score
        return max(0.0, min(1.0, (raw + 1.0) / 2.0))

    def _existing_paths(self, decision: str) -> list[Path]:
        rows = self.feedback.list(
            decision=decision,
            limit=self.max_examples_per_class,
        )
        paths = [Path(row["image_path"]) for row in rows]
        return [path for path in paths if path.exists()]

    def _centroid(self, paths: list[Path]) -> list[float] | None:
        if not paths:
            return None
        embeddings = [self.embedder.image_embedding(path) for path in paths]
        dimensions = len(embeddings[0])
        centroid = [
            sum(vector[index] for vector in embeddings) / len(embeddings)
            for index in range(dimensions)
        ]
        norm = math.sqrt(sum(value * value for value in centroid))
        if norm == 0.0:
            return None
        return [value / norm for value in centroid]


def _cosine(left: list[float], right: list[float]) -> float:
    if len(left) != len(right) or not left:
        return 0.0
    return sum(a * b for a, b in zip(left, right))
