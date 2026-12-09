from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
import re


class WebTextCollector:
    """Collect main web-page text as Markdown using Trafilatura."""

    def __init__(self, output_root: Path) -> None:
        self.output_root = output_root
        self.output_root.mkdir(parents=True, exist_ok=True)

    def collect(self, url: str, filename: str | None = None) -> Path:
        try:
            from trafilatura import extract, fetch_url
        except ImportError as exc:
            raise RuntimeError(
                "Web text collection dependencies are missing. "
                "Install them with: pip install -r requirements-ui.txt"
            ) from exc

        downloaded = fetch_url(url)
        if downloaded is None:
            raise RuntimeError(f"Failed to download URL: {url}")

        text = extract(
            downloaded,
            url=url,
            output_format="markdown",
            include_links=True,
            favor_precision=True,
        )
        if not text or not text.strip():
            raise RuntimeError(f"No main text could be extracted from: {url}")

        stem = filename.strip() if filename else self._slug(url)
        if not stem.endswith(".md"):
            stem += ".md"
        target = self.output_root / stem

        header = (
            "---\n"
            f"source_url: {url}\n"
            f"collected_at: {datetime.now(UTC).isoformat()}\n"
            "---\n\n"
        )
        target.write_text(header + text.strip() + "\n", encoding="utf-8")
        return target

    @staticmethod
    def _slug(value: str) -> str:
        text = re.sub(r"[^0-9A-Za-z_-]+", "_", value).strip("_")
        return text[:100] or "collected"
