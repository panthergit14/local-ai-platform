from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
import json
import re
import uuid


def _slug(value: str) -> str:
    text = re.sub(r"[^0-9A-Za-z_-]+", "_", value.strip()).strip("_")
    return text.lower() or uuid.uuid4().hex[:8]


class GenerationPresetStore:
    """Persist reusable generation presets as editable JSON files."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def list(self) -> list[dict]:
        presets: list[dict] = []
        for path in sorted(self.root.glob("*.json")):
            try:
                presets.append(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):
                continue
        presets.sort(key=lambda item: str(item.get("name", "")).lower())
        return presets

    def get(self, preset_id: str) -> dict | None:
        path = self.root / f"{preset_id}.json"
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def upsert(
        self,
        *,
        name: str,
        preset_id: str | None = None,
        **fields,
    ) -> dict:
        if not name.strip():
            raise ValueError("Preset name is required.")

        now = datetime.now(UTC).isoformat()
        if preset_id:
            existing = self.get(preset_id) or {}
            created_at = existing.get("created_at", now)
        else:
            preset_id = self._unique_id(_slug(name))
            created_at = now

        preset = {
            "preset_id": preset_id,
            "name": name.strip(),
            **fields,
            "created_at": created_at,
            "updated_at": now,
        }
        (self.root / f"{preset_id}.json").write_text(
            json.dumps(preset, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return preset

    def _unique_id(self, base: str) -> str:
        candidate = base
        index = 2
        while (self.root / f"{candidate}.json").exists():
            candidate = f"{base}_{index}"
            index += 1
        return candidate
