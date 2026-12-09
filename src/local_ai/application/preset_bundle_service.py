from __future__ import annotations

from local_ai.infrastructure.generation_preset_store import GenerationPresetStore
from local_ai.infrastructure.preset_bundle_store import PresetBundleStore


class PresetBundleService:
    """Validate and resolve reusable ordered Generation Preset bundles."""

    def __init__(
        self,
        bundles: PresetBundleStore,
        presets: GenerationPresetStore,
    ) -> None:
        self.bundles = bundles
        self.presets = presets

    def save(
        self,
        *,
        name: str,
        preset_ids: list[str],
        description: str = "",
        category: str = "",
        tags: list[str] | None = None,
        bundle_id: str | None = None,
    ) -> dict:
        self._validate_presets(preset_ids)
        return self.bundles.upsert(
            bundle_id=bundle_id,
            name=name,
            description=description,
            category=category,
            tags=tags,
            preset_ids=preset_ids,
        )

    def resolve(self, bundle_id: str) -> tuple[dict, list[dict]]:
        bundle = self.bundles.get(bundle_id)
        if bundle is None:
            raise KeyError(f"Unknown bundle: {bundle_id}")

        preset_ids = [str(value) for value in bundle.get("preset_ids", [])]
        self._validate_presets(preset_ids)
        presets = [self.presets.get(preset_id) for preset_id in preset_ids]
        return bundle, [preset for preset in presets if preset is not None]

    def _validate_presets(self, preset_ids: list[str]) -> None:
        if not preset_ids:
            raise ValueError("At least one preset is required.")

        missing = [
            preset_id
            for preset_id in preset_ids
            if self.presets.get(str(preset_id)) is None
        ]
        if missing:
            raise KeyError(
                "Bundle contains missing presets: " + ", ".join(missing)
            )
