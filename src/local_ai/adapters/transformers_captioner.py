from __future__ import annotations

from pathlib import Path

from PIL import Image


class TransformersCaptioner:
    """Image caption adapter using current Hugging Face Transformers APIs."""

    def __init__(self, model: str, device: int | None = None) -> None:
        try:
            import torch
            from transformers import AutoModelForImageTextToText, AutoProcessor
        except ImportError as exc:
            raise RuntimeError(
                "Transformers dependencies are missing. "
                "Install them with: pip install -r requirements-ml.txt"
            ) from exc

        if device is None:
            target_device = "cuda:0" if torch.cuda.is_available() else "cpu"
        elif device < 0:
            target_device = "cpu"
        else:
            target_device = f"cuda:{device}"

        self.device = target_device
        self.processor = AutoProcessor.from_pretrained(model)
        self.model = AutoModelForImageTextToText.from_pretrained(model)
        self.model.to(self.device)
        self.model.eval()

    def caption(self, image_path: Path) -> str:
        """Generate a single natural-language caption."""
        with Image.open(image_path) as source:
            image = source.convert("RGB")
            inputs = self.processor(images=image, return_tensors="pt")

        inputs = {
            key: value.to(self.device)
            for key, value in inputs.items()
        }
        output = self.model.generate(**inputs, max_new_tokens=64)
        captions = self.processor.batch_decode(output, skip_special_tokens=True)
        return captions[0].strip() if captions else ""
