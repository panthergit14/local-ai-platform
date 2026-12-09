from __future__ import annotations

from pathlib import Path
from typing import Protocol

from .models import ImageCandidate, TrainingRequest


class ImageSourcePort(Protocol):
    def search(self, query: str, limit: int) -> list[ImageCandidate]:
        """Return candidate images from an external source."""


class WriterPort(Protocol):
    def health(self) -> bool:
        """Return whether the writer backend is reachable."""

    def generate(self, prompt: str, system: str | None = None) -> str:
        """Generate text."""


class ImageGeneratorPort(Protocol):
    def health(self) -> bool:
        """Return whether the image backend is reachable."""

    def submit(self, workflow: dict) -> dict:
        """Submit an API-format workflow."""


class TrainerPort(Protocol):
    def run(self, request: TrainingRequest) -> int:
        """Run a training job and return the process exit code."""


class SemanticFilterPort(Protocol):
    def score(self, image_path: Path, text: str) -> float:
        """Return a comparable image/text similarity score in the range 0..1."""


class TaggerPort(Protocol):
    def tag(self, image_path: Path) -> list[str]:
        """Return descriptive training tags for an image."""


class CaptionerPort(Protocol):
    def caption(self, image_path: Path) -> str:
        """Return a natural-language image caption."""
