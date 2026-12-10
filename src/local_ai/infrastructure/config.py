from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import os

import yaml


class ConfigError(RuntimeError):
    """Raised when configuration cannot be loaded."""


def _read_yaml(path: Path) -> dict:
    try:
        with path.open("r", encoding="utf-8") as handle:
            return yaml.safe_load(handle) or {}
    except (OSError, yaml.YAMLError) as exc:
        raise ConfigError(f"Failed to load configuration: {exc}") from exc


def _deep_merge(defaults: dict, overrides: dict) -> dict:
    merged = deepcopy(defaults)
    for key, value in overrides.items():
        if (
            key in merged
            and isinstance(merged[key], dict)
            and isinstance(value, dict)
        ):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_config(path: str | Path = "config.yaml") -> dict:
    """Load config with config.example.yaml as forward-compatible defaults.

    Local config values always win, while newly introduced nested defaults are
    inherited automatically when an older config.yaml omits them.
    """
    requested = Path(path)
    example = Path("config.example.yaml")

    if not requested.exists() and not example.exists():
        raise ConfigError("Neither config.yaml nor config.example.yaml exists.")

    defaults = _read_yaml(example) if example.exists() else {}
    overrides = _read_yaml(requested) if requested.exists() else {}
    config = _deep_merge(defaults, overrides)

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


def training_profile_names(config: dict) -> list[str]:
    training = config.get("training", {})
    profiles = training.get("profiles", {})
    return sorted(str(name) for name in profiles)


def training_profile_args(
    config: dict,
    profile: str | None = None,
) -> tuple[str, ...]:
    training = config.get("training", {})
    common = [str(value) for value in training.get("extra_args", [])]
    selected = profile or str(training.get("default_profile", "") or "")
    profiles = training.get("profiles", {})

    if not selected:
        return tuple(common)
    if selected not in profiles:
        raise ConfigError(f"Unknown training profile: {selected}")

    profile_args = [
        str(value)
        for value in profiles[selected].get("extra_args", [])
    ]
    return tuple(common + profile_args)


def training_profile_script(
    config: dict,
    profile: str | None = None,
) -> str:
    training = config.get("training", {})
    selected = profile or str(training.get("default_profile", "") or "")
    profiles = training.get("profiles", {})
    if not selected:
        return "train_network.py"
    if selected not in profiles:
        raise ConfigError(f"Unknown training profile: {selected}")
    return str(profiles[selected].get("script", "train_network.py"))
