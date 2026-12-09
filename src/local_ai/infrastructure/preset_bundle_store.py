from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
import json
import re
import uuid


def _slug(value: str) -> str:
    text = re.sub(r"[^0-9A-Za-z_-]+", "_", value.strip()).strip("_")
    return text.lower() or uuid.uuid4().hex[:8]


class PresetBundleStore:
    """Persist reusable ordered groups of Generation Presets."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def list(self) -> list[dict]:
        bundles: list[dict] = []
        for path in sorted(self.root.glob("*.json")):
            try:
                bundles.append(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):
                continue
        bundles.sort(key=lambda item: str(item.get("name", "")).lower())
        return bundles

    def get(self, bundle_id: str) -> dict | None:
        path = self.root / f"{bundle_id}.json"
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def upsert(
        self,
        *,
        name: str,
        preset_ids: list[str],
        description: str = "",
        category: str = "",
        tags: list[str] | None = None,
        bundle_id: str | None = None,
    ) -> dict:
        if not name.strip():
            raise ValueError("Bundle name is required.")
        if not preset_ids:
            raise ValueError("At least one preset is required.")

        now = datetime.now(UTC).isoformat()
        if bundle_id:
            existing = self.get(bundle_id) or {}
            created_at = existing.get("created_at", now)
        else:
            bundle_id = self._unique_id(_slug(name))
            created_at = now

        bundle = {
            "bundle_id": bundle_id,
            "name": name.strip(),
            "description": description.strip(),
            "category": category.strip(),
            "tags": sorted({tag.strip() for tag in (tags or []) if tag.strip()}),
            "preset_ids": [str(preset_id) for preset_id in preset_ids],
            "created_at": created_at,
            "updated_at": now,
        }
        (self.root / f"{bundle_id}.json").write_text(
            json.dumps(bundle, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return bundle

    def _unique_id(self, base: str) -> str:
        candidate = base
        index = 2
        while (self.root / f"{candidate}.json").exists():
            candidate = f"{base}_{index}"
            index += 1
        return candidate
