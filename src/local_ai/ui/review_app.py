from __future__ import annotations

from pathlib import Path

from local_ai.application.manual_review_service import ManualReviewService
from local_ai.infrastructure.feedback_store import FeedbackStore
from local_ai.infrastructure.image_utils import IMAGE_SUFFIXES
from local_ai.infrastructure.metadata_store import MetadataStore


def launch_review_app(
    dataset_root: Path,
    metadata_root: Path,
    feedback_database: Path,
    host: str = "127.0.0.1",
    port: int = 7860,
) -> None:
    """Launch a local-only dataset review UI."""
    try:
        import gradio as gr
    except ImportError as exc:
        raise RuntimeError(
            "Review UI dependencies are missing. "
            "Install them with: pip install -r requirements-ui.txt"
        ) from exc

    review_root = dataset_root / "review"
    service = ManualReviewService(
        gold_root=dataset_root / "gold",
        rejected_root=dataset_root / "rejected",
        metadata=MetadataStore(metadata_root),
        feedback=FeedbackStore(feedback_database),
    )

    def collection_choices() -> list[str]:
        if not review_root.exists():
            return []
        return sorted(path.name for path in review_root.iterdir() if path.is_dir())

    def load_collection(name: str | None):
        if not name:
            return [], [], "", None, "", "No collection selected."
        folder = review_root / name
        paths = sorted(
            str(path)
            for path in folder.iterdir()
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
        )
        gallery = [(path, Path(path).name) for path in paths]
        return gallery, paths, "", None, "", f"{len(paths)} images"

    def select_image(paths: list[str], evt: gr.SelectData):
        index = evt.index[0] if isinstance(evt.index, tuple) else evt.index
        if not isinstance(index, int) or index >= len(paths):
            return "", None, ""
        path = Path(paths[index])
        sidecar = path.with_suffix(".txt")
        caption = sidecar.read_text(encoding="utf-8") if sidecar.exists() else ""
        return str(path), str(path), caption

    def refresh(name: str | None):
        return load_collection(name)

    def save(selected: str, caption: str):
        if not selected:
            return "Select an image first."
        service.save_caption(Path(selected), caption)
        return "Caption saved."

    def approve(name: str | None, selected: str, caption: str):
        values = load_collection(name)
        if not selected:
            return (*values[:-1], "Select an image first.")
        target = service.approve(Path(selected), caption)
        values = load_collection(name)
        return (*values[:-1], f"Approved -> {target}")

    def reject(name: str | None, selected: str, caption: str):
        values = load_collection(name)
        if not selected:
            return (*values[:-1], "Select an image first.")
        target = service.reject(Path(selected), caption)
        values = load_collection(name)
        return (*values[:-1], f"Rejected -> {target}")

    choices = collection_choices()
    initial = choices[0] if choices else None

    with gr.Blocks(title="Local AI Dataset Review") as app:
        gr.Markdown("# Dataset Review")
        gr.Markdown("Only explicit **Approve** promotes an image to gold.")

        with gr.Row():
            collection = gr.Dropdown(
                choices=choices,
                value=initial,
                label="Review collection",
            )
            refresh_button = gr.Button("Refresh")

        gallery = gr.Gallery(
            label="Review images",
            columns=5,
            type="filepath",
            allow_preview=True,
        )
        paths_state = gr.State([])
        selected_state = gr.State("")

        with gr.Row():
            selected_image = gr.Image(label="Selected", type="filepath")
            caption = gr.Textbox(label="Training caption / tags", lines=12)

        with gr.Row():
            save_button = gr.Button("Save caption")
            approve_button = gr.Button("Approve -> gold", variant="primary")
            reject_button = gr.Button("Reject")

        status = gr.Textbox(label="Status", interactive=False)

        outputs = [
            gallery,
            paths_state,
            selected_state,
            selected_image,
            caption,
            status,
        ]

        collection.change(
            load_collection,
            inputs=[collection],
            outputs=outputs,
            queue=False,
        )
        refresh_button.click(
            refresh,
            inputs=[collection],
            outputs=outputs,
            queue=False,
        )
        gallery.select(
            select_image,
            inputs=[paths_state],
            outputs=[selected_state, selected_image, caption],
            queue=False,
        )
        save_button.click(
            save,
            inputs=[selected_state, caption],
            outputs=[status],
            queue=False,
        )
        approve_button.click(
            approve,
            inputs=[collection, selected_state, caption],
            outputs=outputs,
        )
        reject_button.click(
            reject,
            inputs=[collection, selected_state, caption],
            outputs=outputs,
        )
        app.load(
            load_collection,
            inputs=[collection],
            outputs=outputs,
        )

    app.launch(
        server_name=host,
        server_port=port,
        share=False,
        inbrowser=True,
    )
