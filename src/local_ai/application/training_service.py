from __future__ import annotations

from local_ai.domain.models import TrainingRequest
from local_ai.domain.ports import TrainerPort


class TrainingService:
    """Application-level training orchestration."""

    def __init__(self, trainer: TrainerPort) -> None:
        self.trainer = trainer

    def run(self, request: TrainingRequest) -> int:
        return self.trainer.run(request)
