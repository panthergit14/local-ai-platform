from __future__ import annotations

from pathlib import Path

from local_ai.application.preference_service import PreferenceService
from local_ai.domain.ports import SemanticFilterPort, TaggerPort


class CompositeRankingService:
    """Combine semantic relevance, required tags, and human preference."""

    def __init__(
        self,
        semantic: SemanticFilterPort,
        tagger: TaggerPort | None = None,
        preference: PreferenceService | None = None,
        semantic_weight: float = 0.6,
        tag_weight: float = 0.2,
        preference_weight: float = 0.2,
    ) -> None:
        self.semantic = semantic
        self.tagger = tagger
        self.preference = preference
        self.semantic_weight = semantic_weight
        self.tag_weight = tag_weight
        self.preference_weight = preference_weight

    def rank(
        self,
        images: list[Path],
        prompt: str,
        required_tags: list[str] | None = None,
    ) -> list[dict]:
        required = [tag.strip().lower() for tag in (required_tags or []) if tag.strip()]
        records: list[dict] = []

        for image in images:
            semantic_score = self.semantic.score(image, prompt)
            tags = self.tagger.tag(image) if self.tagger else []
            tag_score = _tag_match_score(tags, required)
            preference_score = (
                self.preference.score(image) if self.preference else 0.5
            )

            weights = self._effective_weights(bool(required), self.preference is not None)
            total = (
                weights["semantic"] * semantic_score
                + weights["tags"] * tag_score
                + weights["preference"] * preference_score
            )
            records.append(
                {
                    "image_path": str(image),
                    "semantic_score": semantic_score,
                    "tag_score": tag_score,
                    "preference_score": preference_score,
                    "total_score": total,
                    "tags": tags,
                    "prompt": prompt,
                    "required_tags": required,
                    "weights": weights,
                }
            )

        records.sort(key=lambda record: record["total_score"], reverse=True)
        for index, record in enumerate(records, start=1):
            record["rank"] = index
        return records

    def _effective_weights(
        self,
        has_required_tags: bool,
        has_preference: bool,
    ) -> dict[str, float]:
        weights = {
            "semantic": self.semantic_weight,
            "tags": self.tag_weight if has_required_tags else 0.0,
            "preference": self.preference_weight if has_preference else 0.0,
        }
        total = sum(weights.values())
        if total <= 0:
            return {"semantic": 1.0, "tags": 0.0, "preference": 0.0}
        return {name: value / total for name, value in weights.items()}


def _tag_match_score(tags: list[str], required: list[str]) -> float:
    if not required:
        return 1.0
    normalized = {tag.strip().lower() for tag in tags}
    matched = sum(1 for tag in required if tag in normalized)
    return matched / len(required)
