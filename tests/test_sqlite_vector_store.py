from pathlib import Path

from local_ai.domain.models import StoredChunk
from local_ai.infrastructure.sqlite_vector_store import SQLiteVectorStore


def test_store_returns_nearest_chunk(tmp_path: Path) -> None:
    store = SQLiteVectorStore(tmp_path / "rag.sqlite3")
    store.replace_source(
        "test.md",
        [
            StoredChunk("test.md", 0, "alpha", [1.0, 0.0]),
            StoredChunk("test.md", 1, "beta", [0.0, 1.0]),
        ],
    )

    hits = store.search([0.9, 0.1], limit=1)

    assert hits[0].content == "alpha"
