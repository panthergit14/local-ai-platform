from pathlib import Path

from local_ai.application.generation_preset_service import GenerationPresetService
from local_ai.application.generation_queue_service import GenerationQueueService
from local_ai.infrastructure.generation_preset_store import GenerationPresetStore
from local_ai.infrastructure.generation_queue_store import GenerationQueueStore


def test_generation_queue_executes_presets_in_order(tmp_path: Path) -> None:
    preset_store = GenerationPresetStore(tmp_path / "presets")
    preset_service = GenerationPresetService(preset_store)
    first = preset_service.save(name="Portrait", category="portrait")
    second = preset_service.save(name="Face", category="face")

    queue_store = GenerationQueueStore(tmp_path / "queue.sqlite3")
    service = GenerationQueueService(queue_store, preset_store)
    service.enqueue([first["preset_id"], second["preset_id"]])

    executed: list[str] = []

    def executor(preset: dict) -> str:
        executed.append(preset["name"])
        return f"done:{preset['name']}"

    service.run(executor)

    assert executed == ["Portrait", "Face"]
    rows = queue_store.list()
    assert [row["status"] for row in rows] == ["succeeded", "succeeded"]


def test_generation_queue_can_continue_after_failure(tmp_path: Path) -> None:
    preset_store = GenerationPresetStore(tmp_path / "presets")
    preset_service = GenerationPresetService(preset_store)
    first = preset_service.save(name="Broken")
    second = preset_service.save(name="Next")

    queue_store = GenerationQueueStore(tmp_path / "queue.sqlite3")
    service = GenerationQueueService(queue_store, preset_store)
    service.enqueue([first["preset_id"], second["preset_id"]])

    def executor(preset: dict) -> str:
        if preset["name"] == "Broken":
            raise RuntimeError("boom")
        return "ok"

    service.run(executor, stop_on_error=False)

    rows = queue_store.list()
    assert [row["status"] for row in rows] == ["failed", "succeeded"]
