from __future__ import annotations

from local_ai.infrastructure.generation_preset_store import GenerationPresetStore


class GenerationPresetService:
    """Validate and persist generation preset values."""

    def __init__(self, store: GenerationPresetStore) -> None:
        self.store = store

    def save(
        self,
        *,
        name: str,
        preset_id: str | None = None,
        category: str = "",
        purpose: str = "",
        tags: list[str] | None = None,
        character_id: str | None = None,
        workflow_template_id: str | None = None,
        checkpoint_name: str = "",
        sampler_name: str = "",
        scheduler: str = "",
        width: int = 1024,
        height: int = 1024,
        additional_positive_prompt: str = "",
        additional_negative_prompt: str = "",
        seed_strategy: str = "random",
        seed: int | None = None,
        candidate_count: int = 16,
        top_k: int = 4,
        required_tags: list[str] | None = None,
        semantic_weight: float = 0.50,
        tag_weight: float = 0.15,
        preference_weight: float = 0.15,
        identity_weight: float = 0.20,
    ) -> dict:
        if width <= 0 or height <= 0:
            raise ValueError("width and height must be positive.")
        if candidate_count <= 0 or top_k <= 0:
            raise ValueError("candidate_count and top_k must be positive.")
        if seed_strategy not in {"random", "fixed", "increment"}:
            raise ValueError("Invalid seed_strategy.")

        weights = (
            float(semantic_weight)
            + float(tag_weight)
            + float(preference_weight)
            + float(identity_weight)
        )
        if weights <= 0:
            raise ValueError("At least one ranking weight must be positive.")

        return self.store.upsert(
            preset_id=preset_id,
            name=name,
            category=category.strip(),
            purpose=purpose.strip(),
            tags=sorted({tag.strip() for tag in (tags or []) if tag.strip()}),
            character_id=character_id or None,
            workflow_template_id=workflow_template_id or None,
            checkpoint_name=checkpoint_name or "",
            sampler_name=sampler_name or "",
            scheduler=scheduler or "",
            width=int(width),
            height=int(height),
            additional_positive_prompt=additional_positive_prompt or "",
            additional_negative_prompt=additional_negative_prompt or "",
            seed_strategy=seed_strategy,
            seed=seed,
            candidate_count=int(candidate_count),
            top_k=int(top_k),
            required_tags=required_tags or [],
            semantic_weight=float(semantic_weight),
            tag_weight=float(tag_weight),
            preference_weight=float(preference_weight),
            identity_weight=float(identity_weight),
        )
