from __future__ import annotations

from pathlib import Path

from PIL import Image


class OpenCLIPSemanticFilter:
    """Semantic similarity adapter backed by OpenCLIP.

    Heavy ML imports are intentionally delayed until the adapter is constructed.
    CUDA inference keeps model weights in fp32 while enabling TF32 and batching
    for a high-throughput / high-accuracy balance.
    """

    def __init__(
        self,
        model_name: str = "ViT-B-32",
        pretrained: str = "laion2b_s34b_b79k",
        device: str = "auto",
        batch_size: int = 32,
        enable_tf32: bool = True,
        cudnn_benchmark: bool = True,
    ) -> None:
        try:
            import torch
            import open_clip
        except ImportError as exc:
            raise RuntimeError(
                "OpenCLIP dependencies are missing. "
                "Install them with: pip install -r requirements-ml.txt"
            ) from exc

        self._torch = torch
        self._open_clip = open_clip
        if device == "auto":
            device = "cuda" if torch.cuda.is_available() else "cpu"
        self.device = device
        self.batch_size = max(1, int(batch_size))

        if str(device).startswith("cuda") and torch.cuda.is_available():
            if enable_tf32:
                try:
                    torch.set_float32_matmul_precision("high")
                except (AttributeError, RuntimeError):
                    pass
                torch.backends.cuda.matmul.allow_tf32 = True
                torch.backends.cudnn.allow_tf32 = True
            torch.backends.cudnn.benchmark = bool(cudnn_benchmark)

        self.model, _, self.preprocess = open_clip.create_model_and_transforms(
            model_name,
            pretrained=pretrained,
            device=device,
        )
        self.model.eval()
        self.tokenizer = open_clip.get_tokenizer(model_name)

    def _image_tensor(self, image_path: Path):
        with Image.open(image_path) as source:
            return self.preprocess(source.convert("RGB"))

    def _encode_image_batch(self, image_paths: list[Path]):
        torch = self._torch
        batch = torch.stack(
            [self._image_tensor(path) for path in image_paths]
        ).to(self.device, non_blocking=True)
        with torch.inference_mode():
            return self.model.encode_image(batch, normalize=True)

    def image_embedding(self, image_path: Path) -> list[float]:
        """Return a normalized OpenCLIP image embedding."""
        features = self._encode_image_batch([image_path])
        return features[0].detach().cpu().tolist()

    def score_many(
        self,
        image_paths: list[Path],
        text: str,
        batch_size: int | None = None,
    ) -> list[float]:
        """Score many images against one text prompt using GPU batches."""
        if not image_paths:
            return []

        torch = self._torch
        tokens = self.tokenizer([text]).to(self.device)
        with torch.inference_mode():
            text_features = self.model.encode_text(tokens, normalize=True)

        size = max(1, int(batch_size or self.batch_size))
        scores: list[float] = []
        for start in range(0, len(image_paths), size):
            chunk = image_paths[start : start + size]
            image_features = self._encode_image_batch(chunk)
            cosines = (image_features @ text_features.T).squeeze(1)
            mapped = ((cosines + 1.0) / 2.0).clamp_(0.0, 1.0)
            scores.extend(mapped.detach().cpu().tolist())
        return [float(score) for score in scores]

    def score(self, image_path: Path, text: str) -> float:
        """Return cosine similarity mapped from [-1, 1] to [0, 1]."""
        return self.score_many([image_path], text, batch_size=1)[0]
