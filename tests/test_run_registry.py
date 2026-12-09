from pathlib import Path

from local_ai.domain.models import TrainingRequest
from local_ai.infrastructure.run_registry import TrainingRunRegistry


def test_training_run_lifecycle(tmp_path: Path) -> None:
    registry = TrainingRunRegistry(tmp_path / "runs.sqlite3")
    request = TrainingRequest(
        dataset_config=Path("dataset.toml"),
        output_dir=Path("out"),
        output_name="demo",
    )

    run_id = registry.create(request, trainer="sd-scripts")
    registry.mark_running(run_id)
    registry.finish(run_id, exit_code=0)

    run = registry.get(run_id)
    assert run is not None
    assert run["status"] == "succeeded"
    assert run["exit_code"] == 0
