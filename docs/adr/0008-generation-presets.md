# ADR-0008: Generation presets compose reusable creative workflows

- Status: Accepted
- Date: 2026-12-09

## Context

Character Profiles and Workflow Templates removed most repeated configuration, but users still had to repeatedly select the same character, model, sampler, resolution, Best-of-N size and evaluation weights for recurring asset types.

## Decision

Introduce Generation Presets as a separate persistent concept that references Character Profile and Workflow Template IDs while storing generation-specific overrides.

A preset stores:

- character_id
- workflow_template_id
- checkpoint
- sampler
- scheduler
- width / height
- additional positive / negative prompt
- seed strategy / seed
- candidate count
- top-k
- required tags
- semantic / tag / preference / identity weights

Character LoRA remains owned by Character Profile and is not copied into presets.

Workflow Templates gain semantic width/height bindings. Standard latent nodes exposing literal width and height inputs are auto-detected.

## Rationale

ComfyUI API-format workflows keep widget values as node inputs. The official example stores checkpoint, sampler, scheduler, seed and EmptyLatentImage width/height directly in the executable graph, making runtime preset injection compatible with the same binding architecture already used for prompts and LoRA.

Keeping LoRA on Character Profile avoids duplicating character identity configuration across many asset presets.

## Consequences

Positive:
- recurring asset types become one-selection workflows
- resolution becomes reusable and auditable
- evaluation policy can differ by asset type
- changing a character LoRA does not require editing every preset
- presets remain editable JSON files

Trade-offs:
- presets reference other mutable objects by ID
- missing Character/Template references can produce stale presets
- some custom workflows may require manual width/height binding
- preset proliferation may eventually require tags/folders/search

## Future options

- preset categories and tags
- duplicate preset
- import/export preset bundles
- per-preset output directory and filename prefix
- aspect-ratio shortcuts
- style profiles independent from Character Profiles
- bulk generation queue from multiple presets
