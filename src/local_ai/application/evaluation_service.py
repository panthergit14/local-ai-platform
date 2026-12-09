from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
import json

from local_ai.domain.ports import SemanticFilterPort
from local_ai.infrastructure.image_utils import IMAGE_SUFFIXES


class GeneratedImageEvaluationService:
    """Score generated images against a text prompt and persist an audit manifest."""

    def __init__(
        self,
        scorer: SemanticFilterPort,
        threshold: float,
        output_root: Path,
    ) -> None:
        self.scorer = scorer
        self.threshold = threshold
        self.output_root = output_root

    def evaluate_folder(
        self,
        folder: Path,
        prompt: str,
        manifest_name: str | None = None,
    ) -> tuple[list[dict], Path]:
        self.output_root.mkdir(parents=True, exist_ok=True)
        safe_name = manifest_name or folder.name or "evaluation"
        manifest = self.output_root / f"{safe_name}.jsonl"
        records: list[dict] = []

        for image in sorted(folder.rglob("*")):
            if not image.is_file() or image.suffix.lower() not in IMAGE_SUFFIXES:
                continue
            score = self.scorer.score(image, prompt)
            record = {
                "image_path": str(image),
                "prompt": prompt,
                "semantic_score": score,
                "threshold": self.threshold,
                "passed": score >= self.threshold,
                "evaluated_at": datetime.now(UTC).isoformat(),
            }
            records.append(record)

        with manifest.open("w", encoding="utf-8") as handle:
            for record in records:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")

        return records, manifest
