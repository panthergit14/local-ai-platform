from __future__ import annotations

import json
import time
from pathlib import Path

from local_ai.application.evaluation_service import GeneratedImageEvaluationService
from local_ai.domain.ports import ImageGeneratorPort
from local_ai.infrastructure.image_utils import IMAGE_SUFFIXES


class GenerateEvaluateService:
    """Submit a ComfyUI workflow, detect new local images, then evaluate them."""

    def __init__(
        self,
        generator: ImageGeneratorPort,
        evaluator: GeneratedImageEvaluationService,
    ) -> None:
        self.generator = generator
        self.evaluator = evaluator

    def run(
        self,
        workflow_path: Path,
        output_folder: Path,
        prompt: str,
        timeout_seconds: float = 300.0,
        poll_seconds: float = 1.0,
        settle_seconds: float = 2.0,
    ) -> tuple[dict, list[dict], Path]:
        workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
        before = self._images(output_folder)

        submit_result = self.generator.submit(workflow)

        deadline = time.monotonic() + timeout_seconds
        last_change = time.monotonic()
        previous_new: set[Path] = set()

        while time.monotonic() < deadline:
            current = self._images(output_folder)
            new_images = current - before

            if new_images != previous_new:
                previous_new = set(new_images)
                last_change = time.monotonic()

            if new_images and time.monotonic() - last_change >= settle_seconds:
                records, manifest = self.evaluator.evaluate_paths(
                    sorted(new_images),
                    prompt,
                    manifest_name=f"generation_{int(time.time())}",
                )
                return submit_result, records, manifest

            time.sleep(poll_seconds)

        raise TimeoutError(
            f"No settled new images detected in {output_folder} "
            f"within {timeout_seconds} seconds."
        )

    @staticmethod
    def _images(folder: Path) -> set[Path]:
        if not folder.exists():
            return set()
        return {
            path
            for path in folder.rglob("*")
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
        }
