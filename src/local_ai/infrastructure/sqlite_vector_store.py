from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import json
import math
import sqlite3

from local_ai.domain.models import StoredChunk


class SQLiteVectorStore:
    """Small local vector store backed by SQLite and cosine search in Python.

    This intentionally favors transparency and zero extra services over
    million-scale retrieval performance.
    """

    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self):
        return sqlite3.connect(self.database_path)

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS chunks (
                    source TEXT NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    embedding TEXT NOT NULL,
                    PRIMARY KEY (source, chunk_index)
                )
                """
            )

    def replace_source(self, source: str, chunks: list[StoredChunk]) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM chunks WHERE source = ?", (source,))
            connection.executemany(
                """
                INSERT INTO chunks(source, chunk_index, content, embedding)
                VALUES (?, ?, ?, ?)
                """,
                [
                    (
                        chunk.source,
                        chunk.chunk_index,
                        chunk.content,
                        json.dumps(chunk.embedding),
                    )
                    for chunk in chunks
                ],
            )

    def search(
        self,
        query_embedding: list[float],
        limit: int,
    ) -> list[StoredChunk]:
        if limit <= 0:
            return []

        with self._connect() as connection:
            rows = connection.execute(
                "SELECT source, chunk_index, content, embedding FROM chunks"
            ).fetchall()

        scored: list[StoredChunk] = []
        for source, chunk_index, content, embedding_json in rows:
            embedding = json.loads(embedding_json)
            score = _cosine(query_embedding, embedding)
            scored.append(
                StoredChunk(
                    source=source,
                    chunk_index=int(chunk_index),
                    content=content,
                    embedding=embedding,
                    score=score,
                )
            )

        scored.sort(key=lambda chunk: chunk.score or -1.0, reverse=True)
        return scored[:limit]

    def count(self) -> int:
        with self._connect() as connection:
            row = connection.execute("SELECT COUNT(*) FROM chunks").fetchone()
        return int(row[0])


def _cosine(left: list[float], right: list[float]) -> float:
    if len(left) != len(right) or not left:
        return 0.0

    dot = sum(a * b for a, b in zip(left, right))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if left_norm == 0.0 or right_norm == 0.0:
        return 0.0
    return dot / (left_norm * right_norm)
