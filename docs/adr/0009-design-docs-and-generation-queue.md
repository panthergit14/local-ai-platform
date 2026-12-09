# ADR-0009: Responsibility-based design docs and persistent generation queue

- Status: Accepted
- Date: 2026-12-09

## Context

The original detailed design grew by appending one section per implementation phase. After workflow templates, object-info integration, presets and evaluation features were added, the document became difficult to review and the overall design no longer reflected the actual system.

At the same time, reusable Generation Presets created a need to execute multiple asset-generation jobs as one ordered operation.

## Decision

### Documentation

- Keep `docs/00_overall_design.md` as the current system-boundary document.
- Convert `docs/01_detailed_design.md` into an index.
- Store detailed design under `docs/design/`, split by responsibility instead of implementation phase.
- Update only the design file owning the changed responsibility.
- Add a new detailed-design file when a genuinely new responsibility appears.
- Continue to use ADRs for rationale and alternatives rather than current-state specification.

### Generation Queue

- Add category, purpose and tags to Generation Presets.
- Persist application-level queue items in SQLite.
- Queue presets in explicit position order.
- Execute queue items sequentially to avoid local GPU contention.
- Store queued/running/succeeded/failed status and error/result summaries.
- Continue after an item failure by default; allow stop-on-error.
- Treat ComfyUI's own prompt queue as a lower-level execution queue rather than replacing it.

## Rationale

ComfyUI documents `POST /prompt` as validation plus insertion into its execution queue, with `/queue` and `/history/{prompt_id}` available for execution state. The application therefore needs a separate higher-level queue for ordered creative jobs such as portrait -> face -> sprite, not a duplicate implementation of ComfyUI's node execution scheduler.

Responsibility-based documentation maps more directly to package and service ownership than phase-based append-only documentation.

## Consequences

Positive:
- design changes are easier to review
- overall architecture stays concise
- preset collections can be run as reproducible asset batches
- queue state survives GUI restarts
- one failed preset does not lose remaining work

Trade-offs:
- cross-cutting changes can require updates to more than one design file
- queue execution is initially synchronous from the GUI event
- preset references are resolved at execution time, so later profile/template edits affect queued work

## Future options

- queue item snapshot of full preset configuration
- cancel/retry/reorder queue items
- named preset collections/bundles
- prompt_id-aware ComfyUI history polling
- WebSocket progress in the GUI
- persisted queue worker process separate from the GUI
