from pathlib import Path

from local_ai.application.generation_preset_service import GenerationPresetService
from local_ai.infrastructure.generation_preset_store import GenerationPresetStore


def test_generation_preset_round_trip(tmp_path: Path) -> None:
    service = GenerationPresetService(
        GenerationPresetStore(tmp_path / "presets")
    )
    preset = service.save(
        name="Hero portrait",
        category="portrait",
        purpose="normal",
        tags=["hero", "portrait", "hero"],
        character_id="hero",
        workflow_template_id="portrait",
        checkpoint_name="base.safetensors",
        sampler_name="dpmpp_2m",
        scheduler="karras",
        width=832,
        height=1216,
        candidate_count=8,
        top_k=3,
        required_tags=["1girl", "blue hair"],
        identity_weight=0.4,
    )

    loaded = service.store.get(preset["preset_id"])

    assert loaded is not None
    assert loaded["category"] == "portrait"
    assert loaded["purpose"] == "normal"
    assert loaded["tags"] == ["hero", "portrait"]
    assert loaded["character_id"] == "hero"
    assert loaded["width"] == 832
    assert loaded["height"] == 1216
    assert loaded["required_tags"] == ["1girl", "blue hair"]
