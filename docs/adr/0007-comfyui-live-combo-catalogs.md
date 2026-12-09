# ADR-0007: Use live ComfyUI COMBO values for model and sampler selectors

- Status: Accepted
- Date: 2026-12-09

## Context

Workflow binding selection became metadata-driven in Phase 7, but users still had to type actual LoRA/model/sampler values in several places. ComfyUI already exposes those choices through node INPUT_TYPES and /object_info.

## Decision

- Normalize both known COMBO encodings from /object_info:
  - legacy list-of-options input spec
  - explicit COMBO with an options array
- Build a global LoRA catalog from all registered node classes exposing a lora_name COMBO.
- Add checkpoint_name, sampler_name and scheduler semantic bindings to Workflow Templates.
- Auto-detect checkpoint loader ckpt_name and KSampler sampler_name/scheduler inputs.
- Resolve Image Generation override choices from the selected template's bound node/input metadata.
- Preserve current workflow values when no override is selected.
- Allow custom values in GUI so previously saved or temporarily unavailable assets are not silently erased.

## Rationale

ComfyUI INPUT_TYPES uses COMBO values as the authoritative set of selectable runtime strings for many loaders and sampler controls. The options can be generated dynamically from the local model directories, so querying the running server is more accurate than maintaining a static list in this application. citeturn562286search0turn562286search6

## Consequences

Positive:
- LoRA filenames reflect the user's actual ComfyUI installation
- checkpoint/sampler/scheduler typos are greatly reduced
- custom nodes can contribute LoRA-like combo catalogs when they expose compatible input names
- workflow JSON does not need manual edits for common model/sampler changes

Trade-offs:
- available values depend on the currently running ComfyUI server and installed assets
- COMBO metadata may vary across custom-node implementations
- global lora_name aggregation can include values from several loader implementations
- offline mode cannot refresh live asset catalogs

## Future options

- expose VAE, ControlNet, upscale model and text encoder COMBO catalogs
- cache object_info for a short TTL
- add refresh buttons for asset catalogs
- query /object_info/{node_class} lazily for large installations
- display missing/stale saved asset warnings
