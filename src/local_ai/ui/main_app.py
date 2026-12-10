from __future__ import annotations

from pathlib import Path

from local_ai.infrastructure.config import load_config
from local_ai.ui.backend import GuiBackend


_BINDING_KEYS = (
    "positive_prompt",
    "negative_prompt",
    "seed",
    "lora_name",
    "lora_strength_model",
    "lora_strength_clip",
    "checkpoint_name",
    "sampler_name",
    "scheduler",
    "width",
    "height",
)


def launch_main_app(
    config_path: str = "config.yaml",
    host: str | None = None,
    port: int | None = None,
) -> None:
    """Launch the integrated local AI GUI."""
    try:
        import gradio as gr
    except ImportError as exc:
        raise RuntimeError(
            "GUI dependencies are missing. "
            "Install them with: pip install -r requirements-ui.txt"
        ) from exc

    config = load_config(config_path)
    backend = GuiBackend(config)
    ui_config = config.get("review_ui", {})
    server_name = host or str(ui_config.get("host", "127.0.0.1"))
    server_port = port or int(ui_config.get("port", 7860))

    def character_choices():
        return backend.character_choices()

    def template_choices():
        return backend.workflow_template_choices()

    def character_dropdown(value: str | None = None):
        return gr.Dropdown(choices=character_choices(), value=value)

    def template_dropdown(value: str | None = None):
        return gr.Dropdown(choices=template_choices(), value=value)

    def load_profile(character_id: str | None):
        profile = backend.get_character(character_id)
        if not profile:
            return "", "", "", "", "", "", 1.0, 1.0, []
        return (
            profile.get("name", ""),
            profile.get("description", ""),
            profile.get("generation_prompt", ""),
            profile.get("negative_prompt", ""),
            profile.get("notes", ""),
            profile.get("lora_name", ""),
            float(profile.get("lora_strength_model", 1.0)),
            float(profile.get("lora_strength_clip", 1.0)),
            profile.get("reference_images", []),
        )

    def save_profile(
        character_id,
        name,
        description,
        generation_prompt,
        negative_prompt,
        notes,
        lora_name,
        lora_strength_model,
        lora_strength_clip,
    ):
        profile = backend.save_character(
            character_id,
            name,
            description,
            generation_prompt,
            negative_prompt,
            notes,
            lora_name,
            float(lora_strength_model),
            float(lora_strength_clip),
        )
        value = profile["character_id"]
        update = character_dropdown(value)
        status = f"Saved: {profile['name']} ({value})"
        return update, update, update, status

    def add_references(character_id, files):
        if not character_id:
            return [], "Save/select a character first."
        refs = backend.add_character_references(character_id, files or [])
        return refs, f"Reference images: {len(refs)}"

    def _binding_pair(bindings: dict, key: str) -> tuple[str | None, str | None]:
        binding = bindings.get(key) or {}
        node_id = str(binding.get("node_id", "")).strip() or None
        input_name = str(binding.get("input_name", "")).strip() or None
        return node_id, input_name

    def _input_dropdown(
        workflow_path: str,
        node_id: str | None,
        value: str | None = None,
    ):
        choices = backend.workflow_input_choices(workflow_path, node_id)
        valid_values = {choice[1] for choice in choices}
        selected = value if value in valid_values else None
        return gr.Dropdown(choices=choices, value=selected)

    def _binding_updates(
        workflow_path: str,
        node_choices,
        bindings: dict,
    ):
        updates = []
        valid_nodes = {choice[1] for choice in node_choices}
        for key in _BINDING_KEYS:
            node_id, input_name = _binding_pair(bindings, key)
            selected_node = node_id if node_id in valid_nodes else None
            updates.append(
                gr.Dropdown(
                    choices=node_choices,
                    value=selected_node,
                )
            )
            updates.append(
                _input_dropdown(
                    workflow_path,
                    selected_node,
                    input_name,
                )
            )
        return updates

    def inspect_template(workflow_path: str):
        result = backend.inspect_workflow_template(workflow_path)
        updates = _binding_updates(
            workflow_path,
            result["node_choices"],
            result["bindings"],
        )
        status = result["warning"] or "Connected to ComfyUI /object_info."
        return (*updates, result["summary"], status)

    def load_template(template_id: str | None):
        template = backend.get_workflow_template(template_id)
        if not template:
            empty = [
                gr.Dropdown(choices=[], value=None)
                for _ in range(22)
            ]
            return ("", "", *empty, "")
        workflow_path = template.get("source_workflow", "")
        result = backend.inspect_workflow_template(workflow_path)
        updates = _binding_updates(
            workflow_path,
            result["node_choices"],
            template.get("bindings", {}),
        )
        status = f"Loaded template: {template.get('name', '')}"
        if result["warning"]:
            status += f" | {result['warning']}"
        return (
            template.get("name", ""),
            workflow_path,
            *updates,
            status,
        )

    def update_binding_input(workflow_path: str, node_id: str | None):
        return _input_dropdown(workflow_path, node_id)

    def new_template():
        empty = [
            gr.Dropdown(choices=[], value=None)
            for _ in range(22)
        ]
        return (None, "", "", *empty, "", "")

    def save_template(
        template_id,
        name,
        workflow_path,
        positive_node,
        positive_input,
        negative_node,
        negative_input,
        seed_node,
        seed_input,
        lora_name_node,
        lora_name_input,
        lora_model_node,
        lora_model_input,
        lora_clip_node,
        lora_clip_input,
        checkpoint_node,
        checkpoint_input,
        sampler_node,
        sampler_input,
        scheduler_node,
        scheduler_input,
        width_node,
        width_input,
        height_node,
        height_input,
    ):
        raw_pairs = {
            "positive_prompt": (positive_node, positive_input),
            "negative_prompt": (negative_node, negative_input),
            "seed": (seed_node, seed_input),
            "lora_name": (lora_name_node, lora_name_input),
            "lora_strength_model": (lora_model_node, lora_model_input),
            "lora_strength_clip": (lora_clip_node, lora_clip_input),
            "checkpoint_name": (checkpoint_node, checkpoint_input),
            "sampler_name": (sampler_node, sampler_input),
            "scheduler": (scheduler_node, scheduler_input),
            "width": (width_node, width_input),
            "height": (height_node, height_input),
        }
        bindings = {
            key: (
                {"node_id": str(node).strip(), "input_name": str(input_name).strip()}
                if str(node).strip() and str(input_name).strip()
                else None
            )
            for key, (node, input_name) in raw_pairs.items()
        }
        template = backend.save_workflow_template(
            template_id,
            name,
            workflow_path,
            bindings,
        )
        value = template["template_id"]
        update = template_dropdown(value)
        return update, update, f"Saved template: {template['name']} ({value})"

    def preset_choices():
        return backend.generation_preset_choices()

    def preset_dropdown(value: str | None = None):
        return gr.Dropdown(choices=preset_choices(), value=value)

    def load_generation_preset(preset_id: str | None):
        preset = backend.get_generation_preset(preset_id)
        if not preset:
            return (
                "",
                "",
                "",
                "",
                character_dropdown(None),
                template_dropdown(None),
                gr.Dropdown(choices=[], value=None, allow_custom_value=True),
                gr.Dropdown(choices=[], value=None, allow_custom_value=True),
                gr.Dropdown(choices=[], value=None, allow_custom_value=True),
                1024,
                1024,
                "",
                "",
                "random",
                None,
                16,
                4,
                "",
                0.50,
                0.15,
                0.15,
                0.20,
                "No preset selected.",
            )

        template_id = preset.get("workflow_template_id")
        checkpoint_choices = backend.template_combo_choices(
            template_id,
            "checkpoint_name",
        )
        sampler_choices = backend.template_combo_choices(
            template_id,
            "sampler_name",
        )
        scheduler_choices = backend.template_combo_choices(
            template_id,
            "scheduler",
        )
        required_tags = ", ".join(preset.get("required_tags", []))
        preset_tags = ", ".join(preset.get("tags", []))
        return (
            preset.get("name", ""),
            preset.get("category", ""),
            preset.get("purpose", ""),
            preset_tags,
            character_dropdown(preset.get("character_id")),
            template_dropdown(template_id),
            gr.Dropdown(
                choices=checkpoint_choices,
                value=preset.get("checkpoint_name") or None,
                allow_custom_value=True,
            ),
            gr.Dropdown(
                choices=sampler_choices,
                value=preset.get("sampler_name") or None,
                allow_custom_value=True,
            ),
            gr.Dropdown(
                choices=scheduler_choices,
                value=preset.get("scheduler") or None,
                allow_custom_value=True,
            ),
            int(preset.get("width", 1024)),
            int(preset.get("height", 1024)),
            preset.get("additional_positive_prompt", ""),
            preset.get("additional_negative_prompt", ""),
            preset.get("seed_strategy", "random"),
            preset.get("seed"),
            int(preset.get("candidate_count", 16)),
            int(preset.get("top_k", 4)),
            required_tags,
            float(preset.get("semantic_weight", 0.50)),
            float(preset.get("tag_weight", 0.15)),
            float(preset.get("preference_weight", 0.15)),
            float(preset.get("identity_weight", 0.20)),
            f"Loaded preset: {preset.get('name', '')}",
        )

    def save_generation_preset(
        preset_id,
        preset_name,
        preset_category,
        preset_purpose,
        preset_tags,
        character_id,
        template_id,
        checkpoint_name,
        sampler_name,
        scheduler,
        width,
        height,
        positive_prompt,
        negative_prompt,
        seed_strategy,
        seed,
        candidate_count,
        top_k,
        required_tags,
        semantic_weight,
        tag_weight,
        preference_weight,
        identity_weight,
        update_existing,
    ):
        seed_value = None if seed in (None, "") else int(seed)
        target_id = preset_id if update_existing else None
        preset = backend.save_generation_preset(
            preset_id=target_id,
            name=preset_name,
            category=preset_category,
            purpose=preset_purpose,
            tags_text=preset_tags,
            character_id=character_id,
            workflow_template_id=template_id,
            checkpoint_name=checkpoint_name or "",
            sampler_name=sampler_name or "",
            scheduler=scheduler or "",
            width=int(width),
            height=int(height),
            additional_positive_prompt=positive_prompt,
            additional_negative_prompt=negative_prompt,
            seed_strategy=seed_strategy,
            seed=seed_value,
            candidate_count=int(candidate_count),
            top_k=int(top_k),
            required_tags_text=required_tags,
            semantic_weight=float(semantic_weight),
            tag_weight=float(tag_weight),
            preference_weight=float(preference_weight),
            identity_weight=float(identity_weight),
        )
        return (
            preset_dropdown(preset["preset_id"]),
            f"Saved preset: {preset['name']} ({preset['preset_id']})",
        )

    def bundle_choices():
        return backend.preset_bundle_choices()

    def bundle_dropdown(value: str | None = None):
        return gr.Dropdown(choices=bundle_choices(), value=value)

    def bundle_rows(preset_ids):
        rows = []
        for index, preset_id in enumerate(preset_ids or [], start=1):
            preset = backend.get_generation_preset(preset_id)
            name = preset.get("name", preset_id) if preset else f"MISSING: {preset_id}"
            rows.append([index, name, preset_id])
        return rows

    def load_preset_bundle(bundle_id: str | None):
        bundle = backend.get_preset_bundle(bundle_id)
        if not bundle:
            return "", "", "", "", [], [], "No Asset Set selected."
        preset_ids = list(bundle.get("preset_ids", []))
        missing = [
            preset_id
            for preset_id in preset_ids
            if backend.get_generation_preset(preset_id) is None
        ]
        status = f"Loaded Asset Set: {bundle.get('name', '')}"
        if missing:
            status += " | missing presets: " + ", ".join(missing)
        return (
            bundle.get("name", ""),
            bundle.get("description", ""),
            bundle.get("category", ""),
            ", ".join(bundle.get("tags", [])),
            bundle_rows(preset_ids),
            preset_ids,
            status,
        )

    def add_bundle_preset(preset_ids, preset_id):
        values = list(preset_ids or [])
        if preset_id:
            values.append(preset_id)
        return bundle_rows(values), values

    def select_bundle_row(evt: gr.SelectData):
        index = evt.index[0] if isinstance(evt.index, tuple) else evt.index
        return int(index) if isinstance(index, int) else -1

    def move_bundle_preset(preset_ids, selected_index, direction):
        values = list(preset_ids or [])
        index = int(selected_index)
        target = index + int(direction)
        if (
            index < 0
            or index >= len(values)
            or target < 0
            or target >= len(values)
        ):
            return bundle_rows(values), values, index
        values[index], values[target] = values[target], values[index]
        return bundle_rows(values), values, target

    def remove_bundle_preset(preset_ids, selected_index):
        values = list(preset_ids or [])
        index = int(selected_index)
        if 0 <= index < len(values):
            values.pop(index)
        return bundle_rows(values), values, -1

    def save_preset_bundle(
        bundle_id,
        name,
        description,
        category,
        tags,
        preset_ids,
        update_existing,
    ):
        target_id = bundle_id if update_existing else None
        bundle = backend.save_preset_bundle(
            bundle_id=target_id,
            name=name,
            description=description,
            category=category,
            tags_text=tags,
            preset_ids=list(preset_ids or []),
        )
        update = bundle_dropdown(bundle["bundle_id"])
        return update, f"Saved Asset Set: {bundle['name']} ({bundle['bundle_id']})"

    def enqueue_preset_bundle(bundle_id):
        if not bundle_id:
            return "Select an Asset Set.", backend.generation_queue_rows()
        status = backend.enqueue_preset_bundle(bundle_id)
        return status, backend.generation_queue_rows()

    def image_combo_updates(template_id: str | None):
        return (
            gr.Dropdown(
                choices=backend.template_combo_choices(
                    template_id,
                    "checkpoint_name",
                ),
                value=None,
                allow_custom_value=True,
            ),
            gr.Dropdown(
                choices=backend.template_combo_choices(
                    template_id,
                    "sampler_name",
                ),
                value=None,
                allow_custom_value=True,
            ),
            gr.Dropdown(
                choices=backend.template_combo_choices(
                    template_id,
                    "scheduler",
                ),
                value=None,
                allow_custom_value=True,
            ),
        )

    def write_text(prompt, character_id, use_rag, top_k):
        return backend.generate_text(
            prompt,
            character_id=character_id,
            use_rag=bool(use_rag),
            top_k=int(top_k),
        )

    def submit_template(
        template_id,
        character_id,
        positive_prompt,
        negative_prompt,
        seed_strategy,
        seed,
        checkpoint_name,
        sampler_name,
        scheduler,
        width,
        height,
    ):
        seed_value = None if seed in (None, "") else int(seed)
        return backend.submit_template(
            template_id,
            character_id,
            positive_prompt,
            negative_prompt,
            seed_strategy,
            seed_value,
            checkpoint_name or "",
            sampler_name or "",
            scheduler or "",
            int(width),
            int(height),
        )

    def best_of_n_workspace(
        template_id,
        output_folder,
        positive_prompt,
        negative_prompt,
        character_id,
        count,
        top_k,
        required_tags,
        seed_strategy,
        seed,
        checkpoint_name,
        sampler_name,
        scheduler,
        width,
        height,
        semantic_weight,
        tag_weight,
        preference_weight,
        identity_weight,
    ):
        seed_value = None if seed in (None, "") else int(seed)
        return backend.best_of_n_workspace(
            template_id,
            output_folder,
            positive_prompt,
            negative_prompt,
            character_id,
            int(count),
            int(top_k),
            required_tags,
            seed_strategy,
            seed_value,
            checkpoint_name or "",
            sampler_name or "",
            scheduler or "",
            int(width),
            int(height),
            float(semantic_weight),
            float(tag_weight),
            float(preference_weight),
            float(identity_weight),
        )

    def select_workspace_candidate(records, evt: gr.SelectData):
        index = evt.index[0] if isinstance(evt.index, tuple) else evt.index
        if not isinstance(index, int) or index < 0 or index >= len(records or []):
            return None, [], "", "", "", "Select a generated candidate."

        item = records[index]
        review_path = str(item.get("review_path") or "")
        tags = ", ".join(str(tag) for tag in item.get("tags", []))
        caption = backend.review_caption(review_path) if review_path else tags
        score_rows = [
            ["Rank", int(item["rank"])],
            ["Total", round(float(item["total_score"]), 4)],
            ["Semantic", round(float(item["semantic_score"]), 4)],
            ["Tags", round(float(item["tag_score"]), 4)],
            ["Preference", round(float(item["preference_score"]), 4)],
            ["Identity", round(float(item["identity_score"]), 4)],
        ]
        status = (
            "Top-k Review candidate. Approve / Reject is available."
            if review_path
            else "This candidate is outside top-k and is view-only."
        )
        return (
            item["image_path"],
            score_rows,
            tags,
            caption,
            review_path,
            status,
        )

    def approve_workspace_candidate(review_path, caption):
        if not review_path:
            return "", "Only top-k Review candidates can be approved here."
        target = backend.approve_review(review_path, caption)
        return "", f"Approved -> {target}"

    def reject_workspace_candidate(review_path, caption):
        if not review_path:
            return "", "Only top-k Review candidates can be rejected here."
        target = backend.reject_review(review_path, caption)
        return "", f"Rejected -> {target}"

    def queue_preset_choices(category, purpose, tags):
        return gr.Dropdown(
            choices=backend.generation_preset_choices(
                category=category or "",
                purpose=purpose or "",
                tags_text=tags or "",
            ),
            value=[],
            multiselect=True,
        )

    def refresh_generation_queue():
        return backend.generation_queue_rows()

    def enqueue_generation_queue(preset_ids):
        if not preset_ids:
            return "Select at least one preset.", backend.generation_queue_rows()
        status = backend.enqueue_generation_presets(list(preset_ids))
        return status, backend.generation_queue_rows()

    def run_generation_queue(output_folder, stop_on_error):
        status = backend.run_generation_queue(
            output_folder,
            stop_on_error=bool(stop_on_error),
        )
        return status, backend.generation_queue_rows()

    def clear_generation_queue():
        status = backend.clear_completed_generation_queue()
        return status, backend.generation_queue_rows()

    def collect_images(query, limit):
        status, output = backend.collect_images(query, int(limit))
        return status, str(output)

    def prepare_images(folder, query, threshold, generate_tags):
        value = None if threshold in (None, "") else float(threshold)
        return backend.prepare_images(
            folder,
            query,
            value,
            bool(generate_tags),
        )

    def move_review(folder):
        return backend.move_to_review(folder)

    def collect_text(urls, index_after):
        return backend.collect_text(urls, bool(index_after))

    def _review_gallery(paths, selected_paths):
        selected = set(selected_paths or [])
        return [
            (
                path,
                f"[SELECTED] {Path(path).name}"
                if path in selected else Path(path).name,
            )
            for path in paths
        ]

    def review_collection(
        name,
        query="",
        page=1,
        page_size=50,
        selected_paths=None,
        clear_selection=False,
        status="",
    ):
        selected = [] if clear_selection else list(selected_paths or [])
        result = backend.review_page(
            name,
            query=query or "",
            page=int(page or 1),
            page_size=int(page_size or 50),
        )
        existing = set(backend.review_images(name))
        selected = [path for path in selected if path in existing]
        paths = result["paths"]
        gallery = _review_gallery(paths, selected)
        page_info = (
            f"Page {result['page']} / {result['page_count']} · "
            f"{result['total']} images · {len(selected)} selected"
        )
        return (
            gallery,
            paths,
            selected,
            result["page"],
            page_info,
            str(len(selected)),
            "",
            None,
            "",
            status or f"{result['total']} images",
        )

    def change_review_page(
        name,
        query,
        page,
        page_size,
        selected_paths,
        delta,
    ):
        target = max(1, int(page or 1) + int(delta))
        return review_collection(
            name,
            query,
            target,
            page_size,
            selected_paths,
        )

    def select_review(paths, selected_paths, evt: gr.SelectData):
        index = evt.index[0] if isinstance(evt.index, tuple) else evt.index
        if not isinstance(index, int) or index < 0 or index >= len(paths):
            return (
                _review_gallery(paths, selected_paths),
                selected_paths,
                "",
                None,
                "",
                str(len(selected_paths or [])),
                "Select an image.",
            )

        selected = list(selected_paths or [])
        image_path = paths[index]
        if image_path in selected:
            selected.remove(image_path)
            action = "Deselected"
        else:
            selected.append(image_path)
            action = "Selected"

        return (
            _review_gallery(paths, selected),
            selected,
            image_path,
            image_path,
            backend.review_caption(image_path),
            str(len(selected)),
            f"{action}: {Path(image_path).name}",
        )

    def select_review_page(paths, selected_paths):
        selected = list(selected_paths or [])
        seen = set(selected)
        for path in paths:
            if path not in seen:
                selected.append(path)
                seen.add(path)
        return (
            _review_gallery(paths, selected),
            selected,
            str(len(selected)),
            f"Selected current page ({len(paths)} images).",
        )

    def invert_review_page(paths, selected_paths):
        selected = list(selected_paths or [])
        selected_set = set(selected)
        for path in paths:
            if path in selected_set:
                selected.remove(path)
                selected_set.remove(path)
            else:
                selected.append(path)
                selected_set.add(path)
        return (
            _review_gallery(paths, selected),
            selected,
            str(len(selected)),
            "Inverted selection on current page.",
        )

    def clear_review_selection(paths):
        return (
            _review_gallery(paths, []),
            [],
            "0",
            "Selection cleared.",
        )

    def approve_review(
        collection,
        query,
        page,
        page_size,
        selected_paths,
        selected,
        caption,
    ):
        if not selected:
            return review_collection(
                collection,
                query,
                page,
                page_size,
                selected_paths,
                status="Select an image first.",
            )
        target = backend.approve_review(selected, caption)
        remaining = [path for path in (selected_paths or []) if path != selected]
        return review_collection(
            collection,
            query,
            page,
            page_size,
            remaining,
            status=f"Approved -> {target}",
        )

    def reject_review(
        collection,
        query,
        page,
        page_size,
        selected_paths,
        selected,
        caption,
    ):
        if not selected:
            return review_collection(
                collection,
                query,
                page,
                page_size,
                selected_paths,
                status="Select an image first.",
            )
        target = backend.reject_review(selected, caption)
        remaining = [path for path in (selected_paths or []) if path != selected]
        return review_collection(
            collection,
            query,
            page,
            page_size,
            remaining,
            status=f"Rejected -> {target}",
        )

    def bulk_approve_review(collection, query, page, page_size, selected_paths):
        selected = list(selected_paths or [])
        if not selected:
            return review_collection(
                collection,
                query,
                page,
                page_size,
                selected,
                status="Select one or more images first.",
            )
        result = backend.bulk_approve_review(selected)
        message = (
            f"Bulk approve: {result['succeeded']}/{result['requested']} succeeded"
            f", {result['failed']} failed."
        )
        if result["errors"]:
            message += "\n" + "\n".join(result["errors"][:5])
        return review_collection(
            collection,
            query,
            page,
            page_size,
            [],
            status=message,
        )

    def bulk_reject_review(collection, query, page, page_size, selected_paths):
        selected = list(selected_paths or [])
        if not selected:
            return review_collection(
                collection,
                query,
                page,
                page_size,
                selected,
                status="Select one or more images first.",
            )
        result = backend.bulk_reject_review(selected)
        message = (
            f"Bulk reject: {result['succeeded']}/{result['requested']} succeeded"
            f", {result['failed']} failed."
        )
        if result["errors"]:
            message += "\n" + "\n".join(result["errors"][:5])
        return review_collection(
            collection,
            query,
            page,
            page_size,
            [],
            status=message,
        )

    def train(dataset_config, base_model, output_name, profile):
        return backend.train(dataset_config, base_model, output_name, profile)

    def refresh_runs():
        return backend.run_rows()

    initial_characters = character_choices()
    initial_templates = template_choices()
    initial_presets = preset_choices()
    initial_bundles = bundle_choices()
    initial_categories, initial_purposes, initial_tags = (
        backend.generation_preset_filter_values()
    )

    with gr.Blocks(title="Local AI Platform") as app:
        gr.Markdown(
            "# Local AI Platform\n"
            "Character profiles, workflow templates, writing, generation, "
            "collection, review and training."
        )

        with gr.Tabs():
            with gr.Tab("Dashboard"):
                dashboard = gr.Textbox(
                    label="System status",
                    lines=10,
                    interactive=False,
                )
                dashboard_refresh = gr.Button("Refresh")
                dashboard_refresh.click(
                    backend.dashboard,
                    outputs=dashboard,
                    queue=False,
                )

            with gr.Tab("Characters"):
                character_edit = gr.Dropdown(
                    choices=initial_characters,
                    value=None,
                    label="Character",
                )
                with gr.Row():
                    character_name = gr.Textbox(label="Name")
                    character_status = gr.Textbox(
                        label="Status",
                        interactive=False,
                    )
                character_description = gr.Textbox(
                    label="Setting / description",
                    lines=6,
                )
                character_prompt = gr.Textbox(
                    label="Generation prompt",
                    lines=4,
                )
                character_negative = gr.Textbox(
                    label="Negative prompt",
                    lines=3,
                )
                character_notes = gr.Textbox(
                    label="Notes",
                    lines=4,
                )
                with gr.Row():
                    character_lora = gr.Dropdown(
                        choices=backend.global_lora_choices(),
                        value=None,
                        label="LoRA filename (optional)",
                        allow_custom_value=True,
                    )
                    character_lora_model = gr.Number(
                        label="LoRA model strength",
                        value=1.0,
                    )
                    character_lora_clip = gr.Number(
                        label="LoRA CLIP strength",
                        value=1.0,
                    )
                character_files = gr.File(
                    label="Reference images",
                    file_count="multiple",
                    type="filepath",
                )
                character_gallery = gr.Gallery(
                    label="Saved references",
                    columns=5,
                )
                with gr.Row():
                    character_save = gr.Button("Save / Update", variant="primary")
                    character_add_refs = gr.Button("Add reference images")
                    character_new = gr.Button("New")

            with gr.Tab("Workflow Templates"):
                template_edit = gr.Dropdown(
                    choices=initial_templates,
                    value=None,
                    label="Template",
                )
                with gr.Row():
                    template_name = gr.Textbox(label="Template name")
                    template_status = gr.Textbox(label="Status", interactive=False)
                template_workflow = gr.Textbox(
                    label="ComfyUI API Workflow JSON path",
                )
                with gr.Row():
                    template_inspect = gr.Button("Analyze / Auto Detect")
                    template_save = gr.Button("Save Template", variant="primary")
                    template_new = gr.Button("New")
                template_nodes = gr.Textbox(
                    label="Detected nodes",
                    lines=10,
                    interactive=False,
                )

                gr.Markdown(
                    "### Bindings\n"
                    "NodeとInputはComfyUI `/object_info` とWorkflowから候補化されます。"
                )
                with gr.Row():
                    positive_node = gr.Dropdown(
                        choices=[],
                        label="Positive node",
                    )
                    positive_input = gr.Dropdown(
                        choices=[],
                        label="Positive input",
                    )
                with gr.Row():
                    negative_node = gr.Dropdown(
                        choices=[],
                        label="Negative node",
                    )
                    negative_input = gr.Dropdown(
                        choices=[],
                        label="Negative input",
                    )
                with gr.Row():
                    seed_node = gr.Dropdown(
                        choices=[],
                        label="Seed node",
                    )
                    seed_input = gr.Dropdown(
                        choices=[],
                        label="Seed input",
                    )
                with gr.Row():
                    lora_name_node = gr.Dropdown(
                        choices=[],
                        label="LoRA name node",
                    )
                    lora_name_input = gr.Dropdown(
                        choices=[],
                        label="LoRA name input",
                    )
                with gr.Row():
                    lora_model_node = gr.Dropdown(
                        choices=[],
                        label="LoRA model strength node",
                    )
                    lora_model_input = gr.Dropdown(
                        choices=[],
                        label="LoRA model strength input",
                    )
                with gr.Row():
                    lora_clip_node = gr.Dropdown(
                        choices=[],
                        label="LoRA CLIP strength node",
                    )
                    lora_clip_input = gr.Dropdown(
                        choices=[],
                        label="LoRA CLIP strength input",
                    )
                with gr.Row():
                    checkpoint_node = gr.Dropdown(
                        choices=[],
                        label="Checkpoint node",
                    )
                    checkpoint_input = gr.Dropdown(
                        choices=[],
                        label="Checkpoint input",
                    )
                with gr.Row():
                    sampler_node = gr.Dropdown(
                        choices=[],
                        label="Sampler node",
                    )
                    sampler_input = gr.Dropdown(
                        choices=[],
                        label="Sampler input",
                    )
                with gr.Row():
                    scheduler_node = gr.Dropdown(
                        choices=[],
                        label="Scheduler node",
                    )
                    scheduler_input = gr.Dropdown(
                        choices=[],
                        label="Scheduler input",
                    )
                with gr.Row():
                    width_node = gr.Dropdown(
                        choices=[],
                        label="Width node",
                    )
                    width_input = gr.Dropdown(
                        choices=[],
                        label="Width input",
                    )
                with gr.Row():
                    height_node = gr.Dropdown(
                        choices=[],
                        label="Height node",
                    )
                    height_input = gr.Dropdown(
                        choices=[],
                        label="Height input",
                    )

            with gr.Tab("Writer"):
                writer_character = gr.Dropdown(
                    choices=initial_characters,
                    value=None,
                    label="Character (optional)",
                )
                writer_prompt = gr.Textbox(label="Request", lines=8)
                with gr.Row():
                    writer_rag = gr.Checkbox(label="Use local RAG", value=False)
                    writer_top_k = gr.Number(label="RAG top-k", value=5, precision=0)
                writer_button = gr.Button("Generate", variant="primary")
                writer_output = gr.Textbox(label="Generated text", lines=20)

            with gr.Tab("Image Generation"):
                gr.Markdown(
                    "## Image Generation Workspace\n"
                    "左で条件を設定し、中央で候補を比較し、右で評価とReviewを行います。"
                )
                image_ranked_records = gr.State([])
                image_selected_review_path = gr.State("")

                with gr.Row(equal_height=False):
                    with gr.Column(scale=3, min_width=340):
                        gr.Markdown("### Generation Controls")

                        image_preset = gr.Dropdown(
                            choices=initial_presets,
                            value=None,
                            label="Generation Preset",
                        )
                        image_character = gr.Dropdown(
                            choices=initial_characters,
                            value=None,
                            label="Character Profile",
                        )
                        image_template = gr.Dropdown(
                            choices=initial_templates,
                            value=None,
                            label="Workflow Template",
                        )
                        image_output_folder = gr.Textbox(
                            label="ComfyUI output folder",
                        )

                        with gr.Accordion("Preset metadata / save", open=False):
                            image_preset_name = gr.Textbox(label="Preset name")
                            with gr.Row():
                                image_preset_category = gr.Textbox(
                                    label="Category",
                                    placeholder="portrait / face / sprite ...",
                                )
                                image_preset_purpose = gr.Textbox(
                                    label="Purpose",
                                    placeholder="normal / battle / walk ...",
                                )
                            image_preset_tags = gr.Textbox(
                                label="Preset tags",
                                placeholder="character, asset-set, ui ...",
                            )
                            with gr.Row():
                                image_preset_save_new = gr.Button("Save as new")
                                image_preset_update = gr.Button("Update selected")
                            image_preset_status = gr.Textbox(
                                label="Preset status",
                                interactive=False,
                            )

                        with gr.Accordion("Model / sampler / resolution", open=True):
                            image_checkpoint = gr.Dropdown(
                                choices=[],
                                value=None,
                                label="Checkpoint override",
                                allow_custom_value=True,
                            )
                            with gr.Row():
                                image_sampler = gr.Dropdown(
                                    choices=[],
                                    value=None,
                                    label="Sampler",
                                    allow_custom_value=True,
                                )
                                image_scheduler = gr.Dropdown(
                                    choices=[],
                                    value=None,
                                    label="Scheduler",
                                    allow_custom_value=True,
                                )
                            with gr.Row():
                                image_width = gr.Number(
                                    label="Width",
                                    value=1024,
                                    precision=0,
                                )
                                image_height = gr.Number(
                                    label="Height",
                                    value=1024,
                                    precision=0,
                                )

                        image_positive = gr.Textbox(
                            label="Additional positive prompt",
                            lines=5,
                        )
                        image_negative = gr.Textbox(
                            label="Additional negative prompt",
                            lines=3,
                        )

                        with gr.Accordion("Seed / Best-of-N / evaluation", open=False):
                            with gr.Row():
                                image_seed_strategy = gr.Dropdown(
                                    choices=["random", "increment", "fixed"],
                                    value="random",
                                    label="Seed strategy",
                                )
                                image_seed = gr.Number(
                                    label="Base / fixed seed",
                                    value=None,
                                    precision=0,
                                )
                            with gr.Row():
                                image_count = gr.Number(
                                    label="Candidate count",
                                    value=16,
                                    precision=0,
                                )
                                image_top_k = gr.Number(
                                    label="Top-k to Review",
                                    value=4,
                                    precision=0,
                                )
                            image_required_tags = gr.Textbox(
                                label="Required tags",
                                lines=2,
                            )
                            gr.Markdown("**Ranking weights**")
                            with gr.Row():
                                image_semantic_weight = gr.Number(
                                    label="Semantic",
                                    value=0.50,
                                )
                                image_tag_weight = gr.Number(
                                    label="Tags",
                                    value=0.15,
                                )
                            with gr.Row():
                                image_preference_weight = gr.Number(
                                    label="Preference",
                                    value=0.15,
                                )
                                image_identity_weight = gr.Number(
                                    label="Identity",
                                    value=0.20,
                                )

                        with gr.Row():
                            image_submit = gr.Button("Generate once")
                            image_best = gr.Button(
                                "Best-of-N -> Review",
                                variant="primary",
                            )

                    with gr.Column(scale=5, min_width=500):
                        gr.Markdown("### Generated Candidates")
                        image_gallery = gr.Gallery(
                            label="Best-of-N candidates",
                            columns=3,
                            height=650,
                            type="filepath",
                        )
                        image_rank_table = gr.Dataframe(
                            headers=[
                                "rank",
                                "total",
                                "semantic",
                                "tags",
                                "preference",
                                "identity",
                                "review",
                            ],
                            datatype=[
                                "number",
                                "number",
                                "number",
                                "number",
                                "number",
                                "number",
                                "str",
                            ],
                            interactive=False,
                            label="Candidate ranking",
                        )
                        image_status = gr.Textbox(
                            label="Generation result",
                            lines=7,
                            interactive=False,
                        )

                    with gr.Column(scale=2, min_width=300):
                        gr.Markdown("### Evaluation / Review")
                        image_preview = gr.Image(
                            label="Selected candidate",
                            type="filepath",
                            interactive=False,
                            height=360,
                        )
                        image_score_table = gr.Dataframe(
                            headers=["metric", "value"],
                            datatype=["str", "number"],
                            interactive=False,
                            label="Scores",
                        )
                        image_detected_tags = gr.Textbox(
                            label="Detected tags",
                            lines=4,
                            interactive=False,
                        )
                        image_review_caption = gr.Textbox(
                            label="Review caption / tags",
                            lines=5,
                        )
                        with gr.Row():
                            image_workspace_approve = gr.Button(
                                "Approve -> gold",
                                variant="primary",
                            )
                            image_workspace_reject = gr.Button("Reject")
                        image_review_status = gr.Textbox(
                            label="Review status",
                            lines=3,
                            interactive=False,
                        )

            with gr.Tab("Asset Sets"):
                gr.Markdown(
                    "Generation Presetの順序付きセットを保存し、1操作でQueueへ展開します。"
                )
                asset_bundle = gr.Dropdown(
                    choices=initial_bundles,
                    value=None,
                    label="Asset Set",
                )
                with gr.Row():
                    asset_name = gr.Textbox(label="Name")
                    asset_category = gr.Textbox(
                        label="Category",
                        placeholder="character-assets / npc-assets ...",
                    )
                    asset_tags = gr.Textbox(
                        label="Tags",
                        placeholder="character, full-set ...",
                    )
                asset_description = gr.Textbox(
                    label="Description",
                    lines=3,
                )
                with gr.Row():
                    asset_add_preset = gr.Dropdown(
                        choices=initial_presets,
                        value=None,
                        label="Preset to add",
                    )
                    asset_add_button = gr.Button("Add Preset")
                asset_preset_ids = gr.State([])
                asset_selected_index = gr.State(-1)
                asset_table = gr.Dataframe(
                    headers=["order", "preset", "preset_id"],
                    datatype=["number", "str", "str"],
                    interactive=False,
                    label="Ordered presets",
                )
                with gr.Row():
                    asset_up = gr.Button("Move Up")
                    asset_down = gr.Button("Move Down")
                    asset_remove = gr.Button("Remove")
                with gr.Row():
                    asset_save_new = gr.Button("Save as new")
                    asset_update = gr.Button("Update selected")
                    asset_enqueue = gr.Button(
                        "Add Asset Set to Queue",
                        variant="primary",
                    )
                asset_status = gr.Textbox(
                    label="Asset Set status",
                    interactive=False,
                )

            with gr.Tab("Generation Queue"):
                gr.Markdown(
                    "複数Generation Presetを選択し、GPU競合を避けるため順番に実行します。"
                )
                with gr.Row():
                    queue_category = gr.Dropdown(
                        choices=[""] + initial_categories,
                        value="",
                        label="Category filter",
                    )
                    queue_purpose = gr.Dropdown(
                        choices=[""] + initial_purposes,
                        value="",
                        label="Purpose filter",
                    )
                    queue_tags = gr.Textbox(
                        label="Required preset tags",
                        placeholder="tag1, tag2",
                    )
                queue_presets = gr.Dropdown(
                    choices=backend.generation_preset_choices(),
                    value=[],
                    multiselect=True,
                    label="Presets to enqueue",
                )
                queue_output_folder = gr.Textbox(
                    label="ComfyUI output folder",
                )
                queue_stop_on_error = gr.Checkbox(
                    label="Stop queue on first error",
                    value=False,
                )
                with gr.Row():
                    queue_add = gr.Button("Add selected to Queue")
                    queue_run = gr.Button("Run queued", variant="primary")
                    queue_clear = gr.Button("Clear completed")
                    queue_refresh = gr.Button("Refresh")
                queue_status = gr.Textbox(
                    label="Queue status",
                    interactive=False,
                )
                queue_table = gr.Dataframe(
                    headers=[
                        "position",
                        "preset",
                        "status",
                        "batch",
                        "error",
                    ],
                    datatype=["str", "str", "str", "str", "str"],
                    interactive=False,
                )

            with gr.Tab("Image Collection"):
                collect_query = gr.Textbox(label="Search query")
                collect_limit = gr.Number(label="Limit", value=30, precision=0)
                collect_button = gr.Button("Collect", variant="primary")
                collect_status = gr.Textbox(label="Collection status")
                collect_folder = gr.Textbox(label="Raw folder")
                with gr.Row():
                    prepare_threshold = gr.Number(
                        label="Semantic threshold",
                        value=0.60,
                    )
                    prepare_tags = gr.Checkbox(
                        label="Generate WD tags",
                        value=True,
                    )
                with gr.Row():
                    prepare_button = gr.Button("Prepare")
                    review_button = gr.Button("Move to Review")
                prepare_status = gr.Textbox(label="Preparation / Review status")

            with gr.Tab("Text Collection"):
                text_urls = gr.Textbox(
                    label="URLs (one per line)",
                    lines=10,
                )
                text_index = gr.Checkbox(
                    label="Re-index local RAG after collection",
                    value=False,
                )
                text_collect = gr.Button("Collect text", variant="primary")
                text_output = gr.Textbox(
                    label="Saved Markdown files",
                    lines=10,
                )

            with gr.Tab("Dataset / Review"):
                gr.Markdown(
                    "## Bulk Review Workspace\n"
                    "Galleryをクリックして複数選択し、ページ単位または選択単位で"
                    "Approve / Rejectできます。"
                )
                review_paths = gr.State([])
                review_selected_paths = gr.State([])
                review_selected = gr.State("")

                with gr.Row():
                    review_collection_dropdown = gr.Dropdown(
                        choices=backend.review_collections(),
                        value=None,
                        label="Review collection",
                        scale=3,
                    )
                    review_filter = gr.Textbox(
                        label="Filter filename / caption",
                        placeholder="tag or filename",
                        scale=3,
                    )
                    review_page_size = gr.Dropdown(
                        choices=[25, 50, 100, 200],
                        value=50,
                        label="Page size",
                        scale=1,
                    )
                    review_refresh = gr.Button("Apply / Refresh", scale=1)

                with gr.Row():
                    review_prev = gr.Button("Previous")
                    review_page_number = gr.Number(
                        value=1,
                        precision=0,
                        label="Page",
                    )
                    review_next = gr.Button("Next")
                    review_page_info = gr.Textbox(
                        label="Page / selection",
                        interactive=False,
                        scale=3,
                    )

                with gr.Row():
                    review_select_page = gr.Button("Select page")
                    review_invert_page = gr.Button("Invert page")
                    review_clear_selection = gr.Button("Clear selection")
                    review_selected_count = gr.Textbox(
                        value="0",
                        label="Selected",
                        interactive=False,
                    )

                review_gallery = gr.Gallery(
                    label="Images · click to toggle selection",
                    columns=6,
                    rows=5,
                    height=720,
                    type="filepath",
                    allow_preview=True,
                )

                gr.Markdown("### Selected image")
                with gr.Row():
                    review_image = gr.Image(
                        label="Preview",
                        type="filepath",
                        height=420,
                    )
                    review_caption = gr.Textbox(
                        label="Caption / tags",
                        lines=16,
                    )

                with gr.Row():
                    review_approve = gr.Button(
                        "Approve current -> gold",
                        variant="primary",
                    )
                    review_reject = gr.Button("Reject current")

                gr.Markdown("### Bulk actions")
                with gr.Row():
                    review_bulk_approve = gr.Button(
                        "Approve selected -> gold",
                        variant="primary",
                    )
                    review_bulk_reject = gr.Button("Reject selected")

                review_status = gr.Textbox(
                    label="Status",
                    lines=5,
                    interactive=False,
                )

            with gr.Tab("Training"):
                train_config = gr.Textbox(
                    label="Dataset TOML",
                    value="training/configs/example.toml",
                )
                train_base = gr.Textbox(label="Base model path")
                with gr.Row():
                    train_name = gr.Textbox(
                        label="Output name",
                        value="local_ai_lora",
                    )
                    train_profile = gr.Dropdown(
                        choices=backend.training_profiles(),
                        value=str(
                            backend.config["training"].get(
                                "default_profile",
                                "standard_lora",
                            )
                        ),
                        label="Training profile",
                    )
                train_button = gr.Button("Start training", variant="primary")
                train_status = gr.Textbox(label="Training result")
                run_refresh = gr.Button("Refresh runs")
                run_table = gr.Dataframe(
                    headers=["run_id", "status", "created_at", "output_name"],
                    datatype=["str", "str", "str", "str"],
                    interactive=False,
                )

        character_edit.change(
            load_profile,
            inputs=character_edit,
            outputs=[
                character_name,
                character_description,
                character_prompt,
                character_negative,
                character_notes,
                character_lora,
                character_lora_model,
                character_lora_clip,
                character_gallery,
            ],
            queue=False,
        )

        character_save.click(
            save_profile,
            inputs=[
                character_edit,
                character_name,
                character_description,
                character_prompt,
                character_negative,
                character_notes,
                character_lora,
                character_lora_model,
                character_lora_clip,
            ],
            outputs=[
                character_edit,
                writer_character,
                image_character,
                character_status,
            ],
        )
        character_add_refs.click(
            add_references,
            inputs=[character_edit, character_files],
            outputs=[character_gallery, character_status],
        )
        character_new.click(
            lambda: (None, "", "", "", "", "", "", 1.0, 1.0, []),
            outputs=[
                character_edit,
                character_name,
                character_description,
                character_prompt,
                character_negative,
                character_notes,
                character_lora,
                character_lora_model,
                character_lora_clip,
                character_gallery,
            ],
            queue=False,
        )

        template_edit.change(
            load_template,
            inputs=template_edit,
            outputs=[
                template_name,
                template_workflow,
                positive_node,
                positive_input,
                negative_node,
                negative_input,
                seed_node,
                seed_input,
                lora_name_node,
                lora_name_input,
                lora_model_node,
                lora_model_input,
                lora_clip_node,
                lora_clip_input,
                checkpoint_node,
                checkpoint_input,
                sampler_node,
                sampler_input,
                scheduler_node,
                scheduler_input,
                width_node,
                width_input,
                height_node,
                height_input,
                template_status,
            ],
            queue=False,
        )
        template_inspect.click(
            inspect_template,
            inputs=template_workflow,
            outputs=[
                positive_node,
                positive_input,
                negative_node,
                negative_input,
                seed_node,
                seed_input,
                lora_name_node,
                lora_name_input,
                lora_model_node,
                lora_model_input,
                lora_clip_node,
                lora_clip_input,
                checkpoint_node,
                checkpoint_input,
                sampler_node,
                sampler_input,
                scheduler_node,
                scheduler_input,
                width_node,
                width_input,
                height_node,
                height_input,
                template_nodes,
                template_status,
            ],
        )

        for node_component, input_component in (
            (positive_node, positive_input),
            (negative_node, negative_input),
            (seed_node, seed_input),
            (lora_name_node, lora_name_input),
            (lora_model_node, lora_model_input),
            (lora_clip_node, lora_clip_input),
            (checkpoint_node, checkpoint_input),
            (sampler_node, sampler_input),
            (scheduler_node, scheduler_input),
            (width_node, width_input),
            (height_node, height_input),
        ):
            node_component.change(
                update_binding_input,
                inputs=[template_workflow, node_component],
                outputs=input_component,
                queue=False,
            )
        template_save.click(
            save_template,
            inputs=[
                template_edit,
                template_name,
                template_workflow,
                positive_node,
                positive_input,
                negative_node,
                negative_input,
                seed_node,
                seed_input,
                lora_name_node,
                lora_name_input,
                lora_model_node,
                lora_model_input,
                lora_clip_node,
                lora_clip_input,
                checkpoint_node,
                checkpoint_input,
                sampler_node,
                sampler_input,
                scheduler_node,
                scheduler_input,
                width_node,
                width_input,
                height_node,
                height_input,
            ],
            outputs=[template_edit, image_template, template_status],
        )
        template_new.click(
            new_template,
            outputs=[
                template_edit,
                template_name,
                template_workflow,
                positive_node,
                positive_input,
                negative_node,
                negative_input,
                seed_node,
                seed_input,
                lora_name_node,
                lora_name_input,
                lora_model_node,
                lora_model_input,
                lora_clip_node,
                lora_clip_input,
                checkpoint_node,
                checkpoint_input,
                sampler_node,
                sampler_input,
                scheduler_node,
                scheduler_input,
                width_node,
                width_input,
                height_node,
                height_input,
                template_nodes,
                template_status,
            ],
            queue=False,
        )

        writer_button.click(
            write_text,
            inputs=[
                writer_prompt,
                writer_character,
                writer_rag,
                writer_top_k,
            ],
            outputs=writer_output,
        )

        image_preset.change(
            load_generation_preset,
            inputs=image_preset,
            outputs=[
                image_preset_name,
                image_preset_category,
                image_preset_purpose,
                image_preset_tags,
                image_character,
                image_template,
                image_checkpoint,
                image_sampler,
                image_scheduler,
                image_width,
                image_height,
                image_positive,
                image_negative,
                image_seed_strategy,
                image_seed,
                image_count,
                image_top_k,
                image_required_tags,
                image_semantic_weight,
                image_tag_weight,
                image_preference_weight,
                image_identity_weight,
                image_preset_status,
            ],
            queue=False,
        )

        preset_inputs = [
            image_preset,
            image_preset_name,
            image_preset_category,
            image_preset_purpose,
            image_preset_tags,
            image_character,
            image_template,
            image_checkpoint,
            image_sampler,
            image_scheduler,
            image_width,
            image_height,
            image_positive,
            image_negative,
            image_seed_strategy,
            image_seed,
            image_count,
            image_top_k,
            image_required_tags,
            image_semantic_weight,
            image_tag_weight,
            image_preference_weight,
            image_identity_weight,
        ]
        image_preset_save_new.click(
            lambda *values: save_generation_preset(*values, False),
            inputs=preset_inputs,
            outputs=[image_preset, image_preset_status],
        )
        image_preset_update.click(
            lambda *values: save_generation_preset(*values, True),
            inputs=preset_inputs,
            outputs=[image_preset, image_preset_status],
        )

        image_template.change(
            image_combo_updates,
            inputs=image_template,
            outputs=[
                image_checkpoint,
                image_sampler,
                image_scheduler,
            ],
            queue=False,
        )

        image_submit.click(
            submit_template,
            inputs=[
                image_template,
                image_character,
                image_positive,
                image_negative,
                image_seed_strategy,
                image_seed,
                image_checkpoint,
                image_sampler,
                image_scheduler,
                image_width,
                image_height,
            ],
            outputs=image_status,
        )
        image_best.click(
            best_of_n_workspace,
            inputs=[
                image_template,
                image_output_folder,
                image_positive,
                image_negative,
                image_character,
                image_count,
                image_top_k,
                image_required_tags,
                image_seed_strategy,
                image_seed,
                image_checkpoint,
                image_sampler,
                image_scheduler,
                image_width,
                image_height,
                image_semantic_weight,
                image_tag_weight,
                image_preference_weight,
                image_identity_weight,
            ],
            outputs=[
                image_status,
                image_gallery,
                image_rank_table,
                image_ranked_records,
            ],
        )
        image_gallery.select(
            select_workspace_candidate,
            inputs=image_ranked_records,
            outputs=[
                image_preview,
                image_score_table,
                image_detected_tags,
                image_review_caption,
                image_selected_review_path,
                image_review_status,
            ],
            queue=False,
        )
        image_workspace_approve.click(
            approve_workspace_candidate,
            inputs=[
                image_selected_review_path,
                image_review_caption,
            ],
            outputs=[
                image_selected_review_path,
                image_review_status,
            ],
        )
        image_workspace_reject.click(
            reject_workspace_candidate,
            inputs=[
                image_selected_review_path,
                image_review_caption,
            ],
            outputs=[
                image_selected_review_path,
                image_review_status,
            ],
        )

        asset_bundle.change(
            load_preset_bundle,
            inputs=asset_bundle,
            outputs=[
                asset_name,
                asset_description,
                asset_category,
                asset_tags,
                asset_table,
                asset_preset_ids,
                asset_status,
            ],
            queue=False,
        )
        asset_add_button.click(
            add_bundle_preset,
            inputs=[asset_preset_ids, asset_add_preset],
            outputs=[asset_table, asset_preset_ids],
            queue=False,
        )
        asset_table.select(
            select_bundle_row,
            outputs=asset_selected_index,
            queue=False,
        )
        asset_up.click(
            lambda ids, index: move_bundle_preset(ids, index, -1),
            inputs=[asset_preset_ids, asset_selected_index],
            outputs=[asset_table, asset_preset_ids, asset_selected_index],
            queue=False,
        )
        asset_down.click(
            lambda ids, index: move_bundle_preset(ids, index, 1),
            inputs=[asset_preset_ids, asset_selected_index],
            outputs=[asset_table, asset_preset_ids, asset_selected_index],
            queue=False,
        )
        asset_remove.click(
            remove_bundle_preset,
            inputs=[asset_preset_ids, asset_selected_index],
            outputs=[asset_table, asset_preset_ids, asset_selected_index],
            queue=False,
        )

        asset_save_inputs = [
            asset_bundle,
            asset_name,
            asset_description,
            asset_category,
            asset_tags,
            asset_preset_ids,
        ]
        asset_save_new.click(
            lambda *values: save_preset_bundle(*values, False),
            inputs=asset_save_inputs,
            outputs=[asset_bundle, asset_status],
        )
        asset_update.click(
            lambda *values: save_preset_bundle(*values, True),
            inputs=asset_save_inputs,
            outputs=[asset_bundle, asset_status],
        )
        asset_enqueue.click(
            enqueue_preset_bundle,
            inputs=asset_bundle,
            outputs=[asset_status, queue_table],
        )

        for filter_component in (
            queue_category,
            queue_purpose,
            queue_tags,
        ):
            filter_component.change(
                queue_preset_choices,
                inputs=[queue_category, queue_purpose, queue_tags],
                outputs=queue_presets,
                queue=False,
            )

        queue_add.click(
            enqueue_generation_queue,
            inputs=queue_presets,
            outputs=[queue_status, queue_table],
        )
        queue_run.click(
            run_generation_queue,
            inputs=[queue_output_folder, queue_stop_on_error],
            outputs=[queue_status, queue_table],
            concurrency_limit=1,
        )
        queue_clear.click(
            clear_generation_queue,
            outputs=[queue_status, queue_table],
            queue=False,
        )
        queue_refresh.click(
            refresh_generation_queue,
            outputs=queue_table,
            queue=False,
        )

        collect_button.click(
            collect_images,
            inputs=[collect_query, collect_limit],
            outputs=[collect_status, collect_folder],
        )
        prepare_button.click(
            prepare_images,
            inputs=[
                collect_folder,
                collect_query,
                prepare_threshold,
                prepare_tags,
            ],
            outputs=prepare_status,
        )
        review_button.click(
            move_review,
            inputs=collect_folder,
            outputs=prepare_status,
        )

        text_collect.click(
            collect_text,
            inputs=[text_urls, text_index],
            outputs=text_output,
        )

        review_outputs = [
            review_gallery,
            review_paths,
            review_selected_paths,
            review_page_number,
            review_page_info,
            review_selected_count,
            review_selected,
            review_image,
            review_caption,
            review_status,
        ]

        review_collection_dropdown.change(
            lambda name, query, page, page_size, selected: review_collection(
                name,
                query,
                page,
                page_size,
                selected,
                clear_selection=True,
            ),
            inputs=[
                review_collection_dropdown,
                review_filter,
                review_page_number,
                review_page_size,
                review_selected_paths,
            ],
            outputs=review_outputs,
            queue=False,
        )
        review_refresh.click(
            review_collection,
            inputs=[
                review_collection_dropdown,
                review_filter,
                review_page_number,
                review_page_size,
                review_selected_paths,
            ],
            outputs=review_outputs,
            queue=False,
        )
        review_prev.click(
            lambda name, query, page, size, selected: change_review_page(
                name,
                query,
                page,
                size,
                selected,
                -1,
            ),
            inputs=[
                review_collection_dropdown,
                review_filter,
                review_page_number,
                review_page_size,
                review_selected_paths,
            ],
            outputs=review_outputs,
            queue=False,
        )
        review_next.click(
            lambda name, query, page, size, selected: change_review_page(
                name,
                query,
                page,
                size,
                selected,
                1,
            ),
            inputs=[
                review_collection_dropdown,
                review_filter,
                review_page_number,
                review_page_size,
                review_selected_paths,
            ],
            outputs=review_outputs,
            queue=False,
        )
        review_gallery.select(
            select_review,
            inputs=[review_paths, review_selected_paths],
            outputs=[
                review_gallery,
                review_selected_paths,
                review_selected,
                review_image,
                review_caption,
                review_selected_count,
                review_status,
            ],
            queue=False,
        )
        review_select_page.click(
            select_review_page,
            inputs=[review_paths, review_selected_paths],
            outputs=[
                review_gallery,
                review_selected_paths,
                review_selected_count,
                review_status,
            ],
            queue=False,
        )
        review_invert_page.click(
            invert_review_page,
            inputs=[review_paths, review_selected_paths],
            outputs=[
                review_gallery,
                review_selected_paths,
                review_selected_count,
                review_status,
            ],
            queue=False,
        )
        review_clear_selection.click(
            clear_review_selection,
            inputs=review_paths,
            outputs=[
                review_gallery,
                review_selected_paths,
                review_selected_count,
                review_status,
            ],
            queue=False,
        )
        review_approve.click(
            approve_review,
            inputs=[
                review_collection_dropdown,
                review_filter,
                review_page_number,
                review_page_size,
                review_selected_paths,
                review_selected,
                review_caption,
            ],
            outputs=review_outputs,
        )
        review_reject.click(
            reject_review,
            inputs=[
                review_collection_dropdown,
                review_filter,
                review_page_number,
                review_page_size,
                review_selected_paths,
                review_selected,
                review_caption,
            ],
            outputs=review_outputs,
        )
        review_bulk_approve.click(
            bulk_approve_review,
            inputs=[
                review_collection_dropdown,
                review_filter,
                review_page_number,
                review_page_size,
                review_selected_paths,
            ],
            outputs=review_outputs,
        )
        review_bulk_reject.click(
            bulk_reject_review,
            inputs=[
                review_collection_dropdown,
                review_filter,
                review_page_number,
                review_page_size,
                review_selected_paths,
            ],
            outputs=review_outputs,
        )

        train_button.click(
            train,
            inputs=[train_config, train_base, train_name, train_profile],
            outputs=train_status,
        )
        run_refresh.click(
            refresh_runs,
            outputs=run_table,
            queue=False,
        )

        app.load(backend.dashboard, outputs=dashboard)
        app.load(refresh_runs, outputs=run_table)
        app.load(refresh_generation_queue, outputs=queue_table)

    app.launch(
        server_name=server_name,
        server_port=server_port,
        share=False,
        inbrowser=True,
    )
