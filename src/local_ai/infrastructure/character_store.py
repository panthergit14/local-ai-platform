from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
import json
import re
import shutil
import uuid


def _slug(value: str) -> str:
    text = re.sub(r"[^0-9A-Za-z_-]+", "_", value.strip()).strip("_")
    return text.lower() or uuid.uuid4().hex[:8]


class CharacterProfileStore:
    """Persist generic character profiles and local reference images."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def list(self) -> list[dict]:
        profiles: list[dict] = []
        for path in sorted(self.root.glob("*/profile.json")):
            try:
                profiles.append(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):
                continue
        profiles.sort(key=lambda item: str(item.get("name", "")).lower())
        return profiles

    def get(self, character_id: str) -> dict | None:
        path = self.root / character_id / "profile.json"
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def upsert(
        self,
        *,
        name: str,
        description: str = "",
        generation_prompt: str = "",
        negative_prompt: str = "",
        notes: str = "",
        lora_name: str = "",
        lora_strength_model: float = 1.0,
        lora_strength_clip: float = 1.0,
        character_id: str | None = None,
    ) -> dict:
        if not name.strip():
            raise ValueError("Character name is required.")

        now = datetime.now(UTC).isoformat()
        if character_id:
            existing = self.get(character_id) or {}
            created_at = existing.get("created_at", now)
        else:
            base = _slug(name)
            character_id = self._unique_id(base)
            created_at = now

        folder = self.root / character_id
        references = folder / "references"
        references.mkdir(parents=True, exist_ok=True)

        profile = {
            "character_id": character_id,
            "name": name.strip(),
            "description": description.strip(),
            "generation_prompt": generation_prompt.strip(),
            "negative_prompt": negative_prompt.strip(),
            "notes": notes.strip(),
            "lora_name": lora_name.strip(),
            "lora_strength_model": float(lora_strength_model),
            "lora_strength_clip": float(lora_strength_clip),
            "created_at": created_at,
            "updated_at": now,
            "reference_images": self.reference_images(character_id),
        }
        (folder / "profile.json").write_text(
            json.dumps(profile, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return profile

    def add_references(
        self,
        character_id: str,
        source_paths: list[str | Path],
    ) -> list[str]:
        profile = self.get(character_id)
        if profile is None:
            raise KeyError(f"Unknown character: {character_id}")

        destination = self.root / character_id / "references"
        destination.mkdir(parents=True, exist_ok=True)

        for source_value in source_paths:
            source = Path(source_value)
            if not source.exists() or not source.is_file():
                continue
            suffix = source.suffix.lower() or ".png"
            index = len(list(destination.iterdir())) + 1
            target = destination / f"{index:03d}{suffix}"
            while target.exists():
                index += 1
                target = destination / f"{index:03d}{suffix}"
            shutil.copy2(source, target)

        profile["reference_images"] = self.reference_images(character_id)
        profile["updated_at"] = datetime.now(UTC).isoformat()
        (self.root / character_id / "profile.json").write_text(
            json.dumps(profile, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return profile["reference_images"]

    def reference_images(self, character_id: str) -> list[str]:
        folder = self.root / character_id / "references"
        if not folder.exists():
            return []
        return [
            str(path)
            for path in sorted(folder.iterdir())
            if path.is_file()
        ]

    def _unique_id(self, base: str) -> str:
        candidate = base
        index = 2
        while (self.root / candidate).exists():
            candidate = f"{base}_{index}"
            index += 1
        return candidate
