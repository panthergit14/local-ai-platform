from __future__ import annotations

from pathlib import Path

from local_ai.adapters.web_text_collector import WebTextCollector


class TextCollectionService:
    """Application service for collecting web pages into the local knowledge base."""

    def __init__(self, collector: WebTextCollector) -> None:
        self.collector = collector

    def collect_urls(self, urls: list[str]) -> list[Path]:
        results: list[Path] = []
        for url in urls:
            cleaned = url.strip()
            if not cleaned:
                continue
            results.append(self.collector.collect(cleaned))
        return results
