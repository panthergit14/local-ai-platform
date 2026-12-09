from __future__ import annotations

import argparse
from pathlib import Path

from local_ai.adapters.comfyui import ComfyUIAdapter
from local_ai.adapters.ollama import OllamaAdapter
from local_ai.adapters.ollama_embedding import OllamaEmbeddingAdapter
from local_ai.adapters.openclip_filter import OpenCLIPSemanticFilter
from local_ai.adapters.openverse import OpenverseAdapter
from local_ai.adapters.sd_scripts import SdScriptsAdapter
from local_ai.adapters.transformers_captioner import TransformersCaptioner
from local_ai.adapters.wd_tagger import WDTaggerAdapter
from local_ai.application.collect_service import CollectService, DedupService
from local_ai.application.image_service import ImageService
from local_ai.application.preparation_service import (
    ReviewService,
    SemanticFilterService,
    SidecarService,
)
from local_ai.application.rag_service import RagService
from local_ai.application.training_service import TrainingService
from local_ai.application.writer_service import WriterService
from local_ai.domain.models import TrainingRequest
from local_ai.infrastructure.config import load_config
from local_ai.infrastructure.sqlite_vector_store import SQLiteVectorStore


def _writer(config: dict) -> OllamaAdapter:
    writer = config["writer"]
    return OllamaAdapter(
        base_url=writer["base_url"],
        model=writer["model"],
        temperature=float(writer.get("temperature", 0.8)),
        num_ctx=int(writer.get("num_ctx", 8192)),
    )


def _semantic_filter(config: dict) -> OpenCLIPSemanticFilter:
    semantic = config["semantic_filter"]
    return OpenCLIPSemanticFilter(
        model_name=str(semantic.get("model_name", "ViT-B-32")),
        pretrained=str(semantic.get("pretrained", "laion2b_s34b_b79k")),
        device=str(semantic.get("device", "auto")),
    )


def _tagger(config: dict) -> WDTaggerAdapter:
    tagger = config["tagger"]
    return WDTaggerAdapter(
        model_repo=str(
            tagger.get(
                "model_repo",
                "SmilingWolf/wd-eva02-large-tagger-v3",
            )
        ),
        general_threshold=float(tagger.get("general_threshold", 0.35)),
        character_threshold=float(tagger.get("character_threshold", 0.85)),
    )


def _captioner(config: dict) -> TransformersCaptioner:
    captioner = config["captioner"]
    device = captioner.get("device")
    return TransformersCaptioner(
        model=str(
            captioner.get(
                "model",
                "Salesforce/blip-image-captioning-base",
            )
        ),
        device=None if device is None else int(device),
    )


def _dedup_service(config: dict) -> DedupService:
    threshold = int(config["collector"].get("dedup", {}).get("phash_distance", 5))
    return DedupService(
        rejected_dir=Path(config["paths"]["datasets"]) / "rejected" / "duplicates",
        threshold=threshold,
    )


def _semantic_service(
    config: dict,
    threshold: float | None = None,
) -> SemanticFilterService:
    configured = float(config["semantic_filter"].get("threshold", 0.60))
    return SemanticFilterService(
        scorer=_semantic_filter(config),
        rejected_dir=Path(config["paths"]["datasets"]) / "rejected" / "semantic",
        threshold=configured if threshold is None else threshold,
    )


def _rag_service(config: dict) -> RagService:
    rag = config["rag"]
    embedder = OllamaEmbeddingAdapter(
        base_url=config["writer"]["base_url"],
        model=str(rag.get("embedding_model", "qwen3-embedding:0.6b")),
    )
    store = SQLiteVectorStore(Path(config["paths"]["rag_database"]))
    return RagService(
        embedder=embedder,
        store=store,
        writer=_writer(config),
        chunk_chars=int(rag.get("chunk_chars", 1800)),
        overlap_chars=int(rag.get("overlap_chars", 200)),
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

    semantic_parser = sub.add_parser("semantic-filter")
    semantic_parser.add_argument("folder")
    semantic_parser.add_argument("text")
    semantic_parser.add_argument("--threshold", type=float)

    tag_parser = sub.add_parser("tag")
    tag_parser.add_argument("folder")

    caption_parser = sub.add_parser("caption")
    caption_parser.add_argument("folder")
    caption_parser.add_argument("--append", action="store_true")

    prepare_parser = sub.add_parser("prepare")
    prepare_parser.add_argument("folder")
    prepare_parser.add_argument("text")
    prepare_parser.add_argument("--threshold", type=float)
    prepare_parser.add_argument("--caption", action="store_true")

    review_parser = sub.add_parser("review")
    review_parser.add_argument("folder")

    rag_index_parser = sub.add_parser("rag-index")
    rag_index_parser.add_argument("path")

    rag_ask_parser = sub.add_parser("rag-ask")
    rag_ask_parser.add_argument("question")
    rag_ask_parser.add_argument("--top-k", type=int)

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
        rag_database = Path(config["paths"]["rag_database"])
        print(f"Ollama:     {'OK' if writer.health() else 'NOT REACHABLE'}")
        print(f"ComfyUI:    {'OK' if image.health() else 'NOT REACHABLE'}")
        print(f"sd-scripts: {'OK' if trainer.exists() else 'NOT INSTALLED'}")
        print(f"RAG DB:     {rag_database}")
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
        kept, rejected = _dedup_service(config).run(Path(args.folder))
        print(f"kept: {kept}")
        print(f"rejected: {rejected}")
        return 0

    if args.command == "semantic-filter":
        kept, rejected = _semantic_service(config, args.threshold).run(
            Path(args.folder),
            args.text,
        )
        print(f"kept: {kept}")
        print(f"rejected: {rejected}")
        return 0

    if args.command == "tag":
        written = SidecarService(tagger=_tagger(config)).tag_folder(Path(args.folder))
        print(f"tag sidecars written: {written}")
        return 0

    if args.command == "caption":
        written = SidecarService(captioner=_captioner(config)).caption_folder(
            Path(args.folder),
            append=args.append,
        )
        print(f"caption sidecars written: {written}")
        return 0

    if args.command == "prepare":
        folder = Path(args.folder)
        kept, duplicate_rejected = _dedup_service(config).run(folder)
        print(f"dedup kept: {kept}")
        print(f"dedup rejected: {duplicate_rejected}")

        kept, semantic_rejected = _semantic_service(config, args.threshold).run(
            folder,
            args.text,
        )
        print(f"semantic kept: {kept}")
        print(f"semantic rejected: {semantic_rejected}")

        sidecars = SidecarService(
            tagger=_tagger(config),
            captioner=_captioner(config) if args.caption else None,
        )
        tagged = sidecars.tag_folder(folder)
        print(f"tag sidecars written: {tagged}")
        if args.caption:
            captioned = sidecars.caption_folder(folder, append=True)
            print(f"captions appended: {captioned}")
        return 0

    if args.command == "review":
        service = ReviewService(
            review_root=Path(config["paths"]["datasets"]) / "review"
        )
        moved, destination = service.promote(Path(args.folder))
        print(f"moved to review: {moved}")
        print(f"destination: {destination}")
        return 0

    if args.command == "rag-index":
        files, chunks = _rag_service(config).index(Path(args.path))
        print(f"indexed files: {files}")
        print(f"stored chunks: {chunks}")
        return 0

    if args.command == "rag-ask":
        top_k = args.top_k or int(config["rag"].get("top_k", 5))
        answer, hits = _rag_service(config).ask(args.question, top_k=top_k)
        print(answer)
        print("\nSources:")
        for hit in hits:
            print(
                f"- {hit.source}#chunk-{hit.chunk_index} "
                f"(score={hit.score:.4f})"
            )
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
