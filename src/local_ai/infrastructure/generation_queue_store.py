from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
import sqlite3
import uuid


class GenerationQueueStore:
    """Persist ordered preset execution items in SQLite."""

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
                CREATE TABLE IF NOT EXISTS generation_queue (
                    queue_item_id TEXT PRIMARY KEY,
                    batch_id TEXT NOT NULL,
                    position INTEGER NOT NULL,
                    preset_id TEXT NOT NULL,
                    preset_name_snapshot TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    started_at TEXT,
                    finished_at TEXT,
                    result_summary TEXT,
                    error TEXT
                )
                """
            )

    def enqueue_many(self, presets: list[dict]) -> tuple[str, list[str]]:
        if not presets:
            raise ValueError("At least one preset is required.")

        batch_id = uuid.uuid4().hex[:12]
        now = datetime.now(UTC).isoformat()
        item_ids: list[str] = []

        with self._connect() as connection:
            current_max = connection.execute(
                "SELECT COALESCE(MAX(position), 0) FROM generation_queue"
            ).fetchone()[0]

            for offset, preset in enumerate(presets, start=1):
                item_id = uuid.uuid4().hex[:12]
                item_ids.append(item_id)
                connection.execute(
                    """
                    INSERT INTO generation_queue(
                        queue_item_id, batch_id, position, preset_id,
                        preset_name_snapshot, status, created_at
                    ) VALUES (?, ?, ?, ?, ?, 'queued', ?)
                    """,
                    (
                        item_id,
                        batch_id,
                        int(current_max) + offset,
                        str(preset["preset_id"]),
                        str(preset.get("name", preset["preset_id"])),
                        now,
                    ),
                )

        return batch_id, item_ids

    def list(self, limit: int = 500) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT * FROM generation_queue
                ORDER BY position ASC, created_at ASC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def queued(self) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT * FROM generation_queue
                WHERE status = 'queued'
                ORDER BY position ASC, created_at ASC
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def mark_running(self, queue_item_id: str) -> None:
        self._update(
            queue_item_id,
            status="running",
            started_at=datetime.now(UTC).isoformat(),
            error=None,
        )

    def mark_succeeded(self, queue_item_id: str, result_summary: str) -> None:
        self._update(
            queue_item_id,
            status="succeeded",
            finished_at=datetime.now(UTC).isoformat(),
            result_summary=result_summary,
            error=None,
        )

    def mark_failed(self, queue_item_id: str, error: str) -> None:
        self._update(
            queue_item_id,
            status="failed",
            finished_at=datetime.now(UTC).isoformat(),
            error=error,
        )

    def clear_completed(self) -> int:
        with self._connect() as connection:
            cursor = connection.execute(
                """
                DELETE FROM generation_queue
                WHERE status IN ('succeeded', 'failed', 'cancelled')
                """
            )
            return int(cursor.rowcount)

    def _update(self, queue_item_id: str, **fields) -> None:
        columns = ", ".join(f"{key} = ?" for key in fields)
        values = list(fields.values()) + [queue_item_id]
        with self._connect() as connection:
            connection.execute(
                f"UPDATE generation_queue SET {columns} WHERE queue_item_id = ?",
                values,
            )
