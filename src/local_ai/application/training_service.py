from __future__ import annotations

from local_ai.domain.models import TrainingRequest
from local_ai.domain.ports import TrainerPort
from local_ai.infrastructure.run_registry import TrainingRunRegistry


class TrainingService:
    """Application-level training orchestration with optional run tracking."""

    def __init__(
        self,
        trainer: TrainerPort,
        registry: TrainingRunRegistry | None = None,
        trainer_name: str = "trainer",
    ) -> None:
        self.trainer = trainer
        self.registry = registry
        self.trainer_name = trainer_name

    def run(self, request: TrainingRequest) -> int:
        if self.registry is None:
            return self.trainer.run(request)

        run_id = self.registry.create(request, trainer=self.trainer_name)
        self.registry.mark_running(run_id)
        try:
            exit_code = self.trainer.run(request)
        except Exception as exc:
            self.registry.fail(run_id, notes=str(exc))
            raise

        self.registry.finish(run_id, exit_code=exit_code)
        return exit_code

    def run_tracked(self, request: TrainingRequest) -> tuple[str, int]:
        if self.registry is None:
            raise RuntimeError("Training run registry is not configured.")

        run_id = self.registry.create(request, trainer=self.trainer_name)
        self.registry.mark_running(run_id)
        try:
            exit_code = self.trainer.run(request)
        except Exception as exc:
            self.registry.fail(run_id, notes=str(exc))
            raise

        self.registry.finish(run_id, exit_code=exit_code)
        return run_id, exit_code
