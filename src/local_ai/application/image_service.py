from __future__ import annotations

import json
from pathlib import Path

from local_ai.domain.ports import ImageGeneratorPort


class ImageService:
    """Application-level ComfyUI workflow submission."""

    def __init__(self, generator: ImageGeneratorPort) -> None:
        self.generator = generator

    def submit_file(self, workflow_path: Path) -> dict:
        with workflow_path.open("r", encoding="utf-8") as handle:
            workflow = json.load(handle)
        return self.generator.submit(workflow)
