from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
import json
import shutil
import time

from local_ai.application.ranking_service import CompositeRankingService
from local_ai.domain.ports import ImageGeneratorPort
from local_ai.infrastructure.image_utils import IMAGE_SUFFIXES


class BestOfNService:
    """Generate N candidates, rank them, and copy top-k into review."""

    def __init__(
        self,
        generator: ImageGeneratorPort,
        ranking: CompositeRankingService,
        evaluation_root: Path,
        review_root: Path,
    ) -> None:
        self.generator = generator
        self.ranking = ranking
        self.evaluation_root = evaluation_root
        self.review_root = review_root

    def run(
        self,
        workflow_path: Path,
        output_folder: Path,
        prompt: str,
        count: int,
        top_k: int,
        required_tags: list[str] | None = None,
        timeout_seconds: float = 300.0,
        poll_seconds: float = 1.0,
        settle_seconds: float = 2.0,
    ) -> tuple[list[dict], Path, Path]:
        if count <= 0:
            raise ValueError("count must be positive.")
        if top_k <= 0:
            raise ValueError("top_k must be positive.")

        payload = json.loads(workflow_path.read_text(encoding="utf-8"))
        workflow = payload.get("prompt", payload) if isinstance(payload, dict) else payload
        return self.run_workflows(
            [workflow for _ in range(count)],
            output_folder=output_folder,
            prompt=prompt,
            top_k=top_k,
            required_tags=required_tags,
            timeout_seconds=timeout_seconds,
            poll_seconds=poll_seconds,
            settle_seconds=settle_seconds,
        )

    def run_workflows(
        self,
        workflows: list[dict],
        output_folder: Path,
        prompt: str,
        top_k: int,
        required_tags: list[str] | None = None,
        timeout_seconds: float = 300.0,
        poll_seconds: float = 1.0,
        settle_seconds: float = 2.0,
    ) -> tuple[list[dict], Path, Path]:
        if not workflows:
            raise ValueError("workflows must not be empty.")
        if top_k <= 0:
            raise ValueError("top_k must be positive.")

        generated: list[Path] = []
        seen = self._images(output_folder)

        for workflow in workflows:
            self.generator.submit(workflow)
            image = self._wait_for_new_image(
                output_folder,
                seen,
                timeout_seconds,
                poll_seconds,
                settle_seconds,
            )
            generated.append(image)
            seen.add(image)

        ranked = self.ranking.rank(generated, prompt, required_tags)
        selected_count = min(top_k, len(ranked))
        timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        review_folder = self.review_root / f"generated_{timestamp}"
        review_folder.mkdir(parents=True, exist_ok=True)

        for index, record in enumerate(ranked):
            selected = index < selected_count
            record["selected"] = selected
            if selected:
                source = Path(record["image_path"])
                target = review_folder / source.name
                shutil.copy2(source, target)
                target.with_suffix(".txt").write_text(
                    ", ".join(record.get("tags", [])),
                    encoding="utf-8",
                )
                record["review_path"] = str(target)

        self.evaluation_root.mkdir(parents=True, exist_ok=True)
        manifest = self.evaluation_root / f"best_of_{timestamp}.jsonl"
        with manifest.open("w", encoding="utf-8") as handle:
            for record in ranked:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")

        return ranked, manifest, review_folder

    def _wait_for_new_image(
        self,
        folder: Path,
        seen: set[Path],
        timeout_seconds: float,
        poll_seconds: float,
        settle_seconds: float,
    ) -> Path:
        deadline = time.monotonic() + timeout_seconds
        first_seen_at: dict[Path, float] = {}

        while time.monotonic() < deadline:
            current = self._images(folder)
            new_images = current - seen

            for image in new_images:
                first_seen_at.setdefault(image, time.monotonic())

            settled = [
                image
                for image in new_images
                if time.monotonic() - first_seen_at[image] >= settle_seconds
            ]
            if settled:
                return max(settled, key=lambda path: path.stat().st_mtime)

            time.sleep(poll_seconds)

        raise TimeoutError(
            f"No new generated image detected in {folder} "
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
