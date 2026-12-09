from __future__ import annotations

import requests

from local_ai.domain.models import ImageCandidate

OPENVERSE_IMAGES_URL = "https://api.openverse.org/v1/images/"


class OpenverseAdapter:
    """Image search adapter preserving provenance fields from Openverse."""

    def __init__(self, timeout_seconds: int = 30, user_agent: str = "local-ai-platform/0.1") -> None:
        self.timeout_seconds = timeout_seconds
        self.user_agent = user_agent

    def search(self, query: str, limit: int) -> list[ImageCandidate]:
        results: list[ImageCandidate] = []
        page = 1

        while len(results) < limit:
            page_size = min(80, limit - len(results))
            response = requests.get(
                OPENVERSE_IMAGES_URL,
                params={"q": query, "page": page, "page_size": page_size},
                headers={"User-Agent": self.user_agent},
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()
            payload = response.json()
            items = payload.get("results", [])
            if not items:
                break

            for item in items:
                image_url = item.get("url")
                if not image_url:
                    continue
                results.append(
                    ImageCandidate(
                        id=str(item.get("id") or ""),
                        query=query,
                        image_url=image_url,
                        landing_page_url=item.get("foreign_landing_url"),
                        title=item.get("title"),
                        creator=item.get("creator"),
                        source=item.get("source"),
                        license=item.get("license"),
                        license_version=item.get("license_version"),
                        license_url=item.get("license_url"),
                        reported_width=item.get("width"),
                        reported_height=item.get("height"),
                    )
                )
                if len(results) >= limit:
                    break

            if not payload.get("next"):
                break
            page += 1

        return results
