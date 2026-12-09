# ADR-0004: Generic Character Profiles and integrated local GUI

- Status: Accepted
- Date: 2026-12-09

## Context

The project had reached a point where repeated CLI execution was too costly for normal creative work. Character-specific evaluation also needed to be generic rather than tied to any one named character.

## Decision

- Introduce persistent generic Character Profiles.
- Store name, description, generation prompt, negative prompt, notes and multiple reference images.
- Compute Character Identity Score from the normalized centroid of OpenCLIP image embeddings of the registered reference images.
- Add Identity Score as an optional fourth Best-of-N ranking axis.
- Keep identity optional: if no character or no references are selected, the remaining ranking weights are re-normalized.
- Build the primary interactive application with Gradio Blocks/Tabs.
- Keep CLI commands as automation/debugging interfaces.
- Separate GUI presentation from application logic through GuiBackend.
- Add URL-to-Markdown web text collection with Trafilatura for the local RAG knowledge directory.

## Rationale

Gradio Blocks provides a Python-native event/layout model suitable for combining multiple related tools into tabs. Multiple uploaded files can be accepted as reference images. OpenCLIP embeddings allow image-to-image similarity using normalized vectors without adding a separate identity model.

Trafilatura is used for URL text collection because it extracts main page content and can serialize it as Markdown while excluding common page boilerplate.

## Consequences

Positive:
- no character names are hard-coded
- users can define new characters from the GUI
- reference images influence ranking without retraining
- routine generation/collection/review/training no longer requires repeated CLI commands
- CLI and GUI share the same application services

Trade-offs:
- OpenCLIP identity is a broad visual-semantic similarity signal, not a face/character recognition guarantee
- large reference sets should eventually cache embeddings
- GUI training currently blocks one queued UI job until the local subprocess finishes
- ComfyUI workflow prompt injection remains workflow-specific and is not hard-coded in Phase 5

## Future options

- cached character reference embeddings
- dedicated face/character embedding adapters
- per-character LoRA association
- workflow prompt-node mappings/templates
- background training process monitor
- browser-based dataset metadata filters
