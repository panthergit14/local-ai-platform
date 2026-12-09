from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
import sqlite3
import uuid

from local_ai.domain.models import TrainingRequest


class TrainingRunRegistry:
    """Persist local training run state in SQLite."""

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
                CREATE TABLE IF NOT EXISTS training_runs (
                    run_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    started_at TEXT,
                    finished_at TEXT,
                    dataset_config TEXT NOT NULL,
                    base_model TEXT,
                    output_dir TEXT NOT NULL,
                    output_name TEXT NOT NULL,
                    trainer TEXT NOT NULL,
                    exit_code INTEGER,
                    notes TEXT
                )
                """
            )

    def create(self, request: TrainingRequest, trainer: str) -> str:
        run_id = uuid.uuid4().hex[:12]
        now = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO training_runs(
                    run_id, status, created_at, dataset_config, base_model,
                    output_dir, output_name, trainer
                ) VALUES (?, 'queued', ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    now,
                    str(request.dataset_config),
                    request.base_model,
                    str(request.output_dir),
                    request.output_name,
                    trainer,
                ),
            )
        return run_id

    def mark_running(self, run_id: str) -> None:
        self._update(
            run_id,
            status="running",
            started_at=datetime.now(UTC).isoformat(),
        )

    def finish(self, run_id: str, exit_code: int, notes: str | None = None) -> None:
        self._update(
            run_id,
            status="succeeded" if exit_code == 0 else "failed",
            finished_at=datetime.now(UTC).isoformat(),
            exit_code=exit_code,
            notes=notes,
        )

    def fail(self, run_id: str, notes: str) -> None:
        self._update(
            run_id,
            status="failed",
            finished_at=datetime.now(UTC).isoformat(),
            notes=notes,
        )

    def list(self, limit: int = 20) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT * FROM training_runs
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get(self, run_id: str) -> dict | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM training_runs WHERE run_id = ?",
                (run_id,),
            ).fetchone()
        return dict(row) if row else None

    def _update(self, run_id: str, **fields) -> None:
        if not fields:
            return
        columns = ", ".join(f"{key} = ?" for key in fields)
        values = list(fields.values()) + [run_id]
        with self._connect() as connection:
            connection.execute(
                f"UPDATE training_runs SET {columns} WHERE run_id = ?",
                values,
            )
