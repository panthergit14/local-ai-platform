# ADR-0010: Preset Bundles are ordered references, not copied preset snapshots

- Status: Accepted
- Date: 2026-12-09

## Context

Generation Presets made individual generation jobs reusable, and Generation Queue made multiple presets executable in order. Repeated asset production still required manually selecting the same set of presets each time.

Examples include a character asset set composed of portrait, battle-face and walking-sprite presets.

## Decision

Introduce Preset Bundle / Asset Set as a persistent independent concept.

A Bundle stores:

- name
- description
- category
- tags
- ordered preset_ids

It does not copy the referenced Generation Preset configuration.

Bundle-to-Queue execution resolves the current preset records and enqueues them in stored order as one queue batch.

If any referenced preset is missing, enqueue fails explicitly rather than silently skipping it.

## Rationale

Generation Presets remain the source of truth for concrete generation settings. Copying their contents into Bundles would create duplicated configuration and require synchronized edits whenever a prompt, model, resolution or ranking policy changes.

The application-level Generation Queue remains responsible for ordered creative jobs. ComfyUI's server still owns lower-level workflow execution: POST /prompt validates a workflow and adds it to the ComfyUI execution queue, while queue/history routes expose execution state.

## Consequences

Positive:

- recurring asset sets become one-click queue operations
- preset edits automatically apply to every Bundle referencing them
- Bundle files remain small and reviewable
- ordering is explicit and persistent
- missing references are visible instead of producing incomplete asset sets

Trade-offs:

- a Bundle is not a historical snapshot
- changing a Preset changes future Bundle executions
- deleting a Preset can invalidate one or more Bundles

## Future options

- immutable Bundle execution snapshots
- clone Bundle
- nested Bundles
- parameterized Asset Set templates reusable across characters
- per-Bundle output directory templates
- retry failed Bundle batch
