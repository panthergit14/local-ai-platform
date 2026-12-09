# ADR-0002: Metadata synchronization, human review, run registry, evaluation

- Status: Accepted
- Date: 2026-12-09

## Context

The project now needs to connect collection, preparation, training and generation without losing provenance or allowing automatic scores to silently become training truth.

## Decision

- Keep JSONL provenance metadata, but synchronize mutable path/status fields through MetadataStore.
- Add an explicit metadata reconciliation command for pre-existing datasets.
- Use a local Gradio Gallery-based UI for human review.
- Only an explicit human Approve action can move review data into gold.
- Track training runs in a separate SQLite database.
- Evaluate generated images with OpenCLIP prompt relevance and store results as JSONL manifests.
- Keep generated-image scores advisory; they do not automatically promote data into gold.
- For the first generation loop, detect new files in the configured ComfyUI output folder after workflow submission and evaluate only those new files.

## Consequences

Positive:
- provenance remains repairable after file moves
- review decisions are explicit and auditable
- training failures and outputs have stable run IDs
- generated images can be ranked/filtered without destructive automation
- no external database or hosted review service is required

Trade-offs:
- JSONL reconciliation is linear in manifest size
- filesystem-based ComfyUI output detection assumes a shared local output folder
- OpenCLIP semantic score is not a complete quality metric
- Gradio is an optional extra dependency

## Alternatives

- migrate all metadata to SQLite immediately
- use FastAPI plus a custom frontend for review
- use MLflow/W&B for run tracking
- use ComfyUI WebSocket/history as the only generation completion signal
- automatically feed high-scoring generated images back into training

These alternatives remain possible future adapters or migrations.
