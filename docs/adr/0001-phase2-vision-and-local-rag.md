# ADR-0001: Phase 2 vision helpers and local RAG

- Status: Accepted
- Date: 2026-12-09

## Context

The platform needs automatic image dataset preparation and a local knowledge retrieval path without turning the core application into a hard dependency on one ML framework or vector database.

## Decision

- Use OpenCLIP behind `SemanticFilterPort` for coarse image/text relevance filtering.
- Use SmilingWolf WD Tagger v3 behind `TaggerPort` for anime-oriented training tags.
- Use Hugging Face Transformers image-to-text behind `CaptionerPort` for optional natural-language captions.
- Keep ML packages in `requirements-ml.txt` and import them lazily.
- Use Ollama `/api/embed` behind `EmbeddingPort`.
- Use a transparent SQLite implementation behind `VectorStorePort` for the first local RAG implementation.
- Never automatically promote collected data to `gold`; automated processing can only prepare data for `review`.

## Consequences

Positive:
- Core CLI stays lightweight.
- Model/backend changes are isolated to adapters.
- RAG works without running a separate vector database.
- Training data remains auditable.

Trade-offs:
- SQLite cosine search loads embeddings into Python and is not intended for very large corpora.
- OpenCLIP thresholds are model-dependent and require tuning.
- WD Tagger is specialized toward anime/Danbooru-style tagging.
- Model downloads can be large and are intentionally not managed by Git.

## Alternatives

- Chroma/Qdrant/FAISS for initial vector storage.
- A single multimodal VLM for filtering, tagging and captioning.
- Putting all ML dependencies in the default installation.

These remain valid future adapters if scale or quality requirements change.
