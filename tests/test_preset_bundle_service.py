from pathlib import Path

import pytest

from local_ai.application.generation_preset_service import GenerationPresetService
from local_ai.application.preset_bundle_service import PresetBundleService
from local_ai.infrastructure.generation_preset_store import GenerationPresetStore
from local_ai.infrastructure.preset_bundle_store import PresetBundleStore


def test_bundle_preserves_preset_order(tmp_path: Path) -> None:
    presets = GenerationPresetStore(tmp_path / "presets")
    preset_service = GenerationPresetService(presets)
    first = preset_service.save(name="Portrait")
    second = preset_service.save(name="Face")
    third = preset_service.save(name="Walk")

    service = PresetBundleService(
        PresetBundleStore(tmp_path / "bundles"),
        presets,
    )
    bundle = service.save(
        name="Full asset set",
        description="All character assets",
        category="character-assets",
        tags=["full-set", "character"],
        preset_ids=[
            first["preset_id"],
            second["preset_id"],
            third["preset_id"],
        ],
    )

    loaded, resolved = service.resolve(bundle["bundle_id"])

    assert loaded["preset_ids"] == [
        first["preset_id"],
        second["preset_id"],
        third["preset_id"],
    ]
    assert [preset["name"] for preset in resolved] == [
        "Portrait",
        "Face",
        "Walk",
    ]


def test_bundle_rejects_missing_preset(tmp_path: Path) -> None:
    presets = GenerationPresetStore(tmp_path / "presets")
    service = PresetBundleService(
        PresetBundleStore(tmp_path / "bundles"),
        presets,
    )

    with pytest.raises(KeyError):
        service.save(name="Broken", preset_ids=["missing"])
