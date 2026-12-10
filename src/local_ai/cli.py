from __future__ import annotations

import argparse
import json
from pathlib import Path

from local_ai.adapters.comfyui import ComfyUIAdapter
from local_ai.adapters.ollama import OllamaAdapter
from local_ai.adapters.ollama_embedding import OllamaEmbeddingAdapter
from local_ai.adapters.openclip_filter import OpenCLIPSemanticFilter
from local_ai.adapters.openverse import OpenverseAdapter
from local_ai.adapters.sd_scripts import SdScriptsAdapter
from local_ai.adapters.transformers_captioner import TransformersCaptioner
from local_ai.adapters.wd_tagger import WDTaggerAdapter
from local_ai.application.best_of_n_service import BestOfNService
from local_ai.application.character_identity_service import CharacterIdentityService
from local_ai.application.collect_service import CollectService, DedupService
from local_ai.application.evaluation_service import GeneratedImageEvaluationService
from local_ai.application.generate_evaluate_service import GenerateEvaluateService
from local_ai.application.image_service import ImageService
from local_ai.application.preference_service import PreferenceService
from local_ai.application.preparation_service import (
    ReviewService,
    SemanticFilterService,
    SidecarService,
)
from local_ai.application.ranking_service import CompositeRankingService
from local_ai.application.rag_service import RagService
from local_ai.application.training_service import TrainingService
from local_ai.application.workflow_template_service import WorkflowTemplateService
from local_ai.application.writer_service import WriterService
from local_ai.domain.models import TrainingRequest
from local_ai.infrastructure.character_store import CharacterProfileStore
from local_ai.infrastructure.config import (
    load_config,
    training_profile_args,
    training_profile_script,
)
from local_ai.infrastructure.feedback_store import FeedbackStore
from local_ai.infrastructure.metadata_store import MetadataStore
from local_ai.infrastructure.run_registry import TrainingRunRegistry
from local_ai.infrastructure.sqlite_vector_store import SQLiteVectorStore
from local_ai.infrastructure.workflow_template_store import WorkflowTemplateStore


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
        batch_size=int(semantic.get("batch_size", 32)),
        enable_tf32=bool(semantic.get("enable_tf32", True)),
        cudnn_benchmark=bool(semantic.get("cudnn_benchmark", True)),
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
        device=str(tagger.get("device", "auto")),
        batch_size=int(tagger.get("batch_size", 16)),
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
        batch_size=int(captioner.get("batch_size", 8)),
        dtype=str(captioner.get("dtype", "bfloat16")),
    )


def _metadata(config: dict) -> MetadataStore:
    return MetadataStore(Path(config["paths"]["metadata"]))


def _run_registry(config: dict) -> TrainingRunRegistry:
    return TrainingRunRegistry(Path(config["paths"]["runs_database"]))


def _feedback_store(config: dict) -> FeedbackStore:
    return FeedbackStore(Path(config["paths"]["feedback_database"]))


def _ranking_service(
    config: dict,
    character_id: str | None = None,
) -> CompositeRankingService:
    image_config = config["image"]
    best = image_config.get("best_of_n", {})
    clip = _semantic_filter(config)
    preference = PreferenceService(
        embedder=clip,
        feedback=_feedback_store(config),
    )
    identity = None
    if character_id:
        store = CharacterProfileStore(Path(config["paths"]["characters"]))
        profile = store.get(character_id)
        if profile:
            identity = CharacterIdentityService(
                clip,
                [Path(path) for path in profile.get("reference_images", [])],
            )

    return CompositeRankingService(
        semantic=clip,
        tagger=_tagger(config),
        preference=preference,
        identity=identity,
        semantic_weight=float(best.get("semantic_weight", 0.50)),
        tag_weight=float(best.get("tag_weight", 0.15)),
        preference_weight=float(best.get("preference_weight", 0.15)),
        identity_weight=float(best.get("identity_weight", 0.20)),
    )


def _dedup_service(config: dict) -> DedupService:
    threshold = int(config["collector"].get("dedup", {}).get("phash_distance", 5))
    return DedupService(
        rejected_dir=Path(config["paths"]["datasets"]) / "rejected" / "duplicates",
        threshold=threshold,
        metadata=_metadata(config),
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
        metadata=_metadata(config),
    )


def _evaluation_service(
    config: dict,
    threshold: float | None = None,
) -> GeneratedImageEvaluationService:
    image_config = config["image"]
    configured = float(image_config.get("evaluation_threshold", 0.60))
    return GeneratedImageEvaluationService(
        scorer=_semantic_filter(config),
        threshold=configured if threshold is None else threshold,
        output_root=Path(config["paths"]["evaluation_outputs"]),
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


def _workflow_templates(config: dict) -> WorkflowTemplateStore:
    return WorkflowTemplateStore(Path(config["paths"]["workflow_templates"]))


def _print_run(run: dict) -> None:
    print(json.dumps(run, ensure_ascii=False, indent=2))


def _hardware_lines() -> list[str]:
    lines: list[str] = []
    try:
        import torch

        lines.append(f"PyTorch:    {torch.__version__}")
        lines.append(
            f"CUDA:       {'AVAILABLE' if torch.cuda.is_available() else 'NOT AVAILABLE'}"
        )
        if torch.cuda.is_available():
            lines.append(f"GPU:        {torch.cuda.get_device_name(0)}")
            lines.append(
                f"BF16:       {'YES' if torch.cuda.is_bf16_supported() else 'NO'}"
            )
    except ImportError:
        lines.append("PyTorch:    NOT INSTALLED")

    try:
        import onnxruntime as ort

        providers = ", ".join(ort.get_available_providers())
        lines.append(f"ONNX EP:    {providers}")
    except ImportError:
        lines.append("ONNX EP:    NOT INSTALLED")

    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description="Local AI platform")
    parser.add_argument("--config", default="config.yaml")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("doctor")

    gui_parser = sub.add_parser("gui")
    gui_parser.add_argument("--host")
    gui_parser.add_argument("--port", type=int)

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

    sub.add_parser("metadata-sync")

    review_ui_parser = sub.add_parser("review-ui")
    review_ui_parser.add_argument("--host")
    review_ui_parser.add_argument("--port", type=int)

    rag_index_parser = sub.add_parser("rag-index")
    rag_index_parser.add_argument("path")

    rag_ask_parser = sub.add_parser("rag-ask")
    rag_ask_parser.add_argument("question")
    rag_ask_parser.add_argument("--top-k", type=int)

    image_parser = sub.add_parser("image")
    image_parser.add_argument("workflow")

    evaluate_parser = sub.add_parser("evaluate-generated")
    evaluate_parser.add_argument("folder")
    evaluate_parser.add_argument("prompt")
    evaluate_parser.add_argument("--threshold", type=float)
    evaluate_parser.add_argument("--name")

    loop_parser = sub.add_parser("generate-evaluate")
    loop_parser.add_argument("workflow")
    loop_parser.add_argument("output_folder")
    loop_parser.add_argument("prompt")
    loop_parser.add_argument("--threshold", type=float)
    loop_parser.add_argument("--timeout", type=float)

    best_parser = sub.add_parser("best-of-n")
    best_parser.add_argument("workflow")
    best_parser.add_argument("output_folder")
    best_parser.add_argument("prompt")
    best_parser.add_argument("--count", type=int)
    best_parser.add_argument("--top-k", type=int)
    best_parser.add_argument("--required-tag", action="append", default=[])
    best_parser.add_argument("--character")
    best_parser.add_argument("--timeout", type=float)

    sub.add_parser("feedback-stats")

    sub.add_parser("workflow-template-list")

    template_inspect = sub.add_parser("workflow-template-inspect")
    template_inspect.add_argument("workflow")

    template_render = sub.add_parser("workflow-template-render")
    template_render.add_argument("template_id")
    template_render.add_argument("--positive", default="")
    template_render.add_argument("--negative", default="")
    template_render.add_argument("--seed", type=int)
    template_render.add_argument("--output", required=True)

    train_parser = sub.add_parser("train")
    train_parser.add_argument("dataset_config")
    train_parser.add_argument("--base-model")
    train_parser.add_argument("--name", default="local_ai_lora")
    train_parser.add_argument("--profile")

    runs_parser = sub.add_parser("runs")
    runs_parser.add_argument("--limit", type=int, default=20)

    show_parser = sub.add_parser("run-show")
    show_parser.add_argument("run_id")

    args = parser.parse_args()
    config = load_config(args.config)

    if args.command == "gui":
        from local_ai.ui.main_app import launch_main_app

        launch_main_app(
            config_path=args.config,
            host=args.host,
            port=args.port,
        )
        return 0

    if args.command == "doctor":
        writer = _writer(config)
        image = ComfyUIAdapter(config["image"]["base_url"])
        trainer = SdScriptsAdapter(
            Path(config["paths"]["sd_scripts"]),
            str(config["training"].get("python", "python")),
        )
        print(f"Ollama:     {'OK' if writer.health() else 'NOT REACHABLE'}")
        print(f"ComfyUI:    {'OK' if image.health() else 'NOT REACHABLE'}")
        print(f"sd-scripts: {'OK' if trainer.exists() else 'NOT INSTALLED'}")
        for line in _hardware_lines():
            print(line)
        print(f"RAG DB:     {config['paths']['rag_database']}")
        print(f"Runs DB:    {config['paths']['runs_database']}")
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
            review_root=Path(config["paths"]["datasets"]) / "review",
            metadata=_metadata(config),
        )
        moved, destination = service.promote(Path(args.folder))
        print(f"moved to review: {moved}")
        print(f"destination: {destination}")
        return 0

    if args.command == "metadata-sync":
        counts = _metadata(config).reconcile(Path(config["paths"]["datasets"]))
        print(json.dumps(counts, ensure_ascii=False, indent=2))
        return 0

    if args.command == "review-ui":
        from local_ai.ui.review_app import launch_review_app

        ui = config.get("review_ui", {})
        launch_review_app(
            dataset_root=Path(config["paths"]["datasets"]),
            metadata_root=Path(config["paths"]["metadata"]),
            feedback_database=Path(config["paths"]["feedback_database"]),
            host=args.host or str(ui.get("host", "127.0.0.1")),
            port=args.port or int(ui.get("port", 7860)),
        )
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

    if args.command == "evaluate-generated":
        records, manifest = _evaluation_service(
            config,
            args.threshold,
        ).evaluate_folder(
            Path(args.folder),
            args.prompt,
            manifest_name=args.name,
        )
        passed = sum(1 for record in records if record["passed"])
        print(f"evaluated: {len(records)}")
        print(f"passed: {passed}")
        print(f"failed: {len(records) - passed}")
        print(f"manifest: {manifest}")
        return 0

    if args.command == "generate-evaluate":
        image_config = config["image"]
        service = GenerateEvaluateService(
            generator=ComfyUIAdapter(image_config["base_url"]),
            evaluator=_evaluation_service(config, args.threshold),
        )
        submit_result, records, manifest = service.run(
            workflow_path=Path(args.workflow),
            output_folder=Path(args.output_folder),
            prompt=args.prompt,
            timeout_seconds=(
                args.timeout
                if args.timeout is not None
                else float(image_config.get("generation_timeout_seconds", 300))
            ),
            poll_seconds=float(image_config.get("generation_poll_seconds", 1)),
            settle_seconds=float(image_config.get("generation_settle_seconds", 2)),
        )
        passed = sum(1 for record in records if record["passed"])
        print(f"submit: {submit_result}")
        print(f"new images evaluated: {len(records)}")
        print(f"passed: {passed}")
        print(f"manifest: {manifest}")
        return 0

    if args.command == "best-of-n":
        image_config = config["image"]
        best_config = image_config.get("best_of_n", {})
        service = BestOfNService(
            generator=ComfyUIAdapter(image_config["base_url"]),
            ranking=_ranking_service(config, args.character),
            evaluation_root=Path(config["paths"]["evaluation_outputs"]),
            review_root=Path(config["paths"]["datasets"]) / "review",
        )
        ranked, manifest, review_folder = service.run(
            workflow_path=Path(args.workflow),
            output_folder=Path(args.output_folder),
            prompt=args.prompt,
            count=args.count or int(best_config.get("count", 16)),
            top_k=args.top_k or int(best_config.get("top_k", 4)),
            required_tags=args.required_tag,
            timeout_seconds=(
                args.timeout
                if args.timeout is not None
                else float(image_config.get("generation_timeout_seconds", 300))
            ),
            poll_seconds=float(image_config.get("generation_poll_seconds", 1)),
            settle_seconds=float(image_config.get("generation_settle_seconds", 2)),
        )
        print(f"candidates: {len(ranked)}")
        print(f"selected: {sum(1 for record in ranked if record['selected'])}")
        print(f"manifest: {manifest}")
        print(f"review_folder: {review_folder}")
        for record in ranked[: min(10, len(ranked))]:
            print(
                f"#{record['rank']} {record['total_score']:.4f} "
                f"{record['image_path']}"
            )
        return 0

    if args.command == "feedback-stats":
        stats = _feedback_store(config).stats()
        print(json.dumps(stats, ensure_ascii=False, indent=2))
        return 0

    if args.command == "workflow-template-list":
        for template in _workflow_templates(config).list():
            print(f"{template['template_id']}  {template['name']}")
        return 0

    if args.command == "workflow-template-inspect":
        service = WorkflowTemplateService(_workflow_templates(config))
        print(
            json.dumps(
                service.inspect(Path(args.workflow)),
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.command == "workflow-template-render":
        service = WorkflowTemplateService(_workflow_templates(config))
        rendered = service.render(
            args.template_id,
            positive_prompt=args.positive,
            negative_prompt=args.negative,
            seed=args.seed,
        )
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(rendered, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(output)
        return 0

    if args.command == "train":
        trainer = SdScriptsAdapter(
            Path(config["paths"]["sd_scripts"]),
            str(config["training"].get("python", "python")),
            training_profile_script(config, args.profile),
            bool(config["training"].get("use_accelerate", True)),
            int(config["training"].get("num_cpu_threads_per_process", 4)),
        )
        service = TrainingService(
            trainer,
            registry=_run_registry(config),
            trainer_name="sd-scripts",
        )
        request = TrainingRequest(
            dataset_config=Path(args.dataset_config).resolve(),
            output_dir=Path(config["paths"]["training_outputs"]).resolve(),
            output_name=args.name,
            base_model=args.base_model,
            mixed_precision=str(config["training"].get("mixed_precision", "bf16")),
            extra_args=training_profile_args(config, args.profile),
        )
        run_id, exit_code = service.run_tracked(request)
        print(f"run_id: {run_id}")
        print(f"exit_code: {exit_code}")
        return exit_code

    if args.command == "runs":
        runs = _run_registry(config).list(limit=args.limit)
        for run in runs:
            print(
                f"{run['run_id']}  {run['status']:<9}  "
                f"{run['created_at']}  {run['output_name']}"
            )
        return 0

    if args.command == "run-show":
        run = _run_registry(config).get(args.run_id)
        if run is None:
            print(f"Run not found: {args.run_id}")
            return 1
        _print_run(run)
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
