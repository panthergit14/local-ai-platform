from pathlib import Path

from PIL import Image

from local_ai.application.evaluation_service import GeneratedImageEvaluationService


class FakeScorer:
    def score(self, image_path: Path, text: str) -> float:
        return 0.75 if "good" in image_path.name else 0.25


def test_generated_image_evaluation_writes_manifest(tmp_path: Path) -> None:
    folder = tmp_path / "generated"
    folder.mkdir()
    Image.new("RGB", (8, 8), "white").save(folder / "good.png")
    Image.new("RGB", (8, 8), "black").save(folder / "bad.png")

    service = GeneratedImageEvaluationService(
        scorer=FakeScorer(),
        threshold=0.5,
        output_root=tmp_path / "evaluations",
    )
    records, manifest = service.evaluate_folder(folder, "test prompt")

    assert len(records) == 2
    assert sum(1 for record in records if record["passed"]) == 1
    assert manifest.exists()
