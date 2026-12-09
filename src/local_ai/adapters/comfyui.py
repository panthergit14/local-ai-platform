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

    def object_info(self, node_class: str | None = None) -> dict:
        """Return live node metadata from ComfyUI."""
        suffix = f"/{node_class}" if node_class else ""
        response = requests.get(
            f"{self.base_url}/object_info{suffix}",
            timeout=30,
        )
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise RuntimeError("ComfyUI /object_info returned a non-object payload.")
        return payload

    def submit(self, workflow: dict) -> dict:
        payload = workflow if "prompt" in workflow else {"prompt": workflow}
        response = requests.post(
            f"{self.base_url}/prompt",
            json=payload,
            timeout=60,
        )
        response.raise_for_status()
        return response.json()
