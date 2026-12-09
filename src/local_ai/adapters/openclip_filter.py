from __future__ import annotations

from pathlib import Path

from PIL import Image


class OpenCLIPSemanticFilter:
    """Semantic similarity adapter backed by OpenCLIP.

    Heavy ML imports are intentionally delayed until the adapter is constructed.
    """

    def __init__(
        self,
        model_name: str = "ViT-B-32",
        pretrained: str = "laion2b_s34b_b79k",
        device: str = "auto",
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

        self.model, _, self.preprocess = open_clip.create_model_and_transforms(
            model_name,
            pretrained=pretrained,
            device=device,
        )
        self.model.eval()
        self.tokenizer = open_clip.get_tokenizer(model_name)

    def image_embedding(self, image_path: Path) -> list[float]:
        """Return a normalized OpenCLIP image embedding."""
        torch = self._torch
        with Image.open(image_path) as source:
            image = self.preprocess(source.convert("RGB")).unsqueeze(0).to(self.device)
        with torch.no_grad():
            features = self.model.encode_image(image, normalize=True)
        return features[0].detach().cpu().tolist()

    def score(self, image_path: Path, text: str) -> float:
        """Return cosine similarity mapped from [-1, 1] to [0, 1]."""
        torch = self._torch

        image_features = torch.tensor(
            [self.image_embedding(image_path)],
            device=self.device,
        )
        tokens = self.tokenizer([text]).to(self.device)

        with torch.no_grad():
            text_features = self.model.encode_text(tokens, normalize=True)
            cosine = float((image_features @ text_features.T).item())

        return max(0.0, min(1.0, (cosine + 1.0) / 2.0))
