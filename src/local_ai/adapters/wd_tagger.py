from __future__ import annotations

from pathlib import Path

from PIL import Image


_KAOMOJIS = {
    "0_0", "(o)_(o)", "+_+", "+_-", "._.", "<o>_<o>", "<|>_<|>", "=_=",
    ">_<", "3_3", "6_9", ">_o", "@_@", "^_^", "o_o", "u_u", "x_x",
    "|_|", "||_||",
}


class WDTaggerAdapter:
    """Local ONNX adapter for SmilingWolf WD Tagger v3 models.

    CUDAExecutionProvider is preferred when available and folder operations can
    use batched inference. CPUExecutionProvider remains a safe fallback.
    """

    def __init__(
        self,
        model_repo: str,
        general_threshold: float = 0.35,
        character_threshold: float = 0.85,
        device: str = "auto",
        batch_size: int = 16,
    ) -> None:
        try:
            import numpy as np
            import onnxruntime as ort
            import pandas as pd
            from huggingface_hub import hf_hub_download
        except ImportError as exc:
            raise RuntimeError(
                "WD Tagger dependencies are missing. "
                "Install them with: pip install -r requirements-ml.txt"
            ) from exc

        self._np = np
        self.general_threshold = general_threshold
        self.character_threshold = character_threshold
        self.batch_size = max(1, int(batch_size))

        csv_path = hf_hub_download(model_repo, "selected_tags.csv")
        model_path = hf_hub_download(model_repo, "model.onnx")
        dataframe = pd.read_csv(csv_path)

        names = [
            name if name in _KAOMOJIS else name.replace("_", " ")
            for name in dataframe["name"].tolist()
        ]
        self.tag_names = names
        self.general_indexes = list(np.where(dataframe["category"] == 0)[0])
        self.character_indexes = list(np.where(dataframe["category"] == 4)[0])

        if device != "cpu" and hasattr(ort, "preload_dlls"):
            try:
                ort.preload_dlls()
            except Exception:
                pass

        available = ort.get_available_providers()
        if device == "cpu":
            providers = ["CPUExecutionProvider"]
        elif "CUDAExecutionProvider" in available:
            providers = ["CUDAExecutionProvider", "CPUExecutionProvider"]
        else:
            providers = ["CPUExecutionProvider"]

        options = ort.SessionOptions()
        options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        try:
            self.session = ort.InferenceSession(
                model_path,
                sess_options=options,
                providers=providers,
            )
        except Exception:
            if providers == ["CPUExecutionProvider"]:
                raise
            self.session = ort.InferenceSession(
                model_path,
                sess_options=options,
                providers=["CPUExecutionProvider"],
            )
        self.providers = self.session.get_providers()

        _, height, _, _ = self.session.get_inputs()[0].shape
        self.target_size = int(height)
        self.input_name = self.session.get_inputs()[0].name
        self.output_name = self.session.get_outputs()[0].name

    def _prepare(self, source: Image.Image):
        np = self._np
        image = source.convert("RGBA")
        canvas = Image.new("RGBA", image.size, (255, 255, 255, 255))
        canvas.alpha_composite(image)
        image = canvas.convert("RGB")

        width, height = image.size
        side = max(width, height)
        left = (side - width) // 2
        top = (side - height) // 2
        padded = Image.new("RGB", (side, side), (255, 255, 255))
        padded.paste(image, (left, top))

        if side != self.target_size:
            padded = padded.resize(
                (self.target_size, self.target_size),
                Image.Resampling.BICUBIC,
            )

        array = np.asarray(padded, dtype=np.float32)
        array = array[:, :, ::-1]  # RGB -> BGR, matching the reference app.
        return np.expand_dims(array, axis=0)

    def _select_tags(self, predictions) -> list[str]:
        selected: list[tuple[str, float]] = []
        for index in self.character_indexes:
            if predictions[index] > self.character_threshold:
                selected.append((self.tag_names[index], float(predictions[index])))
        for index in self.general_indexes:
            if predictions[index] > self.general_threshold:
                selected.append((self.tag_names[index], float(predictions[index])))

        selected.sort(key=lambda item: item[1], reverse=True)
        return [name for name, _ in selected]

    def tag_many(
        self,
        image_paths: list[Path],
        batch_size: int | None = None,
    ) -> list[list[str]]:
        """Tag many images using batched ONNX inference."""
        if not image_paths:
            return []

        np = self._np
        size = max(1, int(batch_size or self.batch_size))
        results: list[list[str]] = []

        for start in range(0, len(image_paths), size):
            chunk = image_paths[start : start + size]
            prepared = []
            for image_path in chunk:
                with Image.open(image_path) as image:
                    prepared.append(self._prepare(image))

            batch = np.concatenate(prepared, axis=0)
            predictions = self.session.run(
                [self.output_name],
                {self.input_name: batch},
            )[0]
            results.extend(self._select_tags(row) for row in predictions)

        return results

    def tag(self, image_path: Path) -> list[str]:
        """Return character and general tags sorted by confidence."""
        return self.tag_many([image_path], batch_size=1)[0]
