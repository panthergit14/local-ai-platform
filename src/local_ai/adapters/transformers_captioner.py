from __future__ import annotations

from pathlib import Path


class TransformersCaptioner:
    """Image-to-text caption adapter using Hugging Face Transformers."""

    def __init__(self, model: str, device: int | None = None) -> None:
        try:
            from transformers import pipeline
        except ImportError as exc:
            raise RuntimeError(
                "Transformers dependencies are missing. "
                "Install them with: pip install -r requirements-ml.txt"
            ) from exc

        kwargs = {"task": "image-to-text", "model": model}
        if device is not None:
            kwargs["device"] = device
        self.pipeline = pipeline(**kwargs)

    def caption(self, image_path: Path) -> str:
        """Generate a single natural-language caption."""
        output = self.pipeline(str(image_path))
        if not output:
            return ""
        first = output[0]
        return str(first.get("generated_text", "")).strip()
