from __future__ import annotations

from contextlib import nullcontext
from pathlib import Path

from PIL import Image


class TransformersCaptioner:
    """Image caption adapter using current Hugging Face Transformers APIs.

    CUDA inference supports batched generation and autocast while keeping a CPU
    fallback for environments without an NVIDIA accelerator.
    """

    def __init__(
        self,
        model: str,
        device: int | None = None,
        batch_size: int = 8,
        dtype: str = "bfloat16",
    ) -> None:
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

        self._torch = torch
        self.device = target_device
        self.batch_size = max(1, int(batch_size))
        self.autocast_dtype = None

        if target_device.startswith("cuda"):
            if dtype == "bfloat16" and torch.cuda.is_bf16_supported():
                self.autocast_dtype = torch.bfloat16
            elif dtype in {"float16", "fp16"}:
                self.autocast_dtype = torch.float16

            try:
                torch.set_float32_matmul_precision("high")
            except (AttributeError, RuntimeError):
                pass
            torch.backends.cuda.matmul.allow_tf32 = True
            torch.backends.cudnn.allow_tf32 = True
            torch.backends.cudnn.benchmark = True

        self.processor = AutoProcessor.from_pretrained(model)
        self.model = AutoModelForImageTextToText.from_pretrained(model)
        self.model.to(self.device)
        self.model.eval()

    def _autocast(self):
        if self.device.startswith("cuda") and self.autocast_dtype is not None:
            return self._torch.autocast(
                device_type="cuda",
                dtype=self.autocast_dtype,
            )
        return nullcontext()

    def caption_many(
        self,
        image_paths: list[Path],
        batch_size: int | None = None,
    ) -> list[str]:
        """Generate captions for many images in GPU batches."""
        if not image_paths:
            return []

        torch = self._torch
        size = max(1, int(batch_size or self.batch_size))
        captions: list[str] = []

        for start in range(0, len(image_paths), size):
            chunk = image_paths[start : start + size]
            images = []
            for image_path in chunk:
                with Image.open(image_path) as source:
                    images.append(source.convert("RGB").copy())

            inputs = self.processor(
                images=images,
                return_tensors="pt",
                padding=True,
            )
            inputs = {
                key: value.to(self.device, non_blocking=True)
                for key, value in inputs.items()
            }

            with torch.inference_mode(), self._autocast():
                output = self.model.generate(**inputs, max_new_tokens=64)

            decoded = self.processor.batch_decode(
                output,
                skip_special_tokens=True,
            )
            captions.extend(text.strip() for text in decoded)

        return captions

    def caption(self, image_path: Path) -> str:
        """Generate a single natural-language caption."""
        captions = self.caption_many([image_path], batch_size=1)
        return captions[0] if captions else ""
