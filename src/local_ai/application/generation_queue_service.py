from __future__ import annotations

from collections.abc import Callable

from local_ai.infrastructure.generation_preset_store import GenerationPresetStore
from local_ai.infrastructure.generation_queue_store import GenerationQueueStore


class GenerationQueueService:
    """Manage and sequentially execute queued generation presets."""

    def __init__(
        self,
        queue: GenerationQueueStore,
        presets: GenerationPresetStore,
    ) -> None:
        self.queue = queue
        self.presets = presets

    def enqueue(self, preset_ids: list[str]) -> tuple[str, list[str]]:
        presets = []
        for preset_id in preset_ids:
            preset = self.presets.get(preset_id)
            if preset is None:
                raise KeyError(f"Unknown preset: {preset_id}")
            presets.append(preset)
        return self.queue.enqueue_many(presets)

    def run(
        self,
        executor: Callable[[dict], str],
        *,
        stop_on_error: bool = False,
    ) -> list[dict]:
        results: list[dict] = []

        for item in self.queue.queued():
            item_id = str(item["queue_item_id"])
            self.queue.mark_running(item_id)
            try:
                preset = self.presets.get(str(item["preset_id"]))
                if preset is None:
                    raise KeyError(
                        f"Preset no longer exists: {item['preset_id']}"
                    )
                summary = executor(preset)
                self.queue.mark_succeeded(item_id, summary)
                results.append(
                    {
                        "queue_item_id": item_id,
                        "status": "succeeded",
                        "summary": summary,
                    }
                )
            except Exception as exc:
                self.queue.mark_failed(item_id, str(exc))
                results.append(
                    {
                        "queue_item_id": item_id,
                        "status": "failed",
                        "error": str(exc),
                    }
                )
                if stop_on_error:
                    break

        return results
