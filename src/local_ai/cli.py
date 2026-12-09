from __future__ import annotations

import argparse
from pathlib import Path

from local_ai.adapters.comfyui import ComfyUIAdapter
from local_ai.adapters.ollama import OllamaAdapter
from local_ai.adapters.openverse import OpenverseAdapter
from local_ai.adapters.sd_scripts import SdScriptsAdapter
from local_ai.application.collect_service import CollectService, DedupService
from local_ai.application.image_service import ImageService
from local_ai.application.training_service import TrainingService
from local_ai.application.writer_service import WriterService
from local_ai.domain.models import TrainingRequest
from local_ai.infrastructure.config import load_config


def _writer(config: dict) -> OllamaAdapter:
    writer = config["writer"]
    return OllamaAdapter(
        base_url=writer["base_url"],
        model=writer["model"],
        temperature=float(writer.get("temperature", 0.8)),
        num_ctx=int(writer.get("num_ctx", 8192)),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Local AI platform")
    parser.add_argument("--config", default="config.yaml")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("doctor")

    write_parser = sub.add_parser("write")
    write_parser.add_argument("prompt")

    collect_parser = sub.add_parser("collect")
    collect_parser.add_argument("query")
    collect_parser.add_argument("--limit", type=int)

    dedup_parser = sub.add_parser("dedup")
    dedup_parser.add_argument("folder")

    image_parser = sub.add_parser("image")
    image_parser.add_argument("workflow")

    train_parser = sub.add_parser("train")
    train_parser.add_argument("dataset_config")
    train_parser.add_argument("--base-model")
    train_parser.add_argument("--name", default="local_ai_lora")

    args = parser.parse_args()
    config = load_config(args.config)

    if args.command == "doctor":
        writer = _writer(config)
        image = ComfyUIAdapter(config["image"]["base_url"])
        trainer = SdScriptsAdapter(
            Path(config["paths"]["sd_scripts"]),
            str(config["training"].get("python", "python")),
        )
        print(f"Ollama:    {'OK' if writer.health() else 'NOT REACHABLE'}")
        print(f"ComfyUI:   {'OK' if image.health() else 'NOT REACHABLE'}")
        print(f"sd-scripts:{' OK' if trainer.exists() else ' NOT INSTALLED'}")
        return 0

    if args.command == "write":
        print(WriterService(_writer(config)).generate(args.prompt))
        return 0

    if args.command == "collect":
        collector_config = config["collector"]
        source = OpenverseAdapter(
            timeout_seconds=int(collector_config.get("timeout_seconds", 30)),
            user_agent=str(collector_config.get("user_agent", "local-ai-platform/0.1")),
        )
        service = CollectService(
            source=source,
            dataset_root=Path(config["paths"]["datasets"]),
            metadata_root=Path(config["paths"]["metadata"]),
            timeout_seconds=int(collector_config.get("timeout_seconds", 30)),
            user_agent=str(collector_config.get("user_agent", "local-ai-platform/0.1")),
        )
        accepted, failed, output = service.collect(
            query=args.query,
            limit=args.limit or int(collector_config.get("max_images", 100)),
            min_width=int(collector_config.get("min_width", 768)),
            min_height=int(collector_config.get("min_height", 768)),
        )
        print(f"raw: {accepted}")
        print(f"failed/rejected: {failed}")
        print(f"output: {output}")
        return 0

    if args.command == "dedup":
        threshold = int(config["collector"].get("dedup", {}).get("phash_distance", 5))
        service = DedupService(
            rejected_dir=Path(config["paths"]["datasets"]) / "rejected" / "duplicates",
            threshold=threshold,
        )
        kept, rejected = service.run(Path(args.folder))
        print(f"kept: {kept}")
        print(f"rejected: {rejected}")
        return 0

    if args.command == "image":
        service = ImageService(ComfyUIAdapter(config["image"]["base_url"]))
        print(service.submit_file(Path(args.workflow)))
        return 0

    if args.command == "train":
        trainer = SdScriptsAdapter(
            Path(config["paths"]["sd_scripts"]),
            str(config["training"].get("python", "python")),
        )
        service = TrainingService(trainer)
        request = TrainingRequest(
            dataset_config=Path(args.dataset_config).resolve(),
            output_dir=Path(config["paths"]["training_outputs"]).resolve(),
            output_name=args.name,
            base_model=args.base_model,
            mixed_precision=str(config["training"].get("mixed_precision", "bf16")),
        )
        return service.run(request)

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
