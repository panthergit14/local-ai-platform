from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
import json
import os
import tempfile


def _normalize_path(value: str | Path) -> str:
    return Path(value).as_posix()


class MetadataStore:
    """Synchronize mutable dataset state while preserving collection provenance."""

    def __init__(self, metadata_root: Path) -> None:
        self.metadata_root = metadata_root
        self.metadata_root.mkdir(parents=True, exist_ok=True)

    def update(
        self,
        path: Path,
        *,
        new_path: Path | None = None,
        status: str | None = None,
        rejection_reason: str | None = None,
        **fields,
    ) -> int:
        """Update all metadata rows matching the current local path."""
        target = _normalize_path(path)
        changed = 0

        for manifest in sorted(self.metadata_root.glob("*.jsonl")):
            rows = self._read_rows(manifest)
            manifest_changed = False

            for row in rows:
                local_path = row.get("local_path")
                if not local_path or _normalize_path(local_path) != target:
                    continue

                if new_path is not None:
                    row["local_path"] = _normalize_path(new_path)
                if status is not None:
                    row["status"] = status
                row["rejection_reason"] = rejection_reason
                row.update(fields)
                row["last_updated_at"] = datetime.now(UTC).isoformat()
                changed += 1
                manifest_changed = True

            if manifest_changed:
                self._write_rows_atomic(manifest, rows)

        return changed

    def get(self, path: Path) -> dict | None:
        """Return the first metadata row matching a local path."""
        target = _normalize_path(path)
        for manifest in sorted(self.metadata_root.glob("*.jsonl")):
            for row in self._read_rows(manifest):
                local_path = row.get("local_path")
                if local_path and _normalize_path(local_path) == target:
                    return row
        return None

    @staticmethod
    def _read_rows(path: Path) -> list[dict]:
        rows: list[dict] = []
        if not path.exists():
            return rows

        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rows.append(json.loads(line))
        return rows

    @staticmethod
    def _write_rows_atomic(path: Path, rows: list[dict]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(
            prefix=path.name + ".",
            suffix=".tmp",
            dir=path.parent,
            text=True,
        )
        temp_path = Path(temp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                for row in rows:
                    handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            temp_path.replace(path)
        finally:
            temp_path.unlink(missing_ok=True)
