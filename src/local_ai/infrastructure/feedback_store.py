from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
import json
import sqlite3


class FeedbackStore:
    """Persist human review outcomes for preference-aware ranking."""

    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self):
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS review_feedback (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    image_path TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    collection TEXT,
                    reviewed_at TEXT NOT NULL,
                    prompt TEXT,
                    semantic_score REAL,
                    composite_score REAL,
                    tags_json TEXT
                )
                """
            )

    def add(
        self,
        image_path: Path,
        decision: str,
        collection: str | None = None,
        prompt: str | None = None,
        semantic_score: float | None = None,
        composite_score: float | None = None,
        tags: list[str] | None = None,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO review_feedback(
                    image_path, decision, collection, reviewed_at, prompt,
                    semantic_score, composite_score, tags_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(image_path),
                    decision,
                    collection,
                    datetime.now(UTC).isoformat(),
                    prompt,
                    semantic_score,
                    composite_score,
                    json.dumps(tags or [], ensure_ascii=False),
                ),
            )

    def list(self, decision: str | None = None, limit: int = 1000) -> list[dict]:
        with self._connect() as connection:
            if decision:
                rows = connection.execute(
                    """
                    SELECT * FROM review_feedback
                    WHERE decision = ?
                    ORDER BY reviewed_at DESC
                    LIMIT ?
                    """,
                    (decision, limit),
                ).fetchall()
            else:
                rows = connection.execute(
                    """
                    SELECT * FROM review_feedback
                    ORDER BY reviewed_at DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["tags"] = json.loads(item.pop("tags_json") or "[]")
            result.append(item)
        return result

    def stats(self) -> dict[str, int]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT decision, COUNT(*) AS count
                FROM review_feedback
                GROUP BY decision
                """
            ).fetchall()
        stats = {"approved": 0, "rejected": 0}
        for row in rows:
            stats[str(row["decision"])] = int(row["count"])
        return stats
