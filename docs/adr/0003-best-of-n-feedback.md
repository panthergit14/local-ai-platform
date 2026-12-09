# ADR-0003: Best-of-N generation and human preference feedback

- Status: Accepted
- Date: 2026-12-09

## Context

Generated images need to be ranked before human review, but a single prompt similarity score is insufficient for character-oriented game assets. The system also needs to learn from previous human approvals without immediately introducing a second trainable large model.

## Decision

- Generate N candidates by submitting the same ComfyUI API workflow N times.
- Treat workflow seed/batch behavior as workflow configuration rather than hard-coding ComfyUI node IDs in the manager.
- Rank candidates with a weighted composite of:
  - OpenCLIP prompt relevance
  - WD Tagger required-tag match
  - human preference score
- Store Approve/Reject decisions in SQLite.
- Compute the first preference model from OpenCLIP image-embedding centroids of approved vs rejected images.
- Copy only top-k candidates into review; keep original generated images in the ComfyUI output.
- Require explicit human approval before an image reaches gold/training data.

## Evidence and rationale

CLIP-style models rank images against text by comparing normalized image and text representations, which makes them suitable for relative candidate ranking rather than absolute correctness. WD Tagger v3 exposes general and character tags and is therefore useful for explicit visual-attribute checks in anime-oriented datasets.

## Consequences

Positive:
- ranking immediately benefits from human review history
- no extra classifier training is required at the beginning
- semantic, tag, and preference terms remain independently tunable
- top-k review reduces human workload

Trade-offs:
- preference centroid scoring repeatedly embeds feedback images and will need caching as history grows
- exact required-tag matching depends on WD tag vocabulary
- repeated workflow submission assumes the workflow produces variation (for example randomized seed)
- ranking is advisory and can still prefer visually flawed images

## Future options

- cache feedback embeddings in SQLite
- reference-image identity similarity
- facial/character embedding models
- learned logistic/MLP preference model
- pairwise preference learning
- best-of-N diversity penalty
- seed mutation through workflow templates
