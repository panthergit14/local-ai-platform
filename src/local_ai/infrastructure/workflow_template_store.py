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


class WorkflowTemplateStore:
    """Persist ComfyUI API workflows and their input bindings."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def list(self) -> list[dict]:
        templates: list[dict] = []
        for path in sorted(self.root.glob("*/template.json")):
            try:
                templates.append(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):
                continue
        templates.sort(key=lambda item: str(item.get("name", "")).lower())
        return templates

    def get(self, template_id: str) -> dict | None:
        path = self.root / template_id / "template.json"
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def workflow(self, template_id: str) -> dict:
        path = self.root / template_id / "workflow_api.json"
        if not path.exists():
            raise FileNotFoundError(f"Workflow not found for template: {template_id}")
        return json.loads(path.read_text(encoding="utf-8"))

    def upsert(
        self,
        *,
        name: str,
        workflow_path: Path,
        bindings: dict,
        template_id: str | None = None,
    ) -> dict:
        if not name.strip():
            raise ValueError("Template name is required.")
        if not workflow_path.exists():
            raise FileNotFoundError(workflow_path)

        now = datetime.now(UTC).isoformat()
        if template_id:
            existing = self.get(template_id) or {}
            created_at = existing.get("created_at", now)
        else:
            template_id = self._unique_id(_slug(name))
            created_at = now

        folder = self.root / template_id
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copy2(workflow_path, folder / "workflow_api.json")

        template = {
            "template_id": template_id,
            "name": name.strip(),
            "source_workflow": str(workflow_path),
            "bindings": bindings,
            "created_at": created_at,
            "updated_at": now,
        }
        (folder / "template.json").write_text(
            json.dumps(template, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return template

    def _unique_id(self, base: str) -> str:
        candidate = base
        index = 2
        while (self.root / candidate).exists():
            candidate = f"{base}_{index}"
            index += 1
        return candidate
