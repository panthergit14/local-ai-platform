from __future__ import annotations

from pathlib import Path
import os

import yaml


class ConfigError(RuntimeError):
    """Raised when configuration cannot be loaded."""


def load_config(path: str | Path = "config.yaml") -> dict:
    """Load local config, falling back to config.example.yaml."""
    requested = Path(path)
    source = requested if requested.exists() else Path("config.example.yaml")
    if not source.exists():
        raise ConfigError("Neither config.yaml nor config.example.yaml exists.")

    try:
        with source.open("r", encoding="utf-8") as handle:
            config = yaml.safe_load(handle) or {}
    except (OSError, yaml.YAMLError) as exc:
        raise ConfigError(f"Failed to load configuration: {exc}") from exc

    config.setdefault("writer", {})
    config.setdefault("image", {})

    config["writer"]["base_url"] = os.getenv(
        "OLLAMA_BASE_URL",
        config["writer"].get("base_url", "http://127.0.0.1:11434"),
    )
    config["image"]["base_url"] = os.getenv(
        "COMFYUI_BASE_URL",
        config["image"].get("base_url", "http://127.0.0.1:8188"),
    )
    return config
