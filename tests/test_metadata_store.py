import json
from pathlib import Path

from local_ai.infrastructure.metadata_store import MetadataStore


def test_metadata_path_and_status_update(tmp_path: Path) -> None:
    root = tmp_path / "metadata"
    root.mkdir()
    manifest = root / "sample.jsonl"
    manifest.write_text(
        json.dumps({"local_path": "datasets/raw/a.png", "status": "raw"}) + "\n",
        encoding="utf-8",
    )

    store = MetadataStore(root)
    changed = store.update(
        Path("datasets/raw/a.png"),
        new_path=Path("datasets/review/a.png"),
        status="review",
    )

    assert changed == 1
    row = json.loads(manifest.read_text(encoding="utf-8"))
    assert row["local_path"] == "datasets/review/a.png"
    assert row["status"] == "review"
