import json
from pathlib import Path

from PIL import Image

from local_ai.application.manual_review_service import ManualReviewService
from local_ai.infrastructure.feedback_store import FeedbackStore
from local_ai.infrastructure.metadata_store import MetadataStore


def test_approve_moves_to_gold_and_syncs_metadata(tmp_path: Path) -> None:
    review = tmp_path / "datasets" / "review" / "sample"
    review.mkdir(parents=True)
    image = review / "a.png"
    Image.new("RGB", (8, 8), "white").save(image)
    image.with_suffix(".txt").write_text("old", encoding="utf-8")

    metadata_root = tmp_path / "metadata"
    metadata_root.mkdir()
    manifest = metadata_root / "sample.jsonl"
    manifest.write_text(
        json.dumps({"local_path": str(image), "status": "review"}) + "\n",
        encoding="utf-8",
    )

    service = ManualReviewService(
        gold_root=tmp_path / "datasets" / "gold",
        rejected_root=tmp_path / "datasets" / "rejected",
        metadata=MetadataStore(metadata_root),
        feedback=FeedbackStore(tmp_path / "feedback.sqlite3"),
    )
    target = service.approve(image, caption="approved caption")

    assert target.exists()
    assert target.with_suffix(".txt").read_text(encoding="utf-8") == "approved caption"
    row = json.loads(manifest.read_text(encoding="utf-8"))
    assert row["status"] == "gold"
    assert row["local_path"] == target.as_posix()
    feedback = FeedbackStore(tmp_path / "feedback.sqlite3").stats()
    assert feedback["approved"] == 1
