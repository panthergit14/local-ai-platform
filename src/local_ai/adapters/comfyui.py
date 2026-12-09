from __future__ import annotations

import requests


class ComfyUIAdapter:
    """HTTP adapter for a local ComfyUI server."""

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def health(self) -> bool:
        try:
            response = requests.get(f"{self.base_url}/system_stats", timeout=5)
            return response.ok
        except requests.RequestException:
            return False

    def submit(self, workflow: dict) -> dict:
        payload = workflow if "prompt" in workflow else {"prompt": workflow}
        response = requests.post(
            f"{self.base_url}/prompt",
            json=payload,
            timeout=60,
        )
        response.raise_for_status()
        return response.json()
