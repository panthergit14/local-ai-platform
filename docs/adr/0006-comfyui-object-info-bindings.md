# ADR-0006: Use ComfyUI object_info for workflow binding selectors

- Status: Accepted
- Date: 2026-12-09

## Context

Phase 6 removed most direct workflow JSON editing, but custom workflows still required users to type node IDs and input names manually. This is fragile and unnecessary because the running ComfyUI server exposes authoritative node metadata.

## Decision

- Query ComfyUI `GET /object_info` through the ComfyUI adapter.
- Join each API-workflow node's `class_type` to its live node metadata.
- Present workflow nodes as dropdown choices using node ID, display name and class type.
- Present inputs in a second dropdown that is refreshed when the selected node changes.
- Show input type information from required/optional metadata.
- Limit binding choices primarily to inputs already present on the API workflow node.
- Preserve unknown workflow inputs as `UNKNOWN` rather than hiding them.
- Fall back to workflow-only metadata when ComfyUI is offline.
- Keep the Phase 6 binding persistence format unchanged.

## Rationale

ComfyUI builds `/object_info` from the node classes registered in the running server. This includes custom nodes and their declared input schemas, so it is a better source for dynamic UI construction than a hard-coded list of known node classes.

The API workflow itself remains authoritative for which node instances exist in the selected workflow. Combining both sources gives:

```text
Workflow instance graph
+
Live node-class metadata
=
safe binding selector
```

## Consequences

Positive:
- users no longer type node IDs/input names for normal template setup
- custom nodes are discoverable without application releases
- input types are visible during mapping
- stored template JSON remains compatible with existing templates
- template setup remains possible if ComfyUI is temporarily offline

Trade-offs:
- metadata describes node classes, not semantic intent, so a custom STRING input is not automatically assumed to be a prompt
- a custom node may expose dynamic behavior not fully represented by static metadata
- object_info can be large when many custom-node packs are installed

## Future options

- cache object_info with a short TTL
- use `GET /object_info/{node_class}` lazily after node selection
- add semantic filtering of input choices by expected type
- expose COMBO options such as LoRA/checkpoint names directly in GUI
- add stale/custom-node warnings when a stored workflow references a class absent from object_info
