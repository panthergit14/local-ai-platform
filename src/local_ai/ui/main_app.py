from __future__ import annotations

from pathlib import Path

from local_ai.infrastructure.config import load_config
from local_ai.ui.backend import GuiBackend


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

    def choices():
        return backend.character_choices()

    def dropdown_update(value: str | None = None):
        return gr.Dropdown(choices=choices(), value=value)

    def load_profile(character_id: str | None):
        profile = backend.get_character(character_id)
        if not profile:
            return "", "", "", "", "", []
        return (
            profile.get("name", ""),
            profile.get("description", ""),
            profile.get("generation_prompt", ""),
            profile.get("negative_prompt", ""),
            profile.get("notes", ""),
            profile.get("reference_images", []),
        )

    def save_profile(
        character_id,
        name,
        description,
        generation_prompt,
        negative_prompt,
        notes,
    ):
        profile = backend.save_character(
            character_id,
            name,
            description,
            generation_prompt,
            negative_prompt,
            notes,
        )
        value = profile["character_id"]
        update = dropdown_update(value)
        status = f"Saved: {profile['name']} ({value})"
        return update, update, update, update, status

    def add_references(character_id, files):
        if not character_id:
            return [], "Save/select a character first."
        refs = backend.add_character_references(character_id, files or [])
        return refs, f"Reference images: {len(refs)}"

    def write_text(prompt, character_id, use_rag, top_k):
        return backend.generate_text(
            prompt,
            character_id=character_id,
            use_rag=bool(use_rag),
            top_k=int(top_k),
        )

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

    def submit_workflow(workflow):
        return backend.submit_workflow(workflow)

    def best_of_n(
        workflow,
        output_folder,
        prompt,
        character_id,
        count,
        top_k,
        required_tags,
    ):
        return backend.best_of_n(
            workflow,
            output_folder,
            prompt,
            character_id,
            int(count),
            int(top_k),
            required_tags,
        )

    def review_collection(name):
        paths = backend.review_images(name)
        gallery = [(path, Path(path).name) for path in paths]
        return gallery, paths, "", None, "", f"{len(paths)} images"

    def select_review(paths, evt: gr.SelectData):
        index = evt.index[0] if isinstance(evt.index, tuple) else evt.index
        if not isinstance(index, int) or index >= len(paths):
            return "", None, ""
        selected = paths[index]
        return selected, selected, backend.review_caption(selected)

    def approve_review(collection, selected, caption):
        if not selected:
            return *review_collection(collection)[:-1], "Select an image first."
        target = backend.approve_review(selected, caption)
        values = review_collection(collection)
        return *values[:-1], f"Approved -> {target}"

    def reject_review(collection, selected, caption):
        if not selected:
            return *review_collection(collection)[:-1], "Select an image first."
        target = backend.reject_review(selected, caption)
        values = review_collection(collection)
        return *values[:-1], f"Rejected -> {target}"

    def train(dataset_config, base_model, output_name):
        return backend.train(dataset_config, base_model, output_name)

    def refresh_runs():
        return backend.run_rows()

    initial_choices = choices()

    with gr.Blocks(title="Local AI Platform") as app:
        gr.Markdown(
            "# Local AI Platform\n"
            "Character profiles, writing, image generation, collection, review and training."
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
                    choices=initial_choices,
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

            with gr.Tab("Writer"):
                writer_character = gr.Dropdown(
                    choices=initial_choices,
                    value=None,
                    label="Character (optional)",
                )
                writer_prompt = gr.Textbox(
                    label="Request",
                    lines=8,
                )
                with gr.Row():
                    writer_rag = gr.Checkbox(label="Use local RAG", value=False)
                    writer_top_k = gr.Number(label="RAG top-k", value=5, precision=0)
                writer_button = gr.Button("Generate", variant="primary")
                writer_output = gr.Textbox(label="Generated text", lines=20)

            with gr.Tab("Image Generation"):
                image_character = gr.Dropdown(
                    choices=initial_choices,
                    value=None,
                    label="Character profile (optional)",
                )
                image_workflow = gr.Textbox(
                    label="ComfyUI API workflow JSON path",
                )
                image_output_folder = gr.Textbox(
                    label="ComfyUI output folder",
                )
                image_prompt = gr.Textbox(label="Ranking / generation prompt", lines=4)
                image_required_tags = gr.Textbox(
                    label="Required tags (comma or newline separated)",
                    lines=3,
                )
                with gr.Row():
                    image_count = gr.Number(label="Candidate count", value=16, precision=0)
                    image_top_k = gr.Number(label="Top-k to Review", value=4, precision=0)
                with gr.Row():
                    image_submit = gr.Button("Submit workflow once")
                    image_best = gr.Button("Best-of-N -> Review", variant="primary")
                image_status = gr.Textbox(label="Result", lines=12)
                image_gallery = gr.Gallery(label="Selected top candidates", columns=4)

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
                review_collection_dropdown = gr.Dropdown(
                    choices=backend.review_collections(),
                    value=None,
                    label="Review collection",
                )
                review_refresh = gr.Button("Refresh collection")
                review_gallery = gr.Gallery(
                    label="Images",
                    columns=5,
                    type="filepath",
                )
                review_paths = gr.State([])
                review_selected = gr.State("")
                with gr.Row():
                    review_image = gr.Image(label="Selected", type="filepath")
                    review_caption = gr.Textbox(
                        label="Caption / tags",
                        lines=12,
                    )
                with gr.Row():
                    review_approve = gr.Button("Approve -> gold", variant="primary")
                    review_reject = gr.Button("Reject")
                review_status = gr.Textbox(label="Status", interactive=False)

            with gr.Tab("Training"):
                train_config = gr.Textbox(
                    label="Dataset TOML",
                    value="training/configs/example.toml",
                )
                train_base = gr.Textbox(label="Base model path")
                train_name = gr.Textbox(label="Output name", value="local_ai_lora")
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
            ],
            outputs=[
                character_edit,
                writer_character,
                image_character,
                review_collection_dropdown,
                character_status,
            ],
        )
        character_add_refs.click(
            add_references,
            inputs=[character_edit, character_files],
            outputs=[character_gallery, character_status],
        )
        character_new.click(
            lambda: (None, "", "", "", "", "", []),
            outputs=[
                character_edit,
                character_name,
                character_description,
                character_prompt,
                character_negative,
                character_notes,
                character_gallery,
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

        image_submit.click(
            submit_workflow,
            inputs=image_workflow,
            outputs=image_status,
        )
        image_best.click(
            best_of_n,
            inputs=[
                image_workflow,
                image_output_folder,
                image_prompt,
                image_character,
                image_count,
                image_top_k,
                image_required_tags,
            ],
            outputs=[image_status, image_gallery],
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

        review_collection_dropdown.change(
            review_collection,
            inputs=review_collection_dropdown,
            outputs=[
                review_gallery,
                review_paths,
                review_selected,
                review_image,
                review_caption,
                review_status,
            ],
            queue=False,
        )
        review_refresh.click(
            review_collection,
            inputs=review_collection_dropdown,
            outputs=[
                review_gallery,
                review_paths,
                review_selected,
                review_image,
                review_caption,
                review_status,
            ],
            queue=False,
        )
        review_gallery.select(
            select_review,
            inputs=review_paths,
            outputs=[review_selected, review_image, review_caption],
            queue=False,
        )
        review_approve.click(
            approve_review,
            inputs=[
                review_collection_dropdown,
                review_selected,
                review_caption,
            ],
            outputs=[
                review_gallery,
                review_paths,
                review_selected,
                review_image,
                review_caption,
                review_status,
            ],
        )
        review_reject.click(
            reject_review,
            inputs=[
                review_collection_dropdown,
                review_selected,
                review_caption,
            ],
            outputs=[
                review_gallery,
                review_paths,
                review_selected,
                review_image,
                review_caption,
                review_status,
            ],
        )

        train_button.click(
            train,
            inputs=[train_config, train_base, train_name],
            outputs=train_status,
        )
        run_refresh.click(
            refresh_runs,
            outputs=run_table,
            queue=False,
        )

        app.load(backend.dashboard, outputs=dashboard)
        app.load(refresh_runs, outputs=run_table)

    app.launch(
        server_name=server_name,
        server_port=server_port,
        share=False,
        inbrowser=True,
    )
