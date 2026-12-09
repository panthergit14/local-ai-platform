from pathlib import Path

from local_ai.infrastructure.feedback_store import FeedbackStore


def test_feedback_store_counts_decisions(tmp_path: Path) -> None:
    store = FeedbackStore(tmp_path / "feedback.sqlite3")
    store.add(Path("a.png"), decision="approved", collection="demo")
    store.add(Path("b.png"), decision="rejected", collection="demo")
    store.add(Path("c.png"), decision="approved", collection="demo")

    stats = store.stats()

    assert stats["approved"] == 2
    assert stats["rejected"] == 1
