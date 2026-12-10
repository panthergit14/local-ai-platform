from __future__ import annotations

from pathlib import Path

from local_ai.adapters.comfyui import ComfyUIAdapter
from local_ai.adapters.ollama import OllamaAdapter
from local_ai.adapters.ollama_embedding import OllamaEmbeddingAdapter
from local_ai.adapters.openclip_filter import OpenCLIPSemanticFilter
from local_ai.adapters.openverse import OpenverseAdapter
from local_ai.adapters.sd_scripts import SdScriptsAdapter
from local_ai.adapters.web_text_collector import WebTextCollector
from local_ai.adapters.wd_tagger import WDTaggerAdapter
from local_ai.application.best_of_n_service import BestOfNService
from local_ai.application.comfyui_schema_service import ComfyUIWorkflowSchemaService
from local_ai.application.character_identity_service import CharacterIdentityService
from local_ai.application.character_writer_service import CharacterWriterService
from local_ai.application.collect_service import CollectService, DedupService
from local_ai.application.generation_preset_service import GenerationPresetService
from local_ai.application.generation_queue_service import GenerationQueueService
from local_ai.application.image_service import ImageService
from local_ai.application.manual_review_service import ManualReviewService
from local_ai.application.preference_service import PreferenceService
from local_ai.application.preset_bundle_service import PresetBundleService
from local_ai.application.preparation_service import (
    ReviewService,
    SemanticFilterService,
    SidecarService,
)
from local_ai.application.rag_service import RagService
from local_ai.application.ranking_service import CompositeRankingService
from local_ai.application.text_collection_service import TextCollectionService
from local_ai.application.training_service import TrainingService
from local_ai.application.workflow_template_service import WorkflowTemplateService
from local_ai.domain.models import TrainingRequest
from local_ai.infrastructure.character_store import CharacterProfileStore
from local_ai.infrastructure.config import (
    training_profile_args,
    training_profile_names,
    training_profile_script,
)
from local_ai.infrastructure.feedback_store import FeedbackStore
from local_ai.infrastructure.generation_preset_store import GenerationPresetStore
from local_ai.infrastructure.generation_queue_store import GenerationQueueStore
from local_ai.infrastructure.image_utils import IMAGE_SUFFIXES
from local_ai.infrastructure.metadata_store import MetadataStore
from local_ai.infrastructure.preset_bundle_store import PresetBundleStore
from local_ai.infrastructure.run_registry import TrainingRunRegistry
from local_ai.infrastructure.sqlite_vector_store import SQLiteVectorStore
from local_ai.infrastructure.workflow_template_store import WorkflowTemplateStore


class GuiBackend:
    """Application facade used by the local Gradio UI."""

    def __init__(self, config: dict) -> None:
        self.config = config
        paths = config["paths"]
        self.dataset_root = Path(paths["datasets"])
        self.metadata = MetadataStore(Path(paths["metadata"]))
        self.characters = CharacterProfileStore(Path(paths["characters"]))
        self.feedback = FeedbackStore(Path(paths["feedback_database"]))
        self.runs = TrainingRunRegistry(Path(paths["runs_database"]))
        self.workflow_templates = WorkflowTemplateStore(
            Path(paths["workflow_templates"])
        )
        self.generation_presets = GenerationPresetStore(
            Path(paths["generation_presets"])
        )
        self.preset_bundles = PresetBundleStore(
            Path(paths["preset_bundles"])
        )
        self.generation_queue = GenerationQueueStore(
            Path(paths["generation_queue"])
        )

        self._clip: OpenCLIPSemanticFilter | None = None
        self._tagger: WDTaggerAdapter | None = None

    def writer(self) -> OllamaAdapter:
        cfg = self.config["writer"]
        return OllamaAdapter(
            base_url=cfg["base_url"],
            model=cfg["model"],
            temperature=float(cfg.get("temperature", 0.8)),
            num_ctx=int(cfg.get("num_ctx", 8192)),
        )

    def clip(self) -> OpenCLIPSemanticFilter:
        if self._clip is None:
            cfg = self.config["semantic_filter"]
            self._clip = OpenCLIPSemanticFilter(
                model_name=str(cfg.get("model_name", "ViT-B-32")),
                pretrained=str(cfg.get("pretrained", "laion2b_s34b_b79k")),
                device=str(cfg.get("device", "auto")),
                batch_size=int(cfg.get("batch_size", 32)),
                enable_tf32=bool(cfg.get("enable_tf32", True)),
                cudnn_benchmark=bool(cfg.get("cudnn_benchmark", True)),
            )
        return self._clip

    def tagger(self) -> WDTaggerAdapter:
        if self._tagger is None:
            cfg = self.config["tagger"]
            self._tagger = WDTaggerAdapter(
                model_repo=str(
                    cfg.get(
                        "model_repo",
                        "SmilingWolf/wd-eva02-large-tagger-v3",
                    )
                ),
                general_threshold=float(cfg.get("general_threshold", 0.35)),
                character_threshold=float(cfg.get("character_threshold", 0.85)),
                device=str(cfg.get("device", "auto")),
                batch_size=int(cfg.get("batch_size", 16)),
            )
        return self._tagger

    def dashboard(self) -> str:
        writer_ok = self.writer().health()
        image_ok = ComfyUIAdapter(self.config["image"]["base_url"]).health()
        trainer = SdScriptsAdapter(
            Path(self.config["paths"]["sd_scripts"]),
            str(self.config["training"].get("python", "python")),
        )

        review_count = self._count_images(self.dataset_root / "review")
        gold_count = self._count_images(self.dataset_root / "gold")
        feedback = self.feedback.stats()
        runs = self.runs.list(limit=1000)

        return (
            f"Ollama: {'OK' if writer_ok else 'NOT REACHABLE'}\n"
            f"ComfyUI: {'OK' if image_ok else 'NOT REACHABLE'}\n"
            f"sd-scripts: {'OK' if trainer.exists() else 'NOT INSTALLED'}\n"
            f"Characters: {len(self.characters.list())}\n"
            f"Review images: {review_count}\n"
            f"Gold images: {gold_count}\n"
            f"Training runs: {len(runs)}\n"
            f"Feedback approved/rejected: "
            f"{feedback.get('approved', 0)}/{feedback.get('rejected', 0)}"
        )

    def workflow_template_choices(self) -> list[tuple[str, str]]:
        return [
            (template["name"], template["template_id"])
            for template in self.workflow_templates.list()
        ]

    def get_workflow_template(self, template_id: str | None) -> dict | None:
        if not template_id:
            return None
        return self.workflow_templates.get(template_id)

    def inspect_workflow_template(self, workflow_path: str) -> dict:
        template_service = WorkflowTemplateService(self.workflow_templates)
        detected = template_service.inspect(Path(workflow_path))
        schema = ComfyUIWorkflowSchemaService(
            ComfyUIAdapter(self.config["image"]["base_url"])
        ).inspect(Path(workflow_path))

        lines = []
        for node in schema["nodes"]:
            details = []
            if node.get("category"):
                details.append(f"category={node['category']}")
            if node.get("python_module"):
                details.append(f"module={node['python_module']}")
            suffix = f" ({', '.join(details)})" if details else ""
            lines.append(f"{node['label']}{suffix}")

        return {
            "bindings": detected["bindings"],
            "node_choices": [
                (node["label"], node["node_id"])
                for node in schema["nodes"]
            ],
            "inputs_by_node": schema["inputs_by_node"],
            "summary": "\n".join(lines),
            "warning": schema["warning"],
        }

    def global_lora_choices(self) -> list[str]:
        try:
            return ComfyUIWorkflowSchemaService(
                ComfyUIAdapter(self.config["image"]["base_url"])
            ).global_combo_options("lora_name")
        except Exception:
            return []

    def template_combo_choices(
        self,
        template_id: str | None,
        binding_key: str,
    ) -> list[str]:
        if not template_id:
            return []
        template = self.get_workflow_template(template_id)
        if not template:
            return []
        binding = template.get("bindings", {}).get(binding_key)
        if not binding:
            return []
        try:
            service = ComfyUIWorkflowSchemaService(
                ComfyUIAdapter(self.config["image"]["base_url"])
            )
            return service.combo_options(
                Path(template["source_workflow"]),
                str(binding["node_id"]),
                str(binding["input_name"]),
            )
        except Exception:
            return []

    def workflow_input_choices(
        self,
        workflow_path: str,
        node_id: str | None,
    ) -> list[tuple[str, str]]:
        if not workflow_path or not node_id:
            return []
        schema = ComfyUIWorkflowSchemaService(
            ComfyUIAdapter(self.config["image"]["base_url"])
        )
        return schema.input_choices(Path(workflow_path), str(node_id))

    def save_workflow_template(
        self,
        template_id: str | None,
        name: str,
        workflow_path: str,
        bindings: dict,
    ) -> dict:
        return WorkflowTemplateService(self.workflow_templates).save(
            name=name,
            workflow_path=Path(workflow_path),
            bindings=bindings,
            template_id=template_id or None,
        )

    def generation_preset_choices(
        self,
        category: str = "",
        purpose: str = "",
        tags_text: str = "",
    ) -> list[tuple[str, str]]:
        required_tags = {
            tag.strip().lower()
            for tag in tags_text.replace("\n", ",").split(",")
            if tag.strip()
        }
        choices = []
        for preset in self.generation_presets.list():
            if category and preset.get("category", "") != category:
                continue
            if purpose and preset.get("purpose", "") != purpose:
                continue
            preset_tags = {
                str(tag).lower()
                for tag in preset.get("tags", [])
            }
            if required_tags and not required_tags.issubset(preset_tags):
                continue
            label_parts = [preset["name"]]
            if preset.get("category"):
                label_parts.append(f"[{preset['category']}]")
            if preset.get("purpose"):
                label_parts.append(f"({preset['purpose']})")
            choices.append((" ".join(label_parts), preset["preset_id"]))
        return choices

    def generation_preset_filter_values(self) -> tuple[list[str], list[str], list[str]]:
        presets = self.generation_presets.list()
        categories = sorted(
            {str(p.get("category", "")) for p in presets if p.get("category")}
        )
        purposes = sorted(
            {str(p.get("purpose", "")) for p in presets if p.get("purpose")}
        )
        tags = sorted(
            {
                str(tag)
                for preset in presets
                for tag in preset.get("tags", [])
                if str(tag).strip()
            }
        )
        return categories, purposes, tags

    def get_generation_preset(self, preset_id: str | None) -> dict | None:
        if not preset_id:
            return None
        return self.generation_presets.get(preset_id)

    def save_generation_preset(
        self,
        *,
        preset_id: str | None,
        name: str,
        category: str,
        purpose: str,
        tags_text: str,
        character_id: str | None,
        workflow_template_id: str | None,
        checkpoint_name: str,
        sampler_name: str,
        scheduler: str,
        width: int,
        height: int,
        additional_positive_prompt: str,
        additional_negative_prompt: str,
        seed_strategy: str,
        seed: int | None,
        candidate_count: int,
        top_k: int,
        required_tags_text: str,
        semantic_weight: float,
        tag_weight: float,
        preference_weight: float,
        identity_weight: float,
    ) -> dict:
        required_tags = [
            item.strip()
            for item in required_tags_text.replace("\n", ",").split(",")
            if item.strip()
        ]
        preset_tags = [
            item.strip()
            for item in tags_text.replace("\n", ",").split(",")
            if item.strip()
        ]
        return GenerationPresetService(self.generation_presets).save(
            preset_id=preset_id or None,
            name=name,
            category=category,
            purpose=purpose,
            tags=preset_tags,
            character_id=character_id,
            workflow_template_id=workflow_template_id,
            checkpoint_name=checkpoint_name,
            sampler_name=sampler_name,
            scheduler=scheduler,
            width=int(width),
            height=int(height),
            additional_positive_prompt=additional_positive_prompt,
            additional_negative_prompt=additional_negative_prompt,
            seed_strategy=seed_strategy,
            seed=seed,
            candidate_count=int(candidate_count),
            top_k=int(top_k),
            required_tags=required_tags,
            semantic_weight=float(semantic_weight),
            tag_weight=float(tag_weight),
            preference_weight=float(preference_weight),
            identity_weight=float(identity_weight),
        )

    def preset_bundle_choices(self) -> list[tuple[str, str]]:
        return [
            (bundle["name"], bundle["bundle_id"])
            for bundle in self.preset_bundles.list()
        ]

    def get_preset_bundle(self, bundle_id: str | None) -> dict | None:
        if not bundle_id:
            return None
        return self.preset_bundles.get(bundle_id)

    def save_preset_bundle(
        self,
        *,
        bundle_id: str | None,
        name: str,
        description: str,
        category: str,
        tags_text: str,
        preset_ids: list[str],
    ) -> dict:
        tags = [
            item.strip()
            for item in tags_text.replace("\n", ",").split(",")
            if item.strip()
        ]
        service = PresetBundleService(
            self.preset_bundles,
            self.generation_presets,
        )
        return service.save(
            bundle_id=bundle_id or None,
            name=name,
            description=description,
            category=category,
            tags=tags,
            preset_ids=list(preset_ids),
        )

    def enqueue_preset_bundle(self, bundle_id: str) -> str:
        service = PresetBundleService(
            self.preset_bundles,
            self.generation_presets,
        )
        bundle, presets = service.resolve(bundle_id)
        queue = GenerationQueueService(
            self.generation_queue,
            self.generation_presets,
        )
        batch_id, item_ids = queue.enqueue(
            [preset["preset_id"] for preset in presets]
        )
        return (
            f"bundle={bundle['name']}, batch={batch_id}, "
            f"queued={len(item_ids)}"
        )

    def generation_queue_rows(self) -> list[list[str]]:
        return [
            [
                str(item["position"]),
                str(item["preset_name_snapshot"]),
                str(item["status"]),
                str(item.get("batch_id") or ""),
                str(item.get("error") or ""),
            ]
            for item in self.generation_queue.list()
        ]

    def enqueue_generation_presets(self, preset_ids: list[str]) -> str:
        service = GenerationQueueService(
            self.generation_queue,
            self.generation_presets,
        )
        batch_id, item_ids = service.enqueue(preset_ids)
        return f"batch={batch_id}, queued={len(item_ids)}"

    def clear_completed_generation_queue(self) -> str:
        deleted = self.generation_queue.clear_completed()
        return f"cleared={deleted}"

    def run_generation_queue(
        self,
        output_folder: str,
        stop_on_error: bool = False,
    ) -> str:
        service = GenerationQueueService(
            self.generation_queue,
            self.generation_presets,
        )

        def execute(preset: dict) -> str:
            template_id = preset.get("workflow_template_id")
            if not template_id:
                raise ValueError(
                    f"Preset has no workflow_template_id: {preset.get('name')}"
                )
            summary, _ = self.best_of_n_template(
                template_id=str(template_id),
                output_folder=output_folder,
                positive_prompt=str(
                    preset.get("additional_positive_prompt", "")
                ),
                negative_prompt=str(
                    preset.get("additional_negative_prompt", "")
                ),
                character_id=preset.get("character_id"),
                count=int(preset.get("candidate_count", 16)),
                top_k=int(preset.get("top_k", 4)),
                required_tags_text=", ".join(
                    preset.get("required_tags", [])
                ),
                seed_strategy=str(
                    preset.get("seed_strategy", "random")
                ),
                seed=preset.get("seed"),
                checkpoint_name=str(
                    preset.get("checkpoint_name", "")
                ),
                sampler_name=str(preset.get("sampler_name", "")),
                scheduler=str(preset.get("scheduler", "")),
                width=int(preset.get("width", 1024)),
                height=int(preset.get("height", 1024)),
                semantic_weight=float(
                    preset.get("semantic_weight", 0.50)
                ),
                tag_weight=float(preset.get("tag_weight", 0.15)),
                preference_weight=float(
                    preset.get("preference_weight", 0.15)
                ),
                identity_weight=float(
                    preset.get("identity_weight", 0.20)
                ),
            )
            return summary

        results = service.run(
            execute,
            stop_on_error=stop_on_error,
        )
        succeeded = sum(
            1 for result in results if result["status"] == "succeeded"
        )
        failed = sum(
            1 for result in results if result["status"] == "failed"
        )
        return f"processed={len(results)}, succeeded={succeeded}, failed={failed}"

    def character_choices(self) -> list[tuple[str, str]]:
        return [
            (profile["name"], profile["character_id"])
            for profile in self.characters.list()
        ]

    def get_character(self, character_id: str | None) -> dict | None:
        if not character_id:
            return None
        return self.characters.get(character_id)

    def save_character(
        self,
        character_id: str | None,
        name: str,
        description: str,
        generation_prompt: str,
        negative_prompt: str,
        notes: str,
        lora_name: str = "",
        lora_strength_model: float = 1.0,
        lora_strength_clip: float = 1.0,
    ) -> dict:
        return self.characters.upsert(
            character_id=character_id or None,
            name=name,
            description=description,
            generation_prompt=generation_prompt,
            negative_prompt=negative_prompt,
            notes=notes,
            lora_name=lora_name,
            lora_strength_model=lora_strength_model,
            lora_strength_clip=lora_strength_clip,
        )

    def add_character_references(
        self,
        character_id: str,
        files: list[str] | None,
    ) -> list[str]:
        return self.characters.add_references(character_id, files or [])

    def generate_text(
        self,
        prompt: str,
        character_id: str | None = None,
        use_rag: bool = False,
        top_k: int = 5,
    ) -> str:
        character = self.get_character(character_id)
        if use_rag:
            service = self.rag_service()
            question = prompt
            if character:
                question = (
                    f"CHARACTER PROFILE\n{character}\n\n"
                    f"USER REQUEST\n{prompt}"
                )
            answer, _ = service.ask(question, top_k=top_k)
            return answer

        return CharacterWriterService(self.writer()).generate(
            prompt,
            character=character,
        )

    def rag_service(self) -> RagService:
        cfg = self.config["rag"]
        embedder = OllamaEmbeddingAdapter(
            base_url=self.config["writer"]["base_url"],
            model=str(cfg.get("embedding_model", "qwen3-embedding:0.6b")),
        )
        store = SQLiteVectorStore(Path(self.config["paths"]["rag_database"]))
        return RagService(
            embedder=embedder,
            store=store,
            writer=self.writer(),
            chunk_chars=int(cfg.get("chunk_chars", 1800)),
            overlap_chars=int(cfg.get("overlap_chars", 200)),
        )

    def collect_images(self, query: str, limit: int) -> tuple[str, Path]:
        cfg = self.config["collector"]
        source = OpenverseAdapter(
            timeout_seconds=int(cfg.get("timeout_seconds", 30)),
            user_agent=str(cfg.get("user_agent", "local-ai-platform/0.1")),
        )
        service = CollectService(
            source=source,
            dataset_root=self.dataset_root,
            metadata_root=Path(self.config["paths"]["metadata"]),
            timeout_seconds=int(cfg.get("timeout_seconds", 30)),
            user_agent=str(cfg.get("user_agent", "local-ai-platform/0.1")),
        )
        accepted, failed, output = service.collect(
            query=query,
            limit=limit,
            min_width=int(cfg.get("min_width", 768)),
            min_height=int(cfg.get("min_height", 768)),
        )
        return f"raw={accepted}, failed/rejected={failed}, output={output}", output

    def prepare_images(
        self,
        folder: str,
        query: str,
        threshold: float | None,
        generate_tags: bool,
    ) -> str:
        target = Path(folder)
        dedup = DedupService(
            rejected_dir=self.dataset_root / "rejected" / "duplicates",
            threshold=int(
                self.config["collector"].get("dedup", {}).get("phash_distance", 5)
            ),
            metadata=self.metadata,
        )
        kept, duplicates = dedup.run(target)

        semantic_cfg = self.config["semantic_filter"]
        semantic = SemanticFilterService(
            scorer=self.clip(),
            rejected_dir=self.dataset_root / "rejected" / "semantic",
            threshold=(
                float(semantic_cfg.get("threshold", 0.60))
                if threshold is None
                else threshold
            ),
            metadata=self.metadata,
        )
        kept_semantic, semantic_rejected = semantic.run(target, query)

        tagged = 0
        if generate_tags:
            tagged = SidecarService(tagger=self.tagger()).tag_folder(target)

        return (
            f"dedup kept={kept}, duplicates={duplicates}; "
            f"semantic kept={kept_semantic}, rejected={semantic_rejected}; "
            f"tagged={tagged}"
        )

    def move_to_review(self, folder: str) -> str:
        moved, destination = ReviewService(
            review_root=self.dataset_root / "review",
            metadata=self.metadata,
        ).promote(Path(folder))
        return f"moved={moved}, destination={destination}"

    def collect_text(self, urls_text: str, index_after: bool = False) -> str:
        urls = [line.strip() for line in urls_text.splitlines() if line.strip()]
        collector = TextCollectionService(
            WebTextCollector(Path(self.config["paths"]["collected_text"]))
        )
        paths = collector.collect_urls(urls)
        if index_after and paths:
            self.rag_service().index(Path(self.config["paths"]["collected_text"]))
        return "\n".join(str(path) for path in paths)

    @staticmethod
    def _combine_prompt(base: str, extra: str) -> str:
        parts = [part.strip() for part in (base, extra) if part and part.strip()]
        return ", ".join(parts)

    def render_workflow_template(
        self,
        template_id: str,
        character_id: str | None,
        positive_prompt: str,
        negative_prompt: str,
        seed_strategy: str,
        seed: int | None,
        checkpoint_name: str = "",
        sampler_name: str = "",
        scheduler: str = "",
        width: int | None = None,
        height: int | None = None,
        count: int = 1,
    ) -> list[dict]:
        character = self.get_character(character_id)
        character_positive = character.get("generation_prompt", "") if character else ""
        character_negative = character.get("negative_prompt", "") if character else ""
        lora_name = character.get("lora_name", "") if character else ""
        lora_strength_model = (
            float(character.get("lora_strength_model", 1.0))
            if character else None
        )
        lora_strength_clip = (
            float(character.get("lora_strength_clip", 1.0))
            if character else None
        )
        return WorkflowTemplateService(self.workflow_templates).render_many(
            template_id,
            count=count,
            positive_prompt=self._combine_prompt(
                character_positive,
                positive_prompt,
            ),
            negative_prompt=self._combine_prompt(
                character_negative,
                negative_prompt,
            ),
            seed_strategy=seed_strategy,
            seed=seed,
            lora_name=lora_name,
            lora_strength_model=lora_strength_model,
            lora_strength_clip=lora_strength_clip,
            checkpoint_name=checkpoint_name,
            sampler_name=sampler_name,
            scheduler=scheduler,
            width=width,
            height=height,
        )

    def submit_template(
        self,
        template_id: str,
        character_id: str | None,
        positive_prompt: str,
        negative_prompt: str,
        seed_strategy: str,
        seed: int | None,
        checkpoint_name: str = "",
        sampler_name: str = "",
        scheduler: str = "",
        width: int | None = None,
        height: int | None = None,
    ) -> str:
        workflow = self.render_workflow_template(
            template_id=template_id,
            character_id=character_id,
            positive_prompt=positive_prompt,
            negative_prompt=negative_prompt,
            seed_strategy=seed_strategy,
            seed=seed,
            checkpoint_name=checkpoint_name,
            sampler_name=sampler_name,
            scheduler=scheduler,
            width=width,
            height=height,
            count=1,
        )[0]
        result = ComfyUIAdapter(self.config["image"]["base_url"]).submit(workflow)
        return str(result)

    def submit_workflow(self, workflow_path: str) -> str:
        result = ImageService(
            ComfyUIAdapter(self.config["image"]["base_url"])
        ).submit_file(Path(workflow_path))
        return str(result)

    def _run_best_of_n_template(
        self,
        template_id: str,
        output_folder: str,
        positive_prompt: str,
        negative_prompt: str,
        character_id: str | None,
        count: int,
        top_k: int,
        required_tags_text: str,
        seed_strategy: str,
        seed: int | None,
        checkpoint_name: str = "",
        sampler_name: str = "",
        scheduler: str = "",
        width: int | None = None,
        height: int | None = None,
        semantic_weight: float | None = None,
        tag_weight: float | None = None,
        preference_weight: float | None = None,
        identity_weight: float | None = None,
    ) -> tuple[list[dict], Path, Path]:
        workflows = self.render_workflow_template(
            template_id=template_id,
            character_id=character_id,
            positive_prompt=positive_prompt,
            negative_prompt=negative_prompt,
            seed_strategy=seed_strategy,
            seed=seed,
            checkpoint_name=checkpoint_name,
            sampler_name=sampler_name,
            scheduler=scheduler,
            width=width,
            height=height,
            count=count,
        )
        best_cfg = self.config["image"].get("best_of_n", {})
        clip = self.clip()
        character = self.get_character(character_id)
        identity = None
        ranking_prompt = positive_prompt
        if character:
            references = [
                Path(path)
                for path in character.get("reference_images", [])
            ]
            identity = CharacterIdentityService(clip, references)
            ranking_prompt = self._combine_prompt(
                character.get("generation_prompt", ""),
                positive_prompt,
            )

        ranking = CompositeRankingService(
            semantic=clip,
            tagger=self.tagger(),
            preference=PreferenceService(clip, self.feedback),
            identity=identity,
            semantic_weight=(
                float(best_cfg.get("semantic_weight", 0.50))
                if semantic_weight is None else float(semantic_weight)
            ),
            tag_weight=(
                float(best_cfg.get("tag_weight", 0.15))
                if tag_weight is None else float(tag_weight)
            ),
            preference_weight=(
                float(best_cfg.get("preference_weight", 0.15))
                if preference_weight is None else float(preference_weight)
            ),
            identity_weight=(
                float(best_cfg.get("identity_weight", 0.20))
                if identity_weight is None else float(identity_weight)
            ),
        )
        service = BestOfNService(
            generator=ComfyUIAdapter(self.config["image"]["base_url"]),
            ranking=ranking,
            evaluation_root=Path(self.config["paths"]["evaluation_outputs"]),
            review_root=self.dataset_root / "review",
        )
        required_tags = [
            item.strip()
            for item in required_tags_text.replace("\n", ",").split(",")
            if item.strip()
        ]
        return service.run_workflows(
            workflows,
            output_folder=Path(output_folder),
            prompt=ranking_prompt,
            top_k=int(top_k),
            required_tags=required_tags,
            timeout_seconds=float(
                self.config["image"].get("generation_timeout_seconds", 300)
            ),
            poll_seconds=float(
                self.config["image"].get("generation_poll_seconds", 1)
            ),
            settle_seconds=float(
                self.config["image"].get("generation_settle_seconds", 2)
            ),
        )

    @staticmethod
    def _best_of_n_summary(
        ranked: list[dict],
        manifest: Path,
        review_folder: Path,
    ) -> str:
        summary = "\n".join(
            (
                f"#{item['rank']} total={item['total_score']:.4f} "
                f"identity={item['identity_score']:.4f} "
                f"semantic={item['semantic_score']:.4f} "
                f"tags={item['tag_score']:.4f} "
                f"preference={item['preference_score']:.4f}"
            )
            for item in ranked
        )
        return summary + f"\nmanifest={manifest}\nreview={review_folder}"

    def best_of_n_template(
        self,
        template_id: str,
        output_folder: str,
        positive_prompt: str,
        negative_prompt: str,
        character_id: str | None,
        count: int,
        top_k: int,
        required_tags_text: str,
        seed_strategy: str,
        seed: int | None,
        checkpoint_name: str = "",
        sampler_name: str = "",
        scheduler: str = "",
        width: int | None = None,
        height: int | None = None,
        semantic_weight: float | None = None,
        tag_weight: float | None = None,
        preference_weight: float | None = None,
        identity_weight: float | None = None,
    ) -> tuple[str, list[str]]:
        ranked, manifest, review_folder = self._run_best_of_n_template(
            template_id=template_id,
            output_folder=output_folder,
            positive_prompt=positive_prompt,
            negative_prompt=negative_prompt,
            character_id=character_id,
            count=count,
            top_k=top_k,
            required_tags_text=required_tags_text,
            seed_strategy=seed_strategy,
            seed=seed,
            checkpoint_name=checkpoint_name,
            sampler_name=sampler_name,
            scheduler=scheduler,
            width=width,
            height=height,
            semantic_weight=semantic_weight,
            tag_weight=tag_weight,
            preference_weight=preference_weight,
            identity_weight=identity_weight,
        )
        summary = self._best_of_n_summary(ranked, manifest, review_folder)
        selected = [
            item["review_path"]
            for item in ranked
            if item.get("selected") and item.get("review_path")
        ]
        return summary, selected

    def best_of_n_workspace(
        self,
        template_id: str,
        output_folder: str,
        positive_prompt: str,
        negative_prompt: str,
        character_id: str | None,
        count: int,
        top_k: int,
        required_tags_text: str,
        seed_strategy: str,
        seed: int | None,
        checkpoint_name: str = "",
        sampler_name: str = "",
        scheduler: str = "",
        width: int | None = None,
        height: int | None = None,
        semantic_weight: float | None = None,
        tag_weight: float | None = None,
        preference_weight: float | None = None,
        identity_weight: float | None = None,
    ) -> tuple[str, list[tuple[str, str]], list[list], list[dict]]:
        ranked, manifest, review_folder = self._run_best_of_n_template(
            template_id=template_id,
            output_folder=output_folder,
            positive_prompt=positive_prompt,
            negative_prompt=negative_prompt,
            character_id=character_id,
            count=count,
            top_k=top_k,
            required_tags_text=required_tags_text,
            seed_strategy=seed_strategy,
            seed=seed,
            checkpoint_name=checkpoint_name,
            sampler_name=sampler_name,
            scheduler=scheduler,
            width=width,
            height=height,
            semantic_weight=semantic_weight,
            tag_weight=tag_weight,
            preference_weight=preference_weight,
            identity_weight=identity_weight,
        )
        summary = self._best_of_n_summary(ranked, manifest, review_folder)
        gallery = []
        rows = []
        for item in ranked:
            marker = " [REVIEW]" if item.get("selected") else ""
            caption = (
                f"#{item['rank']} total={item['total_score']:.3f}{marker}"
            )
            gallery.append((item["image_path"], caption))
            rows.append(
                [
                    int(item["rank"]),
                    round(float(item["total_score"]), 4),
                    round(float(item["semantic_score"]), 4),
                    round(float(item["tag_score"]), 4),
                    round(float(item["preference_score"]), 4),
                    round(float(item["identity_score"]), 4),
                    "yes" if item.get("selected") else "",
                ]
            )
        return summary, gallery, rows, ranked

    def best_of_n(
        self,
        workflow_path: str,
        output_folder: str,
        prompt: str,
        character_id: str | None,
        count: int,
        top_k: int,
        required_tags_text: str,
    ) -> tuple[str, list[str]]:
        best_cfg = self.config["image"].get("best_of_n", {})
        clip = self.clip()

        character = self.get_character(character_id)
        identity = None
        if character:
            references = [
                Path(path)
                for path in character.get("reference_images", [])
            ]
            identity = CharacterIdentityService(clip, references)
            if character.get("generation_prompt"):
                prompt = f"{prompt}, {character['generation_prompt']}".strip(", ")

        preference = PreferenceService(clip, self.feedback)
        ranking = CompositeRankingService(
            semantic=clip,
            tagger=self.tagger(),
            preference=preference,
            identity=identity,
            semantic_weight=float(best_cfg.get("semantic_weight", 0.50)),
            tag_weight=float(best_cfg.get("tag_weight", 0.15)),
            preference_weight=float(best_cfg.get("preference_weight", 0.15)),
            identity_weight=float(best_cfg.get("identity_weight", 0.20)),
        )
        service = BestOfNService(
            generator=ComfyUIAdapter(self.config["image"]["base_url"]),
            ranking=ranking,
            evaluation_root=Path(self.config["paths"]["evaluation_outputs"]),
            review_root=self.dataset_root / "review",
        )
        required_tags = [
            item.strip()
            for item in required_tags_text.replace("\n", ",").split(",")
            if item.strip()
        ]
        ranked, manifest, review_folder = service.run(
            workflow_path=Path(workflow_path),
            output_folder=Path(output_folder),
            prompt=prompt,
            count=int(count),
            top_k=int(top_k),
            required_tags=required_tags,
            timeout_seconds=float(
                self.config["image"].get("generation_timeout_seconds", 300)
            ),
            poll_seconds=float(
                self.config["image"].get("generation_poll_seconds", 1)
            ),
            settle_seconds=float(
                self.config["image"].get("generation_settle_seconds", 2)
            ),
        )
        lines = [
            (
                f"#{item['rank']} total={item['total_score']:.4f} "
                f"identity={item['identity_score']:.4f} "
                f"semantic={item['semantic_score']:.4f} "
                f"tags={item['tag_score']:.4f} "
                f"preference={item['preference_score']:.4f}"
            )
            for item in ranked
        ]
        summary = (
            "\n".join(lines)
            + f"\nmanifest={manifest}\nreview={review_folder}"
        )
        selected = [
            item["review_path"]
            for item in ranked
            if item.get("selected") and item.get("review_path")
        ]
        return summary, selected

    def review_collections(self) -> list[str]:
        root = self.dataset_root / "review"
        if not root.exists():
            return []
        return sorted(path.name for path in root.iterdir() if path.is_dir())

    def review_images(self, collection: str | None) -> list[str]:
        if not collection:
            return []
        folder = self.dataset_root / "review" / collection
        if not folder.exists():
            return []
        return [
            str(path)
            for path in sorted(folder.iterdir())
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
        ]

    def review_page(
        self,
        collection: str | None,
        *,
        query: str = "",
        page: int = 1,
        page_size: int = 50,
    ) -> dict:
        paths = self.review_images(collection)
        normalized = query.strip().lower()
        if normalized:
            filtered = []
            for image_path in paths:
                path = Path(image_path)
                caption_path = path.with_suffix(".txt")
                caption = ""
                if caption_path.exists():
                    try:
                        caption = caption_path.read_text(
                            encoding="utf-8",
                            errors="ignore",
                        )
                    except OSError:
                        caption = ""
                haystack = f"{path.name}\n{caption}".lower()
                if normalized in haystack:
                    filtered.append(image_path)
            paths = filtered

        size = max(1, min(int(page_size), 200))
        total = len(paths)
        page_count = max(1, (total + size - 1) // size)
        current = max(1, min(int(page), page_count))
        start = (current - 1) * size
        end = start + size
        return {
            "paths": paths[start:end],
            "total": total,
            "page": current,
            "page_size": size,
            "page_count": page_count,
        }

    def bulk_approve_review(self, image_paths: list[str]) -> dict:
        service = ManualReviewService(
            gold_root=self.dataset_root / "gold",
            rejected_root=self.dataset_root / "rejected",
            metadata=self.metadata,
            feedback=self.feedback,
        )
        succeeded = 0
        errors = []
        for image_path in image_paths:
            try:
                caption = self.review_caption(image_path)
                service.approve(Path(image_path), caption)
                succeeded += 1
            except Exception as exc:
                errors.append(f"{image_path}: {exc}")
        return {
            "requested": len(image_paths),
            "succeeded": succeeded,
            "failed": len(errors),
            "errors": errors,
        }

    def bulk_reject_review(self, image_paths: list[str]) -> dict:
        service = ManualReviewService(
            gold_root=self.dataset_root / "gold",
            rejected_root=self.dataset_root / "rejected",
            metadata=self.metadata,
            feedback=self.feedback,
        )
        succeeded = 0
        errors = []
        for image_path in image_paths:
            try:
                caption = self.review_caption(image_path)
                service.reject(Path(image_path), caption)
                succeeded += 1
            except Exception as exc:
                errors.append(f"{image_path}: {exc}")
        return {
            "requested": len(image_paths),
            "succeeded": succeeded,
            "failed": len(errors),
            "errors": errors,
        }

    def review_caption(self, image_path: str | None) -> str:
        if not image_path:
            return ""
        path = Path(image_path).with_suffix(".txt")
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def approve_review(self, image_path: str, caption: str) -> str:
        service = ManualReviewService(
            gold_root=self.dataset_root / "gold",
            rejected_root=self.dataset_root / "rejected",
            metadata=self.metadata,
            feedback=self.feedback,
        )
        return str(service.approve(Path(image_path), caption))

    def reject_review(self, image_path: str, caption: str) -> str:
        service = ManualReviewService(
            gold_root=self.dataset_root / "gold",
            rejected_root=self.dataset_root / "rejected",
            metadata=self.metadata,
            feedback=self.feedback,
        )
        return str(service.reject(Path(image_path), caption))

    def training_profiles(self) -> list[str]:
        return training_profile_names(self.config)

    def train(
        self,
        dataset_config: str,
        base_model: str,
        output_name: str,
        profile: str | None = None,
    ) -> str:
        trainer = SdScriptsAdapter(
            Path(self.config["paths"]["sd_scripts"]),
            str(self.config["training"].get("python", "python")),
            training_profile_script(self.config, profile),
            bool(self.config["training"].get("use_accelerate", True)),
            int(
                self.config["training"].get(
                    "num_cpu_threads_per_process",
                    4,
                )
            ),
        )
        service = TrainingService(
            trainer,
            registry=self.runs,
            trainer_name="sd-scripts",
        )
        request = TrainingRequest(
            dataset_config=Path(dataset_config).resolve(),
            output_dir=Path(self.config["paths"]["training_outputs"]).resolve(),
            output_name=output_name,
            base_model=base_model or None,
            mixed_precision=str(
                self.config["training"].get("mixed_precision", "bf16")
            ),
            extra_args=training_profile_args(self.config, profile),
        )
        run_id, exit_code = service.run_tracked(request)
        return f"run_id={run_id}, exit_code={exit_code}"

    def run_rows(self, limit: int = 30) -> list[list[str]]:
        rows = []
        for run in self.runs.list(limit=limit):
            rows.append(
                [
                    str(run["run_id"]),
                    str(run["status"]),
                    str(run["created_at"]),
                    str(run["output_name"]),
                ]
            )
        return rows

    @staticmethod
    def _count_images(root: Path) -> int:
        if not root.exists():
            return 0
        return sum(
            1
            for path in root.rglob("*")
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
        )
